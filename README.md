# 上海市组织架构、关键岗位与公开任免关系图谱（shanghai-org-graph）

围绕**上海市公开组织架构、关键岗位审批链、公开任免与任期变动**构建的合规、可溯源、可交互数据底座与关系图谱。适用于公开政务与企业信息梳理、审批链模型演示及合规治理辅助分析。

> **合规边界说明**：本项目严格限定于公开政务、人大任免、权威媒体及上市公司公告等可溯源信息整理；图谱中的 6 个 `Project` 节点为流程演示用脱敏模拟数据，不代表真实涉案项目；未获权威公开披露的机构一把手严格留空并标记为 `待核验采集`。

## 核心数据规模（截至 2026-12-23）

| 数据集 | 规模 | 说明 |
| --- | --- | --- |
| 扩展组织架构图谱（v2） | **254 个节点 / 397 条关系边** | 230 `Organization`（市级 124 + 区级 106）+ 18 `Position` + 6 模拟 `Project`；含层级边 253 条、跨部门/业务/监管/审批边 144 条 |
| 230 机构一把手总表 | **200 / 230（87.0%）已核验** | `已核验` 189 个、`原任已免/待补继任` 11 个、`待核验采集` 30 个（均附官方核验入口） |
| Phase 2 人员主档与履历 | **237 人 / 250 条履历** | 含 12 条跨岗/政企流转轨迹（含周海鹰/薛侃/杭迎伟等）、21 对共事重叠关系，已全量同步进交互式甘特时间轴 |
| Phase 3.1 真实采购与工商穿透 | **19 笔真实标段 / 27 家企业 / 11 条股权穿透** | 覆盖杨浦区（11 笔，2023–2026）+ 上海城投（7 笔，2023–2026）+ 普陀区（2026），总金额 58.31 亿元，已运行 R1–R7 风控规则与份额突变率实测 |

## 分类核验覆盖率（230 个机构节点）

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

## 目录结构

```text
shanghai-org-graph/
├── README.md                                  # 项目说明与使用指南
├── HANDOFF.md                                 # 交接文档与后续待办清单
├── .gitignore
├── data/                                      # 当前正式数据（JSON / UTF-8-BOM CSV）
│   ├── shanghai_full_graph_v2.json            # v2 扩展图谱（顶层键：metadata, nodes, cross_edges）
│   ├── shanghai_full_nodes_v2.csv             # v2 全量节点表
│   ├── shanghai_full_edges_v2.csv             # v2 全量关系边表
│   ├── shanghai_230_top_leaders_master.json   # 230 机构一把手总表（顶层键：metadata, rows）
│   ├── shanghai_230_top_leaders_master.csv    # 一把手总表 CSV（便于 Excel 直接打开）
│   ├── shanghai_tenure_records.json           # 历史任期记录（顶层键：metadata, records）
│   ├── shanghai_tenure_records.csv            # 历史任期记录 CSV
│   ├── shanghai_persons_career.json           # Phase 2 人员主档与履历总表（237 人、247 条）
│   ├── shanghai_persons_career.csv            # Phase 2 履历宽表 CSV（UTF-8-BOM）
│   ├── shanghai_phase3_procurements.json      # Phase 3 真实公开中标与工商股权穿透数据
│   ├── shanghai_phase3_procurements.csv       # Phase 3 真实公开招投标宽表 CSV
│   ├── compliance_risk_signals.json           # Phase 3 合规风控规则实测输出（R1–R5）
│   ├── shanghai_org_graph.db                  # 统一 SQLite 数据库（Phase 1+2+3 共 15 表 + 10 视图）
│   └── archive/                               # v1 历史归档数据
│       ├── shanghai_municipal_orgs.json
│       ├── shanghai_municipal_orgs.csv
│       └── shanghai_municipal_edges.csv
├── schemas/                                   # Phase 2/3 Schema 规范与 SQL 迁移 DDL
│   ├── phase2_migration.sql                   # Phase 2 增量建表与共事/流转视图 DDL
│   ├── phase3_migration.sql                   # Phase 3 真实采购与企业股权穿透建表/视图 DDL
│   ├── person_career_record.schema.json       # JSON Schema (Draft 2020-12)
│   └── sample_person_career.json              # Schema 2.0 核验样本
├── scripts/                                   # 可复现构建与同步脚本（均使用相对路径）
│   ├── build_extended_graph.py                # 生成 v2 扩展图谱（254 节点、397 边）
│   ├── build_230_leaders_master.py            # 一把手总表唯一真源脚本
│   ├── build_tenure_data.py                   # 生成 39 条历史任期记录
│   ├── migrate_phase2_persons.py              # 自动迁移生成 Phase 2 人员主档与履历总表
│   ├── build_phase3_procurements.py           # 生成 Phase 3 真实采购与工商股权穿透数据集
│   ├── sync_leaders_to_graph_v2.py            # 幂等同步脚本：刷新一把手字段与计数进 v2 HTML
│   ├── sync_phase2_to_timeline.py             # 幂等同步 Phase 2 全量履历/轨迹/共事网络进时间轴
│   ├── build_sqlite_db.py                     # 幂等构建统一 SQLite 数据库（Phase 1+2+3）
│   ├── run_risk_rules.py                      # 合规风控规则引擎（R1–R5），输出 JSON 与 Markdown 报告
│   ├── query_graph.py                         # 只读多跳图谱、共事网络与流转查询 CLI 工具
│   └── archive/
│       └── upgrade_graph_v2_with_leaders.py   # 一次性 UI 升级脚本（已执行，勿重复运行）
└── docs/                                      # 交互式可视化产物与设计文档（可托管于 GitHub Pages）
    ├── index.html                             # 导航入口页
    ├── SCHEMA_PHASE2.md                       # Phase 2 Schema 升级与人员履历设计规范
    ├── COMPLIANCE_RISK_REPORT.md              # Phase 3 真实采购与合规风控规则实测报告
    ├── shanghai_org_graph_v2.html             # 主图谱：254 节点 + 一把手检索/筛选/红环高亮
    ├── shanghai_tenure_timeline.html          # Phase 2 全量履历甘特时间轴（4 视图看板）
    └── shanghai_org_graph.html                # v1 市级机构关系图谱（历史归档）
```

## 交互式视图

- **导航入口**：`docs/index.html`
- **主图谱（v2）**：`docs/shanghai_org_graph_v2.html` — 支持机构/领导姓名/职务/来源检索、核验状态筛选（`全部` / `已核验` / `变动/免职/辞任` / `待核验`）、变动节点红色虚线环高亮、详情卡片、列表视图与扩展 CSV 导出。
- **任期时间轴**：`docs/shanghai_tenure_timeline.html` — 展示 13 个核心部门与市城投集团的 2023–2026 任职起止与变动事件。
- **v1 市级图谱（归档）**：`docs/shanghai_org_graph.html`

## 标准更新工作流

所有脚本已改为基于 `__file__` 的相对路径，可在仓库根目录直接运行：

```bash
# 1. 重建 v2 扩展图谱（仅在调整机构/岗位/项目结构时需要）
python3 scripts/build_extended_graph.py

# 2. 更新 scripts/build_230_leaders_master.py 中的 verified 字典后重建总表
python3 scripts/build_230_leaders_master.py

# 3. 重建任期记录（仅在修改 scripts/build_tenure_data.py 后需要）
python3 scripts/build_tenure_data.py

# 4. 迁移生成 Phase 2 规范化人员主档与履历总表（data/shanghai_persons_career.json/.csv）
python3 scripts/migrate_phase2_persons.py

# 5. 生成 Phase 3 真实公开招投标与工商股权穿透数据
python3 scripts/build_phase3_procurements.py

# 6. 将最新一把手总表幂等同步进 docs/shanghai_org_graph_v2.html
python3 scripts/sync_leaders_to_graph_v2.py

# 7. 原子重建统一 SQLite 数据库（data/shanghai_org_graph.db）
python3 scripts/build_sqlite_db.py

# 8. 同步 Phase 2 全量履历/流转/共事网络进交互式甘特时间轴
python3 scripts/sync_phase2_to_timeline.py

# 9. 运行 Phase 3 合规风控规则引擎（生成 JSON 与 docs/COMPLIANCE_RISK_REPORT.md）
python3 scripts/run_risk_rules.py
```

## SQLite 统一存储与多跳查询

`data/shanghai_org_graph.db` 整合了 Phase 1 与 Phase 2 全部数据（共 11 张基础表与 8 个分析视图，含共事重叠网络 `v_cotenure_pairs` 与政企/市区流转视图 `v_revolving_door_candidates`）。

可通过零依赖只读 CLI 直接查询（支持 `--json` 输出）：

```bash
python3 scripts/query_graph.py summary                      # 数据库总览（Phase 1 + Phase 2）与分类覆盖率
python3 scripts/query_graph.py vacant                       # 查看 11 个原任已免/待补继任机构
python3 scripts/query_graph.py search 城投                  # 检索机构、一把手与监督关注点
python3 scripts/query_graph.py chain proj_01                # 穿透项目审批、拨付、审计链及责任机构一把手
python3 scripts/query_graph.py neighbors proj_01 --hops 2   # 多跳关系穿透（1–4 跳）
python3 scripts/query_graph.py person 骆大进                # 追踪个人主档与规范化履历轨迹（支持同名消歧）
python3 scripts/query_graph.py cotenure                     # 查看全库共事重叠网络与重叠天数
python3 scripts/query_graph.py revolving                    # 查看政企互转与跨区/市区交流轨迹
python3 scripts/query_graph.py sql "SELECT * FROM v_cross_org_person_moves"
```

### 字段约定
- `scripts/build_230_leaders_master.py` 中 `verified` 字典的值为 4 元组：`(leader_name, leader_title, tenure_start_or_as_of, source)`。
- 若 `leader_name` 包含 `"空缺"`，自动标记为 `原任已免/待补继任`（图谱渲染红色虚线环）；否则标记为 `已核验`；未收录的 `org_id` 标记为 `待核验采集`。
- **切勿**重复执行 `scripts/archive/upgrade_graph_v2_with_leaders.py`（非幂等，仅作历史记录保留）。

## 后续路线图

详见 [HANDOFF.md](./HANDOFF.md)，主要包括：剩余 30 个长尾节点补采、将一把手总表任职时间并入甘特图、合规异常分析规则引擎，以及接入公开政府采购/交易中心真实项目数据。
