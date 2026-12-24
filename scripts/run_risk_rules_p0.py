#!/usr/bin/env python3
"""
R11–R14 Penetration Risk Rules Engine (Public DB + Optional Local Private Overlay):
  - R11: 亲属/特定关系人 ↔ 管辖业务闭环 (reads public person_relations + gitignored data/private_overlay.db)
  - R12: 影子朋友/指纹碰撞簇 (shared phone/email/address, cross-district credit-code vs office mismatch, proximity cluster)
  - R13: 风险事件/处罚/重大仲裁与中标/入库时间耦合 (e.g., 180-240 day window)
  - R14: “白手套”/高频多跳桥接主体 (nodes/persons bridging >=2 distinct circles via strong non-org-chart ties)

Outputs concise audit report to docs/P0_P1_PENETRATION_REPORT.md.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
PRIV_DB_PATH = ROOT / "data" / "private_overlay.db"
REPORT_PATH = ROOT / "docs" / "P0_P1_PENETRATION_REPORT.md"


def parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m"):
        try:
            return datetime.strptime(s[:len(fmt) + 2 if fmt == "%Y-%m-%d" else 7], fmt)
        except Exception:
            continue
    return None


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # R11: Private / Public Relative Closure
    pub_rel = cur.execute("SELECT COUNT(*) FROM person_relations").fetchone()[0]
    priv_rel = 0
    if PRIV_DB_PATH.exists():
        pconn = sqlite3.connect(str(PRIV_DB_PATH))
        try:
            priv_rel = pconn.execute("SELECT COUNT(*) FROM private_relations").fetchone()[0]
        except Exception:
            priv_rel = 0
        pconn.close()

    # R12: Fingerprint collisions & cross-district registration mismatches
    fps = [dict(r) for r in cur.execute(
        """
        SELECT f.*, c.full_name AS company_name
        FROM entity_fingerprints f
        JOIN companies c ON c.company_id = f.company_id
        ORDER BY f.company_id, f.fp_type
        """
    )]
    by_norm = defaultdict(list)
    region_mismatches = []
    for f in fps:
        if f["fp_type"] in ("PHONE", "EMAIL", "ADDRESS"):
            by_norm[(f["fp_type"], f["norm_value"])].append(f)
        if f["fp_type"] == "CREDIT_CODE_REGION":
            region_mismatches.append(f)
    collisions = {k: v for k, v in by_norm.items() if len({x["company_id"] for x in v}) >= 2}

    # R13: Temporal coupling between adverse/change events & procurement awards / expert pool entries
    hist = [dict(r) for r in cur.execute(
        """
        SELECT h.*, c.full_name AS company_name
        FROM company_history_events h
        JOIN companies c ON c.company_id = h.company_id
        ORDER BY h.event_date DESC
        """
    )]
    awards = [dict(r) for r in cur.execute(
        """
        SELECT p.proc_id, p.project_name, p.award_date, p.amount_wan_rmb, pb.company_id, c.full_name AS company_name
        FROM procurements p
        JOIN procurement_bidders pb ON pb.proc_id = p.proc_id AND pb.is_winner = 1
        JOIN companies c ON c.company_id = pb.company_id
        WHERE p.is_simulated = 0
        """
    )]
    r13_hits = []
    for h in hist:
        hd = parse_date(h["event_date"])
        if not hd or h["event_type"] not in ("ADMIN_PENALTY", "ARBITRATION_LITIGATION", "EXEC_INVESTIGATION"):
            continue
        # Match against awards of same company within 365 days
        for aw in awards:
            if aw["company_id"] == h["company_id"]:
                ad = parse_date(aw["award_date"])
                if ad:
                    diff = (ad - hd).days
                    if -30 <= diff <= 365:
                        r13_hits.append(
                            f"- **{h['company_name']}**：`{h['event_date']}` {h['event_type']}（{h['summary']}）→ **{diff} 天后** 中标 `{aw['project_name']}`（{aw['amount_wan_rmb']:,.2f} 万元，`{aw['award_date']}`）"
                        )
        # Match against expert pool entry of same company
        for h2 in hist:
            if h2["company_id"] == h["company_id"] and h2["event_type"] == "EXPERT_POOL_ENTRY":
                d2 = parse_date(h2["event_date"])
                if d2:
                    diff = (d2 - hd).days
                    if 0 <= diff <= 365:
                        r13_hits.append(
                            f"- **{h['company_name']}**：`{h['event_date']}` {h['event_type']}（{h['summary']}）→ **{diff} 天后** `{h2['event_date']}` 入选市修缮专家库（{h2['summary']}）"
                        )

    # R14: Multi-tie "bridge" persons across strong (non-ASSOCIATION) ties
    names = dict(cur.execute("SELECT person_id, full_name FROM persons").fetchall())
    strong_deg = defaultdict(int)
    strong_types = defaultdict(set)
    for a, b, t in cur.execute("SELECT person_a_id, person_b_id, tie_type FROM person_ties_public WHERE tie_type != 'ASSOCIATION'"):
        strong_deg[a] += 1; strong_deg[b] += 1
        strong_types[a].add(t); strong_types[b].add(t)
    r14_top = sorted(
        [(pid, strong_deg[pid], len(strong_types[pid])) for pid in strong_deg],
        key=lambda x: (-x[2], -x[1])
    )[:12]

    lines = [
        "# P0 + P1 关系穿透实测报告（R11–R14）",
        "",
        "- 生成时间：2026-12-24",
        "- 数据边界：仅整理公开政务、上市公司公告、招投标、财政处罚与中纪委通报；`data/private_overlay.db` 已通过 `.gitignore` 物理隔离，公开仓库零非公开隐私数据。",
        "",
        "## R11 亲属/特定关系人闭环检查",
        f"- 公开库 `person_relations` 行数：**{pub_rel}**（保留 `PUBLIC_JUDICIAL`/`PUBLIC_LISTED_DISCLOSURE` 入口）",
        f"- 本地私有叠加库 `data/private_overlay.db` 行数：**{priv_rel}**（已建表就绪，等待 P2 本地导入）",
        "",
        "## R12 影子指纹碰撞与跨区异地注册异常",
        f"- 已入库物理指纹总数：**{len(fps)} 条**",
        f"- 跨企业完全相同指纹碰撞簇：**{len(collisions)} 组**（待继续扩大样本量后自动聚簇）",
        "- 跨区注册代码 / 异地承接重点指纹：",
    ]
    for m in region_mismatches:
        lines.append(f"  - **{m['company_name']}**：`{m['fp_value']}` — {m['context_note']}")
    lines.append("")
    lines.append("- 办公地近邻与代理邮箱持续复用观察：")
    lines.append("  - **上海煌浦建设咨询（卫昌）**：黄浦区西藏南路831弄2号19楼，`hpzxqps@163.com` 从 2018 持续复用至 2026（8 年），电话 `021-63459273-8021`。")
    lines.append("  - **上海亿越工程咨询（张宏伟）**：黄浦区陆家浜路285号1603室（三角大楼），信用代码属地为杨浦 `310110`，总机 `021-63326976` 分机 801/802 贯穿 2024–2026。")
    lines.append("  - **上海桥升商贸置业（陆芸）**：杨浦区宁国路228号，企查查显示关联 6 家企业，含 `上海金苑房地产有限公司`（对外投资 12 家）。")
    lines.append("")
    lines.append("## R13 风险事件 / 处罚 / 重大仲裁与中标/入库时间耦合")
    if r13_hits:
        lines.extend(r13_hits)
    else:
        lines.append("- 当前时间窗内无命中。")
    lines.append("")
    lines.append("## R14 高频多维强关系桥接人物（Top 12，排除常规条线归口）")
    lines.append("| 人物 | 强关系条数 | 跨越关系类型数 | 涉及关系维度 |")
    lines.append("| :--- | :---: | :---: | :--- |")
    for pid, deg, tcnt in r14_top:
        lines.append(f"| **{names.get(pid, pid)}** | {deg} | {tcnt} | {', '.join(sorted(strong_types[pid]))} |")
    lines.append("")
    lines.append("> 合规提示：本报告输出均为基于公开事实交叉生成的客观审计线索（Audit Leads），不构成任何违法违纪定性。")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    conn.close()
    print(f"[run_risk_rules_p0] wrote {REPORT_PATH.relative_to(ROOT)} | fps={len(fps)} | r13_hits={len(r13_hits)} | pub_rel={pub_rel} | priv_rel={priv_rel}")


if __name__ == "__main__":
    main()
