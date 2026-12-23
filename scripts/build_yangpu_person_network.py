#!/usr/bin/env python3
"""
Build standalone interactive Yangpu Person-to-Person Tie Subgraph (Step 3):
  docs/yangpu_person_network.html

Reads exclusively from data/shanghai_org_graph.db (`persons`, `person_education`,
`career_history`, `person_ties_public`). Zero external CDN dependencies.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
OUT_PATH = ROOT / "docs" / "yangpu_person_network.html"

CIRCLE_MAP = {
    "per_0039": ("区委/区府核心", "#2563eb"),
    "per_0037": ("区委/区府核心", "#2563eb"),
    "yp_p_liu_wei": ("区委/区府核心", "#2563eb"),
    "per_0238": ("区委/区府核心", "#2563eb"),
    "per_0239": ("区委/区府核心", "#2563eb"),
    "per_0082": ("区委/区府核心", "#2563eb"),
    "yp_p_shen_lian": ("区委/区府核心", "#2563eb"),
    "yp_p_song_yang": ("区委/区府核心", "#2563eb"),
    "yp_p_wang_hao": ("区委/区府核心", "#2563eb"),
    "yp_p_gou_ruhu": ("区委/区府核心", "#2563eb"),
    "per_0180": ("区委/区府核心", "#2563eb"),

    "yp_p_lu_zhibin": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_bao_lei": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_ying_zheng": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_xu_haisheng": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_yu_yang": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_yu_qi": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_xie_wenbo": ("纪检/政法/组织/常委", "#7c3aed"),
    "yp_p_fang_zhengjie": ("纪检/政法/组织/常委", "#7c3aed"),

    "per_0053": ("滨江/同济科技系", "#059669"),
    "yp_p_qian_liang": ("滨江/同济科技系", "#059669"),
    "yp_p_xu_rui": ("滨江/同济科技系", "#059669"),
    "yp_p_wei_ge": ("滨江/同济科技系", "#059669"),
    "yp_p_zhang_ye": ("滨江/同济科技系", "#059669"),
    "yp_p_wang_mingzhong": ("滨江/同济科技系", "#059669"),
    "yp_p_shen_tianhua": ("滨江/同济科技系", "#059669"),

    "per_0240": ("国资/城投/卫百辛/财政", "#0284c7"),
    "per_0086": ("国资/城投/卫百辛/财政", "#0284c7"),
    "yp_p_wu_bing": ("国资/城投/卫百辛/财政", "#0284c7"),
    "yp_p_bao_xiaolan": ("国资/城投/卫百辛/财政", "#0284c7"),
    "yp_p_han_shenghua": ("国资/城投/卫百辛/财政", "#0284c7"),

    "yp_p_zhang_shangwu": ("高校智库/市住建", "#0891b2"),
    "per_0142": ("高校智库/市住建", "#0891b2"),
    "yp_p_lv_peiming": ("高校智库/市住建", "#0891b2"),
    "yp_p_dong_luo": ("国资/城投/卫百辛/财政", "#0284c7"),
    "yp_p_ye_yuanxin": ("国资/城投/卫百辛/财政", "#0284c7"),

    "yp_p_zhang_siqun": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_yin_yujie": ("中标国企/民企/代理/业主", "#d97706"),
    "per_0174": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_chen_xiaoming": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_zhu_jianming": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_lu_yun": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_zhang_hongwei": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_wei_chang": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_li_yaobing": ("中标国企/民企/代理/业主", "#d97706"),
    "yp_p_wang_suogeng": ("中标国企/民企/代理/业主", "#d97706"),

    "yp_p_zhou_xiang": ("评标委员会专家", "#dc2626"),
    "yp_p_yang_guangquan": ("评标委员会专家", "#dc2626"),
    "yp_p_zhu_wei": ("评标委员会专家", "#dc2626"),
    "yp_p_yang_ying": ("评标委员会专家", "#dc2626"),
    "yp_p_wu_tao": ("评标委员会专家", "#dc2626"),
    "yp_p_shen_jie": ("评标委员会专家", "#dc2626"),
    "yp_p_liu_shuang": ("评标委员会专家", "#dc2626"),
    "yp_p_lu_rongxin": ("评标委员会专家", "#dc2626"),
    "yp_p_zhou_hongbo": ("评标委员会专家", "#dc2626"),
}

TIE_META = {
    "CO_TENURE": ("同班子共事", "#3b82f6"),
    "HANDOVER": ("职务交接", "#8b5cf6"),
    "CO_APPEARANCE": ("公开同框/调研", "#f59e0b"),
    "CO_PANEL": ("跨标段评标共现", "#dc2626"),
    "ALUMNI": ("校友/智库联动", "#10b981"),
    "ASSOCIATION": ("监管/协会条线", "#64748b"),
    "BIZ_LINK": ("招投标甲乙方/代理", "#ea580c"),
}


def load_data() -> dict:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    ties = [dict(r) for r in cur.execute("SELECT * FROM person_ties_public ORDER BY strength DESC, event_date DESC")]
    person_ids = sorted({t["person_a_id"] for t in ties} | {t["person_b_id"] for t in ties})

    edu_map: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute("SELECT * FROM person_education"):
        edu_map[r["person_id"]].append(dict(r))

    career_map: dict[str, list[dict]] = defaultdict(list)
    for r in cur.execute(
        "SELECT person_id, org_name_raw, role, start_date, end_date, tenure_status FROM career_history ORDER BY COALESCE(start_date, '9999')"
    ):
        career_map[r["person_id"]].append(dict(r))

    degree_map: dict[str, int] = defaultdict(int)
    for t in ties:
        degree_map[t["person_a_id"]] += 1
        degree_map[t["person_b_id"]] += 1

    persons = []
    placeholders = ",".join(["?"] * len(person_ids))
    for r in cur.execute(f"SELECT * FROM persons WHERE person_id IN ({placeholders})", person_ids):
        pid = r["person_id"]
        circle, color = CIRCLE_MAP.get(pid, ("其他关联人物", "#475569"))
        persons.append({
            "id": pid,
            "name": r["full_name"],
            "birth": r["birth_year_month"] or "",
            "gender": r["gender"] or "",
            "status": r["current_status"] or "",
            "bio": r["public_bio_summary"] or "",
            "source_url": r["source_url"] or "",
            "circle": circle,
            "color": color,
            "degree": degree_map[pid],
            "education": edu_map.get(pid, []),
            "career": career_map.get(pid, []),
        })
    persons.sort(key=lambda x: (-x["degree"], x["name"]))

    tie_counts = defaultdict(int)
    for t in ties:
        tie_counts[t["tie_type"]] += 1

    conn.close()
    return {
        "nodes": persons,
        "edges": ties,
        "tie_meta": TIE_META,
        "summary": {
            "node_count": len(persons),
            "edge_count": len(ties),
            "tie_counts": dict(tie_counts),
        },
    }


def render_html(data: dict) -> str:
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    s = data["summary"]

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>杨浦区人物关系纽带子图（person_ties_public）</title>
  <style>
    :root {{
      --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0;
      --text: #0f172a; --muted: #475569; --subtle: #64748b;
      --primary: #2563eb; --amber: #d97706; --red: #dc2626;
      --slate-soft: #f1f5f9;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; height: 100%; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); font-size: 13px; }}
    a {{ color: var(--primary); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .app {{ display: flex; flex-direction: column; height: 100vh; }}
    .topbar {{
      background: var(--card); border-bottom: 1px solid var(--border);
      padding: 10px 16px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    }}
    .brand h1 {{ margin: 0; font-size: 15px; font-weight: 700; }}
    .brand p {{ margin: 0; font-size: 11px; color: var(--muted); }}
    .nav {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .btn {{
      padding: 5px 10px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px; cursor: pointer; font-weight: 500;
    }}
    .btn:hover {{ border-color: var(--primary); color: var(--primary); }}
    .btn-primary {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
    .btn-primary:hover {{ color: #fff; opacity: 0.92; }}
    .toolbar {{
      background: var(--card); border-bottom: 1px solid var(--border);
      padding: 8px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    }}
    .select, .input {{
      padding: 5px 8px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px;
    }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; margin-left: auto; }}
    .chip {{
      padding: 3px 8px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--card); font-size: 11px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
    }}
    .chip.active {{ background: var(--text); color: #fff; border-color: var(--text); }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
    .main {{ flex: 1; display: flex; min-height: 0; position: relative; }}
    .canvas-wrap {{ flex: 1; position: relative; overflow: hidden; background: radial-gradient(circle at 20% 20%, #ffffff 0%, #f1f5f9 100%); }}
    canvas {{ display: block; width: 100%; height: 100%; cursor: grab; }}
    canvas:active {{ cursor: grabbing; }}
    .legend {{
      position: absolute; left: 12px; bottom: 12px; background: rgba(255,255,255,0.92);
      border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px; font-size: 11px;
      display: flex; flex-direction: column; gap: 4px; max-width: 220px;
    }}
    .sidebar {{
      width: 370px; max-width: 44vw; background: var(--card); border-left: 1px solid var(--border);
      overflow-y: auto; padding: 14px 16px; display: flex; flex-direction: column; gap: 12px;
    }}
    .panel-box {{
      background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px;
    }}
    .panel-box h3 {{ margin: 0 0 6px; font-size: 13px; }}
    .pill {{
      display: inline-block; padding: 1px 7px; border-radius: 999px;
      font-size: 10px; font-weight: 600; color: #fff; white-space: nowrap;
    }}
    .tie-item {{
      background: var(--card); border: 1px solid var(--border); border-radius: 8px;
      padding: 8px 9px; margin-top: 6px; display: flex; flex-direction: column; gap: 3px;
    }}
    .hop-card {{
      background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px;
      padding: 8px 10px; margin-top: 6px;
    }}
    @media (max-width: 820px) {{
      .main {{ flex-direction: column; }}
      .sidebar {{ width: 100%; max-width: 100%; height: 46%; border-left: none; border-top: 1px solid var(--border); }}
    }}
  </style>
</head>
<body>
<div class="app">
  <header class="topbar">
    <div class="brand">
      <h1>杨浦区人物关系纽带子图（{s['node_count']} 人 · {s['edge_count']} 条公开可核验纽带）</h1>
      <p>聚焦杨浦党政核心班子、同济科技/滨江/城投/卫百辛高管、高校智库、中标国企民企法人与重复评标专家（零隐私推测，全部可溯源）</p>
    </div>
    <nav class="nav">
      <a class="btn" href="./index.html">项目主页</a>
      <a class="btn" href="./shanghai_org_graph_v2.html">v2 组织架构图谱</a>
      <a class="btn" href="./shanghai_risk_dashboard.html">风控看板 (R1–R10)</a>
      <button id="exportCsv" class="btn">导出纽带 CSV</button>
    </nav>
  </header>

  <div class="toolbar">
    <input id="searchBox" class="input" type="text" placeholder="搜索人名/单位/标签..." style="width:155px;" />
    <span style="color:var(--muted);font-size:11px;">最短路径：</span>
    <select id="pathA" class="select"></select>
    <span style="color:var(--subtle)">→</span>
    <select id="pathB" class="select"></select>
    <button id="findPathBtn" class="btn btn-primary">查隔几跳</button>
    <button id="clearPathBtn" class="btn">清除</button>
    <div id="tieChips" class="chips"></div>
  </div>

  <div class="main">
    <div class="canvas-wrap">
      <canvas id="netCanvas"></canvas>
      <div id="legendBox" class="legend"></div>
    </div>
    <aside class="sidebar" id="sidebar"></aside>
  </div>
</div>

<script>
  const DATA = {data_json};
  const esc = (s) => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");

  // State
  const activeTypes = new Set(Object.keys(DATA.tie_meta));
  let selectedId = "per_0082"; // Default focus: 徐明 (crosses govt + SOE bid visit + bridge!)
  let hoveredId = null;
  let searchQ = "";
  let pathResult = null; // {{ nodes: Set, edgeIds: Set, hops: [] }}

  // Prepare nodes with initial circular-by-circle layout
  const byId = new Map();
  const nodes = DATA.nodes.map((n, idx) => {{
    const circleOrder = ["区委/区府核心","纪检/政法/组织/常委","国资/城投/卫百辛/财政","滨江/同济科技系","高校智库/市住建","中标国企/民企/代理/业主","评标委员会专家"];
    const ci = Math.max(0, circleOrder.indexOf(n.circle));
    const baseAngle = (ci / circleOrder.length) * Math.PI * 2 - Math.PI / 2;
    const jitter = ((idx * 37) % 100) / 100 * 0.7 - 0.35;
    const rad = n.circle === "区委/区府核心" ? 130 : (190 + (idx % 3) * 45);
    const obj = {{
      ...n,
      x: Math.cos(baseAngle + jitter) * rad,
      y: Math.sin(baseAngle + jitter) * rad,
      vx: 0, vy: 0,
      r: Math.max(11, Math.min(24, 10 + n.degree * 1.4)),
    }};
    byId.set(obj.id, obj);
    return obj;
  }});
  const edges = DATA.edges;

  // Populate dropdowns
  const pathASel = document.getElementById("pathA");
  const pathBSel = document.getElementById("pathB");
  DATA.nodes.forEach(n => {{
    pathASel.add(new Option(`${{n.name}} (${{n.circle}})`, n.id));
    pathBSel.add(new Option(`${{n.name}} (${{n.circle}})`, n.id));
  }});
  pathASel.value = "per_0039"; // 周海鹰
  pathBSel.value = "yp_p_zhou_xiang"; // 周翔

  // Legend
  const circlesSeen = new Map();
  nodes.forEach(n => circlesSeen.set(n.circle, n.color));
  document.getElementById("legendBox").innerHTML = `<div style="font-weight:700;margin-bottom:2px;">人物圈层图例</div>` +
    Array.from(circlesSeen.entries()).map(([lbl, col]) =>
      `<div style="display:flex;align-items:center;gap:6px;"><span class="dot" style="background:${{col}}"></span><span>${{esc(lbl)}}</span></div>`
    ).join("");

  // Tie chips
  const chipsEl = document.getElementById("tieChips");
  function renderChips() {{
    chipsEl.innerHTML = Object.entries(DATA.tie_meta).map(([k, [label, col]]) => {{
      const cnt = DATA.summary.tie_counts[k] || 0;
      const cls = activeTypes.has(k) ? "chip active" : "chip";
      return `<button class="${{cls}}" data-type="${{k}}"><span class="dot" style="background:${{col}}"></span>${{esc(label)}} (${{cnt}})</button>`;
    }}).join("");
    chipsEl.querySelectorAll(".chip").forEach(btn => {{
      btn.onclick = () => {{
        const t = btn.dataset.type;
        if (activeTypes.has(t)) activeTypes.delete(t); else activeTypes.add(t);
        renderChips();
        draw();
      }};
    }});
  }}
  renderChips();

  // BFS Shortest Path
  function computeShortestPath(srcId, dstId) {{
    if (srcId === dstId) return {{ nodes: new Set([srcId]), edgeIds: new Set(), hops: [] }};
    const adj = new Map();
    nodes.forEach(n => adj.set(n.id, []));
    edges.forEach(e => {{
      if (!activeTypes.has(e.tie_type)) return;
      adj.get(e.person_a_id).push({{ to: e.person_b_id, edge: e }});
      adj.get(e.person_b_id).push({{ to: e.person_a_id, edge: e }});
    }});
    const q = [srcId];
    const prev = new Map([[srcId, null]]);
    while (q.length) {{
      const u = q.shift();
      if (u === dstId) break;
      for (const item of (adj.get(u) || [])) {{
        if (!prev.has(item.to)) {{
          prev.set(item.to, {{ from: u, edge: item.edge }});
          q.push(item.to);
        }}
      }}
    }}
    if (!prev.has(dstId)) return null;
    const pNodes = new Set([dstId]);
    const pEdges = new Set();
    const hops = [];
    let cur = dstId;
    while (prev.get(cur) !== null) {{
      const step = prev.get(cur);
      pNodes.add(step.from);
      pEdges.add(step.edge.tie_id);
      hops.unshift({{ from: step.from, to: cur, edge: step.edge }});
      cur = step.from;
    }}
    return {{ nodes: pNodes, edgeIds: pEdges, hops }};
  }}

  // Force simulation (simple deterministic settle)
  function stepSim(iters = 1) {{
    for (let k = 0; k < iters; k++) {{
      for (let i = 0; i < nodes.length; i++) {{
        const a = nodes[i];
        // Center gravity
        a.vx -= a.x * 0.008;
        a.vy -= a.y * 0.008;
        for (let j = i + 1; j < nodes.length; j++) {{
          const b = nodes[j];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const distSq = dx * dx + dy * dy + 25;
          const force = 2600 / distSq;
          const dist = Math.sqrt(distSq);
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          a.vx -= fx; a.vy -= fy;
          b.vx += fx; b.vy += fy;
        }}
      }}
      for (const e of edges) {{
        const a = byId.get(e.person_a_id);
        const b = byId.get(e.person_b_id);
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const target = e.strength >= 5 ? 78 : (e.strength >= 4 ? 105 : 145);
        const pull = (dist - target) * 0.025 * (e.strength / 3);
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        a.vx += fx; a.vy += fy;
        b.vx -= fx; b.vy -= fy;
      }}
      for (const n of nodes) {{
        n.vx *= 0.82; n.vy *= 0.82;
        n.x += n.vx; n.y += n.vy;
      }}
    }}
  }}
  stepSim(180);

  // Canvas rendering & pan/zoom
  const canvas = document.getElementById("netCanvas");
  const ctx = canvas.getContext("2d");
  let dpr = window.devicePixelRatio || 1;
  let cam = {{ x: 0, y: 0, k: 0.92 }};

  function resize() {{
    const rect = canvas.parentElement.getBoundingClientRect();
    dpr = window.devicePixelRatio || 1;
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    cam.x = rect.width / 2;
    cam.y = rect.height / 2;
    draw();
  }}
  window.addEventListener("resize", resize);

  function toWorld(sx, sy) {{
    return {{ x: (sx - cam.x) / cam.k, y: (sy - cam.y) / cam.k }};
  }}

  function matchesSearch(n) {{
    if (!searchQ) return true;
    const hay = `${{n.name}} ${{n.circle}} ${{n.bio}}`.toLowerCase();
    return hay.includes(searchQ);
  }}

  function draw() {{
    const w = canvas.width / dpr;
    const h = canvas.height / dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.save();
    ctx.translate(cam.x, cam.y);
    ctx.scale(cam.k, cam.k);

    const focusId = hoveredId || selectedId;
    const focusNbrs = new Set([focusId]);
    edges.forEach(e => {{
      if (!activeTypes.has(e.tie_type)) return;
      if (e.person_a_id === focusId) focusNbrs.add(e.person_b_id);
      if (e.person_b_id === focusId) focusNbrs.add(e.person_a_id);
    }});

    // Edges
    for (const e of edges) {{
      if (!activeTypes.has(e.tie_type)) continue;
      const a = byId.get(e.person_a_id);
      const b = byId.get(e.person_b_id);
      const inPath = pathResult && pathResult.edgeIds.has(e.tie_id);
      const touchesFocus = e.person_a_id === focusId || e.person_b_id === focusId;
      const color = (DATA.tie_meta[e.tie_type] || ["","#94a3b8"])[1];
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      if (pathResult) {{
        ctx.strokeStyle = inPath ? "#dc2626" : "#cbd5e1";
        ctx.lineWidth = inPath ? 3.4 : 1;
        ctx.globalAlpha = inPath ? 1 : 0.25;
      }} else {{
        ctx.strokeStyle = color;
        ctx.lineWidth = touchesFocus ? Math.max(2, e.strength * 0.65) : Math.max(1, e.strength * 0.35);
        ctx.globalAlpha = touchesFocus ? 0.92 : 0.28;
      }}
      ctx.stroke();
    }}

    // Nodes
    for (const n of nodes) {{
      const isMatch = matchesSearch(n);
      const inPath = pathResult && pathResult.nodes.has(n.id);
      const isFocus = n.id === selectedId || n.id === hoveredId;
      const dimmed = pathResult ? !inPath : (!isMatch || (focusId && !focusNbrs.has(n.id)));

      ctx.globalAlpha = dimmed ? 0.2 : 1;
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = n.color;
      ctx.fill();
      ctx.lineWidth = (isFocus || inPath) ? 3 : 1.5;
      ctx.strokeStyle = inPath ? "#dc2626" : (isFocus ? "#0f172a" : "#ffffff");
      ctx.stroke();

      ctx.font = (isFocus || inPath || n.degree >= 6) ? "bold 12px sans-serif" : "11px sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillStyle = "#0f172a";
      ctx.fillText(n.name, n.x, n.y + n.r + 3);
    }}
    ctx.restore();
  }}

  function renderSidebar() {{
    const el = document.getElementById("sidebar");
    const blocks = [];

    if (pathResult !== null) {{
      if (pathResult.hops.length === 0 && pathASel.value !== pathBSel.value) {{
        blocks.push(`<div class="panel-box"><h3>路径查询结果</h3><div style="color:var(--muted)">当前启用纽带类型下未连通。</div></div>`);
      }} else {{
        const aName = byId.get(pathASel.value)?.name || "";
        const bName = byId.get(pathBSel.value)?.name || "";
        const hopsHtml = pathResult.hops.map((h, i) => {{
          const [tLabel, tCol] = DATA.tie_meta[h.edge.tie_type] || [h.edge.tie_type, "#475569"];
          const u = byId.get(h.from)?.name;
          const v = byId.get(h.to)?.name;
          return `<div class="hop-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <strong>第 ${{i+1}} 跳：${{esc(u)}} ↔ ${{esc(v)}}</strong>
              <span class="pill" style="background:${{tCol}}">${{esc(tLabel)}}</span>
            </div>
            <div style="font-size:11px;color:var(--muted);margin-top:3px;">${{esc(h.edge.context_label)}}（${{esc(h.edge.event_date || "公开核验")}} · 强度 ${{h.edge.strength}}/5）</div>
            <div style="font-size:11px;margin-top:3px;">${{esc(h.edge.snippet)}}</div>
            ${{h.edge.source_url ? `<div style="margin-top:3px;font-size:10px;"><a href="${{esc(h.edge.source_url)}}" target="_blank">公开来源 ↗</a></div>` : ""}}
          </div>`;
        }}).join("");
        blocks.push(`<div class="panel-box"><h3>最短路径：${{esc(aName)}} → ${{esc(bName)}}（共 ${{pathResult.hops.length}} 跳）</h3>${{hopsHtml}}</div>`);
      }}
    }}

    const n = byId.get(selectedId);
    if (n) {{
      const myTies = edges
        .filter(e => e.person_a_id === n.id || e.person_b_id === n.id)
        .sort((a, b) => b.strength - a.strength);
      const eduHtml = n.education.length
        ? n.education.map(ed => `<div style="font-size:11px;color:var(--muted);">🎓 ${{esc(ed.institution || "未公开院校")}} · ${{esc(ed.degree_level || "")}} ${{esc(ed.major || "")}}</div>`).join("")
        : "";
      const tiesHtml = myTies.map(e => {{
        const otherId = e.person_a_id === n.id ? e.person_b_id : e.person_a_id;
        const other = byId.get(otherId);
        const [tLabel, tCol] = DATA.tie_meta[e.tie_type] || [e.tie_type, "#475569"];
        return `<div class="tie-item">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <a href="#" data-jump="${{otherId}}" style="font-weight:700;color:var(--text);">${{esc(other?.name)}} <span style="font-weight:400;color:var(--subtle);font-size:10px;">(${{esc(other?.circle)}})</span></a>
            <span class="pill" style="background:${{tCol}}">${{esc(tLabel)}} · ${{e.strength}}/5</span>
          </div>
          <div style="font-size:11px;color:var(--muted);">${{esc(e.context_label)}} · ${{esc(e.event_date || "—")}}</div>
          <div style="font-size:11px;">${{esc(e.snippet)}}</div>
          ${{e.source_url ? `<a href="${{esc(e.source_url)}}" target="_blank" style="font-size:10px;">来源链接 ↗</a>` : ""}}
        </div>`;
      }}).join("");

      blocks.push(`<div class="panel-box">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <h3 style="margin:0;font-size:16px;">${{esc(n.name)}}</h3>
          <span class="pill" style="background:${{n.color}}">${{esc(n.circle)}}</span>
        </div>
        <div style="font-size:11px;color:var(--muted);margin:4px 0;">${{n.birth ? `出生：${{esc(n.birth)}} · ` : ""}}状态：${{esc(n.status || "在任")}} · 纽带数：${{n.degree}}</div>
        ${{eduHtml}}
        <div style="font-size:12px;margin-top:6px;line-height:1.5;">${{esc(n.bio)}}</div>
        ${{n.source_url ? `<div style="margin-top:6px;font-size:11px;"><a href="${{esc(n.source_url)}}" target="_blank">公开履历来源 ↗</a></div>` : ""}}
      </div>`);

      blocks.push(`<div class="panel-box"><h3>直接公开纽带（${{myTies.length}} 条，点击人名跳转）</h3>${{tiesHtml}}</div>`);
    }}

    el.innerHTML = blocks.join("");
    el.querySelectorAll("[data-jump]").forEach(a => {{
      a.onclick = (ev) => {{
        ev.preventDefault();
        selectedId = a.dataset.jump;
        renderSidebar();
        draw();
      }};
    }});
  }}

  // Mouse interactions
  let dragging = false, dragStart = {{ x: 0, y: 0 }}, camStart = {{ x: 0, y: 0 }}, moved = false;
  function hitTest(sx, sy) {{
    const p = toWorld(sx, sy);
    for (let i = nodes.length - 1; i >= 0; i--) {{
      const n = nodes[i];
      const dx = p.x - n.x, dy = p.y - n.y;
      if (dx * dx + dy * dy <= (n.r + 5) * (n.r + 5)) return n;
    }}
    return null;
  }}
  canvas.addEventListener("mousedown", e => {{
    dragging = true; moved = false;
    dragStart = {{ x: e.offsetX, y: e.offsetY }};
    camStart = {{ x: cam.x, y: cam.y }};
  }});
  window.addEventListener("mousemove", e => {{
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (dragging) {{
      const dx = sx - dragStart.x, dy = sy - dragStart.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      cam.x = camStart.x + dx; cam.y = camStart.y + dy;
      draw();
    }} else if (sx >= 0 && sy >= 0 && sx <= rect.width && sy <= rect.height) {{
      const h = hitTest(sx, sy);
      const next = h ? h.id : null;
      if (next !== hoveredId) {{ hoveredId = next; canvas.style.cursor = h ? "pointer" : "grab"; draw(); }}
    }}
  }});
  window.addEventListener("mouseup", e => {{
    if (!dragging) return;
    dragging = false;
    if (!moved) {{
      const rect = canvas.getBoundingClientRect();
      const h = hitTest(e.clientX - rect.left, e.clientY - rect.top);
      if (h) {{ selectedId = h.id; renderSidebar(); draw(); }}
    }}
  }});
  canvas.addEventListener("wheel", e => {{
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.91;
    const before = toWorld(e.offsetX, e.offsetY);
    cam.k = Math.max(0.35, Math.min(2.6, cam.k * factor));
    cam.x = e.offsetX - before.x * cam.k;
    cam.y = e.offsetY - before.y * cam.k;
    draw();
  }}, {{ passive: false }});

  // Controls
  document.getElementById("searchBox").addEventListener("input", e => {{
    searchQ = e.target.value.trim().toLowerCase();
    draw();
  }});
  document.getElementById("findPathBtn").onclick = () => {{
    const res = computeShortestPath(pathASel.value, pathBSel.value);
    pathResult = res || {{ nodes: new Set(), edgeIds: new Set(), hops: [] }};
    renderSidebar();
    draw();
  }};
  document.getElementById("clearPathBtn").onclick = () => {{
    pathResult = null;
    renderSidebar();
    draw();
  }};
  document.getElementById("exportCsv").onclick = () => {{
    const csvEsc = v => `"${{String(v ?? "").replace(/"/g, '""')}}"`;
    const header = ["tie_id","人物A","人物B","纽带类型","强度(1-5)","日期","场景标签","公开依据","来源URL"];
    const lines = [header.map(csvEsc).join(",")];
    edges.forEach(e => {{
      lines.push([e.tie_id, byId.get(e.person_a_id)?.name, byId.get(e.person_b_id)?.name, e.tie_type, e.strength, e.event_date, e.context_label, e.snippet, e.source_url].map(csvEsc).join(","));
    }});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\\uFEFF" + lines.join("\\n")], {{ type: "text/csv;charset=utf-8" }}));
    a.download = "yangpu_person_ties_public.csv";
    a.click();
  }};

  resize();
  renderSidebar();
</script>
</body>
</html>
"""


def main() -> None:
    data = load_data()
    html = render_html(data)
    OUT_PATH.write_text(html, encoding="utf-8")
    print(
        f"[build_yangpu_person_network] generated {OUT_PATH.relative_to(ROOT)} "
        f"({OUT_PATH.stat().st_size / 1024:.1f} KB) | "
        f"nodes={data['summary']['node_count']}, edges={data['summary']['edge_count']}"
    )


if __name__ == "__main__":
    main()
