# 项目交接文档（HANDOFF.md）

> **更新时间**：2026-12-23  
> **仓库目录**：`shanghai-org-graph/`（脚本均已改为基于 `__file__` 的相对路径）  
> **交互产出目录**：`docs/`

---

## 1. 项目目标与当前进展

### 项目目标
围绕**上海市公开组织架构、关键岗位审批链、公开任免与任期变动**，构建一套**合规、可溯源、可交互**的反腐/治理查询底表与关系图谱分析基础，为后续 AI 辅助合规分析（如高风险招投标/土地审批岗位轮换、关键项目与中标企业穿透、任期变动关联分析）提供结构化数据底座。

### 当前进展总览
- **仓库结构标准化**：已将根目录散落文件分层整理为 `data/`、`data/archive/`、`scripts/`、`scripts/archive/`、`docs/`，补齐 `.gitignore`、`README.md` 和 `docs/index.html`，并将全部 5 个 Python 脚本中的硬编码路径改为可移植的 `pathlib.Path` 相对路径。
- **组织架构图谱 v2**：已建成覆盖市级 + 全 16 区 + 区属核心部门/城投平台 + 关键岗位（`Position`）+ 模拟招投标项目（`Project`）的扩展图谱，共 **254 个节点**（230 `Organization` + 18 `Position` + 6 模拟 `Project`），**397 条关系边**（见 `data/shanghai_full_edges_v2.csv`）。
- **230 机构一把手信息总表（Master Registry）**：已完成 **200 / 230（87.0%）** 公开核验：
  - `已核验`：**189 个**
  - `原任已免/待补继任`：**11 个**（含免职、转任、辞任、被查/双开等变动状态，图谱中以红色虚线环标识）
  - `待核验采集`：**30 个**（公开检索暂未获近期权威披露，附官方核验入口，严格保留空值）
- **历史任期时间轴**：已梳理 13 个核心部门与市城投集团共 **39 条** 已核验任职起止记录，并可视化为交互式 2023–2026 甘特时间轴。
- **交互图谱 v2**：已将 200/230 一把手数据全量同步进 `docs/shanghai_org_graph_v2.html`，支持领导姓名/职务/来源检索、核验状态筛选、变动节点红环高亮、详情卡片、列表视图与 CSV 导出。

### 当前分类核验覆盖率（230 个机构节点）
| 大类 | 已核验（含变动） | 总数 | 覆盖率 |
| --- | :---: | :---: | :---: |
| 市级顶层 | 6 | 6 | **100.0%** |
| 司法机关 | 2 | 2 | **100.0%** |
| 市政府办公厅 | 1 | 1 | **100.0%** |
| 组成部门 | 25 | 25 | **100.0%** |
| 直属特设机构 | 1 | 1 | **100.0%** |
| 直属机构 | 11 | 11 | **100.0%** |
| 部门管理机构 | 6 | 6 | **100.0%** |
| 重点功能区管委会 | 4 | 4 | **100.0%** |
| 区级行政区 | 16 | 16 | **100.0%** |
| 市属国企 | 44 | 45 | 97.8% |
| 区属城投平台 | 21 | 22 | 95.5% |
| 市委系统 | 17 | 23 | 73.9% |
| 区属核心部门 | 46 | 68 | 67.6% |
| **合计** | **200** | **230** | **87.0%** |

---

## 2. 已完成 / 待完成的任务清单

### 已完成
- [x] **市级机构目录梳理（v1）**：完成 124 个市级节点与 155 条关系的 JSON/CSV（归档于 `data/archive/`）及交互图谱 `docs/shanghai_org_graph.html`。
- [x] **图谱扩展（v2）**：下沉全 16 区核心部门与城投平台，向上挂接 18 个 `Position` 与 6 个模拟 `Project` 审批链节点，生成 254 节点图谱底表（`data/`）。
- [x] **核心部门任期时间轴**：整理 39 条任职起止记录（2023–2026），生成 `docs/shanghai_tenure_timeline.html`。
- [x] **230 机构一把手总表核验至 200/230（87.0%）**：
  - 全 25 个组成部门、11 个直属机构、6 个部门管理机构、4 个重点功能区管委会、16 个区党政一把手、6 个市级顶层、2 个司法机关、市政府办公厅均已 **100%** 核验。
  - 市国资委监管国企核验 **44/45**，区属城投平台核验 **21/22**。
- [x] **交互图谱 v2 升级与数据同步**：新增领导人检索、状态筛选（`全部` / `已核验` / `变动/免职/辞任` / `待核验`）、变动红环高亮、详情卡片及扩展 CSV 导出。
- [x] **幂等同步脚本沉淀**：新增 `scripts/sync_leaders_to_graph_v2.py`，后续更新总表后可一键刷新图谱并校验。
- [x] **仓库整理、路径去硬编码与文档补齐**：
  - 使用 `git mv` 完成 `data/`、`data/archive/`、`scripts/`、`scripts/archive/` 分层整理，保留完整 Git 历史；
  - 全部 5 个 Python 脚本已改为基于 `pathlib.Path(__file__)` 的相对路径，并端到端重跑验证通过（254 节点、397 边、200/230 已核验、39 条任期记录）；
  - 新增 `README.md`、`.gitignore`、`docs/index.html`（GitHub Pages 导航入口）。

- [x] **统一数据存储层（SQLite）与多跳查询 CLI**：
  - 新增 `scripts/build_sqlite_db.py`，原子生成 `data/shanghai_org_graph.db`（6 张基础表 + 12 个索引 + 5 个分析视图，含 `PRAGMA foreign_key_check` 校验）；
  - 新增只读查询工具 `scripts/query_graph.py`，支持 `summary` / `vacant` / `search` / `chain` / `neighbors --hops N` / `person` / `sql`（支持 `--json` 输出）。
- [x] **Phase 2 Schema 升级与全量人员履历落库**：
  - 定稿 `docs/SCHEMA_PHASE2.md`、`schemas/phase2_migration.sql`、`schemas/person_career_record.schema.json`、`schemas/sample_person_career.json`；
  - 新增 `scripts/migrate_phase2_persons.py`，由既有 230 总表与 39 条任期记录自动迁移生成 `data/shanghai_persons_career.json/.csv`（**237 位规范化人员、8 条别名、246 条履历记录**，精准完成刘平/王珏同名消歧与 9 位跨岗/跨部门人员轨迹合并）；
  - 集成至 `scripts/build_sqlite_db.py`（全库现含 11 表 + 8 视图，`v_cotenure_pairs` 已识别 **21 对**共事重叠关系，`v_revolving_door_candidates` 已识别 **4 条**政企/市区交流轨迹），并在 `scripts/query_graph.py` 新增 `cotenure` 与 `revolving` 子命令。

- [x] **扩展任期时间轴至 Phase 2 全量履历看板**：
  - 新增幂等生成脚本 `scripts/sync_phase2_to_timeline.py`，将 `data/shanghai_org_graph.db` 中的 **237 位规范化人员、247 条履历（含 118 条明确起止/变动）、10 条跨岗/政企流转轨迹与 21 对共事重叠网络**同步进 `docs/shanghai_tenure_timeline.html`（4 视图 Tab + 板块/状态筛选 + 独立 `:root` 主题变量 + CSV 导出），并同步更新 `docs/index.html`。
- [x] **Phase 3 / 3.1 真实公开招投标、工商穿透与合规风控规则引擎（含杨浦区 2023–2026 份额突变实测）**：
  - 新增 `schemas/phase3_migration.sql`（4 张新表 `companies` / `company_links` / `procurements` / `procurement_bidders` + 2 个穿透视图 `v_procurement_winner_penetration` / `v_same_parent_bid_clusters`），全库升级至 **15 表 + 10 视图**（684.0 KB）；
  - 新增 `scripts/build_phase3_procurements.py`，围绕 **杨浦区基建与修缮（`dist_yp` / `d_yp_soe` / `d_yp_gzw`，2023–2026，11 笔）+ 上海城投集团（`soe_cit_ct`，2023–2026，7 笔）+ 普陀区基建（`dist_pt` / `d_pt_soe`，2026）** 接入 **19 笔真实公开中标/候选公示（总金额 58.31 亿元、27 家企业、11 条母子公司股权穿透链路、23 条投标候选记录）**，同步补齐杭迎伟（上海建工→上海城投）、周海鹰（静安→杨浦区长→杨浦区委书记）与薛侃已核验履历（全库履历增至 250 条、跨岗轨迹 12 条）；
  - 新增 `scripts/run_risk_rules.py`（R1–R7 确定性规则），生成 `data/compliance_risk_signals.json` 与 `docs/COMPLIANCE_RISK_REPORT.md`，实测命中 **R1 调任跟随 6 条**、**R2 陪标/同母公司关联集群 2 条**、**R6 调任前后中标份额突变率（杨浦区全口径 + 同质修缮子口径 + 城投集团 3 组切口）** 及 **R7 同国资委内部关联中标 1 笔（卫百辛集团→同济建设 13.83 亿元）与 6 家招标代理集中度**。

### 待完成（按优先级建议）
- [ ] **将 Phase 3.1 风控线索与份额突变看板接入交互式 HTML**：在 `docs/` 中新增合规风控实测面板或将 `compliance_risk_signals.json` 集成进 `docs/index.html` 与主图谱。
- [ ] **补齐上海城投 2023–2025 历史大型基建标段**：进一步增强上海城投调任前基线稳健度（当前调任前仅收录 1 笔水表集采）。
- [ ] **剩余 30 个长尾节点补采（可选）**：
  - **市委系统（6 个）**：`sw_yjs`（市委研究室）、`sw_gab`（市委国安办）、`sw_xsb`（市委巡视办）、`sw_jggw`（市级机关工委）、`sw_jqgw`（市郊区工委）、`sw_jyj`（市委机要局）
  - **市属国企（1 个）**：`soe_ind_shls`（上海新集体经济合作联社）
  - **区属城投平台（1 个）**：`d_pd_soe_tk`（上海浦东投资控股（集团）有限公司）
  - **区属核心部门（22 个）**：浦东卫健委、黄浦规资、徐汇（财政/国资）、静安规资、虹口国资、闵行（建管/国资）、宝山国资、嘉定（建管/财政/国资）、金山（建管/规资/财政/国资）、松江（建管/国资）、青浦（建管/国资）、奉贤国资、崇明国资
  - *说明*：建议通过各区门户「政府公报 / 人事任免 PDF」定向补采；内部机要/办事机构若无公开披露，保持 `待核验采集`。

---

## 3. 关键文件路径与架构约定

### 数据与构建脚本
| 文件路径 | 说明 |
| --- | --- |
| `scripts/build_230_leaders_master.py` | **一把手总表唯一真源脚本**（维护 `verified` 字典，生成 master JSON/CSV） |
| `data/shanghai_230_top_leaders_master.json` | 230 机构一把手总表（含 `metadata` 与 `rows` 两个顶层键） |
| `data/shanghai_230_top_leaders_master.csv` | UTF-8-BOM 编码总表，便于 Excel 直接打开 |
| `scripts/sync_leaders_to_graph_v2.py` | **幂等同步脚本**：将 master JSON 的领导字段与计数刷新进 `docs/shanghai_org_graph_v2.html` |
| `scripts/build_phase3_procurements.py` | **Phase 3 真实采购构建脚本**：生成 `data/shanghai_phase3_procurements.json/.csv`（6 笔真实公开标段、12 家企业、7 条股权穿透） |
| `scripts/run_risk_rules.py` | **合规风控规则引擎**：执行 R1–R5 确定性规则，生成 `data/compliance_risk_signals.json` 与 `docs/COMPLIANCE_RISK_REPORT.md` |
| `scripts/build_sqlite_db.py` | **统一存储层构建脚本**：原子生成 `data/shanghai_org_graph.db`（Phase 1+2+3 共 15 表 + 10 视图） |
| `scripts/query_graph.py` | **只读查询 CLI**：支持多跳遍历、审批链穿透、人员追踪、共事网络与政企流转 |
| `data/shanghai_org_graph.db` | 统一 SQLite 数据库（约 668 KB，整合图谱/一把手/任期/履历/真实采购与工商穿透） |
| `scripts/archive/upgrade_graph_v2_with_leaders.py` | 一次性 UI 升级脚本（已在 v2 HTML 上执行完毕，**勿重复直接运行**） |
| `scripts/build_extended_graph.py` | 构建 v2 扩展图谱（254 节点、397 边） |
| `data/shanghai_full_graph_v2.json` | v2 图谱数据（顶层键：`metadata`, `nodes`, `cross_edges`） |
| `data/shanghai_full_nodes_v2.csv` | v2 全量节点表 |
| `data/shanghai_full_edges_v2.csv` | v2 全量关系边表 |
| `scripts/build_tenure_data.py` | 构建 39 条历史任期记录 |
| `data/shanghai_tenure_records.json` / `.csv` | 任期记录数据（顶层键：`metadata`, `records`） |
| `data/archive/shanghai_municipal_orgs.json` / `.csv` | v1 市级机构底表（历史归档） |
| `data/archive/shanghai_municipal_edges.csv` | v1 市级关系边表（历史归档） |

### 交互式 HTML 产物（`docs/`）
- `docs/index.html` — 导航入口页（适用于 GitHub Pages）
- `docs/shanghai_org_graph_v2.html` — **主交付图谱**（254 节点，已灌入 200/230 一把手数据）
- `docs/shanghai_tenure_timeline.html` — 2023–2026 核心部门任期甘特时间轴
- `docs/shanghai_org_graph.html` — v1 市级机构关系图谱（历史归档）

### 标准更新工作流
在仓库根目录每次向 `scripts/build_230_leaders_master.py` 的 `verified` 字典新增/修订条目后，依次执行：
```bash
python3 scripts/build_230_leaders_master.py
python3 scripts/migrate_phase2_persons.py
python3 scripts/build_phase3_procurements.py
python3 scripts/sync_leaders_to_graph_v2.py
python3 scripts/build_sqlite_db.py
python3 scripts/sync_phase2_to_timeline.py
python3 scripts/run_risk_rules.py
```
若本地已安装 Node.js，可抽取 `docs/shanghai_org_graph_v2.html` 最后一个 `<script>` 标签运行 `node --check` 验证语法无误。

### 状态字段与架构约定
- `scripts/build_230_leaders_master.py` 中 `verified` 字典的值为 4 元组：`(leader_name, leader_title, tenure_start_or_as_of, source)`。
- **状态自动判定逻辑**：
  - 若 `leader_name` 包含 `"空缺"` → 自动标记为 `原任已免/待补继任`（图谱渲染红色虚线环）；
  - 否则 → `已核验`；
  - 未出现在 `verified` 字典中的 `org_id` → `待核验采集`。

---

## 4. 已知问题或需要注意的约束

1. **严格零编造原则（红线约束）**：
   - 所有姓名、职务、任职/变动时间必须有可追溯的公开工具检索来源（官网、政府公报、人大任免、权威媒体、上市公司公告等）。
   - 核验时注意核对**机构全称与地域归属**，防止同名或异地机构误配（例如：`sw_tb` 是**市委台办**而非统战部；`soe_ind_shls` 是**上海新集体经济合作联社**而非东浩兰生）。
2. **`scripts/archive/upgrade_graph_v2_with_leaders.py` 非幂等**：
   - 该脚本包含针对升级前 DOM 结构的 `assert` 检查，**不要**在已经升级过的 `docs/shanghai_org_graph_v2.html` 上重复执行；后续数据刷新统一使用幂等的 `scripts/sync_leaders_to_graph_v2.py`。
3. **JSON 顶层结构差异**：
   - `data/shanghai_230_top_leaders_master.json` 的列表键为 `rows`；
   - `data/shanghai_tenure_records.json` 的列表键为 `records`；
   - `data/shanghai_full_graph_v2.json` 的关系边键为 `cross_edges`（而非 `edges` 或 `links`）。
4. **区属部门命名差异与检索技巧**：
   - 上海市多个区的建设主管部门全称为 **`建设和管理委员会`（建管委）**，而非 `建设和交通委员会`（建交委）。
   - 检索时使用短关键词（如 `XX区 财政局 局长 2026`）配合 `领导分工` / `政府公报` 命中率远高于长 `OR` 表达式或过严的 `site:` 限制。
5. **时间基线与演示数据说明**：
   - 少量区属部门记录基于 2023–2024 年官方任命或领导分工页（已在 `tenure_start_or_as_of` 中明确标注 `待核验续任`），若后续发现调整需及时覆盖。
   - 图谱中的 6 个 `Project` 节点仅作审批链模型演示，不代表真实涉案项目。
6. **合规与边界说明**：
   - 系统定位严格限定为**基于公开政务与企业信息的合规治理分析辅助工具**，不涉及未公开个人隐私采集、非公开资金流水获取或对未定性人员的违法结论推断。
