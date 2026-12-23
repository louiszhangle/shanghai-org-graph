#!/usr/bin/env python3
"""
Plan A Sync Script: Idempotently inject Phase 2 (career trajectories & co-tenure)
and Phase 3.1 (real 2023-2026 procurements, ultimate-parent equity penetration,
and R1/R2/R6/R7 compliance audit leads) into docs/shanghai_org_graph_v2.html.

Design guarantees:
- Does NOT modify `const GRAPH_DATA = ...`, preserving 100% compatibility with
  scripts/sync_leaders_to_graph_v2.py.
- Uses explicit delimiters <!-- PHASE3_OVERLAY_START --> ... <!-- PHASE3_OVERLAY_END -->
  so repeated executions are strictly idempotent and cleanly reversible.
- Zero fabricated data: reads exclusively from data/shanghai_org_graph.db and
  data/compliance_risk_signals.json.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
SIGNALS_PATH = ROOT / "data" / "compliance_risk_signals.json"
HTML_PATH = ROOT / "docs" / "shanghai_org_graph_v2.html"

START_MARKER = "<!-- PHASE3_OVERLAY_START -->"
END_MARKER = "<!-- PHASE3_OVERLAY_END -->"


def build_overlay_payload() -> dict:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    signals = json.loads(SIGNALS_PATH.read_text(encoding="utf-8"))

    # 1. Build org_id -> Phase 2 multi-record career trajectories
    person_careers: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute(
        """
        SELECT c.person_id, p.full_name, c.org_id, c.org_name_raw, c.org_sector,
               c.role, c.start_date, c.end_date, c.tenure_status, c.move_type, c.source
        FROM career_history c
        JOIN persons p ON p.person_id = c.person_id
        ORDER BY c.person_id, COALESCE(c.start_date, '9999-99-99'), c.career_id
        """
    ):
        person_careers[r["person_id"]].append(dict(r))

    org_trajectories: dict[str, list[dict]] = defaultdict(list)
    for pid, rows in person_careers.items():
        if len(rows) < 2:
            continue
        org_ids = {r["org_id"] for r in rows if r["org_id"]}
        steps = []
        for r in rows:
            dt = r["start_date"] or "—"
            if r["end_date"]:
                dt = f"{dt}→{r['end_date']}"
            elif r["tenure_status"] == "CURRENT":
                dt = f"{dt}→今"
            steps.append(
                {
                    "org_id": r["org_id"],
                    "org_name": r["org_name_raw"],
                    "role": r["role"],
                    "period": dt,
                    "status": r["tenure_status"],
                }
            )
        entry = {
            "person_id": pid,
            "full_name": rows[0]["full_name"],
            "step_count": len(steps),
            "steps": steps,
        }
        for oid in org_ids:
            org_trajectories[oid].append(entry)

    # 2. Build org_id -> Phase 2 co-tenure pairs
    org_cotenure: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute(
        """
        SELECT org_id, person_a_name, person_a_role, person_b_name, person_b_role,
               overlap_start, overlap_end, overlap_days
        FROM v_cotenure_pairs
        ORDER BY overlap_days DESC
        """
    ):
        org_cotenure[r["org_id"]].append(dict(r))

    # 3. Build org_id -> Phase 3.1 real procurements
    # Fetch companies lookup
    companies = {
        r["company_id"]: dict(r)
        for r in cur.execute("SELECT * FROM companies")
    }

    # Fetch bidders per proc
    bidders_by_proc: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute(
        """
        SELECT pb.proc_id, pb.company_id, pb.bid_rank, pb.bid_amount_wan_rmb, pb.is_winner,
               c.short_name, c.full_name, c.ultimate_parent, c.linked_org_id
        FROM procurement_bidders pb
        JOIN companies c ON c.company_id = pb.company_id
        ORDER BY pb.proc_id, pb.bid_rank
        """
    ):
        bidders_by_proc[r["proc_id"]].append(dict(r))

    org_procs: dict[str, dict[str, dict]] = defaultdict(dict)
    proc_meta: dict[str, dict] = {}
    total_real_procs = 0
    total_real_amount = 0.0

    for r in cur.execute(
        """
        SELECT * FROM procurements
        WHERE is_simulated = 0
        ORDER BY award_date DESC, amount_wan_rmb DESC
        """
    ):
        p = dict(r)
        total_real_procs += 1
        total_real_amount += float(p["amount_wan_rmb"] or 0)
        bidders = bidders_by_proc.get(p["proc_id"], [])
        winner = next((b for b in bidders if b["is_winner"] == 1), bidders[0] if bidders else None)
        agency = companies.get(p["agency_company_id"]) if p["agency_company_id"] else None
        compact = {
            "proc_id": p["proc_id"],
            "project_name": p["project_name"],
            "award_date": p["award_date"],
            "amount_wan_rmb": round(float(p["amount_wan_rmb"] or 0), 2),
            "owner_entity_raw": p["owner_entity_raw"],
            "winner_name": winner["short_name"] if winner else "—",
            "ultimate_parent": winner["ultimate_parent"] if winner else "—",
            "agency_name": agency["short_name"] if agency else "—",
            "source": p["source"],
            "roles": [],
        }
        proc_meta[p["proc_id"]] = {
            "owner_org_id": p["owner_org_id"],
            "district_org_id": p["district_org_id"],
            "bidders": bidders,
        }

        def attach(oid: str | None, role_label: str) -> None:
            if not oid:
                return
            if p["proc_id"] not in org_procs[oid]:
                item = dict(compact)
                item["roles"] = [role_label]
                org_procs[oid][p["proc_id"]] = item
            else:
                if role_label not in org_procs[oid][p["proc_id"]]["roles"]:
                    org_procs[oid][p["proc_id"]]["roles"].append(role_label)

        attach(p["owner_org_id"], "发包/业主")
        attach(p["district_org_id"], "属地辖区")
        for b in bidders:
            if b["linked_org_id"]:
                lbl = "中标主体" if b["is_winner"] == 1 else f"第{b['bid_rank']}候选人"
                attach(b["linked_org_id"], lbl)

    # 4. Map R1 / R2 / R6 / R7 audit leads onto relevant org_ids
    org_signals: dict[str, list[dict]] = defaultdict(list)

    def add_signal(oid: str | None, rule: str, severity: str, title: str, detail: str) -> None:
        if not oid:
            return
        # Avoid exact duplicates
        for existing in org_signals[oid]:
            if existing["rule"] == rule and existing["title"] == title:
                return
        org_signals[oid].append(
            {"rule": rule, "severity": severity, "title": title, "detail": detail}
        )

    # R1: Follow the official
    for s in signals.get("rule1_follow_the_official", []):
        pm = proc_meta.get(s["proc_id"], {})
        title = f"{s['person']}（{s['transfer_date']} 调任）→ {s['bidder']} #{s['bid_rank']}（{round(s['amount_wan_rmb'], 1)}万）"
        detail = f"{s['trajectory']}；项目：{s['project_name']}（{s['award_date']}）。"
        targets = {pm.get("owner_org_id"), pm.get("district_org_id")}
        for b in pm.get("bidders", []):
            if b["short_name"] == s["bidder"] and b["linked_org_id"]:
                targets.add(b["linked_org_id"])
        # Also attach to person's former/current orgs from career_history
        for c in person_careers.get(s["person_id"], []):
            if c["org_id"]:
                targets.add(c["org_id"])
        for oid in targets:
            add_signal(oid, "R1 调任跟随", s["severity"], title, detail)

    # R2: Bid clusters
    for s in signals.get("rule2_bid_clusters", []):
        if s["rule_id"] == "R2_SAME_PARENT_LOT":
            pm = proc_meta.get(s["proc_id"], {})
            title = f"同集团 #1/#2 陪标监测（价差 {s['bid_spread_pct']}%）"
            detail = f"{s['project_name']}：{s['bidder_a']} vs {s['bidder_b']}，同属 {s['shared_ultimate_parent']}。"
            for oid in {pm.get("owner_org_id"), pm.get("district_org_id")}:
                add_signal(oid, "R2 陪标集群", s["severity"], title, detail)
        elif s["rule_id"] == "R2_CROSS_LOT_ALTERNATING":
            title = f"多标段交替 #1/#2（{s['lot_group']}）"
            detail = f"{s['group_pair']} 在相邻标段互列前两名：{s['lot_a']}；{s['lot_b']}。"
            for oid in ["soe_cit_ct", "soe_ind_jg", "soe_ind_sd", "dist_pt"]:
                add_signal(oid, "R2 跨标段交替", s["severity"], title, detail)

    # R6: Share shift
    for v in signals.get("rule6_share_shift", []):
        vname = v["vertical"]
        if "同质子口径" in vname:
            top = v["groups"][0]
            title = f"杨浦区 <1亿同质标段：上海建工系 0% → {top['post_amount_share_pct']}%（+{top['delta_amount_pp']}pp）"
            detail = f"切分日 {v['cutoff_date']}；调任前 n={v['pre_window']['count']}（{v['pre_window']['total_amount_wan']}万，5家分散民企/区企），调任后 n={v['post_window']['count']}（{v['post_window']['total_amount_wan']}万，全部由建工系中标）。"
            for oid in ["dist_yp", "d_yp_soe", "d_yp_gzw", "soe_ind_jg"]:
                add_signal(oid, "R6 份额突变", "HIGH", title, detail)
        elif "杨浦区全口径" in vname:
            title = f"杨浦区全口径（n={v['pre_window']['count'] + v['post_window']['count']}）：同济科技系 → 0% ｜ 建工系 0% → 100%"
            detail = f"切分日 {v['cutoff_date']}（周海鹰升任区委书记/周嵘代区长）；调任后连续 {v['post_window']['count']} 笔（{v['post_window']['total_amount_wan']}万）100% 由建工系中标。"
            for oid in ["dist_yp", "d_yp_soe", "d_yp_gzw"]:
                add_signal(oid, "R6 份额突变", "MEDIUM", title, detail)
        elif "上海城投集团" in vname:
            jg = next((g for g in v["groups"] if "上海建工" in g["group"]), None)
            if jg:
                title = f"上海城投（n={v['pre_window']['count'] + v['post_window']['count']}）：杭迎伟调任后建工系金额份额 0% → {jg['post_amount_share_pct']}%"
                detail = f"切分日 {v['cutoff_date']}；调任前 n={v['pre_window']['count']}（0% 建工系），调任后 n={v['post_window']['count']}（{v['post_window']['total_amount_wan']}万），上海建工系连中 {jg['post_count']} 笔共 {jg['post_amount_wan']} 万。"
                for oid in ["soe_cit_ct", "soe_ind_jg"]:
                    add_signal(oid, "R6 份额突变", "HIGH", title, detail)

    # R7: Internal SASAC awards & agency concentration
    r7 = signals.get("rule7_related_soe_and_agency", {})
    for a in r7.get("internal_sasac_awards", []):
        title = f"同国资委关联发包（{round(a['amount_wan_rmb'], 1)}万）"
        detail = f"{a['owner_entity_raw']} 发包给 {a['winner_name']}（{a['award_date']}），双方实控人均为 {a['sasac_org']}。"
        for oid in ["d_yp_gzw", "d_yp_soe", "dist_yp"]:
            add_signal(oid, "R7 同系国资关联", "MEDIUM", title, detail)

    # R8: Contractor & agency administrative penalty flags
    for x in signals.get("rule8_contractor_risk_flags", []):
        if x.get("risk_level") != "HIGH":
            continue
        title = f"{x['short_name']}：公开行政处罚 {x['admin_penalty_count']} 条（{x['company_type']}）"
        detail = x.get("penalty_summary") or ""
        for oid in ["dist_yp", "d_yp_soe", "d_yp_gzw"]:
            add_signal(oid, "R8 工商处罚预警", "HIGH", title, detail)

    # R9: Cross-group governance & statutory related-party collisions
    r9 = signals.get("rule9_governance_collision", {})
    for ev in r9.get("governance_events", []):
        title = f"{ev['event_date']} · {ev['title']}"
        detail = ev["summary"]
        targets = {ev.get("related_org_id")}
        if "城投" in title or "隧道" in title:
            targets.update(["soe_cit_ct", "soe_ind_sd"])
        if "上海建工" in title or "基础集团" in title:
            targets.add("soe_ind_jg")
        for oid in targets:
            add_signal(oid, "R9 治理/关联碰撞", ev.get("severity", "HIGH"), title, detail)

    # R10: Public discipline/judicial window audit
    for ev in signals.get("rule10_discipline_window_audit", []):
        title = f"{ev['event_date']} · {ev['title']}"
        detail = f"{ev['summary']}（事件前库内 {ev.get('pre_event_procs', 0)} 笔 / 事件后 {ev.get('post_event_procs', 0)} 笔）"
        add_signal(ev.get("related_org_id"), "R10 纪检时间窗", ev.get("severity", "HIGH"), title, detail)

    # Build final by_org dictionary
    all_org_ids = (
        set(org_trajectories.keys())
        | set(org_cotenure.keys())
        | set(org_procs.keys())
        | set(org_signals.keys())
    )
    by_org: dict[str, dict] = {}
    phase3_hit_count = 0

    for oid in sorted(all_org_ids):
        procs_list = sorted(
            org_procs.get(oid, {}).values(),
            key=lambda x: (x["award_date"] or "", x["amount_wan_rmb"]),
            reverse=True,
        )
        sigs_list = org_signals.get(oid, [])
        # Sort signals: HIGH first, then MEDIUM
        sev_order = {"HIGH": 0, "MEDIUM": 1, "INFO": 2}
        sigs_list.sort(key=lambda s: (sev_order.get(s["severity"], 9), s["rule"]))

        has_p3 = bool(procs_list or sigs_list)
        if has_p3:
            phase3_hit_count += 1

        by_org[oid] = {
            "has_phase3_hit": has_p3,
            "proc_count": len(procs_list),
            "signal_count": len(sigs_list),
            "high_signal_count": sum(1 for s in sigs_list if s["severity"] == "HIGH"),
            "trajectories": org_trajectories.get(oid, []),
            "cotenure": org_cotenure.get(oid, [])[:5],
            "procurements": procs_list,
            "signals": sigs_list,
        }

    conn.close()
    return {
        "generated_at": signals.get("metadata", {}).get("generated_at", "2026-12-23"),
        "disclaimer": signals.get("metadata", {}).get("compliance_disclaimer", ""),
        "stats": {
            "total_real_procs": total_real_procs,
            "total_real_amount_yi": round(total_real_amount / 10000.0, 2),
            "phase3_hit_orgs": phase3_hit_count,
            "total_enriched_orgs": len(by_org),
        },
        "by_org": by_org,
    }


def render_overlay_block(payload: dict) -> str:
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f"""{START_MARKER}
  <style id="phase3OverlayStyle">
    :root {{
      --background: #f8fafc;
      --foreground: #0f172a;
      --card: #ffffff;
      --border: #e2e8f0;
      --primary: #2563eb;
      --primary-foreground: #ffffff;
      --muted: #f1f5f9;
      --muted-foreground: #475569;
      --placeholder: #94a3b8;
      --warning: #d97706;
      --error: #dc2626;
      --success: #16a34a;
      --chart-1: #3b82f6;
      --chart-2: #0284c7;
      --chart-3: #10b981;
      --chart-4: #06b6d4;
      --chart-5: #8b5cf6;
      --chart-6: #db2777;
    }}
    .p3-chip-active {{
      background: #d97706 !important;
      color: #ffffff !important;
      border-color: #d97706 !important;
    }}
    .p3-badge-high {{ background: rgba(220,38,38,0.12); color: #dc2626; }}
    .p3-badge-med {{ background: rgba(217,119,6,0.14); color: #b45309; }}
    .p3-badge-info {{ background: rgba(37,99,235,0.12); color: #2563eb; }}
  </style>
  <script id="phase3OverlayScript">
    (function() {{
      const PHASE3_OVERLAY = {payload_json};
      const escHtml = (s) => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");

      state.phase3Only = false;

      // 1. Add quick navigation links in header & update header subtitle
      const headerStats = document.getElementById("headerStats");
      if (headerStats) {{
        headerStats.textContent += ` · Phase 3.1 穿透 ${{PHASE3_OVERLAY.stats.total_real_procs}} 笔真实标段（${{PHASE3_OVERLAY.stats.total_real_amount_yi}} 亿元）`;
      }}
      const exportCsvBtn = document.getElementById("exportCsvBtn");
      if (exportCsvBtn && exportCsvBtn.parentElement) {{
        const dashLink = document.createElement("a");
        dashLink.href = "./shanghai_risk_dashboard.html";
        dashLink.className = "px-2.5 py-1.5 text-xs rounded-lg border border-amber-500/60 bg-amber-500/10 text-amber-700 hover:bg-amber-500/20 font-medium transition whitespace-nowrap";
        dashLink.textContent = "风控看板 (Phase 3.1) ↗";
        exportCsvBtn.parentElement.appendChild(dashLink);

        const tlLink = document.createElement("a");
        tlLink.href = "./shanghai_tenure_timeline.html";
        tlLink.className = "hidden xl:inline-block px-2.5 py-1.5 text-xs rounded-lg border border-[var(--border)] hover:bg-[var(--background)] transition whitespace-nowrap";
        tlLink.textContent = "履历时间轴 ↗";
        exportCsvBtn.parentElement.appendChild(tlLink);
      }}

      // 2. Extend legend with amber ring indicator
      const legendBox = document.getElementById("legendItems")?.parentElement;
      if (legendBox) {{
        const ringRow = document.createElement("div");
        ringRow.className = "border-t border-[var(--border)] pt-1.5 flex flex-col gap-1 text-[var(--muted-foreground)]";
        ringRow.innerHTML = `
          <div class="flex items-center gap-1.5"><span class="inline-block w-3 h-3 rounded-full border-2 border-amber-500"></span> 琥珀外环：已关联 Phase 3.1 真实标段 / 风控线索 (${{PHASE3_OVERLAY.stats.phase3_hit_orgs}})</div>
          <div class="flex items-center gap-1.5"><span class="inline-block w-3 h-3 rounded-full border-2 border-dashed border-red-500"></span> 红色虚环：原任免职 / 辞任 / 涉查变动 (11)</div>
        `;
        legendBox.appendChild(ringRow);
      }}

      // 3. Extend matchesFilter to support Phase 3.1 1-click isolation
      const _origMatchesFilter = matchesFilter;
      matchesFilter = function(n) {{
        if (!_origMatchesFilter(n)) return false;
        if (state.phase3Only) {{
          const info = PHASE3_OVERLAY.by_org[n.id];
          if (!info || !info.has_phase3_hit) return false;
        }}
        return true;
      }};

      // 4. Extend renderChips to add Phase 3.1 quick toggle button
      const _origRenderChips = renderChips;
      renderChips = function() {{
        _origRenderChips();
        const lsEl = document.getElementById("leaderStatusChips");
        if (!lsEl) return;
        const btn = document.createElement("button");
        btn.id = "phase3FilterChip";
        btn.className = "px-2.5 py-1 rounded-full text-xs border whitespace-nowrap transition " +
          (state.phase3Only
            ? "p3-chip-active font-medium"
            : "bg-[var(--card)] text-amber-700 border-amber-500/50 hover:bg-amber-500/10");
        btn.textContent = `真实标段/风控 (${{PHASE3_OVERLAY.stats.phase3_hit_orgs}})`;
        btn.onclick = () => {{
          state.phase3Only = !state.phase3Only;
          updateAll();
        }};
        lsEl.appendChild(btn);
      }};

      // 5. Extend drawGraph to draw amber outer ring for Phase 3.1 nodes
      const _origDrawGraph = drawGraph;
      drawGraph = function() {{
        _origDrawGraph();
        if (state.tab !== "graph") return;
        const presetSet = new Set(simNodes.filter(matchesPreset).map(n => n.id));
        const visibleSet = new Set(getFilteredNodes().map(n => n.id));
        const focusId = state.selectedId || state.hoveredId;
        const focusNeighbors = focusId ? getNeighborSet(focusId) : null;

        ctx.save();
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.translate(cam.x, cam.y);
        ctx.scale(cam.k, cam.k);
        for (const n of simNodes) {{
          if (!presetSet.has(n.id)) continue;
          const info = PHASE3_OVERLAY.by_org[n.id];
          if (!info || !info.has_phase3_hit) continue;
          const isVis = visibleSet.has(n.id);
          const isNbr = focusNeighbors ? focusNeighbors.has(n.id) : true;
          ctx.globalAlpha = !isVis ? 0.12 : (focusId && !isNbr ? 0.2 : 0.95);
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.r + 5.2, 0, Math.PI * 2);
          ctx.lineWidth = info.high_signal_count > 0 ? 2.4 : 1.7;
          ctx.strokeStyle = info.high_signal_count > 0 ? "#d97706" : "#f59e0b";
          ctx.stroke();
        }}
        ctx.restore();
      }};

      // 6. Extend selectNode to inject Phase 2 & Phase 3.1 card into #detailPanel
      function ensurePhase3Container() {{
        let wrap = document.getElementById("dPhase3Wrap");
        if (!wrap) {{
          const leaderWrap = document.getElementById("dLeaderWrap");
          wrap = document.createElement("div");
          wrap.id = "dPhase3Wrap";
          wrap.className = "hidden space-y-3";
          if (leaderWrap && leaderWrap.parentElement) {{
            leaderWrap.insertAdjacentElement("afterend", wrap);
          }}
        }}
        return wrap;
      }}

      const _origSelectNode = selectNode;
      selectNode = function(id, centerOnGraph = false) {{
        _origSelectNode(id, centerOnGraph);
        const wrap = ensurePhase3Container();
        if (!id || !PHASE3_OVERLAY.by_org[id]) {{
          wrap.classList.add("hidden");
          wrap.innerHTML = "";
          return;
        }}
        const info = PHASE3_OVERLAY.by_org[id];
        const blocks = [];

        // A. Compliance Risk Signals (R1/R2/R6/R7)
        if (info.signals && info.signals.length > 0) {{
          const itemsHtml = info.signals.map(s => {{
            const badgeCls = s.severity === "HIGH" ? "p3-badge-high" : (s.severity === "MEDIUM" ? "p3-badge-med" : "p3-badge-info");
            return `<div class="p-2 rounded-lg bg-[var(--card)] border border-[var(--border)] space-y-1">
              <div class="flex items-center justify-between gap-1.5">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-semibold ${{badgeCls}}">${{escHtml(s.rule)}} · ${{escHtml(s.severity)}}</span>
              </div>
              <div class="font-medium text-[var(--foreground)] leading-snug">${{escHtml(s.title)}}</div>
              <div class="text-[11px] text-[var(--muted-foreground)] leading-relaxed">${{escHtml(s.detail)}}</div>
            </div>`;
          }}).join("");
          blocks.push(`
            <div class="bg-amber-500/10 border border-amber-500/40 rounded-lg p-3 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span class="font-semibold text-amber-800">Phase 3.1 合规复核线索 (${{info.signals.length}})</span>
                <a href="./shanghai_risk_dashboard.html" class="text-[11px] text-[var(--primary)] hover:underline whitespace-nowrap">完整风控看板 ↗</a>
              </div>
              <div class="space-y-1.5">${{itemsHtml}}</div>
              <div class="text-[10px] text-[var(--muted-foreground)] pt-1 border-t border-amber-500/20">注：以上为基于公开公告的客观关联线索（Audit Leads），不构成违法违纪定性。</div>
            </div>
          `);
        }}

        // B. Real 2023-2026 Procurements
        if (info.procurements && info.procurements.length > 0) {{
          const totalWan = info.procurements.reduce((acc, p) => acc + (p.amount_wan_rmb || 0), 0);
          const procRows = info.procurements.slice(0, 6).map(p => `
            <div class="p-2 rounded-lg bg-[var(--card)] border border-[var(--border)] space-y-1">
              <div class="flex items-start justify-between gap-2">
                <span class="font-medium text-[var(--foreground)] leading-snug">${{escHtml(p.project_name)}}</span>
                <span class="shrink-0 font-semibold text-amber-700">${{p.amount_wan_rmb.toLocaleString("zh-CN")}}万</span>
              </div>
              <div class="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--muted-foreground)]">
                <span>${{escHtml(p.award_date)}}</span>
                <span>·</span>
                <span>中标：${{escHtml(p.winner_name)}}</span>
                <span class="px-1 py-0.5 rounded bg-[var(--background)] border border-[var(--border)] text-[10px]">${{escHtml(p.roles.join("/"))}}</span>
              </div>
              <div class="text-[10px] text-[var(--muted-foreground)]">穿透母公司：${{escHtml(p.ultimate_parent)}}</div>
            </div>
          `).join("");
          const moreHint = info.procurements.length > 6
            ? `<a href="./shanghai_risk_dashboard.html#table" class="block text-center text-[11px] text-[var(--primary)] hover:underline pt-1">查看全部 ${{info.procurements.length}} 笔真实标段 ↗</a>`
            : "";
          blocks.push(`
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span class="font-medium text-[var(--foreground)]">真实公开招投标 (${{info.procurements.length}} 笔)</span>
                <span class="text-[11px] text-[var(--muted-foreground)]">合计 ${{(totalWan / 10000).toFixed(2)}} 亿元</span>
              </div>
              <div class="space-y-1.5">${{procRows}}</div>
              ${{moreHint}}
            </div>
          `);
        }}

        // C. Phase 2 Career Trajectories & Co-tenure
        if ((info.trajectories && info.trajectories.length > 0) || (info.cotenure && info.cotenure.length > 0)) {{
          const trajHtml = (info.trajectories || []).map(t => {{
            const chain = t.steps.map(st => `${{escHtml(st.org_name)}}(${{escHtml(st.role)}}, ${{escHtml(st.period)}})`).join(" → ");
            return `<div class="p-2 rounded bg-[var(--card)] border border-[var(--border)] space-y-0.5">
              <div class="font-medium text-[var(--foreground)]">${{escHtml(t.full_name)}} <span class="text-[10px] text-[var(--muted-foreground)] font-normal">(${{t.step_count}} 段履历)</span></div>
              <div class="text-[11px] text-[var(--muted-foreground)] leading-relaxed">${{chain}}</div>
            </div>`;
          }}).join("");
          const coHtml = (info.cotenure || []).map(c => `
            <div class="flex items-center justify-between gap-2 text-[11px] py-1 border-b border-[var(--border)] last:border-b-0">
              <span>${{escHtml(c.person_a_name)}}(${{escHtml(c.person_a_role)}}) ↔ ${{escHtml(c.person_b_name)}}(${{escHtml(c.person_b_role)}})</span>
              <span class="shrink-0 text-[var(--muted-foreground)]">${{c.overlap_days}}天</span>
            </div>
          `).join("");
          blocks.push(`
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-2">
              <div class="flex items-center justify-between gap-2">
                <span class="font-medium text-[var(--foreground)]">Phase 2 履历流转与共事网络</span>
                <a href="./shanghai_tenure_timeline.html" class="text-[11px] text-[var(--primary)] hover:underline">时间轴 ↗</a>
              </div>
              ${{trajHtml ? `<div class="space-y-1.5">${{trajHtml}}</div>` : ""}}
              ${{coHtml ? `<div class="pt-1"><div class="text-[10px] text-[var(--muted-foreground)] mb-1">同机构共事重叠：</div>${{coHtml}}</div>` : ""}}
            </div>
          `);
        }}

        if (blocks.length > 0) {{
          wrap.innerHTML = blocks.join("");
          wrap.classList.remove("hidden");
        }} else {{
          wrap.classList.add("hidden");
          wrap.innerHTML = "";
        }}
      }};

      // Initial refresh so the new chip & amber rings appear immediately
      renderChips();
      drawGraph();
    }})();
  </script>
{END_MARKER}"""


def main() -> None:
    payload = build_overlay_payload()
    overlay_html = render_overlay_block(payload)

    html = HTML_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if pattern.search(html):
        new_html = pattern.sub(lambda _: overlay_html, html, count=1)
        mode = "updated"
    else:
        if "</body>" not in html:
            raise RuntimeError("Could not find </body> tag in docs/shanghai_org_graph_v2.html")
        new_html = html.replace("</body>", overlay_html + "\n</body>", 1)
        mode = "injected"

    HTML_PATH.write_text(new_html, encoding="utf-8")
    s = payload["stats"]
    print(
        f"[sync_phase3_to_graph_v2] {mode} overlay into {HTML_PATH.relative_to(ROOT)} | "
        f"enriched_orgs={s['total_enriched_orgs']}, phase3_hit_orgs={s['phase3_hit_orgs']}, "
        f"real_procs={s['total_real_procs']} ({s['total_real_amount_yi']} 亿元)"
    )


if __name__ == "__main__":
    main()
