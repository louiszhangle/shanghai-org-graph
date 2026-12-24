#!/usr/bin/env python3
"""
Build unified city-wide interactive Shanghai Person-to-Person Tie Network:
  docs/shanghai_person_network.html

Reads all 279 connected persons and 470 public ties from data/shanghai_org_graph.db.
Zero external CDN dependencies. Includes:
  - 7-circle color coding across city/district/SOE/Yangpu/Tongji/procurement ecosystems
  - "Strong Ties Only" mode (hides routine org-chart ASSOCIATION edges to spotlight real human bridges)
  - BFS shortest-path finder ("查隔几跳") across ANY two persons in Shanghai
  - Cross-circle super-connector leaderboard
  - One-click CSV export
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
OUT_PATH = ROOT / "docs" / "shanghai_person_network.html"

TIE_META = {
    "CO_TENURE": ("同班子/同单位共事", "#3b82f6"),
    "HANDOVER": ("职务交接", "#8b5cf6"),
    "CO_APPEARANCE": ("公开同框/签约", "#f59e0b"),
    "CO_PANEL": ("评标/专家库共现", "#dc2626"),
    "ALUMNI": ("校友/党校同校", "#10b981"),
    "BIZ_LINK": ("招投标甲乙方/代理", "#ea580c"),
    "ASSOCIATION": ("条线归口/协会", "#94a3b8"),
    "PRIVATE_LOCAL": ("本地私有叠加（亲属/朋友）", "#be123c"),
}


def classify_circle(pid: str, bio: str, note: str, career_text: str) -> tuple[str, str]:
    hay = f"{pid} {bio} {note} {career_text}"
    if pid.startswith("yp_p_") or "杨浦" in note:
        if any(k in hay for k in ["评标", "专家#", "外聘专家", "周翔", "杨光全", "杨英", "吴涛", "沈劼", "刘爽", "陆荣欣", "周红波", "朱玮"]):
            return ("招投标企业/代理/专家", "#dc2626")
        if any(k in hay for k in ["桥升", "亿越", "煌浦", "基础工程", "舜申", "濑江", "皓科", "建工"]):
            return ("招投标企业/代理/专家", "#dc2626")
        if any(k in hay for k in ["同济大学", "规划", "吕培明", "张尚武"]):
            return ("高校智库/科研", "#0891b2")
        return ("杨浦区生态圈", "#2563eb")
    if pid in {"per_0039", "per_0037", "per_0082", "per_0238", "per_0239", "per_0240", "per_0053", "per_0086", "per_0180"}:
        return ("杨浦区生态圈", "#2563eb")
    if pid in {"p_tian_sainan", "per_0119", "per_0048", "per_0026", "per_0174", "per_0245"}:
        return ("市属国企高管", "#d97706")
    if any(k in hay for k in ["同济大学", "高校", "教授", "学院", "研究院"]):
        return ("高校智库/科研", "#0891b2")
    if any(k in hay for k in ["集团", "公司", "国企", "城投", "建工", "隧道", "申通", "久事", "上港", "申能", "光明", "百联", "电气", "锦江", "绿地"]):
        return ("市属国企高管", "#d97706")
    if any(k in hay for k in ["浦东", "黄浦", "静安", "徐汇", "长宁", "普陀", "虹口", "闵行", "宝山", "嘉定", "金山", "松江", "青浦", "奉贤", "崇明", "区委", "区长", "副区长"]):
        return ("其余15区党政班子", "#6366f1")
    if any(k in hay for k in ["住建", "房屋", "交通", "规划", "财政", "国资", "发改", "水务", "绿化", "生态", "应急", "数据", "科委"]):
        return ("住建/交通/规划/财政/国资委", "#0284c7")
    return ("市级党政中枢", "#1e3a8a")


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
    strong_deg_map: dict[str, int] = defaultdict(int)
    for t in ties:
        degree_map[t["person_a_id"]] += 1
        degree_map[t["person_b_id"]] += 1
        if t["tie_type"] != "ASSOCIATION":
            strong_deg_map[t["person_a_id"]] += 1
            strong_deg_map[t["person_b_id"]] += 1

    persons = []
    circle_of: dict[str, str] = {}
    placeholders = ",".join(["?"] * len(person_ids))
    for r in cur.execute(f"SELECT * FROM persons WHERE person_id IN ({placeholders})", person_ids):
        pid = r["person_id"]
        careers = career_map.get(pid, [])
        ctext = " ".join(f"{c['org_name_raw']} {c['role']}" for c in careers)
        circle, color = classify_circle(pid, r["public_bio_summary"] or "", r["disambiguation_note"] or "", ctext)
        circle_of[pid] = circle
        is_risk = (
            (r["current_status"] or "") == "被查/处分"
            or pid in {"city_p_zhang_huizhong", "per_0076", "per_0060", "per_0088", "yp_p_zhang_hongwei", "yp_p_lu_yun", "yp_p_wei_chang"}
        )
        persons.append({
            "id": pid,
            "risk_flag": is_risk,
            "name": r["full_name"],
            "birth": r["birth_year_month"] or "",
            "status": r["current_status"] or "",
            "note": r["disambiguation_note"] or "",
            "bio": r["public_bio_summary"] or "",
            "source_url": r["source_url"] or "",
            "circle": circle,
            "color": color,
            "degree": degree_map[pid],
            "strong_degree": strong_deg_map[pid],
            "education": edu_map.get(pid, []),
            "career": careers,
        })

    # Compute cross-circle bridge count
    cross_circles: dict[str, set[str]] = defaultdict(set)
    for t in ties:
        ca = circle_of.get(t["person_a_id"], "")
        cb = circle_of.get(t["person_b_id"], "")
        if ca and cb and ca != cb:
            cross_circles[t["person_a_id"]].add(cb)
            cross_circles[t["person_b_id"]].add(ca)
    for p in persons:
        p["cross_circles"] = len(cross_circles[p["id"]])

    persons.sort(key=lambda x: (-x["strong_degree"], -x["cross_circles"], -x["degree"], x["name"]))

    tie_counts = defaultdict(int)
    for t in ties:
        tie_counts[t["tie_type"]] += 1

    circle_counts = defaultdict(int)
    for p in persons:
        circle_counts[p["circle"]] += 1

    conn.close()
    return {
        "nodes": persons,
        "edges": ties,
        "tie_meta": TIE_META,
        "summary": {
            "node_count": len(persons),
            "edge_count": len(ties),
            "tie_counts": dict(tie_counts),
            "circle_counts": dict(circle_counts),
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
  <title>上海市全组织人物关系交叉总图（{s['node_count']} 人 · {s['edge_count']} 条公开纽带）</title>
  <style>
    :root {{
      --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0;
      --text: #0f172a; --muted: #475569; --subtle: #64748b;
      --primary: #2563eb; --amber: #d97706; --red: #dc2626;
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
    .nav {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .btn {{
      padding: 5px 9px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px; cursor: pointer; font-weight: 500;
    }}
    .btn:hover {{ border-color: var(--primary); color: var(--primary); }}
    .btn-primary {{ background: var(--primary); border-color: var(--primary); color: #fff; }}
    .btn-primary:hover {{ color: #fff; opacity: 0.92; }}
    .btn-active {{ background: #0f172a; border-color: #0f172a; color: #fff; }}
    .toolbar {{
      background: var(--card); border-bottom: 1px solid var(--border);
      padding: 7px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 7px;
    }}
    .select, .input {{
      padding: 5px 8px; border-radius: 7px; border: 1px solid var(--border);
      background: var(--card); color: var(--text); font-size: 12px;
    }}
    .chips {{ display: flex; flex-wrap: wrap; gap: 4px; align-items: center; margin-left: auto; }}
    .chip {{
      padding: 3px 7px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--card); font-size: 11px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
    }}
    .chip.active {{ background: var(--text); color: #fff; border-color: var(--text); }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
    .main {{ flex: 1; display: flex; min-height: 0; position: relative; }}
    .canvas-wrap {{ flex: 1; position: relative; overflow: hidden; background: radial-gradient(circle at 25% 25%, #ffffff 0%, #f1f5f9 100%); }}
    canvas {{ display: block; width: 100%; height: 100%; cursor: grab; }}
    canvas:active {{ cursor: grabbing; }}
    .legend {{
      position: absolute; left: 12px; bottom: 12px; background: rgba(255,255,255,0.93);
      border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px; font-size: 11px;
      display: flex; flex-direction: column; gap: 3px; max-width: 230px;
    }}
    .sidebar {{
      width: 380px; max-width: 44vw; background: var(--card); border-left: 1px solid var(--border);
      overflow-y: auto; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px;
    }}
    .panel-box {{
      background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px;
    }}
    .panel-box h3 {{ margin: 0 0 6px; font-size: 13px; }}
    .pill {{
      display: inline-block; padding: 1px 7px; border-radius: 999px;
      font-size: 10px; font-weight: 600; color: #fff; white-space: nowrap;
    }}
    .tie-item, .bridge-row {{
      background: var(--card); border: 1px solid var(--border); border-radius: 8px;
      padding: 7px 9px; margin-top: 5px;
    }}
    .bridge-row {{ display: flex; align-items: center; justify-content: space-between; cursor: pointer; }}
    .bridge-row:hover {{ border-color: var(--primary); }}
    .hop-card {{
      background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px;
      padding: 7px 9px; margin-top: 5px;
    }}
    @media (max-width: 860px) {{
      .main {{ flex-direction: column; }}
      .sidebar {{ width: 100%; max-width: 100%; height: 48%; border-left: none; border-top: 1px solid var(--border); }}
    }}
  </style>
</head>
<body>
<div class="app">
  <header class="topbar">
    <div class="brand">
      <h1>上海市全组织人物关系交叉总图（{s['node_count']} 人 · {s['edge_count']} 条公开纽带）</h1>
      <p>将杨浦区经验复制至全市党政中枢、15个兄弟区、市属国企、高校智库与招投标生态，一键查任意两人隔几跳与跨圈层超级连接人</p>
    </div>
    <nav class="nav">
      <a class="btn" href="./index.html">项目主页</a>
      <a class="btn" href="./shanghai_org_graph_v2.html">v2 组织图谱</a>
      <a class="btn" href="./shanghai_risk_dashboard.html">风控看板</a>
      <button id="loadPrivateBtn" class="btn" title="仅在本地浏览器内存中读取 private_relations_template.csv，绝不上传或写入仓库">叠加本地私有包</button>
      <input id="privateFileInput" type="file" accept=".csv" style="display:none;" />
      <button id="exportCsv" class="btn">导出 CSV</button>
    </nav>
  </header>

  <div class="toolbar">
    <input id="searchBox" class="input" type="text" placeholder="搜索人名/机构/圈层..." style="width:145px;" />
    <button id="strongOnlyBtn" class="btn btn-active" title="隐藏常规条线归口边，仅突出真实共事/签约/校友/招投标/评标纽带">强关系穿透</button>
    <button id="yangpuOnlyBtn" class="btn" title="仅显示杨浦区生态圈及其直接关联人物">仅看杨浦</button>
    <button id="riskOnlyBtn" class="btn" style="color:#b91c1c;border-color:#fca5a5;" title="高亮被查/双开/处罚/代理关联焦点人物及其一跳邻域">⚠ 合规/涉查焦点</button>
    <button id="boardBtn" class="btn">跨圈层桥接榜</button>
    <select id="pathA" class="select" style="max-width:140px;"></select>
    <span style="color:var(--subtle)">→</span>
    <select id="pathB" class="select" style="max-width:140px;"></select>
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

  // Default to Strong Ties mode (hides routine org-chart ASSOCIATION edges so real bridges shine!)
  const activeTypes = new Set(Object.keys(DATA.tie_meta).filter(k => k !== "ASSOCIATION"));
  let strongOnly = true;
  let yangpuOnly = false;
  let riskOnly = false;
  let showBoard = false;
  let selectedId = "per_0119"; // 杭迎伟 (bridges Pudong + SCG + Chengtou + Yangpu + Xuhui + Hongkou + Songjiang + Tunnel Co.)
  let hoveredId = null;
  let searchQ = "";
  let pathResult = null;

  const circleOrder = [
    "市级党政中枢", "住建/交通/规划/财政/国资委", "其余15区党政班子",
    "市属国企高管", "杨浦区生态圈", "高校智库/科研", "招投标企业/代理/专家"
  ];

  // Radial cluster positions
  const byId = new Map();
  const nodes = DATA.nodes.map((n, idx) => {{
    const ci = Math.max(0, circleOrder.indexOf(n.circle));
    const baseAngle = (ci / circleOrder.length) * Math.PI * 2 - Math.PI / 2;
    const spread = ((idx * 53) % 100) / 100 * 0.65 - 0.325;
    const ring = 140 + ((idx * 29) % 180) + (n.strong_degree >= 5 ? -45 : 25);
    const obj = {{
      ...n,
      x: Math.cos(baseAngle + spread) * ring,
      y: Math.sin(baseAngle + spread) * ring,
      vx: 0, vy: 0,
      r: Math.max(4.5, Math.min(18, 4.5 + n.strong_degree * 0.9 + n.cross_circles * 0.6)),
    }};
    byId.set(obj.id, obj);
    return obj;
  }});
  const edges = DATA.edges;

  // Dropdowns
  const pathASel = document.getElementById("pathA");
  const pathBSel = document.getElementById("pathB");
  DATA.nodes.forEach(n => {{
    pathASel.add(new Option(`${{n.name}} (${{n.circle}})`, n.id));
    pathBSel.add(new Option(`${{n.name}} (${{n.circle}})`, n.id));
  }});
  pathASel.value = "per_0039"; // 周海鹰 (杨浦)
  pathBSel.value = "per_0119"; // 杭迎伟 (城投/建工)

  // Legend
  const circlesSeen = new Map();
  nodes.forEach(n => circlesSeen.set(n.circle, n.color));
  document.getElementById("legendBox").innerHTML = `<div style="font-weight:700;margin-bottom:2px;">全市圈层图例</div>` +
    circleOrder.filter(c => circlesSeen.has(c)).map(c =>
      `<div style="display:flex;align-items:center;gap:6px;"><span class="dot" style="background:${{circlesSeen.get(c)}}"></span><span>${{esc(c)}} (${{DATA.summary.circle_counts[c] || 0}})</span></div>`
    ).join("");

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
        strongOnly = !activeTypes.has("ASSOCIATION");
        document.getElementById("strongOnlyBtn").classList.toggle("btn-active", strongOnly);
        renderChips();
        draw();
      }};
    }});
  }}
  renderChips();

  // Compute BFS shortest path over activeTypes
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

  // Fast cluster-anchored settle (keeps 279 nodes tidy)
  const anchors = new Map();
  circleOrder.forEach((c, ci) => {{
    const a = (ci / circleOrder.length) * Math.PI * 2 - Math.PI / 2;
    anchors.set(c, {{ x: Math.cos(a) * 230, y: Math.sin(a) * 230 }});
  }});
  for (let k = 0; k < 100; k++) {{
    for (let i = 0; i < nodes.length; i++) {{
      const a = nodes[i];
      const anc = anchors.get(a.circle) || {{ x: 0, y: 0 }};
      a.vx += (anc.x - a.x) * 0.015;
      a.vy += (anc.y - a.y) * 0.015;
    }}
    for (const e of edges) {{
      if (e.tie_type === "ASSOCIATION") continue;
      const a = byId.get(e.person_a_id);
      const b = byId.get(e.person_b_id);
      const dx = b.x - a.x, dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const pull = (dist - 95) * 0.018;
      a.vx += (dx / dist) * pull; a.vy += (dy / dist) * pull;
      b.vx -= (dx / dist) * pull; b.vy -= (dy / dist) * pull;
    }}
    // Simple pairwise push only on strong-degree nodes for speed
    for (let i = 0; i < nodes.length; i++) {{
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {{
        const b = nodes[j];
        const dx = b.x - a.x, dy = b.y - a.y;
        const d2 = dx * dx + dy * dy;
        if (d2 < 1400 && d2 > 0.1) {{
          const d = Math.sqrt(d2);
          const f = (38 - d) * 0.12;
          if (f > 0) {{
            const fx = (dx / d) * f, fy = (dy / d) * f;
            a.vx -= fx; a.vy -= fy;
            b.vx += fx; b.vy += fy;
          }}
        }}
      }}
    }}
    for (const n of nodes) {{
      n.vx *= 0.78; n.vy *= 0.78;
      n.x += n.vx; n.y += n.vy;
    }}
  }}

  const canvas = document.getElementById("netCanvas");
  const ctx = canvas.getContext("2d");
  let dpr = window.devicePixelRatio || 1;
  let cam = {{ x: 0, y: 0, k: 0.9 }};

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
  function toWorld(sx, sy) {{ return {{ x: (sx - cam.x) / cam.k, y: (sy - cam.y) / cam.k }}; }}
  function isYangpuNode(n) {{
    return n.circle === "杨浦区生态圈" || n.id.startsWith("yp_p_") || n.circle === "招投标企业/代理/专家" || (n.note || "").includes("杨浦") || (n.bio || "").includes("杨浦");
  }}
  function matchesSearch(n) {{
    if (yangpuOnly && !isYangpuNode(n)) return false;
    if (!searchQ) return true;
    return `${{n.name}} ${{n.circle}} ${{n.note}} ${{n.bio}}`.toLowerCase().includes(searchQ);
  }}

  function draw() {{
    const w = canvas.width / dpr, h = canvas.height / dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.save();
    ctx.translate(cam.x, cam.y);
    ctx.scale(cam.k, cam.k);

    const focusId = hoveredId || selectedId;
    const focusNbrs = new Set([focusId]);
    if (riskOnly) nodes.filter(x => x.risk_flag).forEach(x => focusNbrs.add(x.id));
    edges.forEach(e => {{
      if (!activeTypes.has(e.tie_type)) return;
      if (e.person_a_id === focusId) focusNbrs.add(e.person_b_id);
      if (e.person_b_id === focusId) focusNbrs.add(e.person_a_id);
    }});

    for (const e of edges) {{
      if (!activeTypes.has(e.tie_type)) continue;
      const a = byId.get(e.person_a_id);
      const b = byId.get(e.person_b_id);
      if (yangpuOnly && !pathResult && (!isYangpuNode(a) || !isYangpuNode(b))) continue;
      const inPath = pathResult && pathResult.edgeIds.has(e.tie_id);
      const touches = e.person_a_id === focusId || e.person_b_id === focusId;
      const color = (DATA.tie_meta[e.tie_type] || ["","#94a3b8"])[1];
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      if (pathResult) {{
        ctx.strokeStyle = inPath ? "#dc2626" : "#cbd5e1";
        ctx.lineWidth = inPath ? 3.2 : 0.7;
        ctx.globalAlpha = inPath ? 1 : 0.14;
      }} else {{
        ctx.strokeStyle = color;
        ctx.lineWidth = touches ? 2.2 : (e.tie_type === "ASSOCIATION" ? 0.6 : 1.0);
        ctx.globalAlpha = touches ? 0.92 : (e.tie_type === "ASSOCIATION" ? 0.10 : 0.25);
      }}
      ctx.stroke();
    }}

    for (const n of nodes) {{
      const isMatch = (riskOnly ? (n.risk_flag || focusNbrs.has(n.id)) : matchesSearch(n));
      const inPath = pathResult && pathResult.nodes.has(n.id);
      const isFocus = n.id === selectedId || n.id === hoveredId;
      const visible = pathResult ? inPath : (isMatch && (riskOnly ? (n.risk_flag || focusNbrs.has(n.id)) : (n.strong_degree > 0 || !strongOnly || isFocus || focusNbrs.has(n.id))));
      ctx.globalAlpha = pathResult ? (inPath ? 1 : 0.12) : (visible ? (focusId && !focusNbrs.has(n.id) ? 0.3 : 1) : 0.08);
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fillStyle = n.color;
      ctx.fill();
      ctx.lineWidth = (isFocus || inPath) ? 2.6 : 1;
      ctx.strokeStyle = inPath ? "#dc2626" : (isFocus ? "#0f172a" : "#ffffff");
      ctx.stroke();
      if (n.risk_flag) {{
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + 3.5, 0, Math.PI * 2);
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#dc2626";
        ctx.stroke();
      }}

      if (isFocus || inPath || n.risk_flag || (n.strong_degree >= 5 && cam.k > 0.6) || (searchQ && isMatch)) {{
        ctx.font = (isFocus || inPath) ? "bold 12px sans-serif" : "10px sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        ctx.fillStyle = "#0f172a";
        ctx.fillText(n.name, n.x, n.y + n.r + 2);
      }}
    }}
    ctx.restore();
  }}

  function renderSidebar() {{
    const el = document.getElementById("sidebar");
    const blocks = [];

    if (showBoard) {{
      const top = [...DATA.nodes].sort((a, b) => (b.cross_circles - a.cross_circles) || (b.strong_degree - a.strong_degree)).slice(0, 20);
      blocks.push(`<div class="panel-box"><h3>跨圈层超级连接人 Top 20</h3>` +
        `<div style="font-size:11px;color:var(--muted);margin-bottom:6px;">按跨越的圈层数 + 强关系纽带数排序，点击跳转</div>` +
        top.map(n => `<div class="bridge-row" data-jump="${{n.id}}">
          <div><strong>${{esc(n.name)}}</strong> <span style="font-size:10px;color:var(--subtle);">${{esc(n.circle)}}</span></div>
          <div style="font-size:11px;color:var(--primary);font-weight:600;">跨 ${{n.cross_circles}} 圈 · 强 ${{n.strong_degree}} / 总 ${{n.degree}}</div>
        </div>`).join("") + `</div>`);
    }}

    if (pathResult !== null) {{
      if (pathResult.hops.length === 0 && pathASel.value !== pathBSel.value) {{
        blocks.push(`<div class="panel-box"><h3>路径查询结果</h3><div style="color:var(--muted)">当前启用纽带类型下未连通。试试开启“条线归口”或切换过滤标签。</div></div>`);
      }} else {{
        const aName = byId.get(pathASel.value)?.name || "";
        const bName = byId.get(pathBSel.value)?.name || "";
        blocks.push(`<div class="panel-box"><h3>最短路径：${{esc(aName)}} → ${{esc(bName)}}（共 ${{pathResult.hops.length}} 跳）</h3>` +
          pathResult.hops.map((h, i) => {{
            const [tLabel, tCol] = DATA.tie_meta[h.edge.tie_type] || [h.edge.tie_type, "#475569"];
            return `<div class="hop-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                <strong>第 ${{i+1}} 跳：${{esc(byId.get(h.from)?.name)}} ↔ ${{esc(byId.get(h.to)?.name)}}</strong>
                <span class="pill" style="background:${{tCol}}">${{esc(tLabel)}}</span>
              </div>
              <div style="font-size:11px;color:var(--muted);margin-top:2px;">${{esc(h.edge.context_label)}} · ${{esc(h.edge.event_date || "—")}}</div>
              <div style="font-size:11px;margin-top:2px;">${{esc(h.edge.snippet)}}</div>
              ${{h.edge.source_url ? `<a href="${{esc(h.edge.source_url)}}" target="_blank" style="font-size:10px;">公开来源 ↗</a>` : ""}}
            </div>`;
          }}).join("") + `</div>`);
      }}
    }}

    const n = byId.get(selectedId);
    if (n && !showBoard) {{
      const myTies = edges.filter(e => e.person_a_id === n.id || e.person_b_id === n.id)
        .sort((a, b) => (a.tie_type === "ASSOCIATION" ? 1 : 0) - (b.tie_type === "ASSOCIATION" ? 1 : 0) || b.strength - a.strength);
      const eduHtml = n.education.map(ed => `<div style="font-size:11px;color:var(--muted);">🎓 ${{esc(ed.institution || "未公开")}} · ${{esc(ed.degree_level || "")}} ${{esc(ed.major || "")}}</div>`).join("");
      blocks.push(`<div class="panel-box">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <h3 style="margin:0;font-size:16px;">${{esc(n.name)}}${{n.risk_flag ? ` <span style="font-size:10px;background:#fee2e2;color:#b91c1c;padding:1px 6px;border-radius:999px;vertical-align:middle;">⚠ 合规/涉查焦点</span>` : ""}}</h3>
          <span class="pill" style="background:${{n.color}}">${{esc(n.circle)}}</span>
        </div>
        <div style="font-size:11px;color:var(--muted);margin:4px 0;">跨 ${{n.cross_circles}} 个圈层 · 强关系 ${{n.strong_degree}} · 总纽带 ${{n.degree}}</div>
        ${{eduHtml}}
        <div style="font-size:12px;margin-top:5px;line-height:1.45;">${{esc(n.bio || n.note)}}</div>
        ${{n.source_url ? `<div style="margin-top:5px;font-size:11px;"><a href="${{esc(n.source_url)}}" target="_blank">公开履历来源 ↗</a></div>` : ""}}
      </div>`);
      blocks.push(`<div class="panel-box"><h3>直接公开纽带（${{myTies.length}} 条）</h3>` +
        myTies.slice(0, 60).map(e => {{
          const oid = e.person_a_id === n.id ? e.person_b_id : e.person_a_id;
          const other = byId.get(oid);
          const [tLabel, tCol] = DATA.tie_meta[e.tie_type] || [e.tie_type, "#475569"];
          return `<div class="tie-item">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <a href="#" data-jump="${{oid}}" style="font-weight:700;color:var(--text);">${{esc(other?.name)}} <span style="font-weight:400;color:var(--subtle);font-size:10px;">(${{esc(other?.circle)}})</span></a>
              <span class="pill" style="background:${{tCol}}">${{esc(tLabel)}}</span>
            </div>
            <div style="font-size:11px;color:var(--muted);">${{esc(e.context_label)}} · ${{esc(e.event_date || "—")}}</div>
            <div style="font-size:11px;">${{esc(e.snippet)}}</div>
            ${{e.source_url ? `<a href="${{esc(e.source_url)}}" target="_blank" style="font-size:10px;">来源链接 ↗</a>` : ""}}
          </div>`;
        }}).join("") + `</div>`);
    }}

    el.innerHTML = blocks.join("");
    el.querySelectorAll("[data-jump]").forEach(item => {{
      item.onclick = (ev) => {{
        ev.preventDefault();
        selectedId = item.dataset.jump;
        showBoard = false;
        renderSidebar();
        draw();
      }};
    }});
  }}

  let dragging = false, dragStart = {{ x: 0, y: 0 }}, camStart = {{ x: 0, y: 0 }}, moved = false;
  function hitTest(sx, sy) {{
    const p = toWorld(sx, sy);
    for (let i = nodes.length - 1; i >= 0; i--) {{
      const n = nodes[i];
      const dx = p.x - n.x, dy = p.y - n.y;
      if (dx * dx + dy * dy <= (n.r + 4) * (n.r + 4)) return n;
    }}
    return null;
  }}
  canvas.addEventListener("mousedown", e => {{ dragging = true; moved = false; dragStart = {{ x: e.offsetX, y: e.offsetY }}; camStart = {{ x: cam.x, y: cam.y }}; }});
  window.addEventListener("mousemove", e => {{
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left, sy = e.clientY - rect.top;
    if (dragging) {{
      if (Math.abs(sx - dragStart.x) + Math.abs(sy - dragStart.y) > 3) moved = true;
      cam.x = camStart.x + sx - dragStart.x; cam.y = camStart.y + sy - dragStart.y;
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
      if (h) {{ selectedId = h.id; showBoard = false; renderSidebar(); draw(); }}
    }}
  }});
  canvas.addEventListener("wheel", e => {{
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.91;
    const before = toWorld(e.offsetX, e.offsetY);
    cam.k = Math.max(0.3, Math.min(2.8, cam.k * factor));
    cam.x = e.offsetX - before.x * cam.k; cam.y = e.offsetY - before.y * cam.k;
    draw();
  }}, {{ passive: false }});

  document.getElementById("strongOnlyBtn").onclick = (e) => {{
    strongOnly = !strongOnly;
    if (strongOnly) activeTypes.delete("ASSOCIATION"); else activeTypes.add("ASSOCIATION");
    e.currentTarget.classList.toggle("btn-active", strongOnly);
    renderChips();
    draw();
  }};
  document.getElementById("riskOnlyBtn").onclick = (e) => {{ riskOnly = !riskOnly; e.currentTarget.classList.toggle("btn-active", riskOnly); if (riskOnly) {{ const f = nodes.find(x => x.risk_flag); if (f) selectedId = f.id; }} renderSidebar(); draw(); }};
  document.getElementById("yangpuOnlyBtn").onclick = (e) => {{ yangpuOnly = !yangpuOnly; e.currentTarget.classList.toggle("btn-active", yangpuOnly); draw(); }};
  document.getElementById("boardBtn").onclick = () => {{ showBoard = !showBoard; renderSidebar(); }};
  document.getElementById("searchBox").addEventListener("input", e => {{ searchQ = e.target.value.trim().toLowerCase(); draw(); }});
  document.getElementById("findPathBtn").onclick = () => {{
    pathResult = computeShortestPath(pathASel.value, pathBSel.value) || {{ nodes: new Set(), edgeIds: new Set(), hops: [] }};
    showBoard = false;
    renderSidebar();
    draw();
  }};
  document.getElementById("clearPathBtn").onclick = () => {{ pathResult = null; renderSidebar(); draw(); }};
  document.getElementById("exportCsv").onclick = () => {{
    const c = v => `"${{String(v ?? "").replace(/"/g, '""')}}"`;
    const lines = [["tie_id","人物A","圈层A","人物B","圈层B","纽带类型","强度","日期","场景","公开依据","来源URL"].map(c).join(",")];
    edges.forEach(e => {{
      const a = byId.get(e.person_a_id), b = byId.get(e.person_b_id);
      lines.push([e.tie_id, a?.name, a?.circle, b?.name, b?.circle, e.tie_type, e.strength, e.event_date, e.context_label, e.snippet, e.source_url].map(c).join(","));
    }});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\\uFEFF" + lines.join("\\n")], {{ type: "text/csv;charset=utf-8" }}));
    a.download = "shanghai_person_ties_public_all.csv";
    a.click();
  }};


  // Support ?focus=<keyword> jump from shanghai_org_graph_v2.html
  try {{
    const focusParam = new URLSearchParams(window.location.search).get("focus");
    if (focusParam) {{
      const q = focusParam.trim().toLowerCase();
      document.getElementById("searchBox").value = focusParam;
      searchQ = q;
      const hit = nodes.find(n => `${{n.name}} ${{n.note}} ${{n.bio}}`.toLowerCase().includes(q));
      if (hit) selectedId = hit.id;
    }}
  }} catch (_e) {{}}

  // Local-only private CSV overlay (reads purely in browser memory, never uploaded!)
  const loadBtn = document.getElementById("loadPrivateBtn");
  const privInput = document.getElementById("privateFileInput");
  if (loadBtn && privInput) {{
    loadBtn.onclick = () => privInput.click();
    privInput.onchange = (ev) => {{
      const file = ev.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {{
        const lines = String(reader.result || "").split(/\r?\n/).filter(l => l.trim());
        let added = 0;
        for (let i = 1; i < lines.length; i++) {{
          const parts = lines[i].split(",").map(x => x.trim().replace(/^"|"$/g, ""));
          if (parts.length < 3 || !parts[0] || !parts[1]) continue;
          const [nameA, nameB, relType, conf, relComp, note] = parts;
          const findOrMake = (nm) => {{
            let ex = nodes.find(n => n.name === nm);
            if (!ex) {{
              ex = {{
                id: "priv_" + nm, name: nm, birth: "", status: "私有叠加", note: relComp || "本地私有节点",
                bio: note || "来自本地私有叠加 CSV（仅当前浏览器内存可见）", source_url: "",
                circle: "本地私有叠加", color: "#be123c", degree: 0, strong_degree: 0, cross_circles: 1,
                education: [], career: [], x: (Math.random()-0.5)*160, y: (Math.random()-0.5)*160, vx: 0, vy: 0, r: 9
              }};
              nodes.push(ex); byId.set(ex.id, ex);
              pathASel.add(new Option(`${{ex.name}} (私有)`, ex.id));
              pathBSel.add(new Option(`${{ex.name}} (私有)`, ex.id));
            }}
            return ex;
          }};
          const a = findOrMake(nameA), b = findOrMake(nameB);
          edges.push({{
            tie_id: "priv_e_" + i, person_a_id: a.id, person_b_id: b.id, tie_type: "PRIVATE_LOCAL",
            strength: 5, event_date: "私有核验", context_label: `私有关系: ${{relType}}${{relComp ? " · " + relComp : ""}}`,
            snippet: `${{conf || "UNVERIFIED_LEAD"}} | ${{note || "仅本地内存叠加"}}`, source_url: ""
          }});
          a.degree++; a.strong_degree++; b.degree++; b.strong_degree++;
          added++;
        }}
        activeTypes.add("PRIVATE_LOCAL");
        DATA.summary.tie_counts["PRIVATE_LOCAL"] = (DATA.summary.tie_counts["PRIVATE_LOCAL"] || 0) + added;
        renderChips();
        renderSidebar();
        draw();
        alert(`已在本地浏览器内存中叠加 ${{added}} 条私有关系（未上传服务器、未写入仓库）。`);
      }};
      reader.readAsText(file, "utf-8");
    }};
  }}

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
        f"[build_shanghai_person_network] generated {OUT_PATH.relative_to(ROOT)} "
        f"({OUT_PATH.stat().st_size / 1024:.1f} KB) | "
        f"nodes={data['summary']['node_count']}, edges={data['summary']['edge_count']}"
    )


if __name__ == "__main__":
    main()
