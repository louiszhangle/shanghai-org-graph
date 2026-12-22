import json
import re

HTML_PATH = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/c0225464-fea0-4c1a-9d69-eac691622796/shanghai_org_graph_v2.html"
MASTER_PATH = "/home/antigravity/shanghai_org/shanghai_230_top_leaders_master.json"

with open(MASTER_PATH, "r", encoding="utf-8") as f:
    master = json.load(f)

leader_by_id = {r["org_id"]: r for r in master["rows"]}
meta = master["metadata"]
verified_ok = sum(1 for r in master["rows"] if r["status"] == "已核验")
vacant_cnt = sum(1 for r in master["rows"] if r["status"] == "原任已免/待补继任")
pending_cnt = sum(1 for r in master["rows"] if r["status"] == "待核验采集")

with open(HTML_PATH, "r", encoding="utf-8") as f:
    html = f.read()

# 1. Extract and enrich GRAPH_DATA JSON
m = re.search(r"const GRAPH_DATA = (\{.*?\});\n", html, flags=re.DOTALL)
assert m, "GRAPH_DATA not found"
graph = json.loads(m.group(1))

for n in graph["nodes"]:
    info = leader_by_id.get(n["id"])
    if info:
        n["leader_name"] = info["leader_name"]
        n["leader_title"] = info["leader_title"]
        n["leader_status"] = info["status"]
        n["leader_start"] = info["tenure_start_or_as_of"]
        n["leader_source"] = info["source"]
    else:
        n["leader_name"] = ""
        n["leader_title"] = ""
        n["leader_status"] = ""
        n["leader_start"] = ""
        n["leader_source"] = ""

new_graph_line = "const GRAPH_DATA = " + json.dumps(graph, ensure_ascii=False, separators=(",", ":")) + ";\n"
html = html[:m.start()] + new_graph_line + html[m.end():]

# 2. Update header subtitle & search placeholder
html = html.replace(
    '254 个节点（市级124 + 区级106 + 岗位18 + 项目6）· 397 条关系',
    f'254 个节点（230机构 + 18岗位 + 6项目）· {meta["verified_count"]}/230 一把手已核验（含{vacant_cnt}条辞任/免职/涉查变动）'
)
html = html.replace(
    'placeholder="搜索机构/区/岗位/项目..."',
    'placeholder="搜索机构/一把手/区/岗位/项目..."'
)

# 3. Add Leader Status Filter Chips inside filterBar
old_filter_bar = '''  <!-- Filter Chips -->
  <div id="filterBar" class="shrink-0 bg-[var(--background)] border-b border-[var(--border)] px-4 py-1.5 flex items-center gap-1.5 overflow-x-auto">
    <div id="categoryChips" class="flex items-center gap-1.5 shrink-0"></div>
  </div>'''
new_filter_bar = '''  <!-- Filter Chips -->
  <div id="filterBar" class="shrink-0 bg-[var(--background)] border-b border-[var(--border)] px-4 py-1.5 flex flex-wrap items-center justify-between gap-2 overflow-x-auto">
    <div id="categoryChips" class="flex items-center gap-1.5 shrink-0"></div>
    <div id="leaderStatusChips" class="flex items-center gap-1.5 shrink-0 border-l border-[var(--border)] pl-2.5"></div>
  </div>'''
assert old_filter_bar in html, "filterBar block not found"
html = html.replace(old_filter_bar, new_filter_bar)

# 4. Add Leader Info Card into Detail Inspector Panel
old_tags_anchor = '''        <div>
          <div class="text-[var(--muted-foreground)] font-medium mb-1.5">合规风险标签</div>'''
new_leader_card = '''        <div id="dLeaderWrap" class="hidden bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-[var(--muted-foreground)] font-medium">现任一把手 / 核验状态</span>
            <span id="dLeaderStatus" class="px-1.5 py-0.5 rounded text-[11px] font-medium"></span>
          </div>
          <div id="dLeaderName" class="text-sm font-semibold text-[var(--foreground)]"></div>
          <div id="dLeaderTitle" class="text-xs text-[var(--muted-foreground)]"></div>
          <div id="dLeaderMeta" class="text-[11px] text-[var(--muted-foreground)] pt-1 border-t border-[var(--border)]"></div>
        </div>

        <div>
          <div class="text-[var(--muted-foreground)] font-medium mb-1.5">合规风险标签</div>'''
assert old_tags_anchor in html, "tags anchor not found"
html = html.replace(old_tags_anchor, new_leader_card, 1)

# 5. Add Leader column to Table header
old_th = '<th class="px-3 py-2.5 font-medium whitespace-nowrap">规格/量级</th>'
new_th = '''<th class="px-3 py-2.5 font-medium cursor-pointer hover:text-[var(--foreground)] whitespace-nowrap" data-sort="leader_name">一把手 ↕</th>
            <th class="px-3 py-2.5 font-medium cursor-pointer hover:text-[var(--foreground)] whitespace-nowrap" data-sort="leader_status">核验状态 ↕</th>
            <th class="px-3 py-2.5 font-medium whitespace-nowrap">规格/量级</th>'''
assert old_th in html, "th anchor not found"
html = html.replace(old_th, new_th, 1)

# 6. Extend state with leaderFilter
html = html.replace(
    'category: "ALL",\n      search: "",',
    'category: "ALL",\n      leaderFilter: "ALL",\n      search: "",'
)

# 7. Extend matchesFilter to include leaderFilter & leader fields in search
old_match = '''      if (state.category !== "ALL" && n.category !== state.category) return false;
      if (state.search) {
        const q = state.search.toLowerCase();
        const hay = `${n.name} ${n.short_name} ${n.category} ${n.sub_category} ${n.layer} ${n.domain_tags.join(" ")} ${n.oversight_focus}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }'''
new_match = '''      if (state.category !== "ALL" && n.category !== state.category) return false;
      if (state.leaderFilter !== "ALL") {
        if (n.node_type !== "Organization") return false;
        if (n.leader_status !== state.leaderFilter) return false;
      }
      if (state.search) {
        const q = state.search.toLowerCase();
        const hay = `${n.name} ${n.short_name} ${n.category} ${n.sub_category} ${n.layer} ${n.domain_tags.join(" ")} ${n.oversight_focus} ${n.leader_name || ""} ${n.leader_title || ""} ${n.leader_status || ""} ${n.leader_source || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }'''
assert old_match in html, "matchesFilter block not found"
html = html.replace(old_match, new_match, 1)

# 8. Render leaderStatusChips inside renderChips()
old_render_chips_end = '''      catEl.querySelectorAll(".cat-chip").forEach(btn => {
        btn.onclick = () => { state.category = btn.dataset.cat; updateAll(); };
      });
    }'''
new_render_chips_end = f'''      catEl.querySelectorAll(".cat-chip").forEach(btn => {{
        btn.onclick = () => {{ state.category = btn.dataset.cat; updateAll(); }};
      }});
      const lsEl = document.getElementById("leaderStatusChips");
      const lsItems = [
        {{ key: "ALL", label: "人员: 全部" }},
        {{ key: "已核验", label: "已核验 ({verified_ok})" }},
        {{ key: "原任已免/待补继任", label: "变动/免职/辞任 ({vacant_cnt})" }},
        {{ key: "待核验采集", label: "待核验 ({pending_cnt})" }}
      ];
      lsEl.innerHTML = lsItems.map(c => {{
        const active = state.leaderFilter === c.key;
        const extra = (c.key === "原任已免/待补继任" && !active) ? "text-[var(--error)] border-[var(--error)]/40" : "";
        return `<button data-ls="${{c.key}}" class="ls-chip px-2 py-1 rounded-full text-xs border whitespace-nowrap transition ${{active ? 'chip-active' : 'bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] border-[var(--border)]'}} ${{extra}}">${{c.label}}</button>`;
      }}).join("");
      lsEl.querySelectorAll(".ls-chip").forEach(btn => {{
        btn.onclick = () => {{ state.leaderFilter = btn.dataset.ls; updateAll(); }};
      }});
    }}'''
assert old_render_chips_end in html, "renderChips end not found"
html = html.replace(old_render_chips_end, new_render_chips_end, 1)

# 9. Populate dLeaderWrap in selectNode()
old_select_focus = '      document.getElementById("dFocus").textContent = n.oversight_focus;'
new_select_focus = '''      const lw = document.getElementById("dLeaderWrap");
      if (n.node_type === "Organization") {
        lw.classList.remove("hidden");
        const stBadge = document.getElementById("dLeaderStatus");
        stBadge.textContent = n.leader_status || "待核验采集";
        if (n.leader_status === "已核验") {
          stBadge.style.background = cssVar("--success", "#16a34a") + "22";
          stBadge.style.color = cssVar("--success", "#16a34a");
        } else if (n.leader_status === "原任已免/待补继任") {
          stBadge.style.background = cssVar("--error", "#ef4444") + "22";
          stBadge.style.color = cssVar("--error", "#ef4444");
        } else {
          stBadge.style.background = cssVar("--muted", "#94a3b8") + "22";
          stBadge.style.color = cssVar("--muted-foreground", "#64748b");
        }
        document.getElementById("dLeaderName").textContent = n.leader_name || "暂未采集到公开一把手信息";
        document.getElementById("dLeaderTitle").textContent = n.leader_title || "—";
        const metaParts = [];
        if (n.leader_start) metaParts.push("时间：" + n.leader_start);
        if (n.leader_source) metaParts.push("来源：" + n.leader_source);
        document.getElementById("dLeaderMeta").textContent = metaParts.join(" · ") || "请通过官方人事任免/企业信息公示系统核验";
      } else {
        lw.classList.add("hidden");
      }
      document.getElementById("dFocus").textContent = n.oversight_focus;'''
assert old_select_focus in html, "selectNode dFocus not found"
html = html.replace(old_select_focus, new_select_focus, 1)

# 10. Highlight 原任已免/待补继任 nodes on canvas with dashed error ring
old_node_stroke = '''        ctx.lineWidth = isSel ? 2.5 : 1.2;
        ctx.strokeStyle = isSel ? fg : cardBg;
        ctx.stroke();'''
new_node_stroke = '''        ctx.lineWidth = isSel ? 2.5 : 1.2;
        ctx.strokeStyle = isSel ? fg : cardBg;
        ctx.stroke();
        if (n.leader_status === "原任已免/待补继任") {
          ctx.save();
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.r + 3.5, 0, Math.PI * 2);
          ctx.setLineDash([3, 2]);
          ctx.lineWidth = 1.6;
          ctx.strokeStyle = cssVar("--error", "#ef4444");
          ctx.stroke();
          ctx.restore();
        }'''
assert old_node_stroke in html, "node stroke not found"
html = html.replace(old_node_stroke, new_node_stroke, 1)

# 11. Update renderTree hasFilter & show short leader badge
html = html.replace(
    'const hasFilter = state.category !== "ALL" || state.search !== "" || state.preset !== "ALL";',
    'const hasFilter = state.category !== "ALL" || state.leaderFilter !== "ALL" || state.search !== "" || state.preset !== "ALL";'
)
html = html.replace(
    '<span class="hidden sm:inline text-xs text-[var(--muted-foreground)] shrink-0">${n.node_type} · ${n.admin_rank}</span>',
    '<span class="hidden sm:inline text-xs shrink-0 ${n.leader_status === \'原任已免/待补继任\' ? \'text-[var(--error)] font-medium\' : \'text-[var(--muted-foreground)]\'}">${n.leader_name ? n.leader_name + \' · \' : \'\'}${n.leader_status || n.node_type}</span>'
)

# 12. Update renderTable rows & CSV export
old_td = '<td class="px-3 py-2 whitespace-nowrap">${n.admin_rank}</td>'
new_td = '''<td class="px-3 py-2 whitespace-nowrap font-medium">${n.leader_name || '<span class="text-[var(--muted-foreground)]">—</span>'}</td>
          <td class="px-3 py-2 whitespace-nowrap">${n.leader_status ? `<span class="px-1.5 py-0.5 rounded text-[11px] ${n.leader_status === '已核验' ? 'bg-[var(--success)]/15 text-[var(--success)]' : (n.leader_status === '原任已免/待补继任' ? 'bg-[var(--error)]/15 text-[var(--error)]' : 'bg-[var(--card)] text-[var(--muted-foreground)] border border-[var(--border)]')}">${n.leader_status}</span>` : '<span class="text-[var(--muted-foreground)]">—</span>'}</td>
          <td class="px-3 py-2 whitespace-nowrap">${n.admin_rank}</td>'''
assert old_td in html, "td anchor not found"
html = html.replace(old_td, new_td, 1)

old_csv_header = 'const rows = [["id","节点类型","层级","名称","简称","大类","细分类型","上级ID","行政规格","合规标签","关注点"]];'
new_csv_header = 'const rows = [["id","节点类型","层级","名称","简称","大类","细分类型","上级ID","一把手","职务","核验状态","核验时间","公开来源","行政规格","合规标签","关注点"]];'
old_csv_row = 'getFilteredNodes().forEach(n => rows.push([n.id,n.node_type,n.layer,n.name,n.short_name,n.category,n.sub_category,n.parent_id||"",n.admin_rank,n.domain_tags.join(" | "),n.oversight_focus]));'
new_csv_row = 'getFilteredNodes().forEach(n => rows.push([n.id,n.node_type,n.layer,n.name,n.short_name,n.category,n.sub_category,n.parent_id||"",n.leader_name||"",n.leader_title||"",n.leader_status||"",n.leader_start||"",n.leader_source||"",n.admin_rank,n.domain_tags.join(" | "),n.oversight_focus]));'
html = html.replace(old_csv_header, new_csv_header, 1).replace(old_csv_row, new_csv_row, 1)

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Upgraded {HTML_PATH}: {len(html)} bytes, injected {meta['verified_count']}/{meta['total_orgs']} verified leaders ({verified_ok} 已核验, {vacant_cnt} 变动/免职/辞任, {pending_cnt} 待核验).")
