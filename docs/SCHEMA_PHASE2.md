# Phase 2 Schema 升级规范与人员履历数据结构设计（SCHEMA_PHASE2.md）

> **版本**：v2.0（Draft 冻结版）  
> **适用数据库**：`data/shanghai_org_graph.db`  
> **配套文件**：`schemas/phase2_migration.sql`、`schemas/person_career_record.schema.json`、`schemas/sample_person_career.json`

## 1. 升级目标与设计原则

Phase 1 已将 254 个图谱节点、397 条关系边、230 机构一把手总表和 39 条历史任期记录统一落库。Phase 2 的目标是将“以机构为中心”的静态表，升级为**“以人员为主键、以履历时间轴和共事重叠网络为核心”**的关系穿透底座，同时保持与 Phase 1 全部表、视图和 HTML 同步流程 100% 向后兼容。

### 核心约束
1. **严格公开可溯源**：所有人员与履历字段必须附带公开来源（`source`）与核验日期（`verified_as_of`），无公开披露则留空，绝不推算或补造日期。
2. **隐私与合规隔离**：严禁通过公开爬虫采集配偶、亲属等非公开个人隐私。关联方接口（`coi_disclosures_hook`）通过数据库 `CHECK` 约束强制要求合法来源枚举（`public_exchange_filing` / `official_bulletin` / `internal_coi_declaration`）。
3. **强制同名消歧**：现有 230 总表中已存在真实同名案例（例如 **`王珏`** 分任市生态环境局局长与市民族宗教局党组书记，**`刘平`** 分任长宁区区长与奉贤区委书记）。因此严禁以 `full_name` 作为主键，必须使用独立 `person_id` 配合 `disambiguation_note`。
4. **区分“任职起始日”与“最近确认在任日”**：避免将 `2026-11在任` 误当成上任时间；通过 `start_date` + `start_precision` 与 `verified_as_of` 分列存储。

## 2. 增量表结构总览（Phase 2 新增 5 表）

Phase 1 既有 6 张表（`metadata`、`nodes`、`node_tags`、`edges`、`leaders`、`tenure_records`）保持不变，Phase 2 增量新增以下 5 张表：

| 表名 | 主键 | 定位 | 关键外键与约束 |
| --- | --- | --- | --- |
| `persons` | `person_id` | 规范化人员主档 | `current_status` 枚举校验；`disambiguation_note` 解决同名冲突 |
| `person_aliases` | `(alias_name, person_id)` | 原始显示名映射表 | 解决 `李政(兼)`、`周嵘(代)` 等后缀清洗与历史别名回溯 |
| `career_history` | `career_id` | 统一履历与升迁轨迹表 | `person_id -> persons`；`org_id -> nodes`（**允许 NULL**，以容纳 230 节点之外的历史单位/央企/外省市任职）；`legacy_tenure_id -> tenure_records` |
| `education_records` | `edu_id` | 可选公开学历表（弱辅助信号） | `person_id -> persons`；仅作多重交叉加权，不单独触发告警 |
| `coi_disclosures_hook` | `disclosure_id` | 关联方/利益冲突合规接口表 | `legal_basis` 强制枚举校验，结构性阻断非公开隐私写入 |

完整 DDL 见 [`schemas/phase2_migration.sql`](../schemas/phase2_migration.sql)。

## 3. 核心字段与精度规范

### 3.1 日期精度模型（`start_precision` / `end_precision`）
由于公开任免公告与简历存在不同时间粒度，统一采用**“ISO 前缀字符串 + 显式精度标记”**双字段设计：

| 原始公开表述示例 | `start_date` | `start_precision` | `verified_as_of` | 说明 |
| --- | :---: | :---: | :---: | --- |
| `2026-11-20`（人大任命日） | `2026-11-20` | `day` | `2026-12-22` | 精确到日 |
| `2025-10`（组织部宣布月） | `2025-10` | `month` | `2026-12-22` | 精确到月，共事计算按月初/月末保守对齐 |
| `2026`（仅披露年份） | `2026` | `year` | `2026-12-22` | 精确到年 |
| `2026-11在任` / `公开报道在任` | `NULL` | `unknown` | `2026-11-30` 或 `2026-12-22` | 仅确认该时间点在任，不伪造上任日期 |

在任记录的 `end_date` 统一为 `NULL` 且 `end_precision = 'ongoing'`；已卸任但截止日未知的记录标记为 `tenure_status = '已卸任(截止待补)'` 且 `end_precision = 'unknown'`。

### 3.2 变动类型枚举（`move_type`）
用于支撑后续合规异常规则（如“调任跟随”“政企旋转门”）：
- `首次核验`：仅收录当前在任节点，尚无前序履历
- `内部提拔`：同机构内由副职升任正职（如肖辉：市交通委副主任 → 主任）
- `平级跨部门`：市级委办局之间平级转任（如邵军：市数据局局长 → 市科委主任）
- `跨区调任`：不同行政区之间调动
- `市区交流`：区级党政/部门与市级委办局之间交流（如骆大进：市科委主任 → 浦东新区代区长）
- `政转企` / `企转政`：党政机关与国企/市场主体之间的跨部门流转（如于福林：市交通委主任 → 上港集团董事长）
- `退休/辞任`、`免职/涉查`：退出或异常变动节点

## 4. 新增分析视图（为 Phase 1/3 规则引擎直接供数）

1. **`v_person_career_timeline`**：按 `person_id` 与时间正序输出每人完整履历链。
2. **`v_cotenure_pairs`（共事重叠网络）**：自动对齐 `start_precision` / `end_precision`，计算在同一 `org_id` 中任职区间有交集的全部人员对 `(person_a, person_b)` 及重叠天数 `overlap_days`。
3. **`v_revolving_door_candidates`（跨板块/政企流转视图）**：自动识别跨越多个 `org_sector`（如 `党政机关 -> 市属国企`）或包含 `政转企` / `企转政` / `跨区调任` / `市区交流` 轨迹的人员。

## 5. 从现有数据（Phase 1）到 Phase 2 的平滑迁移规则

对现有 230 条 `leaders` 与 39 条 `tenure_records` 执行初始化迁移时，需严格按以下 4 条清洗规则处理（现有 `leaders` 中共 34 条含 `/`）：

1. **双一把手拆分**：如 `sh_top`（`张国清 / 朱忠明`）、16 个行政区（`区委书记 / 区长`）、`zcbm_mz`（`陈昶 / 王珏`）、`gw_hq`（`卢山 / 杨正伟`），按 `/` 拆分为两条独立的 `persons` + `career_history` 记录，并分别匹配对应职务。
2. **空缺/变动条目剥离**：`leader_name` 含 `空缺` 的 11 条记录**不创建空缺人物**；若 `leader_title` 或括号内明确披露了原任姓名及免职/转任/处分时间（如原审计局长刘向民、原数据局长邵军、原军民融合办彭崧），则仅写入原任人员的已卸任/被查 `career_history`。
3. **括号修饰符清洗**：提取 `李政(兼)`、`周嵘(代)`、`姜海涛（总裁/董事）` 中的纯姓名作为 `persons.full_name`，原字符串存入 `person_aliases`，兼任/代理属性写入 `career_history.role`。
4. **既有 `tenure_records` 优先合并**：39 条已核验任期记录通过 `legacy_tenure_id` 与 `career_history` 绑定，避免重复建档，并作为 `docs/shanghai_tenure_timeline.html` 后续扩容的数据源。

## 6. 下一步落地清单

1. 编写 `scripts/migrate_phase2_persons.py`，按第 5 节规则从 `data/shanghai_230_top_leaders_master.json` 与 `data/shanghai_tenure_records.json` 自动生成初版 `data/shanghai_persons_career.json`（含同名冲突人工复核清单）。
2. 将 `schemas/phase2_migration.sql` 集成进 `scripts/build_sqlite_db.py`，实现单命令全量重建与外键校验。
3. 在 `scripts/query_graph.py` 新增 `cotenure`（查共事网络）与 `revolving`（查政企/跨区流转）两个子命令。
