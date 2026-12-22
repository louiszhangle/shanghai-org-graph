import json
import csv
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

BASE_JSON = DATA_DIR / "archive" / "shanghai_municipal_orgs.json"
OUT_JSON = DATA_DIR / "shanghai_full_graph_v2.json"
OUT_NODES_CSV = DATA_DIR / "shanghai_full_nodes_v2.csv"
OUT_EDGES_CSV = DATA_DIR / "shanghai_full_edges_v2.csv"

with open(BASE_JSON, "r", encoding="utf-8") as f:
    base = json.load(f)

nodes = []
for n in base["nodes"]:
    n["node_type"] = "Organization"
    n["layer"] = "市级"
    nodes.append(n)

cross_edges = list(base["cross_edges"])

# 1. 16 Districts + core departments + urban investment platforms
districts = [
    ("pd", "浦东新区", "副省部级高配", "特殊高配区", "上海浦东发展（集团）有限公司", "浦发集团"),
    ("hp", "黄浦区", "正厅局级", "中心城区", "上海黄浦区属城市建设/更新平台（代表）", "黄浦城建平台"),
    ("xh", "徐汇区", "正厅局级", "中心城区", "上海徐汇城市建设投资（集团）有限公司", "徐汇城投集团"),
    ("cn", "长宁区", "正厅局级", "中心城区", "上海长宁区属城市更新/建设平台（代表）", "长宁城建平台"),
    ("ja", "静安区", "正厅局级", "中心城区", "上海静安区属城市更新/置业平台（代表）", "静安城建平台"),
    ("pt", "普陀区", "正厅局级", "中心城区", "上海普陀区属城市建设/开发平台（代表）", "普陀城建平台"),
    ("hk", "虹口区", "正厅局级", "中心城区", "上海虹口区属北外滩/城市更新平台（代表）", "虹口开发平台"),
    ("yp", "杨浦区", "正厅局级", "中心城区", "上海杨浦区属滨江/城市建设平台（代表）", "杨浦开发平台"),
    ("mh", "闵行区", "正厅局级", "近郊/新城", "上海闵行区属城市建设投资平台（代表）", "闵行城投平台"),
    ("bs", "宝山区", "正厅局级", "近郊/新城", "上海宝山区属城市建设/国投平台（代表）", "宝山城投平台"),
    ("jd", "嘉定区", "正厅局级", "五个新城", "上海嘉定区属城市发展/新城建设平台（代表）", "嘉定城发平台"),
    ("js", "金山区", "正厅局级", "远郊", "上海金山区属城市建设投资平台（代表）", "金山城投平台"),
    ("sj", "松江区", "正厅局级", "五个新城", "上海松江区属城市建设/国投平台（代表）", "松江城投平台"),
    ("qp", "青浦区", "正厅局级", "五个新城", "上海青浦区属新城发展/城建平台（代表）", "青浦发展平台"),
    ("fx", "奉贤区", "正厅局级", "五个新城", "上海奉贤发展（集团）有限公司", "奉发集团"),
    ("cm", "崇明区", "正厅局级", "远郊生态", "上海崇明区属城市建设/生态开发平台（代表）", "崇明城投平台"),
]

# Pudong additional verified SOEs from pudong.gov.cn/jgzn_jgdw/
pudong_extra_soes = [
    ("d_pd_soe_tk", "上海浦东投资控股（集团）有限公司", "投控集团", "浦东资本运营与国资控股核心平台"),
    ("d_pd_soe_ljz", "上海陆家嘴（集团）有限公司", "陆家嘴集团", "金融城综合开发与商办物业运营"),
    ("d_pd_soe_jq", "上海金桥（集团）有限公司", "金桥集团", "开发区城市更新与产业园区开发"),
    ("d_pd_soe_zj", "上海张江（集团）有限公司", "张江集团", "科创园区土地开发与创投基金"),
    ("d_pd_soe_wgq", "上海外高桥集团股份有限公司", "外高桥集团股份", "保税区开发建设与物流贸易"),
    ("d_pd_soe_pk", "上海浦东开发（集团）有限公司", "浦开集团", "区域基础设施与保障房开发"),
]

for code, name, rank, sub_cat, soe_full, soe_short in districts:
    did = f"dist_{code}"
    is_pd = code == "pd"
    dept_rank = "副厅局级" if is_pd else "正县处级"
    nodes.append({
        "id": did,
        "name": f"上海市{name}人民政府",
        "short_name": name,
        "category": "区级行政区",
        "sub_category": sub_cat,
        "parent_id": "szf",
        "admin_rank": rank,
        "domain_tags": ["区级治理", "财政资金", "土地城建"],
        "oversight_focus": f"{name}财政预算、辖区土地开发、旧改/新城建设与基层审批监督",
        "notes": "浦东新区为副省级高配，区属局一般为副厅局级" if is_pd else "正厅局级行政区，区属委办局一般为正县处级",
        "node_type": "Organization",
        "layer": "区级"
    })

    # Core district bureaus (4 high-frequency anti-corruption/funds bureaus per district)
    core_bureaus = [
        ("jjw", f"{name}建设和交通委员会", f"{name}建交委", "zcbm_zjw", ["土地城建", "招投标高频"], "辖区工程招投标监管、施工许可与市政养护"),
        ("gzj", f"{name}规划和自然资源局", f"{name}规资局", "zcbm_gzj", ["土地城建", "审批执法"], "辖区土地收储、规划许可与不动产登记"),
        ("czj", f"{name}财政局", f"{name}财政局", "zcbm_czj", ["财政资金", "招投标高频"], "区级预算拨付、转移支付与政府采购监管"),
        ("gzw", f"{name}国有资产监督管理委员会", f"{name}国资委", "ts_gzw", ["国资运营", "财政资金"], "区属国企/城投平台出资监管与重大事项审批"),
    ]
    if is_pd:
        core_bureaus.extend([
            ("fgw", f"{name}发展和改革委员会", f"{name}发改委", "zcbm_fgw", ["重大项目", "财政资金"], "新区重大项目立项与专项资金审批"),
            ("scjg", f"{name}市场监督管理局", f"{name}市场监管局", "zcbm_scjg", ["审批执法"], "企业登记与综合执法"),
            ("wjw", f"{name}卫生健康委员会", f"{name}卫健委", "zcbm_wjw", ["医药采购", "财政资金"], "区属公立医院基建与医药采购"),
            ("jw", f"{name}纪委监委", f"{name}纪委监委", "sjw", ["纪检监督", "干部监督"], "区级党纪政务监督与审查调查"),
        ])

    for bcode, bfull, bshort, mun_parent, tags, focus in core_bureaus:
        bid = f"d_{code}_{bcode}"
        nodes.append({
            "id": bid,
            "name": f"上海市{bfull}",
            "short_name": bshort,
            "category": "区属核心部门",
            "sub_category": f"{name}职能部门",
            "parent_id": did,
            "admin_rank": dept_rank,
            "domain_tags": tags,
            "oversight_focus": focus,
            "notes": f"条线受上级市级部门业务指导（{mun_parent}）",
            "node_type": "Organization",
            "layer": "区级"
        })
        # Vertical line-ministry guidance link
        rel_name = "纪检垂直领导" if bcode == "jw" else "条线业务指导"
        cross_edges.append({"source": mun_parent, "target": bid, "relation": rel_name, "type": "vertical"})

    # District SOE / Urban Investment Platform
    soe_id = f"d_{code}_soe"
    nodes.append({
        "id": soe_id,
        "name": soe_full,
        "short_name": soe_short,
        "category": "区属城投平台",
        "sub_category": f"{name}城投/开发平台",
        "parent_id": f"d_{code}_gzw",
        "admin_rank": "区管国企",
        "domain_tags": ["国资运营", "土地城建", "招投标高频"],
        "oversight_focus": "区属基建工程代建发包、土地一级开发、发债融资与工程分包转包",
        "notes": "具体名称按公开信息录入；未直接核实全称的区已标注为代表性平台节点，便于后续补充工商统一社会信用代码",
        "node_type": "Organization",
        "layer": "区级"
    })
    cross_edges.append({"source": f"d_{code}_jjw", "target": soe_id, "relation": "工程监管", "type": "regulatory"})

    if is_pd:
        for sid, sfull, sshort, sfocus in pudong_extra_soes:
            nodes.append({
                "id": sid,
                "name": sfull,
                "short_name": sshort,
                "category": "区属城投平台",
                "sub_category": "浦东新区核心开发集团",
                "parent_id": "d_pd_gzw",
                "admin_rank": "区管重点国企",
                "domain_tags": ["国资运营", "土地城建", "招投标高频"],
                "oversight_focus": sfocus,
                "notes": "来源：浦东新区门户网站监管单位一览表",
                "node_type": "Organization",
                "layer": "区级"
            })

# 2. Positions (岗位/分管权限节点) for 4 core high-frequency units
positions = [
    # 市住建委
    ("pos_zjw_01", "市住建委主任（主要负责人）", "住建委主任", "zcbm_zjw", "正厅局级", ["土地城建", "重大项目"], "全市住建重大决策、“三重一大”事项终审", "警惕违规干预工程招投标与资质审批"),
    ("pos_zjw_02", "分管城建/招投标副主任", "住建分管副职", "zcbm_zjw", "副厅局级", ["招投标高频", "土地城建"], "分管工程建设市场、招投标监管与施工许可", "评标干预、围标串标纵容与资格审查偏差"),
    ("pos_zjw_03", "建筑市场监管处处长", "建管处处长", "zcbm_zjw", "正县处级", ["审批执法", "招投标高频"], "企业资质许可、执业人员监管与转包挂靠处罚", "资质挂靠放水、选择性执法风险"),
    ("pos_zjw_04", "招投标管理部门负责人", "招投标监管岗", "zcbm_zjw", "正县处级", ["招投标高频"], "招标备案、评标专家库管理与异议处理", "泄露标底/专家名单、定向设置门槛"),
    ("pos_zjw_05", "重大工程建设协调处负责人", "重大工程处长", "zcbm_zjw", "正县处级", ["重大项目", "土地城建"], "市重大工程计划统筹与推进协调", "工程变更签证与工期资金协调权"),
    # 市规资局
    ("pos_gzj_01", "市规资局局长（主要负责人）", "规资局局长", "zcbm_gzj", "正厅局级", ["土地城建", "审批执法"], "全市国土空间规划与土地出让重大事项审批", "规划调整、容积率变更与协议出让风险"),
    ("pos_gzj_02", "分管规划/土地出让副局长", "规资分管副职", "zcbm_gzj", "副厅局级", ["土地城建", "审批执法"], "分管控制性详规调整、供地计划审批", "控规微调、用地性质变更寻租"),
    ("pos_gzj_03", "土地利用管理处处长", "土地利用处长", "zcbm_gzj", "正县处级", ["土地城建"], "土地储备、招拍挂条件拟定与出让合同审核", "出让底价泄露、定制拿地条件"),
    ("pos_gzj_04", "详细规划与风貌管理处处长", "详规处处长", "zcbm_gzj", "正县处级", ["土地城建", "审批执法"], "控规调整审核、规划条件核发", "容积率指标与建筑退界调整"),
    # 市财政局
    ("pos_czj_01", "市财政局局长（主要负责人）", "财政局局长", "zcbm_czj", "正厅局级", ["财政资金"], "全市财政预算编制、大额专项资金与转移支付统筹", "财政资金分配倾斜与国库调度监督"),
    ("pos_czj_02", "分管预算与政府采购副局长", "财政分管副职", "zcbm_czj", "副厅局级", ["财政资金", "招投标高频"], "分管部门预算审核、专项债额度与政采监管", "专项债资金挪用与采购方式变更审批"),
    ("pos_czj_03", "预算处处长", "预算处处长", "zcbm_czj", "正县处级", ["财政资金"], "项目预算核定、追加预算审批", "突击花钱、虚报项目套取预算"),
    ("pos_czj_04", "政府采购管理处处长", "政采处处长", "zcbm_czj", "正县处级", ["招投标高频", "财政资金"], "政采政策制定、单一来源采购审批与投诉处理", "违规批准单一来源/非招标采购"),
    # 市城投集团
    ("pos_ct_01", "市城投集团党委书记/董事长", "城投董事长", "soe_cit_ct", "市管国企正职", ["国资运营", "重大项目"], "重大投融资决策、“三重一大”与高管人事", "集团关联交易、海外并购与隐蔽利益输送"),
    ("pos_ct_02", "分管工程建设副总裁", "城投建设副总", "soe_cit_ct", "市管国企副职", ["土地城建", "招投标高频"], "分管路桥水务重大基建工程发包与结算", "工程分包指定队伍与变更签单"),
    ("pos_ct_03", "招投标与采购管理部总经理", "城投采购部长", "soe_cit_ct", "国企中层正职", ["招投标高频"], "集团集中采购、招标代理选取与合同评审", "围标串标、拆分标段规避公开招标"),
    ("pos_ct_04", "工程建设管理部总经理", "城投工程部长", "soe_cit_ct", "国企中层正职", ["土地城建", "重大项目"], "现场施工管理、签证变更与竣工验收", "虚增工程量、低标高结与偷工减料"),
    ("pos_ct_05", "财务资金部总经理", "城投财务部长", "soe_cit_ct", "国企中层正职", ["财政资金", "国资运营"], "工程进度款支付审批、发债融资与资金池管理", "超进度付款、关联方资金拆借"),
]

for pid, pfull, pshort, org_id, rank, tags, scope, focus in positions:
    nodes.append({
        "id": pid,
        "name": pfull,
        "short_name": pshort,
        "category": "关键岗位",
        "sub_category": f"职权与审批节点",
        "parent_id": org_id,
        "admin_rank": rank,
        "domain_tags": tags,
        "oversight_focus": f"【权限】{scope} ｜ 【风险点】{focus}",
        "notes": "抽象岗位模型（不含具体个人姓名），用于后续挂载 Tenure（任职时间轴）与审批链穿透",
        "node_type": "Position",
        "layer": "岗位审批层"
    })

# 3. Projects (招投标项目模拟示例节点 — 用于演示完整审批链)
projects = [
    ("proj_01", "[模拟] 某跨江越江隧道新建工程（总包标段）", "越江隧道工程[模拟]", "soe_cit_ct", "约 32 亿元", ["土地城建", "重大项目", "招投标高频"], "典型超大型市政工程：立项→规划→招标→代建→拨付→审计全链条演示"),
    ("proj_02", "[模拟] 某大型污水处理厂提标改造工程", "污水厂改造[模拟]", "soe_cit_ct", "约 8.5 亿元", ["土地城建", "招投标高频"], "水务环保工程：重点监测设备采购参数排他性与工程变更"),
    ("proj_03", "[模拟] 某片区城市更新保障房代建项目", "城市更新保障房[模拟]", "soe_cit_dc", "约 18 亿元", ["土地城建", "财政资金", "招投标高频"], "涉及规划容积率核定、土储出让与代建发包"),
    ("proj_04", "[模拟] 某市政路网智慧交通信息化采购", "智慧交通采购[模拟]", "zcbm_jtw", "约 1.2 亿元", ["数字与数据", "招投标高频", "财政资金"], "政务信息化采购：重点监测单一来源与软件分包"),
    ("proj_05", "[模拟] 某区滨江生态廊道综合整治工程", "区滨江整治[模拟]", "d_xh_soe", "约 4.6 亿元", ["土地城建", "区级治理", "招投标高频"], "市区联动工程：用于演示区级审批与市级条线监管交叉"),
    ("proj_06", "[模拟] 某新城土地储备整理及配套管网工程", "新城管网工程[模拟]", "d_fx_soe", "约 6.8 亿元", ["土地城建", "区级治理", "招投标高频"], "五个新城代表性工程：涉及专项债预算与土地出让"),
]

for prid, prfull, prshort, owner_org, amount, tags, desc in projects:
    nodes.append({
        "id": prid,
        "name": prfull,
        "short_name": prshort,
        "category": "招投标项目(示例)",
        "sub_category": f"模拟项目 · {amount}",
        "parent_id": owner_org,
        "admin_rank": "脱敏示例项目",
        "domain_tags": tags,
        "oversight_focus": desc,
        "notes": "合成/脱敏演示节点，用于串联“机构→岗位→项目→监督”完整合规分析链路",
        "node_type": "Project",
        "layer": "项目执行层"
    })

# Cross-edges representing full approval / bidding / supervision chains
approval_edges = [
    # Project 1: Tunnel
    {"source": "zcbm_fgw", "target": "proj_01", "relation": "立项审批", "type": "approval"},
    {"source": "pos_gzj_03", "target": "proj_01", "relation": "用地预审/规划许可", "type": "approval"},
    {"source": "pos_zjw_04", "target": "proj_01", "relation": "招投标监管备案", "type": "approval"},
    {"source": "pos_czj_03", "target": "proj_01", "relation": "财政预算/专项债下达", "type": "approval"},
    {"source": "pos_ct_03", "target": "proj_01", "relation": "招标发包/合同评审", "type": "approval"},
    {"source": "pos_ct_05", "target": "proj_01", "relation": "进度款拨付", "type": "approval"},
    {"source": "zcbm_sjj", "target": "proj_01", "relation": "竣工决算审计", "type": "audit"},
    # Project 2: Wastewater plant
    {"source": "pos_zjw_04", "target": "proj_02", "relation": "招投标备案", "type": "approval"},
    {"source": "pos_ct_04", "target": "proj_02", "relation": "工程变更签证", "type": "approval"},
    {"source": "zcbm_sthj", "target": "proj_02", "relation": "环评审批", "type": "approval"},
    # Project 3: Urban renewal
    {"source": "pos_gzj_04", "target": "proj_03", "relation": "控规与容积率审核", "type": "approval"},
    {"source": "pos_zjw_02", "target": "proj_03", "relation": "施工许可/监管", "type": "approval"},
    {"source": "pos_czj_03", "target": "proj_03", "relation": "保障房补贴资金", "type": "approval"},
    # Project 4: Smart traffic IT procurement
    {"source": "pos_czj_04", "target": "proj_04", "relation": "政府采购方式审批", "type": "approval"},
    {"source": "zcbm_sjj2", "target": "proj_04", "relation": "信息化项目审查", "type": "approval"},
    {"source": "soe_ind_yd", "target": "proj_04", "relation": "潜在总包/承建示例", "type": "regulatory"},
    # Project 5: District riverfront (Xuhui)
    {"source": "d_xh_gzj", "target": "proj_05", "relation": "区级规划许可", "type": "approval"},
    {"source": "d_xh_jjw", "target": "proj_05", "relation": "区级招投标监管", "type": "approval"},
    {"source": "d_xh_czj", "target": "proj_05", "relation": "区级预算拨付", "type": "approval"},
    {"source": "pos_zjw_05", "target": "proj_05", "relation": "市级统筹指导", "type": "vertical"},
    # Project 6: New town land & pipes (Fengxian)
    {"source": "d_fx_gzj", "target": "proj_06", "relation": "土储规划许可", "type": "approval"},
    {"source": "d_fx_czj", "target": "proj_06", "relation": "专项债资金安排", "type": "approval"},
    {"source": "d_fx_jjw", "target": "proj_06", "relation": "管网工程监管", "type": "approval"},
    # Anti-corruption supervision on key positions
    {"source": "sjw", "target": "pos_zjw_02", "relation": "廉政风险重点监督", "type": "supervision"},
    {"source": "sjw", "target": "pos_gzj_03", "relation": "廉政风险重点监督", "type": "supervision"},
    {"source": "sjw", "target": "pos_czj_04", "relation": "廉政风险重点监督", "type": "supervision"},
    {"source": "sjw", "target": "pos_ct_01", "relation": "国企一把手监督", "type": "supervision"},
    {"source": "zcbm_sjj", "target": "pos_ct_05", "relation": "资金池审计抽查", "type": "audit"},
]

cross_edges.extend(approval_edges)

# Validate uniqueness & edge references
ids = [n["id"] for n in nodes]
assert len(ids) == len(set(ids)), f"Duplicate IDs: {[k for k, v in Counter(ids).items() if v > 1]}"
id_set = set(ids)
id_to_name = {n["id"]: n["short_name"] for n in nodes}

for n in nodes:
    if n["parent_id"] is not None:
        assert n["parent_id"] in id_set, f"Missing parent {n['parent_id']} for {n['id']}"

for e in cross_edges:
    assert e["source"] in id_set, f"Missing source {e['source']}"
    assert e["target"] in id_set, f"Missing target {e['target']}"

out_obj = {
    "metadata": {
        "title": "上海市市区两级组织架构、关键岗位与审批链关系图谱 (v2)",
        "version": "2026-12-v2",
        "sources": base["metadata"]["sources"] + [
            "浦东新区门户网站 (pudong.gov.cn) - 监管单位一览表",
            "各区公开政务结构",
            "脱敏模拟项目示例（用于验证审批链与合规监督模型）"
        ],
        "note": "含市级124节点 + 16个行政区/核心部门/区属城投平台 + 18个关键岗位节点 + 6个脱敏模拟招投标项目节点"
    },
    "nodes": nodes,
    "cross_edges": cross_edges
}

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(out_obj, f, ensure_ascii=False, indent=2)

# Export Nodes CSV
with open(OUT_NODES_CSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "节点类型", "层级", "名称", "简称", "大类", "细分类型", "上级ID", "上级简称", "行政规格/量级", "合规风险标签", "监督关注点", "备注"])
    for n in nodes:
        w.writerow([
            n["id"], n["node_type"], n["layer"], n["name"], n["short_name"],
            n["category"], n["sub_category"], n["parent_id"] or "",
            id_to_name.get(n["parent_id"], ""), n["admin_rank"],
            " | ".join(n["domain_tags"]), n["oversight_focus"], n["notes"]
        ])

# Export Edges CSV
edges_rows = []
for n in nodes:
    if n["parent_id"]:
        if n["node_type"] == "Position":
            rel = "内设岗位"
        elif n["node_type"] == "Project":
            rel = "建设/发包主体"
        elif n["category"] in ("市属国企", "区属城投平台"):
            rel = "国资监管/出资"
        elif n["category"] == "部门管理机构":
            rel = "部门管理"
        else:
            rel = "隶属/下设"
        edges_rows.append([n["parent_id"], id_to_name[n["parent_id"]], n["id"], n["short_name"], rel, "hierarchy"])

for e in cross_edges:
    edges_rows.append([e["source"], id_to_name[e["source"]], e["target"], id_to_name[e["target"]], e["relation"], e["type"]])

with open(OUT_EDGES_CSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["source_id", "起点名称", "target_id", "终点名称", "关系名称", "关系类型"])
    w.writerows(edges_rows)

print(f"Total nodes: {len(nodes)}")
print(f"Total edges: {len(edges_rows)} (hierarchy={len(edges_rows)-len(cross_edges)}, cross={len(cross_edges)})")
print("By layer:", dict(Counter(n["layer"] for n in nodes)))
print("By node_type:", dict(Counter(n["node_type"] for n in nodes)))
print("By category:", dict(Counter(n["category"] for n in nodes)))
print("Cross edge types:", dict(Counter(e["type"] for e in cross_edges)))
