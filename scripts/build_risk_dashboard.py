#!/usr/bin/env python3
"""
Build standalone interactive Phase 4A/4B Compliance Risk & Share-Shift Dashboard:
  docs/shanghai_risk_dashboard.html

Reads exclusively from:
  - data/shanghai_org_graph.db (24 real procurements, 36 companies, 12 equity links,
    13 corporate officers, 6 risk profiles, 6 compliance/discipline events)
  - data/compliance_risk_signals.json (R1-R10 structured audit leads)

Zero external CDN dependencies — renders cleanly offline in any browser.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
SIGNALS_PATH = ROOT / "data" / "compliance_risk_signals.json"
OUT_PATH = ROOT / "docs" / "shanghai_risk_dashboard.html"


def load_dashboard_data() -> dict:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    signals = json.loads(SIGNALS_PATH.read_text(encoding="utf-8"))

    companies = {r["company_id"]: dict(r) for r in cur.execute("SELECT * FROM companies")}
    equity_links = [dict(r) for r in cur.execute("SELECT * FROM company_links")]
    nodes_name = {r["id"]: r["short_name"] for r in cur.execute("SELECT id, short_name FROM nodes")}
    risk_by_comp = {
        r["company_id"]: dict(r) for r in cur.execute("SELECT * FROM company_risk_profiles")
    }

    bidders_by_proc: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute(
        """
        SELECT pb.proc_id, pb.company_id, pb.bid_rank, pb.bid_amount_wan_rmb, pb.is_winner,
               c.short_name, c.full_name, c.ultimate_parent, c.company_type
        FROM procurement_bidders pb
        JOIN companies c ON c.company_id = pb.company_id
        ORDER BY pb.proc_id, pb.bid_rank
        """
    ):
        bidders_by_proc[r["proc_id"]].append(dict(r))

    procurements = []
    vertical_counts: dict[str, int] = defaultdict(int)
    for r in cur.execute(
        """
        SELECT * FROM procurements
        WHERE is_simulated = 0
        ORDER BY award_date DESC, amount_wan_rmb DESC
        """
    ):
        p = dict(r)
        bidders = bidders_by_proc.get(p["proc_id"], [])
        winner = next((b for b in bidders if b["is_winner"] == 1), bidders[0] if bidders else None)
        runner_up = next((b for b in bidders if b["bid_rank"] == 2), None)
        agency = companies.get(p["agency_company_id"]) if p["agency_company_id"] else None
        win_risk = risk_by_comp.get(winner["company_id"]) if winner else None
        ag_risk = risk_by_comp.get(p["agency_company_id"]) if p["agency_company_id"] else None

        if p["district_org_id"] == "dist_yp":
            vertical = "杨浦区"
        elif p["owner_org_id"] == "soe_cit_ct":
            vertical = "上海城投集团"
        elif p["district_org_id"] == "dist_pt":
            vertical = "普陀区"
        else:
            vertical = nodes_name.get(p["owner_org_id"] or p["district_org_id"], "其他")
        vertical_counts[vertical] += 1

        flags = []
        if win_risk and win_risk["admin_penalty_count"] > 0:
            flags.append(f"中标人处罚:{win_risk['admin_penalty_count']}条")
        if ag_risk and ag_risk["admin_penalty_count"] > 0:
            flags.append(f"代理处罚:{ag_risk['admin_penalty_count']}条")

        procurements.append(
            {
                "proc_id": p["proc_id"],
                "project_name": p["project_name"],
                "lot_group": p["lot_group"] or "",
                "vertical": vertical,
                "award_date": p["award_date"] or "",
                "year": (p["award_date"] or "")[:4],
                "amount_wan_rmb": round(float(p["amount_wan_rmb"] or 0), 2),
                "owner_entity_raw": p["owner_entity_raw"] or "",
                "owner_org_name": nodes_name.get(p["owner_org_id"], "—"),
                "district_name": nodes_name.get(p["district_org_id"], "市级跨区"),
                "agency_name": agency["short_name"] if agency else "—",
                "winner_name": winner["short_name"] if winner else "—",
                "winner_parent": winner["ultimate_parent"] if winner else "—",
                "runner_up": (
                    f"{runner_up['short_name']} ({round(float(runner_up['bid_amount_wan_rmb'] or 0), 1)}万)"
                    if runner_up
                    else "—"
                ),
                "risk_badge": " · ".join(flags),
                "procurement_method": p["procurement_method"] or "公开招标",
                "source": p["source"] or "",
            }
        )

    total_amount_wan = round(sum(p["amount_wan_rmb"] for p in procurements), 2)
    conn.close()

    return {
        "metadata": signals.get("metadata", {}),
        "summary": {
            "proc_count": len(procurements),
            "total_amount_wan": total_amount_wan,
            "total_amount_yi": round(total_amount_wan / 10000.0, 2),
            "company_count": len(companies),
            "equity_link_count": len(equity_links),
            "vertical_counts": dict(vertical_counts),
        },
        "signals": signals,
        "procurements": procurements,
    }


def render_html(data: dict) -> str:
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    meta = data["metadata"]
    summary = data["summary"]
    counts = meta.get("signal_counts", {})
    vc = summary.get("vertical_counts", {})

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>上海市公开招投标与合规风控实测看板（Phase 4A/4B）</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --card: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --subtle: #64748b;
      --primary: #2563eb;
      --primary-soft: #eff6ff;
      --amber: #d97706;
      --amber-soft: #fffbeb;
      --red: #dc2626;
      --red-soft: #fef2f2;
      --green: #16a34a;
      --green-soft: #f0fdf4;
      --slate-soft: #f1f5f9;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      font-size: 14px;
    }}
    a {{ color: var(--primary); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .topbar {{
      background: var(--card);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
    }}
    .topbar-inner {{
      max-width: 1240px;
      margin: 0 auto;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .brand {{ display: flex; align-items: center; gap: 10px; }}
    .brand-icon {{
      width: 34px; height: 34px; border-radius: 8px;
      background: var(--amber); color: #fff; font-weight: 700;
      display: flex; align-items: center; justify-content: center; font-size: 14px; flex-shrink: 0;
    }}
    .brand h1 {{ margin: 0; font-size: 16px; font-weight: 700; }}
    .brand p {{ margin: 0; font-size: 12px; color: var(--muted); }}
    .nav-links {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .nav-btn {{
      padding: 6px 12px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px; font-weight: 500;
    }}
    .nav-btn:hover {{ border-color: var(--primary); color: var(--primary); text-decoration: none; }}
    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 20px 20px 56px; }}
    .disclaimer {{
      background: var(--amber-soft); border: 1px solid #fde68a; color: #92400e;
      border-radius: 10px; padding: 10px 14px; font-size: 12px; margin-bottom: 18px;
    }}
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 12px; margin-bottom: 20px;
    }}
    .kpi {{
      background: var(--card); border: 1px solid var(--border);
      border-radius: 12px; padding: 14px 16px;
    }}
    .kpi .num {{ font-size: 21px; font-weight: 700; letter-spacing: -0.02em; }}
    .kpi .lbl {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
    .kpi .sub {{ font-size: 11px; color: var(--subtle); margin-top: 4px; }}
    .tabs {{
      display: flex; flex-wrap: wrap; gap: 8px;
      border-bottom: 1px solid var(--border); margin-bottom: 18px; padding-bottom: 10px;
    }}
    .tab-btn {{
      padding: 8px 14px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--muted); font-size: 13px; font-weight: 600; cursor: pointer;
    }}
    .tab-btn.active {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
    .panel {{ display: none; }}
    .panel.active {{ display: block; }}
    .card {{
      background: var(--card); border: 1px solid var(--border);
      border-radius: 12px; padding: 16px 18px; margin-bottom: 16px;
    }}
    .card-head {{
      display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between;
      gap: 8px; margin-bottom: 10px;
    }}
    .card-head h2 {{ margin: 0; font-size: 16px; }}
    .note {{
      font-size: 12px; color: var(--muted); background: var(--slate-soft);
      border-radius: 8px; padding: 8px 12px; margin-bottom: 14px;
    }}
    .bar-row {{ margin-bottom: 12px; }}
    .bar-label {{ display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px; gap: 8px; }}
    .bar-track {{ height: 10px; background: var(--slate-soft); border-radius: 999px; overflow: hidden; margin-bottom: 4px; }}
    .bar-fill-pre {{ height: 100%; background: #94a3b8; border-radius: 999px; }}
    .bar-fill-post {{ height: 100%; background: var(--amber); border-radius: 999px; }}
    .pill {{
      display: inline-block; padding: 2px 8px; border-radius: 999px;
      font-size: 11px; font-weight: 600; white-space: nowrap;
    }}
    .pill-high {{ background: var(--red-soft); color: var(--red); }}
    .pill-med {{ background: var(--amber-soft); color: var(--amber); }}
    .pill-up {{ background: var(--red-soft); color: var(--red); }}
    .pill-down {{ background: var(--slate-soft); color: var(--muted); }}
    .pill-ok {{ background: var(--green-soft); color: var(--green); }}
    .lead-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 12px; }}
    .lead-card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 14px 16px; display: flex; flex-direction: column; gap: 6px;
    }}
    .lead-card.high {{ border-left: 4px solid var(--red); }}
    .lead-card.med {{ border-left: 4px solid var(--amber); }}
    .lead-title {{ font-weight: 700; font-size: 14px; }}
    .lead-meta {{ font-size: 12px; color: var(--muted); }}
    .lead-note {{
      font-size: 12px; background: var(--slate-soft); padding: 8px 10px; border-radius: 8px; color: var(--text);
    }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 14px; }}
    .input, .select {{
      padding: 7px 10px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px;
    }}
    .input {{ min-width: 240px; flex: 1; }}
    .btn {{
      padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px; font-weight: 600; cursor: pointer;
    }}
    .btn:hover {{ border-color: var(--primary); color: var(--primary); }}
    .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 10px; background: var(--card); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    th {{ background: var(--slate-soft); font-weight: 600; color: var(--muted); white-space: nowrap; }}
    tr:last-child td {{ border-bottom: none; }}
    .num-cell {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .filter-chips {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; }}
    .fchip {{
      padding: 5px 10px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--card); font-size: 12px; cursor: pointer;
    }}
    .fchip.active {{ background: var(--text); color: #fff; border-color: var(--text); }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-icon">风</div>
        <div>
          <h1>上海市公开招投标与合规风控实测看板（Phase 4A/4B）</h1>
          <p>生成时间：{meta.get("generated_at", "2026-12-23")} · 真实公开标段 + 股权/工商处罚穿透 + R1–R10 规则引擎</p>
        </div>
      </div>
      <nav class="nav-links">
        <a class="nav-btn" href="./index.html">项目主页</a>
        <a class="nav-btn" href="./shanghai_org_graph_v2.html">v2 组织架构图谱</a>
        <a class="nav-btn" href="./shanghai_tenure_timeline.html">Phase 2/4B 履历时间轴</a>
      </nav>
    </div>
  </header>

  <main class="wrap">
    <div class="disclaimer">
      <strong>合规边界声明：</strong>{meta.get("compliance_disclaimer", "")}
    </div>

    <section class="kpi-grid">
      <div class="kpi">
        <div class="num">{summary["proc_count"]} 笔 / {summary["total_amount_yi"]} 亿元</div>
        <div class="lbl">2023–2026 真实公开招投标样本</div>
        <div class="sub">杨浦区 {vc.get("杨浦区", 0)} 笔 · 上海城投 {vc.get("上海城投集团", 0)} 笔 · 普陀区 {vc.get("普陀区", 0)} 笔（共 {summary["total_amount_wan"]:,.2f} 万）</div>
      </div>
      <div class="kpi">
        <div class="num">R8: {counts.get("rule8_high_penalty_flags", 0)} HIGH · R9: {counts.get("rule9_cross_officers", 0)} 跨企</div>
        <div class="lbl">工商处罚预警 &amp; 跨集团董监高/关联方</div>
        <div class="sub">含上海濑江 16 条处罚、亿越咨询财政局处罚、田赛男双任监事会主席</div>
      </div>
      <div class="kpi">
        <div class="num">R1: {counts.get("rule1_follow_official", 0)} · R2: {counts.get("rule2_bid_clusters", 0)} · R6: {counts.get("rule6_share_shift_verticals", 0)}</div>
        <div class="lbl">调任跟随 / 陪标集群 / 份额突变切口</div>
        <div class="sub">杨浦调任后连续 4 笔 100% 建工系；城投调任后建工系连中 3 笔大标</div>
      </div>
      <div class="kpi">
        <div class="num">R10: {counts.get("rule10_discipline_events", 0)} 纪检 · R7: {counts.get("rule7_agencies_tracked", 0)} 代理</div>
        <div class="lbl">公开纪检时间窗 &amp; 招标代理集中度</div>
        <div class="sub">追踪城投蒋曙杰/胡欣案时间轴及 {summary["company_count"]} 家穿透企业实体</div>
      </div>
    </section>

    <div class="tabs" role="tablist">
      <button class="tab-btn active" data-tab="r8910">1. 深度穿透预警 (R8 工商 · R9 治理 · R10 纪检)</button>
      <button class="tab-btn" data-tab="r6">2. 调任前后份额突变率 (R6)</button>
      <button class="tab-btn" data-tab="r12">3. 调任跟随与陪标集群 (R1 + R2)</button>
      <button class="tab-btn" data-tab="r73">4. 同国资委关联、代理与变动传导 (R7 + R3)</button>
      <button class="tab-btn" data-tab="table">5. {summary["proc_count"]} 笔真实招投标与穿透底表</button>
    </div>

    <section id="tab-r8910" class="panel active"></section>
    <section id="tab-r6" class="panel"></section>
    <section id="tab-r12" class="panel"></section>
    <section id="tab-r73" class="panel"></section>
    <section id="tab-table" class="panel">
      <div class="toolbar">
        <input id="procSearch" class="input" type="text" placeholder="搜索项目名称、发包主体、中标人、穿透母公司或招标代理..." />
        <select id="procVertical" class="select">
          <option value="ALL">全部切口</option>
          <option value="杨浦区">杨浦区</option>
          <option value="上海城投集团">上海城投集团</option>
          <option value="普陀区">普陀区</option>
        </select>
        <select id="procYear" class="select">
          <option value="ALL">全部年份</option>
          <option value="2026">2026</option>
          <option value="2025">2025</option>
          <option value="2024">2024</option>
          <option value="2023">2023</option>
        </select>
        <button id="exportProcCsv" class="btn">导出筛选 CSV</button>
      </div>
      <div id="procCountBar" style="font-size:12px;color:var(--muted);margin-bottom:8px;"></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>中标日期</th>
              <th>切口</th>
              <th>项目名称</th>
              <th class="num-cell">金额 (万元)</th>
              <th>发包 / 业主单位</th>
              <th>中标主体</th>
              <th>穿透最终母公司</th>
              <th>第二候选人</th>
              <th>招标代理</th>
              <th>工商/处罚标签</th>
              <th>公开来源</th>
            </tr>
          </thead>
          <tbody id="procTableBody"></tbody>
        </table>
      </div>
    </section>
  </main>

  <script>
    const DASH_DATA = {data_json};
    const esc = (s) => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
    const fmtWan = (v) => Number(v || 0).toLocaleString("zh-CN", {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});

    function activateTab(key) {{
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === key));
      document.querySelectorAll(".panel").forEach(p => p.classList.toggle("active", p.id === "tab-" + key));
    }}
    document.querySelectorAll(".tab-btn").forEach(btn => {{
      btn.onclick = () => activateTab(btn.dataset.tab);
    }});
    if (window.location.hash === "#table") activateTab("table");

    // 0. Render R8 + R9 + R10 (Phase 4A Deep Audit)
    function renderR8910() {{
      const r8 = DASH_DATA.signals.rule8_contractor_risk_flags || [];
      const r9 = DASH_DATA.signals.rule9_governance_collision || {{}};
      const r10 = DASH_DATA.signals.rule10_discipline_window_audit || [];
      const container = document.getElementById("tab-r8910");

      container.innerHTML = `
        <div class="card">
          <div class="card-head">
            <h2>规则 R8：中标人及高频代理行政处罚与工商异常核查（${{r8.length}} 家）</h2>
            <span class="pill pill-high">HIGH 级行政处罚预警：${{r8.filter(x => x.risk_level === 'HIGH').length}} 家</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>企业名称</th>
                  <th>角色类型</th>
                  <th>风险级别</th>
                  <th class="num-cell">行政处罚</th>
                  <th>关联中标 / 代理</th>
                  <th>统一社会信用代码 / 法人 / 参保</th>
                  <th>公开核验摘要</th>
                </tr>
              </thead>
              <tbody>
                ${{r8.map(x => {{
                  const pillCls = x.risk_level === 'HIGH' ? 'pill-high' : (x.risk_level === 'LOW' ? 'pill-ok' : 'pill-down');
                  const relParts = [];
                  if (x.win_count) relParts.push(`中标 ${{x.win_count}}笔 / ${{fmtWan(x.win_amount_wan)}}万`);
                  if (x.agency_count) relParts.push(`代理 ${{x.agency_count}}笔 / ${{fmtWan(x.agency_amount_wan)}}万`);
                  const meta = [x.credit_code, x.legal_rep ? `法人:${{x.legal_rep}}` : null, x.insured_staff ? `参保:${{x.insured_staff}}人` : null, x.reg_capital_wan ? `注册资本:${{x.reg_capital_wan}}万` : null].filter(Boolean).join(" · ");
                  return `
                    <tr>
                      <td><strong>${{esc(x.short_name)}}</strong></td>
                      <td>${{esc(x.company_type)}}</td>
                      <td><span class="pill ${{pillCls}}">${{esc(x.risk_level)}}</span></td>
                      <td class="num-cell"><strong style="color:${{x.admin_penalty_count > 0 ? 'var(--red)' : 'var(--muted)'}}">${{x.admin_penalty_count}}</strong></td>
                      <td>${{esc(relParts.join(" / ") || "招标业主")}}</td>
                      <td style="color:var(--muted)">${{esc(meta || "—")}}</td>
                      <td>${{esc(x.penalty_summary)}}</td>
                    </tr>
                  `;
                }}).join("")}}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R9：跨集团董监高交叉任职、法定关联方与中标后调研碰撞</h2>
            <span class="pill pill-med">${{(r9.cross_group_officers || []).length}} 名跨企高管 · ${{(r9.governance_events || []).length}} 项公开碰撞</span>
          </div>
          <div class="lead-grid" style="margin-bottom:12px;">
            ${{(r9.governance_events || []).map(ev => `
              <div class="lead-card ${{ev.severity === 'HIGH' ? 'high' : 'med'}}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <span class="pill ${{ev.severity === 'HIGH' ? 'pill-high' : 'pill-med'}}">${{esc(ev.event_type)}} · ${{esc(ev.severity)}}</span>
                  <span style="font-size:12px;color:var(--muted)">${{esc(ev.event_date)}}</span>
                </div>
                <div class="lead-title">${{esc(ev.title)}}</div>
                <div class="lead-note">${{esc(ev.summary)}}</div>
                <div style="font-size:11px;color:var(--subtle)">公开来源：${{esc(ev.source)}}</div>
              </div>
            `).join("")}}
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>跨企任职人物</th>
                  <th class="num-cell">涉及企业数</th>
                  <th>跨集团/政企交叉任职链</th>
                </tr>
              </thead>
              <tbody>
                ${{(r9.cross_group_officers || []).map(co => `
                  <tr>
                    <td><strong>${{esc(co.officer_name)}}</strong></td>
                    <td class="num-cell">${{co.company_count}}</td>
                    <td>${{esc(co.roles_chain)}}</td>
                  </tr>
                `).join("")}}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R10：公开纪检 / 司法涉案背景与高敏时间窗回溯（${{r10.length}} 项）</h2>
          </div>
          <div class="lead-grid">
            ${{r10.map(ev => `
              <div class="lead-card high">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <span class="pill pill-high">${{esc(ev.event_type)}} · ${{esc(ev.related_org_name || "—")}}</span>
                  <span style="font-size:12px;color:var(--muted)">${{esc(ev.event_date)}}</span>
                </div>
                <div class="lead-title">${{esc(ev.title)}}</div>
                <div class="lead-note">${{esc(ev.summary)}}</div>
                <div class="lead-meta">时间窗标段对比：事件前 <strong>${{ev.pre_event_procs || 0}}</strong> 笔（${{fmtWan(ev.pre_event_amount_wan)}}万） vs 事件后 <strong>${{ev.post_event_procs || 0}}</strong> 笔（${{fmtWan(ev.post_event_amount_wan)}}万）</div>
                <div style="font-size:11px;color:var(--subtle)">公开来源：${{esc(ev.source)}}</div>
              </div>
            `).join("")}}
          </div>
        </div>
      `;
    }}

    // 1. Render R6 Share Shift
    function renderR6() {{
      const list = DASH_DATA.signals.rule6_share_shift || [];
      const container = document.getElementById("tab-r6");
      container.innerHTML = list.map(v => {{
        const barsHtml = (v.groups || []).map(g => {{
          const deltaStr = (g.delta_amount_pp > 0 ? "+" : "") + g.delta_amount_pp.toFixed(2) + "pp";
          const pillCls = g.delta_amount_pp > 0 ? "pill-up" : "pill-down";
          return `
            <div class="bar-row">
              <div class="bar-label">
                <span><strong>${{esc(g.group)}}</strong> <span class="pill ${{pillCls}}">${{deltaStr}} · ${{esc(g.shift_tag)}}</span></span>
                <span style="color:var(--muted)">调任前 ${{g.pre_amount_share_pct.toFixed(2)}}% (${{g.pre_count}}笔 / ${{fmtWan(g.pre_amount_wan)}}万) → 调任后 <strong>${{g.post_amount_share_pct.toFixed(2)}}%</strong> (${{g.post_count}}笔 / ${{fmtWan(g.post_amount_wan)}}万)</span>
              </div>
              <div class="bar-track" title="调任前份额 ${{g.pre_amount_share_pct}}%">
                <div class="bar-fill-pre" style="width:${{Math.max(g.pre_amount_share_pct, g.pre_amount_share_pct > 0 ? 1.5 : 0)}}%"></div>
              </div>
              <div class="bar-track" title="调任后份额 ${{g.post_amount_share_pct}}%">
                <div class="bar-fill-post" style="width:${{Math.max(g.post_amount_share_pct, g.post_amount_share_pct > 0 ? 1.5 : 0)}}%"></div>
              </div>
            </div>
          `;
        }}).join("");

        return `
          <div class="card">
            <div class="card-head">
              <h2>${{esc(v.vertical)}}</h2>
              <span class="pill pill-med">切分节点：${{esc(v.cutoff_date)}} ｜ 前 ${{v.pre_window.count}} 笔 (${{fmtWan(v.pre_window.total_amount_wan)}}万) vs 后 ${{v.post_window.count}} 笔 (${{fmtWan(v.post_window.total_amount_wan)}}万)</span>
            </div>
            <div class="note">${{esc(v.scope_note)}} <span style="margin-left:8px;color:var(--subtle)">图例：灰条 = 调任前金额份额，琥珀条 = 调任后金额份额</span></div>
            ${{barsHtml}}
          </div>
        `;
      }}).join("");
    }}

    // 2. Render R1 + R2
    let sevFilter = "ALL";
    function renderR12() {{
      const r1 = DASH_DATA.signals.rule1_follow_the_official || [];
      const r2 = DASH_DATA.signals.rule2_bid_clusters || [];
      const container = document.getElementById("tab-r12");

      const filterFn = (s) => sevFilter === "ALL" || s.severity === sevFilter;
      const r1Filtered = r1.filter(filterFn);
      const r2Filtered = r2.filter(filterFn);

      container.innerHTML = `
        <div class="filter-chips">
          <button class="fchip ${{sevFilter==='ALL'?'active':''}}" data-sev="ALL">全部级别 (${{r1.length + r2.length}})</button>
          <button class="fchip ${{sevFilter==='HIGH'?'active':''}}" data-sev="HIGH">HIGH 优先复核 (${{r1.filter(x=>x.severity==='HIGH').length + r2.filter(x=>x.severity==='HIGH').length}})</button>
          <button class="fchip ${{sevFilter==='MEDIUM'?'active':''}}" data-sev="MEDIUM">MEDIUM 关注监测 (${{r1.filter(x=>x.severity==='MEDIUM').length + r2.filter(x=>x.severity==='MEDIUM').length}})</button>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R1：跨机构调任跟随监测（${{r1Filtered.length}} 条）</h2>
            <span style="font-size:12px;color:var(--muted)">核验高管/主官调任后原任职体系在新机构/辖区的中标与候选分布</span>
          </div>
          <div class="lead-grid">
            ${{r1Filtered.map(s => `
              <div class="lead-card ${{s.severity === 'HIGH' ? 'high' : 'med'}}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <span class="pill ${{s.severity === 'HIGH' ? 'pill-high' : 'pill-med'}}">${{esc(s.rule_id)}} · ${{esc(s.severity)}}</span>
                  <span style="font-size:12px;font-weight:700;color:var(--amber)">${{fmtWan(s.amount_wan_rmb)}} 万元</span>
                </div>
                <div class="lead-title">${{esc(s.person)}}：${{esc(s.trajectory)}}</div>
                <div class="lead-meta">调任时间：${{esc(s.transfer_date)}} ｜ 项目：${{esc(s.project_name)}}（${{esc(s.award_date)}}）</div>
                <div class="lead-meta">投标主体：<strong>${{esc(s.bidder)}}</strong>（第 ${{s.bid_rank}} 候选/中标）｜ 最终母公司：${{esc(s.ultimate_parent)}}</div>
                <div class="lead-note">${{esc(s.review_note)}}</div>
                <div style="font-size:11px;color:var(--subtle)">公开来源：${{esc(s.source)}}</div>
              </div>
            `).join("") || '<div style="color:var(--muted);font-size:12px;">当前筛选无匹配记录</div>'}}
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R2：同母公司陪标与跨标段交替集群（${{r2Filtered.length}} 条）</h2>
          </div>
          <div class="lead-grid">
            ${{r2Filtered.map(s => `
              <div class="lead-card ${{s.severity === 'HIGH' ? 'high' : 'med'}}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <span class="pill ${{s.severity === 'HIGH' ? 'pill-high' : 'pill-med'}}">${{esc(s.rule_id)}} · ${{esc(s.severity)}}</span>
                  ${{s.bid_spread_pct !== undefined ? `<span style="font-size:12px;font-weight:700;color:var(--red)">报价差 ${{s.bid_spread_pct}}%</span>` : `<span style="font-size:12px;color:var(--muted)">${{esc(s.lot_group)}}</span>`}}
                </div>
                <div class="lead-title">${{esc(s.pattern)}}</div>
                ${{s.project_name ? `<div class="lead-meta">项目：${{esc(s.project_name)}}（${{esc(s.award_date)}}）</div>` : ""}}
                ${{s.bidder_a ? `<div class="lead-meta">候选对比：<strong>${{esc(s.bidder_a)}}</strong> vs <strong>${{esc(s.bidder_b)}}</strong> ｜ 共同母公司：${{esc(s.shared_ultimate_parent)}}</div>` : ""}}
                ${{s.group_pair ? `<div class="lead-meta">交替集团：<strong>${{esc(s.group_pair)}}</strong><br/>${{esc(s.lot_a)}}<br/>${{esc(s.lot_b)}}</div>` : ""}}
                <div class="lead-note">${{esc(s.review_note)}}</div>
                <div style="font-size:11px;color:var(--subtle)">公开来源：${{esc(s.source)}}</div>
              </div>
            `).join("") || '<div style="color:var(--muted);font-size:12px;">当前筛选无匹配记录</div>'}}
          </div>
        </div>
      `;

      container.querySelectorAll(".fchip").forEach(b => {{
        b.onclick = () => {{ sevFilter = b.dataset.sev; renderR12(); }};
      }});
    }}

    // 3. Render R7 + R3
    function renderR73() {{
      const r7 = DASH_DATA.signals.rule7_related_soe_and_agency || {{}};
      const internal = r7.internal_sasac_awards || [];
      const agencies = r7.agency_concentration || [];
      const r3 = DASH_DATA.signals.rule3_vacant_ripple || [];
      const maxAgencyCount = Math.max(...agencies.map(a => a.tender_count), 1);

      document.getElementById("tab-r73").innerHTML = `
        <div class="card">
          <div class="card-head">
            <h2>规则 R7-A：同级国资委体系内关联发包监测（${{internal.length}} 笔）</h2>
          </div>
          ${{internal.map(a => `
            <div class="lead-card med">
              <div style="display:flex;justify-content:space-between;gap:8px;">
                <span class="pill pill-med">同实控人：${{esc(a.sasac_org)}}</span>
                <span style="font-weight:700;color:var(--amber)">${{fmtWan(a.amount_wan_rmb)}} 万元</span>
              </div>
              <div class="lead-title">${{esc(a.project_name)}}</div>
              <div class="lead-meta">发包业主：${{esc(a.owner_entity_raw)}} → 中标人：<strong>${{esc(a.winner_name)}}</strong>（${{esc(a.ultimate_parent)}}）｜ 日期：${{esc(a.award_date)}}</div>
              <div style="font-size:11px;color:var(--subtle)">公开来源：${{esc(a.source)}}</div>
            </div>
          `).join("")}}
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R7-B：招标代理机构集中度（${{agencies.length}} 家）</h2>
          </div>
          ${{agencies.map(a => `
            <div class="bar-row">
              <div class="bar-label">
                <span><strong>${{esc(a.agency_name)}}</strong> <span class="pill pill-down">${{esc(a.scope_area)}}</span></span>
                <span><strong>${{a.tender_count}} 笔</strong> · ${{fmtWan(a.total_amount_wan)}} 万元 <span style="color:var(--subtle)">(${{esc(a.proc_list)}})</span></span>
              </div>
              <div class="bar-track">
                <div class="bar-fill-post" style="width:${{(a.tender_count / maxAgencyCount * 100).toFixed(1)}}%"></div>
              </div>
            </div>
          `).join("")}}
        </div>

        <div class="card">
          <div class="card-head">
            <h2>规则 R3：高敏空缺 / 变动节点审批链传导（${{r3.length}} 个节点）</h2>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>机构</th>
                  <th>大类</th>
                  <th>变动情况 / 说明</th>
                  <th>时间</th>
                  <th class="num-cell">直连审批/监督边</th>
                  <th>直接传导目标</th>
                </tr>
              </thead>
              <tbody>
                ${{r3.map(x => `
                  <tr>
                    <td><strong>${{esc(x.org_name)}}</strong></td>
                    <td>${{esc(x.category)}}</td>
                    <td>${{esc(x.leader_title)}}</td>
                    <td style="white-space:nowrap">${{esc(x.tenure_start_or_as_of)}}</td>
                    <td class="num-cell">${{x.direct_out_links}}</td>
                    <td style="color:var(--muted)">${{esc(x.affected_targets || "—")}}</td>
                  </tr>
                `).join("")}}
              </tbody>
            </table>
          </div>
        </div>
      `;
    }}

    // 4. Render Full Procurements Table
    function getFilteredProcs() {{
      const q = document.getElementById("procSearch").value.trim().toLowerCase();
      const v = document.getElementById("procVertical").value;
      const y = document.getElementById("procYear").value;
      return DASH_DATA.procurements.filter(p => {{
        if (v !== "ALL" && p.vertical !== v) return false;
        if (y !== "ALL" && p.year !== y) return false;
        if (q) {{
          const hay = `${{p.project_name}} ${{p.owner_entity_raw}} ${{p.winner_name}} ${{p.winner_parent}} ${{p.agency_name}} ${{p.risk_badge}} ${{p.source}} ${{p.vertical}}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});
    }}

    function renderProcTable() {{
      const rows = getFilteredProcs();
      const sumWan = rows.reduce((acc, r) => acc + r.amount_wan_rmb, 0);
      document.getElementById("procCountBar").textContent =
        `当前显示 ${{rows.length}} / ${{DASH_DATA.procurements.length}} 笔真实标段 · 合计 ${{fmtWan(sumWan)}} 万元（${{(sumWan / 10000).toFixed(2)}} 亿元）`;
      document.getElementById("procTableBody").innerHTML = rows.map(p => `
        <tr>
          <td style="white-space:nowrap">${{esc(p.award_date)}}</td>
          <td style="white-space:nowrap"><span class="pill pill-down">${{esc(p.vertical)}}</span></td>
          <td><strong>${{esc(p.project_name)}}</strong></td>
          <td class="num-cell"><strong>${{fmtWan(p.amount_wan_rmb)}}</strong></td>
          <td>${{esc(p.owner_entity_raw)}}</td>
          <td style="white-space:nowrap">${{esc(p.winner_name)}}</td>
          <td>${{esc(p.winner_parent)}}</td>
          <td style="color:var(--muted)">${{esc(p.runner_up)}}</td>
          <td style="white-space:nowrap">${{esc(p.agency_name)}}</td>
          <td>${{p.risk_badge ? `<span class="pill pill-high">${{esc(p.risk_badge)}}</span>` : '<span style="color:var(--subtle)">—</span>'}}</td>
          <td style="color:var(--subtle)">${{esc(p.source)}}</td>
        </tr>
      `).join("");
    }}

    document.getElementById("procSearch").addEventListener("input", renderProcTable);
    document.getElementById("procVertical").addEventListener("change", renderProcTable);
    document.getElementById("procYear").addEventListener("change", renderProcTable);
    document.getElementById("exportProcCsv").onclick = () => {{
      const rows = getFilteredProcs();
      const csvEsc = (v) => `"${{String(v ?? "").replace(/"/g, '""')}}"`;
      const header = ["proc_id","中标日期","切口","项目名称","金额(万元)","发包业主","中标主体","穿透母公司","第二候选人","招标代理","工商处罚标签","公开来源"];
      const lines = [header.map(csvEsc).join(",")];
      rows.forEach(p => {{
        lines.push([p.proc_id,p.award_date,p.vertical,p.project_name,p.amount_wan_rmb,p.owner_entity_raw,p.winner_name,p.winner_parent,p.runner_up,p.agency_name,p.risk_badge,p.source].map(csvEsc).join(","));
      }});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob(["\\uFEFF" + lines.join("\\n")], {{ type: "text/csv;charset=utf-8" }}));
      a.download = "shanghai_phase4a_real_procurements.csv";
      a.click();
    }};

    renderR8910();
    renderR6();
    renderR12();
    renderR73();
    renderProcTable();
  </script>
</body>
</html>
"""


def main() -> None:
    data = load_dashboard_data()
    html = render_html(data)
    OUT_PATH.write_text(html, encoding="utf-8")
    s = data["summary"]
    print(
        f"[build_risk_dashboard] generated {OUT_PATH.relative_to(ROOT)} "
        f"({OUT_PATH.stat().st_size / 1024:.1f} KB) | "
        f"procs={s['proc_count']} ({s['total_amount_yi']} 亿元), companies={s['company_count']}"
    )


if __name__ == "__main__":
    main()
