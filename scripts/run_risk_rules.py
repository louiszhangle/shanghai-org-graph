#!/usr/bin/env python3
"""Compliance Anomaly & Penetration Rule Engine (Phase 1 + Phase 2 + Phase 3.1).

Reads data/shanghai_org_graph.db (read-only) and executes 7 deterministic rules:
  - Rule 1 (Follow-the-Official / 调任跟随与前任职主体关联中标复核)
  - Rule 2 (Same-Parent & Cross-Lot Bid Clusters / 同母公司关联投标与跨标段轮流陪标提示)
  - Rule 3 (Vacant/Changed Node Ripple Audit / 变动与涉查节点连带复核)
  - Rule 4 (Revolving Door & Cross-District Moves / 政企互转与市区交流轨迹)
  - Rule 5 (Co-tenure Executive Overlap / 核心机构共事重叠高频对)
  - Rule 6 (Pre- vs. Post-Transfer Market Share Shift / 调任前后中标份额突变率计算 — 重点：杨浦区 & 上海城投)
  - Rule 7 (Same-SASAC Internal Award & Agency Concentration / 同国资委内部关联中标与高频招标代理集中度)

Outputs:
  - data/compliance_risk_signals.json
  - docs/COMPLIANCE_RISK_REPORT.md

Compliance Disclaimer: All outputs are objective public-data audit review signals,
NOT conclusions of illegality or misconduct.
"""
import json
import sqlite3
from collections import defaultdict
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
    """Rule 1: Cross-check officials/executives who transferred between orgs against real procurements."""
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


def _compute_share_shift(rows: list[sqlite3.Row], cutoff_date: str, label: str, scope_note: str) -> dict:
    """Compute pre- vs. post-transfer market share shift (both by amount & by count) per ultimate_parent."""
    pre_rows = [r for r in rows if r["award_date"] < cutoff_date]
    post_rows = [r for r in rows if r["award_date"] >= cutoff_date]

    pre_total_amt = sum(r["amount_wan_rmb"] or 0.0 for r in pre_rows)
    post_total_amt = sum(r["amount_wan_rmb"] or 0.0 for r in post_rows)
    pre_cnt = len(pre_rows)
    post_cnt = len(post_rows)

    groups = sorted({r["ultimate_parent"] or r["bidder_short"] for r in rows})
    breakdown = []
    for g in groups:
        g_pre = [r for r in pre_rows if (r["ultimate_parent"] or r["bidder_short"]) == g]
        g_post = [r for r in post_rows if (r["ultimate_parent"] or r["bidder_short"]) == g]
        pre_amt = sum(r["amount_wan_rmb"] or 0.0 for r in g_pre)
        post_amt = sum(r["amount_wan_rmb"] or 0.0 for r in g_post)
        pre_amt_pct = round(100.0 * pre_amt / pre_total_amt, 2) if pre_total_amt > 0 else 0.0
        post_amt_pct = round(100.0 * post_amt / post_total_amt, 2) if post_total_amt > 0 else 0.0
        pre_cnt_pct = round(100.0 * len(g_pre) / pre_cnt, 2) if pre_cnt > 0 else 0.0
        post_cnt_pct = round(100.0 * len(g_post) / post_cnt, 2) if post_cnt > 0 else 0.0

        delta_amt_pp = round(post_amt_pct - pre_amt_pct, 2)
        delta_cnt_pp = round(post_cnt_pct - pre_cnt_pct, 2)
        # Relative surge ratio (when pre > 0) or 'NEW_ENTRY' when jumping from 0%
        if pre_amt_pct == 0 and post_amt_pct > 0:
            shift_tag = "NEW_ENTRY（0%→新进跃升）"
        elif pre_amt_pct > 0 and post_amt_pct == 0:
            shift_tag = "DROP_TO_ZERO（份额归零）"
        elif delta_amt_pp >= 20.0:
            shift_tag = f"SURGE（+{delta_amt_pp}pp）"
        elif delta_amt_pp <= -20.0:
            shift_tag = f"DECLINE（{delta_amt_pp}pp）"
        else:
            shift_tag = "STABLE"

        breakdown.append({
            "group": g,
            "pre_count": len(g_pre),
            "pre_amount_wan": round(pre_amt, 2),
            "pre_amount_share_pct": pre_amt_pct,
            "pre_count_share_pct": pre_cnt_pct,
            "post_count": len(g_post),
            "post_amount_wan": round(post_amt, 2),
            "post_amount_share_pct": post_amt_pct,
            "post_count_share_pct": post_cnt_pct,
            "delta_amount_pp": delta_amt_pp,
            "delta_count_pp": delta_cnt_pp,
            "shift_tag": shift_tag,
        })

    breakdown.sort(key=lambda x: abs(x["delta_amount_pp"]), reverse=True)
    return {
        "vertical": label,
        "cutoff_date": cutoff_date,
        "scope_note": scope_note,
        "pre_window": {"count": pre_cnt, "total_amount_wan": round(pre_total_amt, 2)},
        "post_window": {"count": post_cnt, "total_amount_wan": round(post_total_amt, 2)},
        "groups": breakdown,
    }


def run_rule_share_shift(conn: sqlite3.Connection) -> list[dict]:
    """Rule 6: Pre- vs. Post-Transfer Market Share Shift (杨浦区全口径 + 杨浦区同质修缮子口径 + 上海城投)."""
    results = []

    # 6a. 杨浦区全口径（cutoff: 2026-08-31 周海鹰升任区委书记 / 2026-09-04 周嵘任代区长）
    yp_all = conn.execute(
        """
        SELECT pr.proc_id, pr.project_name, pr.award_date, pr.amount_wan_rmb,
               c.short_name AS bidder_short, c.ultimate_parent
        FROM procurements pr
        JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id AND pb.is_winner = 1
        JOIN companies c ON c.company_id = pb.company_id
        WHERE pr.is_simulated = 0 AND pr.district_org_id = 'dist_yp'
        ORDER BY pr.award_date
        """
    ).fetchall()
    results.append(
        _compute_share_shift(
            yp_all,
            cutoff_date="2026-08-31",
            label="杨浦区全口径（2023–2026 全部 11 笔真实公开标段）",
            scope_note="切分节点：2026-08-31（周海鹰由杨浦区区长升任区委书记，周嵘 2026-09-04 接任代区长）。统计提示：调任后窗口仅 4 个月（n=3），属早期突变初筛信号。",
        )
    )

    # 6b. 杨浦区同质修缮/中小标段子口径（单笔 < 1 亿元，剔除 2023-2024 三笔 7~13.8 亿超大房建项目）
    yp_renovation = [r for r in yp_all if (r["amount_wan_rmb"] or 0.0) < 10000.0]
    results.append(
        _compute_share_shift(
            yp_renovation,
            cutoff_date="2026-08-31",
            label="杨浦区同质子口径（单笔 < 1 亿元修缮与改扩建标段，n=8）",
            scope_note="剔除 2023–2024 年三笔超 7 亿元超大房建项目以消除大单偏态；对比调任前（5 笔修缮）与调任后（3 笔修缮/滨江改扩建）的中标主体结构突变。",
        )
    )

    # 6c. 上海城投集团（cutoff: 2025-12-01 杭迎伟由上海建工董事长调任上海城投董事长）
    ct_all = conn.execute(
        """
        SELECT pr.proc_id, pr.project_name, pr.award_date, pr.amount_wan_rmb,
               c.short_name AS bidder_short, c.ultimate_parent
        FROM procurements pr
        JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id AND pb.is_winner = 1
        JOIN companies c ON c.company_id = pb.company_id
        WHERE pr.is_simulated = 0 AND pr.owner_org_id = 'soe_cit_ct'
        ORDER BY pr.award_date
        """
    ).fetchall()
    results.append(
        _compute_share_shift(
            ct_all,
            cutoff_date="2025-12-01",
            label="上海城投集团（2023–2026 共 7 笔真实公开标段）",
            scope_note="切分节点：2025-12-01（杭迎伟由上海建工董事长调任上海城投董事长）。统计提示：调任前样本仅收录 1 笔水表集采（n=1），需继续补采 2023–2025 年城投大型基建标段以提高基线稳健度。",
        )
    )

    return results


def run_rule_related_soe_and_agency(conn: sqlite3.Connection) -> dict:
    """Rule 7: Same-SASAC internal award linkage & bidding agency concentration."""
    # 7a. Same district SASAC internal award (owner_org_id == bidder's parent linked_org_id)
    internal_awards = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                pr.proc_id,
                pr.project_name,
                pr.award_date,
                pr.amount_wan_rmb,
                pr.owner_entity_raw,
                no.short_name AS sasac_org,
                c.short_name AS winner_name,
                c.ultimate_parent,
                pr.source
            FROM procurements pr
            JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id AND pb.is_winner = 1
            JOIN companies c ON c.company_id = pb.company_id
            JOIN nodes no ON no.id = pr.owner_org_id
            WHERE pr.is_simulated = 0
              AND pr.owner_org_id IN (
                  SELECT linked_org_id FROM companies
                  WHERE ultimate_parent = c.ultimate_parent AND linked_org_id IS NOT NULL
              )
            ORDER BY pr.award_date DESC
            """
        ).fetchall()
    ]

    # 7b. Bidding agency concentration across real procurements
    agency_stats = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                ag.company_id,
                ag.short_name AS agency_name,
                COALESCE(nd.short_name, no.short_name) AS scope_area,
                COUNT(*) AS tender_count,
                ROUND(SUM(pr.amount_wan_rmb), 2) AS total_amount_wan,
                GROUP_CONCAT(pr.proc_id || '(' || pr.award_date || ')', ', ') AS proc_list
            FROM procurements pr
            JOIN companies ag ON ag.company_id = pr.agency_company_id
            JOIN nodes no ON no.id = pr.owner_org_id
            LEFT JOIN nodes nd ON nd.id = pr.district_org_id
            WHERE pr.is_simulated = 0
            GROUP BY ag.company_id, scope_area
            ORDER BY tender_count DESC, total_amount_wan DESC
            """
        ).fetchall()
    ]

    return {"internal_sasac_awards": internal_awards, "agency_concentration": agency_stats}


def main() -> None:
    conn = open_ro()
    try:
        r1 = run_rule_follow_the_official(conn)
        r2 = run_rule_bid_clusters(conn)
        r3 = run_rule_vacant_ripple(conn)
        r4 = [dict(r) for r in conn.execute("SELECT * FROM v_revolving_door_candidates").fetchall()]
        r5 = [dict(r) for r in conn.execute("SELECT * FROM v_cotenure_pairs ORDER BY overlap_days DESC LIMIT 10").fetchall()]
        r6 = run_rule_share_shift(conn)
        r7 = run_rule_related_soe_and_agency(conn)
        real_procs = [dict(r) for r in conn.execute("SELECT * FROM v_procurement_winner_penetration").fetchall()]
    finally:
        conn.close()

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    payload = {
        "metadata": {
            "title": "上海市组织架构与公开招投标合规异常分析实测报告（Phase 3.1：含杨浦区 2023–2026 份额突变分析）",
            "generated_at": generated_at,
            "compliance_disclaimer": "本报告全部数据来自公开政务、招投标平台及上市公司公告；输出内容仅为客观关联线索与合规复核优先级提示，不构成对任何单位或个人的违法违纪定性。",
            "signal_counts": {
                "rule1_follow_official": len(r1),
                "rule2_bid_clusters": len(r2),
                "rule3_vacant_ripple": len(r3),
                "rule4_revolving_door": len(r4),
                "rule5_top_cotenure": len(r5),
                "rule6_share_shift_verticals": len(r6),
                "rule7_internal_sasac_awards": len(r7["internal_sasac_awards"]),
                "rule7_agencies_tracked": len(r7["agency_concentration"]),
            },
        },
        "rule1_follow_the_official": r1,
        "rule2_bid_clusters": r2,
        "rule3_vacant_ripple": r3,
        "rule4_revolving_door": r4,
        "rule5_top_cotenure": r5,
        "rule6_share_shift": r6,
        "rule7_related_soe_and_agency": r7,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Render Markdown audit report
    lines = [
        "# 上海市组织架构与公开招投标合规异常分析实测报告（Phase 3.1）",
        "",
        f"> **生成时间**：{generated_at}  ",
        "> **切口范围**：**杨浦区基建与修缮（`dist_yp` / `d_yp_soe` / `d_yp_gzw`，2023–2026）** + 上海城投集团（`soe_cit_ct`，2023–2026）+ 普陀区基建（`dist_pt` / `d_pt_soe`，2026）  ",
        "> **合规声明**：本报告全部数据来自公开政务、招投标平台与上市公司公告；规则输出仅为**可复核的客观关联线索（Audit Leads）**，不代表违法违纪结论。",
        "",
        "## 一、规则命中总览",
        "",
        "| 规则编号 | 规则名称 | 命中/覆盖数 | 说明 |",
        "| --- | --- | :---: | --- |",
        f"| **R1** | 调任跟随 / 前任职主体关联中标复核 | **{len(r1)}** | 跨机构/条线调任人员与新辖区/新机构真实中标企业股权交叉 |",
        f"| **R2** | 同母公司关联投标与跨标段陪标集群 | **{len(r2)}** | 同标段共享实控母公司候选人 + 多标段互为第一/第二候选人 |",
        f"| **R3** | 变动/涉查节点连带复核 | **{len(r3)}** | 当前 11 个空缺/免职/涉查机构及其直接关联的审批/审计节点 |",
        f"| **R4** | 政企互转与市区交流轨迹 | **{len(r4)}** | `v_revolving_door_candidates` 自动识别跨板块/市区调动 |",
        f"| **R5** | 核心机构共事重叠网络（Top 10） | **{len(r5)}** | `v_cotenure_pairs` 计算同机构任职区间重叠天数 |",
        f"| **R6** | 调任前后中标份额突变率（重点：杨浦区 & 城投） | **{len(r6)} 组切口** | 计算调任节点前后各实控集团的金额份额与件数份额变动（Δpp） |",
        f"| **R7** | 同国资委内部关联中标 & 高频招标代理集中度 | **{len(r7['internal_sasac_awards'])} 笔关联 / {len(r7['agency_concentration'])} 家代理** | 监测同级国资委下属企业互为甲乙方与高频代理机构聚集 |",
        "",
        "## 二、R6 重点实测：调任前后中标份额突变率（杨浦区 & 上海城投）",
        "",
    ]

    for sec in r6:
        lines.extend([
            f"### {sec['vertical']}",
            f"- **切分节点**：`{sec['cutoff_date']}` | 调任前：**{sec['pre_window']['count']} 笔**（合计 {sec['pre_window']['total_amount_wan']:,.2f} 万元） vs. 调任后：**{sec['post_window']['count']} 笔**（合计 {sec['post_window']['total_amount_wan']:,.2f} 万元）",
            f"- **口径说明**：{sec['scope_note']}",
            "",
            "| 最终母公司/集团 | 调任前笔数 | 调任前金额(万) | 调任前金额占比 | 调任后笔数 | 调任后金额(万) | 调任后金额占比 | 金额份额突变(Δpp) | 件数份额突变(Δpp) | 信号标签 |",
            "| --- | :---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: | --- |",
        ])
        for g in sec["groups"]:
            lines.append(
                f"| {g['group']} | {g['pre_count']} | {g['pre_amount_wan']:,.2f} | {g['pre_amount_share_pct']:.2f}% | "
                f"{g['post_count']} | {g['post_amount_wan']:,.2f} | {g['post_amount_share_pct']:.2f}% | "
                f"**{g['delta_amount_pp']:+.2f}pp** | {g['delta_count_pp']:+.2f}pp | {g['shift_tag']} |"
            )
        lines.append("")

    lines.extend([
        "## 三、R7 实测：同国资委内部关联中标 & 高频招标代理集中度",
        "",
        "### 3.1 同国资委控制企业互为招标人/中标人",
        "",
    ])
    for ia in r7["internal_sasac_awards"]:
        lines.append(
            f"- **`{ia['proc_id']}`**（{ia['award_date']}）：{ia['project_name']} — 招标人 **{ia['owner_entity_raw']}**，中标人 **{ia['winner_name']}**（金额 **{ia['amount_wan_rmb']:,.2f} 万元**），双方同受 **{ia['sasac_org']}** 控制（来源：{ia['source']}）。"
        )
    lines.extend([
        "",
        "### 3.2 高频招标代理机构集中度（按区域/切口聚合）",
        "",
        "| 招标代理机构 | 所属切口 | 代理标段数 | 代理总金额(万元) | 关联标段 |",
        "| --- | --- | :---: | ---: | --- |",
    ])
    for ag in r7["agency_concentration"]:
        lines.append(
            f"| {ag['agency_name']} | {ag['scope_area']} | {ag['tender_count']} | {ag['total_amount_wan']:,.2f} | {ag['proc_list']} |"
        )

    lines.extend([
        "",
        "## 四、R1 实测结果：调任跟随 / 前任职主体关联中标（Follow-the-Official）",
        "",
    ])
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
        "## 五、R2 实测结果：同母公司关联投标与跨标段陪标集群（Bid-Rigging Cluster）",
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
        "## 六、R3 变动/涉查机构连带复核清单",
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
        f"## 七、全量真实公开招投标底表（共 {len({r['proc_id'] for r in real_procs})} 笔，{len(real_procs)} 条投标记录）",
        "",
        "| 编号 | 项目名称 | 归口/辖区 | 日期 | 排名 | 投标/中标企业 | 最终母公司 | 报价/中标额(万元) |",
        "| --- | --- | --- | :---: | :---: | --- | --- | ---: |",
    ])
    for r in real_procs:
        area = r["district_short"] or r["owner_org_short"]
        lines.append(
            f"| `{r['proc_id']}` | {r['project_name']} | {area} | {r['award_date']} | #{r['bid_rank']} | {r['bidder_short']} | {r['ultimate_parent'] or '—'} | {r['bid_amount_wan_rmb']} |"
        )

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {OUT_JSON.relative_to(ROOT_DIR)} and {OUT_MD.relative_to(ROOT_DIR)}")
    print("Rule signal counts:", payload["metadata"]["signal_counts"])


if __name__ == "__main__":
    main()
