#!/usr/bin/env python3
"""Idempotently sync shanghai_230_top_leaders_master.json into shanghai_org_graph_v2.html."""
import json
import re
from collections import Counter

MASTER_JSON = "/home/antigravity/shanghai_org/shanghai_230_top_leaders_master.json"
HTML_PATH = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/c0225464-fea0-4c1a-9d69-eac691622796/shanghai_org_graph_v2.html"

with open(MASTER_JSON, encoding="utf-8") as f:
    master = json.load(f)

leader_by_id = {r["org_id"]: r for r in master["rows"]}
counts = Counter(r["status"] for r in master["rows"])
n_ok = counts["已核验"]
n_chg = counts["原任已免/待补继任"]
n_pend = counts["待核验采集"]
n_ver = n_ok + n_chg
n_total = len(master["rows"])

with open(HTML_PATH, encoding="utf-8") as f:
    html = f.read()

# 1. Replace embedded GRAPH_DATA JSON object cleanly
m = re.search(r"const GRAPH_DATA = (\{.*?\});\n", html, flags=re.S)
assert m, "Could not locate GRAPH_DATA JSON block"
graph = json.loads(m.group(1))

updated_nodes = 0
for node in graph["nodes"]:
    nid = node["id"]
    if nid in leader_by_id:
        r = leader_by_id[nid]
        node["leader_name"] = r["leader_name"]
        node["leader_title"] = r["leader_title"]
        node["tenure_start_or_as_of"] = r["tenure_start_or_as_of"]
        node["leader_status"] = r["status"]
        node["leader_source"] = r["source"]
        node["official_verify_entry"] = r["official_verify_entry"]
        updated_nodes += 1

new_json = json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
html = html[:m.start(1)] + new_json + html[m.end(1):]

# 2. Update header stats line (idempotent regex)
html, c1 = re.subn(
    r'id="headerStats">[^<]+</p>',
    f'id="headerStats">254 个节点（230机构 + 18岗位 + 6项目）· {n_ver}/{n_total} 一把手已核验（含{n_chg}条辞任/免职/涉查变动）</p>',
    html,
    count=1,
)
assert c1 == 1, "Could not update headerStats"

# 3. Update leader status filter chip counts (idempotent regexes)
html, c2 = re.subn(r'label: "已核验 \(\d+\)"', f'label: "已核验 ({n_ok})"', html, count=1)
html, c3 = re.subn(r'label: "变动/免职/辞任 \(\d+\)"', f'label: "变动/免职/辞任 ({n_chg})"', html, count=1)
html, c4 = re.subn(r'label: "待核验 \(\d+\)"', f'label: "待核验 ({n_pend})"', html, count=1)
assert c2 == c3 == c4 == 1, f"Failed to update filter chip counts: {c2}, {c3}, {c4}"

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Synced {updated_nodes} org nodes into shanghai_org_graph_v2.html")
print(f"Stats: {n_ver}/{n_total} verified ({n_ok} 已核验, {n_chg} 变动/免职/辞任, {n_pend} 待核验采集)")
print(f"HTML size: {len(html.encode('utf-8'))} bytes")
