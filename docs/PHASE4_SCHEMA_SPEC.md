# Phase 4 Schema 升级规范：深度人物网络、企业董监高穿透与私有关系预留

**版本**：v4.0（Phase 4B）  
**基线日期**：2026-12-23  
**适用数据库**：`data/shanghai_org_graph.db`（SQLite 3，向下完全兼容 Phase 1–3.1 全部 15 张表与 10 个视图）

---

## 1. 设计目标与合规隔离原则

Phase 4 在既有“机构—岗位—人员—履历—招投标—股权”六层图谱基础上，新增 3 张核心实体/关系表与 4 个穿透视图，实现两项核心能力：

1. **公开侧深度击穿（Public Deep Network）**：
   - 将关键切口（杨浦区 + 上海城投/建工 + 市住建委/普陀）的人物履历从“现任一把手快照”升级为 **10 年完整公开履历 + 副职班子 + 国企高管**，显性暴露跨区/跨委办局/跨国企的历史共事与提拔通道。
   - 新增 `person_education`（公开学历/毕业院校/专业）与 `company_officers`（企业董监高/法定代表人任职与跨公司交叉任职），打通“党政干部 ↔ 国企/上市公司高管”实名桥梁。
2. **私有侧亲属/特定关系人预留（Private-Reserved Isolation）**：
   - 新增 `person_relations` 表，完整定义亲属（配偶、子女、父母、兄弟姐妹）、特定关系人及利益回避声明的字段、隐私分级（`privacy_tier`）与合法溯源类型（`source_type`）。
   - **默认隔离约束**：公开仓库中 `person_relations` 默认保持 **0 条非公开记录**；仅在本地私有部署导入合规申报/回避清单，或录入已公开司法判决/上市公司年报法定披露的关联自然人时启用。配套视图 `v_private_relation_conflicts` 已预置完成，一旦导入即自动穿透匹配 `company_officers` 与 `procurement_bidders`。

---

## 2. 新增数据表结构（DDL 摘要）

### 2.1 `person_relations`（私有预留：亲属与特定关系人表）

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| `relation_id` | TEXT PK | 唯一关系 ID（如 `rel_priv_0001`） |
| `person_a_id` | TEXT NOT NULL | 关联方 A（外键 `persons.person_id`） |
| `person_b_id` | TEXT | 关联方 B（若已入 `persons` 表则填外键） |
| `person_b_name_raw` | TEXT NOT NULL | 关联方 B 姓名（私有模式支持脱敏/哈希） |
| `relation_type` | TEXT NOT NULL | `SPOUSE` / `CHILD` / `PARENT` / `SIBLING` / `IN_LAW` / `SPECIFIC_RELATED` / `BUSINESS_PARTNER` |
| `privacy_tier` | TEXT NOT NULL | `PRIVATE_LOCAL_ONLY`（默认禁止推送至公开仓库）/ `PUBLIC_JUDICIAL` / `PUBLIC_LISTED_DISCLOSURE` |
| `source_type` | TEXT NOT NULL | `PRIVATE_DECLARATION` / `JUDICIAL_VERDICT` / `LISTED_DISCLOSURE` |
| `source_ref` | TEXT | 来源文号/公告/申报批次 |
| `valid_from` / `valid_to` | TEXT | 关系存续区间（选填） |
| `notes` | TEXT | 合规复核备注 |

### 2.2 `person_education`（公开学历与求学背景表）

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| `edu_id` | TEXT PK | 唯一学历 ID（如 `edu_0001`） |
| `person_id` | TEXT NOT NULL | 外键 `persons.person_id` |
| `institution` | TEXT NOT NULL | 毕业院校/党校全称（若公开简历仅载明学历层次未披露校名，记为 `未公开院校（官方简历）`） |
| `school_or_dept` | TEXT | 院系（公开披露时填写） |
| `major` | TEXT | 专业/学科（如 `工学`、`经济学`、`公共管理`、`法律`） |
| `degree_level` | TEXT NOT NULL | `博士` / `硕士` / `本科/大学` / `中央党校研究生` / `中央党校大学` / `中专` |
| `study_mode` | TEXT | `全日制` / `在职` / `党校` / `未注明` |
| `start_year` / `end_year` | INTEGER | 入学/毕业年份（仅在公开来源明确披露时填写） |
| `source` / `source_url` | TEXT | 官方简历或上市公司公告来源 |

### 2.3 `company_officers`（企业董监高与法定代表人任职表）

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| `officer_id` | TEXT PK | 唯一任职 ID（如 `off_0001`） |
| `company_id` | TEXT NOT NULL | 外键 `companies.company_id` |
| `person_id` | TEXT | 外键 `persons.person_id`（若与党政/国企人物库实名打通则填写） |
| `officer_name` | TEXT NOT NULL | 高管姓名 |
| `role_title` | TEXT NOT NULL | 职务（如 `董事长`、`总裁`、`董事`、`法定代表人`、`监事`） |
| `is_legal_rep` | INTEGER DEFAULT 0 | 是否法定代表人（`1`/`0`） |
| `start_date` / `end_date` | TEXT | 任职起止日期 |
| `status` | TEXT NOT NULL | `CURRENT` / `FORMER` |
| `source` | TEXT NOT NULL | 工商公示或上市公司公告来源 |

---

## 3. 新增穿透视图（SQL Views）

1. **`v_alumni_pairs`**：识别在同一明确毕业院校（排除 `未公开院校` 占位）就读的规范化人物对，支持同校校友网络检索。
2. **`v_officer_cross_appointments`**：识别在 `>= 2` 家企业实体（如区属开发平台 + 上市公司）担任董监高，或同时存在于 `company_officers` 与党政 `career_history` 的跨界高管。
3. **`v_deep_cross_vertical_bridges`**：基于扩充后的 10 年 `career_history`，自动抽取跨越多个行政区、委办局或市属国企的关键“桥梁人物”及其完整轨迹。
4. **`v_private_relation_conflicts`**：私有合规规则视图——当 `person_relations` 录入亲属/特定关系人后，自动关联 `company_officers` 与 `procurement_bidders`，输出“官员/高管亲属任职企业参与其管辖机构/辖区招投标”的复核线索。
