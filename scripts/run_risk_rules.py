#!/usr/bin/env python3
"""Compliance Anomaly & Penetration Rule Engine (Phase 1 + Phase 2 + Phase 3).

Reads data/shanghai_org_graph.db (read-only) and executes 5 deterministic rules:
  - Rule 1 (Follow-the-Official / 调任跟随与前任职主体关联中标复核)
  - Rule 2 (Same-Parent & Cross-Lot Bid Clusters / 同母公司关联投标与跨标段轮流陪标提示)
  - Rule 3 (Vacant/Changed Node Ripple Audit / 变动与涉查节点连带复核)
  - Rule 4 (Revolving Door & Cross-District Moves / 政企互转与市区交流轨迹)
  - Rule 5 (Co-tenure Executive Overlap / 核心机构共事重叠高频对)

Outputs:
  - data/compliance_risk_signals.json
  - docs/COMPLIANCE_RISK_REPORT.md

Compliance Disclaimer: All outputs are objective public-data audit review signals,
NOT conclusions of illegality or misconduct.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "shanghai_org_graph.db"
OUT_JSON = ROOT_DIR / "data" / "compliance_risk_signals.json"
OUT_MD = ROOT_DIR / "docs" / "COMPLIANCE_RISK_REPORT.md"


def open_ro() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def run_rule_follow_the_official(conn: sqlite3.Connection) -> list[dict]:
    """Rule 1: Cross-check officials/executives who transferred between orgs against real procurements.

    Two verifiable patterns:
      (1a) Direct former-employer linkage: Executive moved from Org A (e.g. soe_ind_jg) to Org B (e.g. soe_cit_ct),
           and Org A (or its subsidiary) later won/bid on Org B's real procurement.
      (1b) Former regulator -> district linkage: Official moved from municipal construction regulator (e.g. zcbm_zjw)
           to district leadership (e.g. dist_pt), and major regulated municipal SOE contractors (or their subsidiaries)
           won real district/corridor infrastructure tenders.
    """
    signals = []

    # Pattern 1a: Former org itself (linked_org_id) or its group won/bid at the official's new org
    rows_1a = conn.execute(
        """
        SELECT
            p.person_id,
            p.full_name,
            c_old.org_id AS old_org_id,
            no_old.short_name AS old_org_name,
            c_old.role AS old_role,
            c_old.end_date AS transfer_date,
            c_new.org_id AS new_org_id,
            no_new.short_name AS new_org_name,
            c_new.role AS new_role,
            pr.proc_id,
            pr.project_name,
            pr.award_date,
            pr.amount_wan_rmb,
            comp.short_name AS bidder_name,
            comp.ultimate_parent,
            pb.bid_rank,
            pb.is_winner,
            pr.source
        FROM career_history c_old
        JOIN career_history c_new
          ON c_old.person_id = c_new.person_id
         AND c_old.org_id != c_new.org_id
         AND c_old.end_precision != 'ongoing'
         AND c_new.end_precision = 'ongoing'
        JOIN persons p ON p.person_id = c_old.person_id
        JOIN nodes no_old ON no_old.id = c_old.org_id
        JOIN nodes no_new ON no_new.id = c_new.org_id
        JOIN procurements pr
          ON pr.is_simulated = 0
         AND (pr.owner_org_id = c_new.org_id OR pr.district_org_id = c_new.org_id)
        JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id
        JOIN companies comp ON comp.company_id = pb.company_id
        WHERE comp.linked_org_id = c_old.org_id
           OR comp.ultimate_parent IN (
                SELECT ultimate_parent FROM companies WHERE linked_org_id = c_old.org_id AND ultimate_parent IS NOT NULL
           )
        ORDER BY pr.award_date DESC, pr.proc_id
        """
    ).fetchall()

    for r in rows_1a:
        signals.append({
            "rule_id": "R1_FOLLOW_OFFICIAL_DIRECT",
            "severity": "HIGH",
            "pattern": "前任职主体（或其全资子公司）在新任职机构发包项目中标/候选",
            "person_id": r["person_id"],
            "person": r["full_name"],
            "trajectory": f"{r['old_org_name']}({r['old_role']}) -> {r['new_org_name']}({r['new_role']})",
            "transfer_date": r["transfer_date"] or "未披露",
            "proc_id": r["proc_id"],
            "project_name": r["project_name"],
            "award_date": r["award_date"],
            "amount_wan_rmb": r["amount_wan_rmb"],
            "bidder": r["bidder_name"],
            "ultimate_parent": r["ultimate_parent"],
            "bid_rank": r["bid_rank"],
            "review_note": "高管跨国企/跨机构调任后，原任职集团进入新机构关联标段候选/中标名单，建议按国企关联交易与回避制度例行复核。",
            "source": r["source"],
        })

    # Pattern 1b: Former line-ministry regulator (e.g. zcbm_zjw) -> District top leader (e.g. dist_pt)
    rows_1b = conn.execute(
        """
        SELECT
            p.person_id,
            p.full_name,
            c_old.org_id AS old_org_id,
            no_old.short_name AS old_org_name,
            c_old.role AS old_role,
            c_old.end_date AS transfer_date,
            c_new.org_id AS new_org_id,
            no_new.short_name AS new_org_name,
            c_new.role AS new_role,
            pr.proc_id,
            pr.project_name,
            pr.owner_entity_raw,
            pr.award_date,
            pr.amount_wan_rmb,
            comp.short_name AS bidder_name,
            comp.ultimate_parent,
            pb.bid_rank,
            pr.source
        FROM career_history c_old
        JOIN career_history c_new
          ON c_old.person_id = c_new.person_id
         AND c_old.org_id != c_new.org_id
         AND c_old.end_precision != 'ongoing'
         AND c_new.end_precision = 'ongoing'
        JOIN persons p ON p.person_id = c_old.person_id
        JOIN nodes no_old ON no_old.id = c_old.org_id
        JOIN nodes no_new ON no_new.id = c_new.org_id
        JOIN procurements pr
          ON pr.is_simulated = 0
         AND pr.district_org_id = c_new.org_id
        JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id AND pb.is_winner = 1
        JOIN companies comp ON comp.company_id = pb.company_id
        WHERE no_old.id = 'zcbm_zjw'
          AND comp.company_type IN ('市属国企', '国企子公司')
        ORDER BY pr.award_date DESC, pr.proc_id
        """
    ).fetchall()

    for r in rows_1b:
        signals.append({
            "rule_id": "R1_FOLLOW_OFFICIAL_REGULATOR",
            "severity": "MEDIUM",
            "pattern": "市级住建监管条线调任区级主官后，市属龙头建工/城建系中标辖区重点工程",
            "person_id": r["person_id"],
            "person": r["full_name"],
            "trajectory": f"{r['old_org_name']}({r['old_role']}) -> {r['new_org_name']}({r['new_role']})",
            "transfer_date": r["transfer_date"] or "未披露",
            "proc_id": r["proc_id"],
            "project_name": r["project_name"],
            "award_date": r["award_date"],
            "amount_wan_rmb": r["amount_wan_rmb"],
            "bidder": r["bidder_name"],
            "ultimate_parent": r["ultimate_parent"],
            "bid_rank": r["bid_rank"],
            "review_note": "属正常大型市属国企参与区域基建背景下的条线交叉信号，适合在接入多年度中标基线后做份额突变对比。",
            "source": r["source"],
        })

    return signals


def run_rule_bid_clusters(conn: sqlite3.Connection) -> list[dict]:
    """Rule 2: Same-lot shared ultimate parent + cross-lot alternating #1/#2 bidder clusters."""
    signals = []

    # 2a: Same-lot shared ultimate parent
    same_parent = conn.execute("SELECT * FROM v_same_parent_bid_clusters").fetchall()
    for r in same_parent:
        signals.append({
            "rule_id": "R2_SAME_PARENT_LOT",
            "severity": "HIGH",
            "pattern": "同一标段第一/第二中标候选人归属同一最终母公司集团",
            "proc_id": r["proc_id"],
            "project_name": r["project_name"],
            "award_date": r["award_date"],
            "shared_ultimate_parent": r["shared_ultimate_parent"],
            "bidder_a": f"{r['bidder_a']} (#{r['rank_a']}, {r['amount_a_wan']}万元)",
            "bidder_b": f"{r['bidder_b']} (#{r['rank_b']}, {r['amount_b_wan']}万元)",
            "bid_spread_pct": r["bid_spread_pct"],
            "review_note": f"两家候选人同属【{r['shared_ultimate_parent']}】，报价差仅 {r['bid_spread_pct']}%；建议核查招标文件对同一母公司下属独立法人同时投标的合规条款。",
            "source": r["source"],
        })

    # 2b: Cross-lot alternating #1/#2 pairs within the same lot_group
    alt_rows = conn.execute(
        """
        SELECT
            p1.lot_group,
            p1.proc_id AS proc_a,
            p1.project_name AS project_a,
            c1w.ultimate_parent AS group_x,
            c1w.short_name AS lot_a_winner,
            c1r.short_name AS lot_a_runnerup,
            p2.proc_id AS proc_b,
            p2.project_name AS project_b,
            c2w.ultimate_parent AS group_y,
            c2w.short_name AS lot_b_winner,
            c2r.short_name AS lot_b_runnerup,
            p1.source
        FROM procurements p1
        JOIN procurements p2
          ON p1.lot_group IS NOT NULL
         AND p1.lot_group = p2.lot_group
         AND p1.proc_id < p2.proc_id
        JOIN procurement_bidders b1w ON b1w.proc_id = p1.proc_id AND b1w.bid_rank = 1
        JOIN procurement_bidders b1r ON b1r.proc_id = p1.proc_id AND b1r.bid_rank = 2
        JOIN procurement_bidders b2w ON b2w.proc_id = p2.proc_id AND b2w.bid_rank = 1
        JOIN procurement_bidders b2r ON b2r.proc_id = p2.proc_id AND b2r.bid_rank = 2
        JOIN companies c1w ON c1w.company_id = b1w.company_id
        JOIN companies c1r ON c1r.company_id = b1r.company_id
        JOIN companies c2w ON c2w.company_id = b2w.company_id
        JOIN companies c2r ON c2r.company_id = b2r.company_id
        WHERE c1w.ultimate_parent = c2r.ultimate_parent
          AND c1r.ultimate_parent = c2w.ultimate_parent
          AND c1w.ultimate_parent != c1r.ultimate_parent
        """
    ).fetchall()

    for r in alt_rows:
        signals.append({
            "rule_id": "R2_CROSS_LOT_ALTERNATING",
            "severity": "MEDIUM",
            "pattern": "同一工程多标段中两大集团互为第一/第二中标候选人",
            "lot_group": r["lot_group"],
            "group_pair": f"{r['group_x']} <-> {r['group_y']}",
            "lot_a": f"{r['proc_a']} ({r['lot_a_winner']} #1 / {r['lot_a_runnerup']} #2)",
            "lot_b": f"{r['proc_b']} ({r['lot_b_winner']} #1 / {r['lot_b_runnerup']} #2)",
            "review_note": "两家头部集团在相邻标段交叉互列第一/第二候选人，属典型“寡头/分标”监测特征，建议结合历史多项目中标分布评估竞争充分性。",
            "source": r["source"],
        })

    return signals


def run_rule_vacant_ripple(conn: sqlite3.Connection) -> list[dict]:
    """Rule 3: Vacant/changed orgs affecting approval/audit chains."""
    rows = conn.execute(
        """
        SELECT
            v.org_id,
            v.short_name AS org_name,
            v.category,
            v.leader_title,
            v.tenure_start_or_as_of,
            v.leader_source,
            COUNT(DISTINCT e.target_id) AS direct_out_links,
            GROUP_CONCAT(DISTINCT nt.short_name || '(' || e.relation || ')') AS affected_targets
        FROM v_vacant_or_changed_orgs v
        LEFT JOIN edges e ON e.source_id = v.org_id AND e.is_hierarchy = 0
        LEFT JOIN nodes nt ON nt.id = e.target_id
        GROUP BY v.org_id
        ORDER BY direct_out_links DESC, v.org_id
        """
    ).fetchall()
    return [dict(r) for r in rows]


def main() -> None:
    conn = open_ro()
    try:
        r1 = run_rule_follow_the_official(conn)
        r2 = run_rule_bid_clusters(conn)
        r3 = run_rule_vacant_ripple(conn)
        r4 = [dict(r) for r in conn.execute("SELECT * FROM v_revolving_door_candidates").fetchall()]
        r5 = [dict(r) for r in conn.execute("SELECT * FROM v_cotenure_pairs ORDER BY overlap_days DESC LIMIT 10").fetchall()]
        real_procs = [dict(r) for r in conn.execute("SELECT * FROM v_procurement_winner_penetration").fetchall()]
    finally:
        conn.close()

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    payload = {
        "metadata": {
            "title": "上海市组织架构与公开招投标合规异常分析实测报告（Phase 3）",
            "generated_at": generated_at,
            "compliance_disclaimer": "本报告全部数据来自公开政务、招投标平台及上市公司公告；输出内容仅为客观关联线索与合规复核优先级提示，不构成对任何单位或个人的违法违纪定性。",
            "signal_counts": {
                "rule1_follow_official": len(r1),
                "rule2_bid_clusters": len(r2),
                "rule3_vacant_ripple": len(r3),
                "rule4_revolving_door": len(r4),
                "rule5_top_cotenure": len(r5),
            },
        },
        "rule1_follow_the_official": r1,
        "rule2_bid_clusters": r2,
        "rule3_vacant_ripple": r3,
        "rule4_revolving_door": r4,
        "rule5_top_cotenure": r5,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Render clean Markdown audit report
    lines = [
        "# 上海市组织架构与公开招投标合规异常分析实测报告（Phase 3）",
        "",
        f"> **生成时间**：{generated_at}  ",
        "> **切口范围**：上海城投集团（`soe_cit_ct`）+ 普陀区基建与城市更新（`dist_pt` / `d_pt_soe`）  ",
        "> **合规声明**：本报告全部数据来自公开政务、招投标平台与上市公司公告；规则输出仅为**可复核的客观关联线索（Audit Leads）**，不代表违法违纪结论。",
        "",
        "## 一、规则命中总览",
        "",
        "| 规则编号 | 规则名称 | 命中条数 | 说明 |",
        "| --- | --- | :---: | --- |",
        f"| **R1** | 调任跟随 / 前任职主体关联中标复核 | **{len(r1)}** | 跨机构/条线调任人员与新辖区/新机构真实中标企业股权交叉 |",
        f"| **R2** | 同母公司关联投标与跨标段陪标集群 | **{len(r2)}** | 同标段共享实控母公司候选人 + 多标段互为第一/第二候选人 |",
        f"| **R3** | 变动/涉查节点连带复核 | **{len(r3)}** | 当前 11 个空缺/免职/涉查机构及其直接关联的审批/审计节点 |",
        f"| **R4** | 政企互转与市区交流轨迹 | **{len(r4)}** | `v_revolving_door_candidates` 自动识别跨板块/市区调动 |",
        f"| **R5** | 核心机构共事重叠网络（Top 10） | **{len(r5)}** | `v_cotenure_pairs` 计算同机构任职区间重叠天数 |",
        "",
        "## 二、R1 实测结果：调任跟随 / 前任职主体关联中标（Follow-the-Official）",
        "",
    ]
    for idx, s in enumerate(r1, 1):
        lines.extend([
            f"### R1-{idx} [{s['severity']}] {s['person']} · {s['pattern']}",
            f"- **履历轨迹**：`{s['trajectory']}`（变动时间：{s['transfer_date']}）",
            f"- **关联真实标段**：`{s['proc_id']}` {s['project_name']}（公示/中标日期：{s['award_date']}，金额：{s['amount_wan_rmb']} 万元）",
            f"- **投标/中标穿透**：**{s['bidder']}**（排名 #{s['bid_rank']}，母公司集团：{s['ultimate_parent']}）",
            f"- **复核提示**：{s['review_note']}",
            f"- **公开来源**：{s['source']}",
            "",
        ])

    lines.extend([
        "## 三、R2 实测结果：同母公司关联投标与跨标段陪标集群（Bid-Rigging Cluster）",
        "",
    ])
    for idx, s in enumerate(r2, 1):
        if s["rule_id"] == "R2_SAME_PARENT_LOT":
            lines.extend([
                f"### R2-{idx} [{s['severity']}] {s['pattern']}（{s['proc_id']}）",
                f"- **标段名称**：{s['project_name']}（公示日期：{s['award_date']}）",
                f"- **共同实控母公司**：**{s['shared_ultimate_parent']}**",
                f"- **候选人对比**：{s['bidder_a']} vs {s['bidder_b']}（报价差 **{s['bid_spread_pct']}%**）",
                f"- **复核提示**：{s['review_note']}",
                f"- **公开来源**：{s['source']}",
                "",
            ])
        else:
            lines.extend([
                f"### R2-{idx} [{s['severity']}] {s['pattern']}（{s['lot_group']}）",
                f"- **交叉集团对**：**{s['group_pair']}**",
                f"- **标段 A**：{s['lot_a']}",
                f"- **标段 B**：{s['lot_b']}",
                f"- **复核提示**：{s['review_note']}",
                f"- **公开来源**：{s['source']}",
                "",
            ])

    lines.extend([
        "## 四、R3 变动/涉查机构连带复核清单（Top 关联节点）",
        "",
        "| 机构 | 大类 | 变动摘要 | 直接外部监管/审计关联 |",
        "| --- | --- | --- | --- |",
    ])
    for r in r3:
        lines.append(
            f"| {r['org_name']} (`{r['org_id']}`) | {r['category']} | {r['leader_title']} ({r['tenure_start_or_as_of']}) | {r['affected_targets'] or '—'} |"
        )

    lines.extend([
        "",
        "## 五、本次接入的真实公开招投标底表（共 6 笔，9 条投标记录）",
        "",
        "| 编号 | 项目名称 | 归口机构 | 日期 | 候选排名 | 投标/中标企业 | 最终母公司 | 报价/中标额(万元) |",
        "| --- | --- | --- | :---: | :---: | --- | --- | ---: |",
    ])
    for r in real_procs:
        lines.append(
            f"| `{r['proc_id']}` | {r['project_name']} | {r['owner_org_short']} | {r['award_date']} | #{r['bid_rank']} | {r['bidder_short']} | {r['ultimate_parent'] or '—'} | {r['bid_amount_wan_rmb']} |"
        )

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {OUT_JSON.relative_to(ROOT_DIR)} and {OUT_MD.relative_to(ROOT_DIR)}")
    print("Rule signal counts:", payload["metadata"]["signal_counts"])


if __name__ == "__main__":
    main()
