#!/usr/bin/env python3
"""Idempotently generate docs/shanghai_tenure_timeline.html from data/shanghai_org_graph.db (Phase 2).

Embeds:
  - All Phase 2 career_history records (246 rows across 237 canonical persons)
  - Co-tenure overlap pairs from v_cotenure_pairs (21 pairs)
  - Multi-record / revolving-door trajectories across persons
"""
import json
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "shanghai_org_graph.db"
OUT_HTML = ROOT_DIR / "docs" / "shanghai_tenure_timeline.html"


def fetch_data() -> dict:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        records = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    c.career_id AS id,
                    c.person_id,
                    p.full_name AS person,
                    p.current_status AS person_status,
                    p.disambiguation_note,
                    c.org_id,
                    COALESCE(n.short_name, c.org_name_raw) AS org_name,
                    COALESCE(n.category, c.org_sector) AS org_category,
                    COALESCE(n.layer, '') AS org_layer,
                    c.org_sector,
                    c.role,
                    c.is_top_leader,
                    COALESCE(c.start_date, '') AS start_date,
                    c.start_precision,
                    COALESCE(c.end_date, '') AS end_date,
                    c.end_precision,
                    c.tenure_status AS status,
                    COALESCE(c.move_type, '') AS move_type,
                    COALESCE(c.change_note, '') AS change_note,
                    c.source,
                    c.verified_as_of
                FROM career_history c
                JOIN persons p ON p.person_id = c.person_id
                LEFT JOIN nodes n ON n.id = c.org_id
                ORDER BY
                    CASE WHEN c.legacy_tenure_id IS NOT NULL THEN 0 ELSE 1 END,
                    CASE WHEN c.tenure_status = '被查免职' THEN 0
                         WHEN c.tenure_status IN ('跨部门调任', '跨岗升任', '政企互转') THEN 1
                         WHEN c.tenure_status != '在任' THEN 2
                         ELSE 3 END,
                    c.org_sector,
                    COALESCE(n.short_name, c.org_name_raw),
                    CASE WHEN c.end_precision = 'ongoing' THEN 1 ELSE 0 END,
                    COALESCE(c.start_date, '0000-00-00')
                """
            ).fetchall()
        ]

        cotenure = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM v_cotenure_pairs ORDER BY overlap_days DESC, org_id"
            ).fetchall()
        ]

        revolving_ids = {
            r["person_id"]
            for r in conn.execute("SELECT person_id FROM v_revolving_door_candidates").fetchall()
        }

        as_of = conn.execute(
            "SELECT as_of_date FROM metadata WHERE dataset = 'persons_career_v2'"
        ).fetchone()
        as_of_date = as_of["as_of_date"] if as_of and as_of["as_of_date"] else "2026-12-22"

        total_persons = conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
        total_orgs = conn.execute(
            "SELECT COUNT(DISTINCT COALESCE(org_id, org_name_raw)) FROM career_history"
        ).fetchone()[0]
    finally:
        conn.close()

    # Group multi-record person trajectories
    by_person: dict[str, list[dict]] = {}
    for rec in records:
        by_person.setdefault(rec["person_id"], []).append(rec)

    trajectories = []
    for pid, recs in by_person.items():
        if len(recs) >= 2:
            recs_sorted = sorted(
                recs,
                key=lambda x: (
                    1 if x["end_precision"] == "ongoing" else 0,
                    x["start_date"] or "0000-00-00",
                    x["end_date"] or "9999-99-99",
                ),
            )
            sectors = list(dict.fromkeys(x["org_sector"] for x in recs_sorted))
            trajectories.append(
                {
                    "person_id": pid,
                    "person": recs_sorted[0]["person"],
                    "person_status": recs_sorted[0]["person_status"],
                    "is_revolving": pid in revolving_ids,
                    "sector_count": len(sectors),
                    "sectors": sectors,
                    "steps": recs_sorted,
                }
            )
    trajectories.sort(key=lambda t: (0 if t["is_revolving"] else 1, -t["sector_count"], t["person_id"]))

    return {
        "as_of_date": as_of_date,
        "total_persons": total_persons,
        "total_orgs": total_orgs,
        "records": records,
        "cotenure": cotenure,
        "trajectories": trajectories,
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>上海市关键人员履历时间轴、流转与共事看板（Phase 2）</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    :root {
      --background: #f8fafc;
      --card: #ffffff;
      --border: #e2e8f0;
      --foreground: #0f172a;
      --muted-foreground: #64748b;
      --placeholder: #94a3b8;
      --primary: #2563eb;
      --primary-foreground: #ffffff;
      --success: #16a34a;
      --warning: #d97706;
      --error: #dc2626;
    }
    * { box-sizing: border-box; }
    html, body { height: 100%; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Segoe UI", Roboto, sans-serif; }
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 9999px; }
    .chip-active { background: var(--primary) !important; color: var(--primary-foreground) !important; border-color: var(--primary) !important; }
    .tab-active { color: var(--primary) !important; border-bottom: 2px solid var(--primary); }
  </style>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased flex flex-col h-full overflow-hidden">

  <header class="shrink-0 bg-[var(--card)] border-b border-[var(--border)] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
    <div class="flex items-center gap-2.5 min-w-0">
      <div class="w-8 h-8 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] flex items-center justify-center font-bold text-xs shrink-0">履历</div>
      <div class="min-w-0">
        <h1 class="text-sm sm:text-base font-semibold truncate">上海市关键人员履历时间轴、跨岗流转与共事看板（Phase 2）</h1>
        <p id="headerMeta" class="text-xs text-[var(--muted-foreground)] truncate"></p>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <a href="./index.html" class="px-2.5 py-1.5 text-xs rounded-lg border border-[var(--border)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:bg-[var(--background)] whitespace-nowrap">导航首页</a>
      <a href="./shanghai_org_graph_v2.html" class="px-2.5 py-1.5 text-xs rounded-lg border border-[var(--border)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:bg-[var(--background)] whitespace-nowrap">组织图谱 v2</a>
      <input id="searchInput" type="text" placeholder="搜索姓名/机构/职务/来源..."
        class="w-44 sm:w-56 px-3 py-1.5 text-xs rounded-lg bg-[var(--background)] border border-[var(--border)] text-[var(--foreground)] placeholder-[var(--placeholder)] focus:outline-none focus:border-[var(--primary)]" />
      <button id="exportCsvBtn" class="px-2.5 py-1.5 text-xs rounded-lg border border-[var(--border)] hover:bg-[var(--background)] whitespace-nowrap font-medium">导出 CSV</button>
    </div>
  </header>

  <div class="shrink-0 bg-[var(--card)] border-b border-[var(--border)] px-4 flex flex-wrap items-center justify-between gap-2">
    <nav class="flex items-center gap-4 sm:gap-5 overflow-x-auto shrink-0">
      <button data-tab="timeline" class="tab-btn tab-active py-2.5 text-xs font-medium whitespace-nowrap">任职时间轴 (<span id="timelineCount">0</span>)</button>
      <button data-tab="trajectories" class="tab-btn py-2.5 text-xs font-medium text-[var(--muted-foreground)] whitespace-nowrap">跨岗/政企流转 (<span id="trajCount">0</span>)</button>
      <button data-tab="cotenure" class="tab-btn py-2.5 text-xs font-medium text-[var(--muted-foreground)] whitespace-nowrap">共事重叠网络 (<span id="coCount">0</span>)</button>
      <button data-tab="table" class="tab-btn py-2.5 text-xs font-medium text-[var(--muted-foreground)] whitespace-nowrap">全量履历表 (<span id="tableCount">0</span>)</button>
    </nav>
    <div class="flex flex-wrap items-center gap-2 py-1.5">
      <label id="datedToggleWrap" class="flex items-center gap-1.5 text-xs text-[var(--muted-foreground)] cursor-pointer select-none pr-2 border-r border-[var(--border)]">
        <input id="onlyDatedCheck" type="checkbox" checked class="accent-[var(--primary)] rounded" />
        <span>仅看含明确日期/变动</span>
      </label>
      <div id="sectorChips" class="flex items-center gap-1 overflow-x-auto"></div>
      <div id="statusChips" class="flex items-center gap-1 overflow-x-auto pl-2 border-l border-[var(--border)]"></div>
    </div>
  </div>

  <div class="shrink-0 bg-[var(--background)] border-b border-[var(--border)] px-4 py-2 grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs" id="kpiBar"></div>

  <main class="flex-1 min-h-0 overflow-auto p-4 bg-[var(--background)]">
    <section id="view-timeline" class="max-w-6xl mx-auto space-y-4"></section>

    <section id="view-trajectories" class="hidden max-w-5xl mx-auto space-y-3"></section>

    <section id="view-cotenure" class="hidden max-w-6xl mx-auto overflow-x-auto bg-[var(--card)] border border-[var(--border)] rounded-xl">
      <table class="w-full text-left border-collapse text-xs">
        <thead class="bg-[var(--background)] border-b border-[var(--border)] text-[var(--muted-foreground)]">
          <tr>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">共事机构</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">人员 A（职务）</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">人员 B（职务）</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">重叠区间</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">重叠天数</th>
          </tr>
        </thead>
        <tbody id="cotenureBody" class="divide-y divide-[var(--border)]"></tbody>
      </table>
    </section>

    <section id="view-table" class="hidden max-w-7xl mx-auto overflow-x-auto bg-[var(--card)] border border-[var(--border)] rounded-xl">
      <table class="w-full text-left border-collapse text-xs">
        <thead class="bg-[var(--background)] border-b border-[var(--border)] text-[var(--muted-foreground)]">
          <tr>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">人员ID</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">姓名</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">板块</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">机构</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">职务</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">开始时间</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">结束时间</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">状态</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">变动类型</th>
            <th class="px-3 py-2.5 font-medium min-w-[200px]">变动说明</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">公开来源</th>
          </tr>
        </thead>
        <tbody id="tableBody" class="divide-y divide-[var(--border)]"></tbody>
      </table>
    </section>
  </main>

  <script>
    const PAYLOAD = __PAYLOAD_JSON__;
    const RECORDS = PAYLOAD.records;
    const COTENURE = PAYLOAD.cotenure;
    const TRAJECTORIES = PAYLOAD.trajectories;

    const SECTORS = ["ALL", "党政机关", "市属国企", "区属国企", "司法机关"];
    const STATUSES = ["ALL", "在任", "已卸任", "跨部门调任", "跨岗升任", "辞任", "被查免职"];
    const state = { tab: "timeline", sector: "ALL", status: "ALL", search: "", onlyDated: true };

    const MIN_MS = new Date("2020-01-01").getTime();
    const MAX_MS = new Date("2026-12-31").getTime();
    const SPAN = MAX_MS - MIN_MS;

    function escHtml(s) {
      return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }

    function toMs(str, isEnd) {
      if (!str) return isEnd ? new Date("2026-12-22").getTime() : new Date("2023-01-01").getTime();
      const parts = str.split("-");
      const y = parts[0], m = parts[1] || "01", d = parts[2] || (isEnd ? "28" : "01");
      return new Date(`${y}-${m}-${d}`).getTime();
    }

    function pct(ms) {
      return Math.max(0, Math.min(100, ((ms - MIN_MS) / SPAN) * 100));
    }

    function statusColor(s) {
      if (s === "在任") return "var(--success)";
      if (s === "被查免职") return "var(--error)";
      if (s === "跨部门调任" || s === "跨岗升任" || s === "政企互转") return "var(--warning)";
      return "var(--muted-foreground)";
    }

    function filteredRecords(applyOnlyDated) {
      return RECORDS.filter(r => {
        if (applyOnlyDated && state.onlyDated) {
          const hasDate = !!(r.start_date || r.end_date);
          const isChange = r.status !== "在任";
          if (!hasDate && !isChange) return false;
        }
        if (state.sector !== "ALL" && r.org_sector !== state.sector) return false;
        if (state.status !== "ALL") {
          if (state.status === "已卸任" && !r.status.startsWith("已卸任")) return false;
          else if (state.status !== "已卸任" && r.status !== state.status) return false;
        }
        if (state.search) {
          const q = state.search.toLowerCase();
          const hay = `${r.person_id} ${r.org_name} ${r.org_sector} ${r.person} ${r.role} ${r.change_note} ${r.status} ${r.move_type} ${r.source}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
    }

    function renderHeaderAndKPIs() {
      document.getElementById("headerMeta").textContent =
        `核验截至 ${PAYLOAD.as_of_date} · ${PAYLOAD.total_persons} 位规范化人员 · ${RECORDS.length} 条履历记录 · ${PAYLOAD.total_orgs} 个机构 · ${COTENURE.length} 对共事重叠`;

      const counts = {
        active: RECORDS.filter(r => r.status === "在任").length,
        exited: RECORDS.filter(r => r.status.startsWith("已卸任") || r.status === "辞任").length,
        moved: RECORDS.filter(r => ["跨部门调任", "跨岗升任", "政企互转"].includes(r.status)).length,
        investigated: RECORDS.filter(r => r.status === "被查免职").length,
        revolving: TRAJECTORIES.filter(t => t.is_revolving).length
      };
      const items = [
        ["在任履历（已核验）", counts.active, "var(--success)"],
        ["已卸任 / 辞任", counts.exited, "var(--muted-foreground)"],
        ["跨部门 / 升任变动", counts.moved, "var(--warning)"],
        ["被查 / 处分免职", counts.investigated, "var(--error)"],
        ["政企/市区流转 · 共事对", `${counts.revolving} / ${COTENURE.length}`, "var(--primary)"]
      ];
      document.getElementById("kpiBar").innerHTML = items.map(([label, val, col]) => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-lg px-3 py-1.5 flex items-center justify-between">
          <span class="text-[var(--muted-foreground)]">${label}</span>
          <span class="font-semibold font-mono tabular-nums" style="color:${col}">${val}</span>
        </div>
      `).join("");
    }

    function renderChips() {
      const secEl = document.getElementById("sectorChips");
      secEl.innerHTML = SECTORS.map(s => `
        <button data-sec="${s}" class="sec-chip px-2 py-1 rounded text-xs border border-[var(--border)] whitespace-nowrap ${state.sector === s ? 'chip-active' : 'bg-[var(--background)] text-[var(--muted-foreground)]'}">${s === 'ALL' ? '全部板块' : s}</button>
      `).join("");
      secEl.querySelectorAll(".sec-chip").forEach(b => b.onclick = () => { state.sector = b.dataset.sec; renderAll(); });

      const stEl = document.getElementById("statusChips");
      stEl.innerHTML = STATUSES.map(s => `
        <button data-st="${s}" class="st-chip px-2 py-1 rounded text-xs border border-[var(--border)] whitespace-nowrap ${state.status === s ? 'chip-active' : 'bg-[var(--background)] text-[var(--muted-foreground)]'}">${s === 'ALL' ? '全部状态' : s}</button>
      `).join("");
      stEl.querySelectorAll(".st-chip").forEach(b => b.onclick = () => { state.status = b.dataset.st; renderAll(); });
    }

    function renderTimeline() {
      const list = filteredRecords(true);
      const grouped = new Map();
      list.forEach(r => {
        const key = `${r.org_name}|||${r.org_sector}`;
        if (!grouped.has(key)) grouped.set(key, []);
        grouped.get(key).push(r);
      });

      const years = [2020, 2021, 2022, 2023, 2024, 2025, 2026];
      const axisHtml = `
        <div class="flex items-center text-[11px] text-[var(--muted-foreground)] pb-1 px-3">
          <div class="w-44 sm:w-52 shrink-0 font-medium">姓名 · 职务</div>
          <div class="flex-1 relative h-4 border-b border-[var(--border)]">
            ${years.map(y => `<span class="absolute top-0" style="left:${pct(new Date(y+'-01-01').getTime())}%">${y}</span>`).join("")}
            <span class="absolute top-0 right-0">2026-12</span>
          </div>
        </div>
      `;

      let html = "";
      grouped.forEach((rows, key) => {
        const [org, sector] = key.split("|||");
        html += `
          <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl overflow-hidden">
            <div class="px-3 py-2 bg-[var(--background)] border-b border-[var(--border)] flex items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <span class="text-xs font-semibold">${escHtml(org)}</span>
                <span class="text-[11px] px-1.5 py-0.5 rounded bg-[var(--card)] border border-[var(--border)] text-[var(--muted-foreground)]">${escHtml(sector)}</span>
              </div>
              <span class="text-xs text-[var(--muted-foreground)]">${rows.length} 条履历</span>
            </div>
            ${axisHtml}
            <div class="divide-y divide-[var(--border)]">
              ${rows.map(r => {
                const startKnown = !!r.start_date;
                const left = pct(toMs(r.start_date, false));
                const right = pct(toMs(r.end_date, true));
                const width = Math.max(2.2, right - left);
                const col = statusColor(r.status);
                const labelDate = `${r.start_date || '起始未披露'} → ${r.end_date || (r.status === '在任' ? '至今' : '截止待补')}`;
                const moveBadge = r.move_type && r.move_type !== "首次核验"
                  ? `<span class="text-[10px] px-1.5 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">${escHtml(r.move_type)}</span>`
                  : "";
                return `
                  <div class="px-3 py-2.5 flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-0 hover:bg-[var(--background)]/50 transition">
                    <div class="w-full sm:w-52 shrink-0 pr-2">
                      <div class="flex flex-wrap items-center gap-1">
                        <span class="text-xs font-semibold">${escHtml(r.person)}</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded border" style="color:${col};border-color:${col}44;background:${col}14">${escHtml(r.status)}</span>
                        ${moveBadge}
                      </div>
                      <div class="text-[11px] text-[var(--muted-foreground)] truncate" title="${escHtml(r.role)}">${escHtml(r.role)}</div>
                    </div>
                    <div class="flex-1 min-w-0">
                      <div class="relative h-5 rounded bg-[var(--background)] border border-[var(--border)] overflow-hidden">
                        <div class="absolute inset-y-0.5 rounded-sm"
                          title="${escHtml(r.change_note)}（来源：${escHtml(r.source)}）"
                          style="left:${left}%;width:${width}%;background:${col};opacity:${startKnown ? 0.88 : 0.42};${!startKnown ? 'border-left:2px dashed var(--foreground);' : ''}">
                        </div>
                      </div>
                      <div class="flex flex-wrap items-center justify-between gap-2 mt-1 text-[11px] text-[var(--muted-foreground)]">
                        <span class="font-mono">${escHtml(labelDate)}</span>
                        <span class="truncate max-w-full sm:max-w-[65%]" title="${escHtml(r.change_note)} · ${escHtml(r.source)}">${escHtml(r.change_note || r.source)}</span>
                      </div>
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          </div>
        `;
      });

      document.getElementById("view-timeline").innerHTML = html || `<p class="text-xs text-[var(--muted-foreground)] py-10 text-center">无匹配记录（可尝试取消勾选“仅看含明确日期/变动”）</p>`;
    }

    function renderTrajectories() {
      const q = state.search.toLowerCase();
      const list = TRAJECTORIES.filter(t => {
        if (!q) return true;
        return t.person.toLowerCase().includes(q) ||
          t.steps.some(s => `${s.org_name} ${s.role} ${s.move_type} ${s.change_note}`.toLowerCase().includes(q));
      });
      document.getElementById("view-trajectories").innerHTML = list.map(t => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div class="flex items-center gap-2">
              <span class="text-sm font-semibold">${escHtml(t.person)}</span>
              <span class="text-[11px] font-mono text-[var(--muted-foreground)]">${escHtml(t.person_id)}</span>
              ${t.is_revolving ? '<span class="text-[11px] px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200 font-medium">政企 / 市区交流重点轨迹</span>' : '<span class="text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">多岗/跨部门履历</span>'}
            </div>
            <span class="text-xs text-[var(--muted-foreground)]">${t.steps.length} 段公开记录 · 涉及 ${t.sectors.join(" / ")}</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            ${t.steps.map((s, idx) => {
              const col = statusColor(s.status);
              return `
                <div class="rounded-lg border border-[var(--border)] bg-[var(--background)] p-3">
                  <div class="flex items-center justify-between gap-2 mb-1">
                    <span class="text-xs font-semibold">#${idx + 1} ${escHtml(s.org_name)} · ${escHtml(s.role)}</span>
                    <span class="text-[10px] px-1.5 py-0.5 rounded" style="color:${col};background:${col}18">${escHtml(s.status)}</span>
                  </div>
                  <div class="text-[11px] font-mono text-[var(--muted-foreground)] mb-1">
                    ${escHtml(s.start_date || '起始未披露')} → ${escHtml(s.end_date || (s.status === '在任' ? '至今' : '截止待补'))} · ${escHtml(s.org_sector)} · ${escHtml(s.move_type || '—')}
                  </div>
                  <div class="text-[11px] text-[var(--muted-foreground)]">${escHtml(s.change_note || s.source)}</div>
                </div>
              `;
            }).join("")}
          </div>
        </div>
      `).join("") || `<p class="text-xs text-[var(--muted-foreground)] py-10 text-center">无匹配轨迹</p>`;
    }

    function renderCotenure() {
      const q = state.search.toLowerCase();
      const list = COTENURE.filter(c => {
        if (!q) return true;
        return `${c.org_name} ${c.person_a_name} ${c.person_a_role} ${c.person_b_name} ${c.person_b_role}`.toLowerCase().includes(q);
      });
      const maxDays = Math.max(1, ...COTENURE.map(c => c.overlap_days || 0));
      document.getElementById("cotenureBody").innerHTML = list.map(c => {
        const w = Math.max(4, Math.round((c.overlap_days / maxDays) * 100));
        return `
          <tr class="hover:bg-[var(--background)]/50">
            <td class="px-3 py-2 font-semibold whitespace-nowrap">${escHtml(c.org_name)}</td>
            <td class="px-3 py-2 whitespace-nowrap"><span class="font-medium">${escHtml(c.person_a_name)}</span> <span class="text-[var(--muted-foreground)]">(${escHtml(c.person_a_role)})</span></td>
            <td class="px-3 py-2 whitespace-nowrap"><span class="font-medium">${escHtml(c.person_b_name)}</span> <span class="text-[var(--muted-foreground)]">(${escHtml(c.person_b_role)})</span></td>
            <td class="px-3 py-2 font-mono whitespace-nowrap text-[var(--muted-foreground)]">${escHtml(c.overlap_start)} → ${escHtml(c.overlap_end)}</td>
            <td class="px-3 py-2 whitespace-nowrap">
              <div class="flex items-center gap-2">
                <div class="w-24 h-2 rounded bg-[var(--background)] overflow-hidden border border-[var(--border)]">
                  <div class="h-full bg-[var(--primary)]" style="width:${w}%"></div>
                </div>
                <span class="font-mono font-semibold">${c.overlap_days} 天</span>
              </div>
            </td>
          </tr>
        `;
      }).join("") || `<tr><td colspan="5" class="px-3 py-8 text-center text-[var(--muted-foreground)]">无匹配共事记录</td></tr>`;
    }

    function renderTable() {
      const list = filteredRecords(false);
      document.getElementById("tableBody").innerHTML = list.map(r => {
        const col = statusColor(r.status);
        return `
          <tr class="hover:bg-[var(--background)]/50">
            <td class="px-3 py-2 font-mono text-[var(--muted-foreground)] whitespace-nowrap">${escHtml(r.person_id)}</td>
            <td class="px-3 py-2 font-medium whitespace-nowrap">${escHtml(r.person)}</td>
            <td class="px-3 py-2 whitespace-nowrap text-[var(--muted-foreground)]">${escHtml(r.org_sector)}</td>
            <td class="px-3 py-2 font-medium whitespace-nowrap">${escHtml(r.org_name)}</td>
            <td class="px-3 py-2 whitespace-nowrap">${escHtml(r.role)}</td>
            <td class="px-3 py-2 font-mono whitespace-nowrap text-[var(--muted-foreground)]">${escHtml(r.start_date || '待补/未披露')}</td>
            <td class="px-3 py-2 font-mono whitespace-nowrap text-[var(--muted-foreground)]">${escHtml(r.end_date || (r.status === '在任' ? '至今' : '待补'))}</td>
            <td class="px-3 py-2 whitespace-nowrap"><span class="px-1.5 py-0.5 rounded text-[11px]" style="color:${col};background:${col}18">${escHtml(r.status)}</span></td>
            <td class="px-3 py-2 whitespace-nowrap text-[var(--muted-foreground)]">${escHtml(r.move_type || '—')}</td>
            <td class="px-3 py-2 text-[var(--muted-foreground)]">${escHtml(r.change_note)}</td>
            <td class="px-3 py-2 text-[var(--muted-foreground)] whitespace-nowrap">${escHtml(r.source)}</td>
          </tr>
        `;
      }).join("");
    }

    function renderAll() {
      document.getElementById("timelineCount").textContent = filteredRecords(true).length;
      document.getElementById("trajCount").textContent = TRAJECTORIES.length;
      document.getElementById("coCount").textContent = COTENURE.length;
      document.getElementById("tableCount").textContent = filteredRecords(false).length;
      document.getElementById("datedToggleWrap").classList.toggle("hidden", state.tab !== "timeline");
      renderChips();
      if (state.tab === "timeline") renderTimeline();
      else if (state.tab === "trajectories") renderTrajectories();
      else if (state.tab === "cotenure") renderCotenure();
      else renderTable();
    }

    document.querySelectorAll(".tab-btn").forEach(btn => btn.onclick = () => {
      state.tab = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach(b => {
        b.classList.toggle("tab-active", b === btn);
        b.classList.toggle("text-[var(--muted-foreground)]", b !== btn);
      });
      ["timeline", "trajectories", "cotenure", "table"].forEach(t => {
        document.getElementById(`view-${t}`).classList.toggle("hidden", state.tab !== t);
      });
      renderAll();
    });

    document.getElementById("onlyDatedCheck").addEventListener("change", e => {
      state.onlyDated = e.target.checked;
      renderAll();
    });

    document.getElementById("searchInput").addEventListener("input", e => {
      state.search = e.target.value.trim();
      renderAll();
    });

    document.getElementById("exportCsvBtn").onclick = () => {
      const esc = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
      const list = state.tab === "timeline" ? filteredRecords(true) : filteredRecords(false);
      const rows = [["career_id","person_id","姓名","板块","机构ID","机构简称","职务","开始日期","结束日期","状态","变动类型","变动说明","公开来源"]];
      list.forEach(r => rows.push([r.id, r.person_id, r.person, r.org_sector, r.org_id || "", r.org_name, r.role, r.start_date || "待补/未披露", r.end_date || (r.status === "在任" ? "至今" : "待补"), r.status, r.move_type, r.change_note, r.source]));
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob(["\\uFEFF" + rows.map(r => r.map(esc).join(",")).join("\\n")], { type: "text/csv" }));
      a.download = "shanghai_persons_career_filtered.csv";
      a.click();
    };

    renderHeaderAndKPIs();
    renderAll();
  </script>
</body>
</html>
"""


def main() -> None:
    payload = fetch_data()
    # Escape </script> defensively in JSON payload
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    OUT_HTML.write_text(html, encoding="utf-8")
    dated_or_chg = sum(1 for r in payload["records"] if r["start_date"] or r["end_date"] or r["status"] != "在任")
    print(f"Generated {OUT_HTML.relative_to(ROOT_DIR)} ({len(html.encode('utf-8')) / 1024:.1f} KB)")
    print(
        f"Embedded: {len(payload['records'])} career records ({dated_or_chg} dated/changed), "
        f"{len(payload['trajectories'])} multi-record trajectories, "
        f"{len(payload['cotenure'])} co-tenure overlap pairs"
    )


if __name__ == "__main__":
    main()
