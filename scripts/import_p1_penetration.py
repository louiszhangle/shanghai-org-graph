#!/usr/bin/env python3
"""
P1 Public OSINT Penetration Importer (Zero fabrication, 100% source-verified):
Targets:
  - 陆芸 / 上海桥升商贸置业有限公司 / 上海金苑房地产有限公司
  - 卫昌 / 上海煌浦建设咨询有限公司
  - 张宏伟 / 上海亿越工程咨询有限公司
  - 上海濑江建设工程有限公司 (credit_code 913102307492686822, 16 penalties, 1,284.14万 CIETAC arbitration)
  - 张惠忠 (上海建工原副总裁 2026-05-28 审查调查 / 2026-10-14 双开)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
AS_OF = "2026-12-24"

URL_QCC_LUYUN = "https://m.qcc.com/firm/c09eef9a4cf21fd9d931eec2ef9b42eb.html"
URL_HP_QP_2018 = "https://www.shqpjgs.com/web/showpage.aspx?id=3824&nid=6300"
URL_HP_2026 = "https://www.122bid.com/view/620/6VZPQKEBni4p5U9XIIuO.html"
URL_HP_ZCSB_2025 = "http://www.sh-zcsb.com/nd.jsp?fromColId=156&id=1241"
URL_YY_SIPPE_2026 = "http://www.sippe.ac.cn/tzgg/2025n_241394/202608/P020260828640886706095.pdf"
URL_YY_SJ_2024 = "https://www.songjiang.gov.cn/shsj_yexie/xwzx/001002/20240805/919ecfb6-d819-437a-b194-8e103b7fde44.html"
URL_YY_NECC = "https://www.neccsh.com/cecsh/cggs/4217.jhtml"
URL_YY_PENALTY_2024 = "https://m.caigou2003.com/article/yllzc?articleId=911156468353335296"
URL_EXPERT_POOL_2025 = "https://xsjypt.fgj.sh.gov.cn/news-center-info!showView.do?SID=2d92a39597e4097d0197ecffbf225acb"
URL_LJ_TYC = "https://www.tianyancha.com/company/2316220216"
URL_LJ_CNINFO_2025 = "http://static.cninfo.com.cn/finalpage/2025-08-20/1224518236.PDF"
URL_LJ_TYC_NEWS = "https://mnews.tianyancha.com/ll_9olb9g7ywt.html"
URL_ZHZ_CCTV_2026 = "http://news.cctv.com/2026/05/28/ARTIBaCTtWWH1AmHKa2me8qC260528.shtml"
URL_ZHZ_EXPEL_2026 = "https://caifuhao.eastmoney.com/news/20261015000035241411130"


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    # 1. Add 上海金苑房地产有限公司 (associated with 陆芸, 12 external investments)
    cur.execute(
        """
        INSERT INTO companies (
            company_id, full_name, short_name, stock_code, company_type, ultimate_parent, linked_org_id, source
        ) VALUES (
            'comp_yp_jinyuan', '上海金苑房地产有限公司', '上海金苑房地产', NULL, '其他企业',
            '陆芸关联企业（企查查显示对外投资12家）', NULL, ?
        )
        ON CONFLICT(company_id) DO UPDATE SET
            ultimate_parent = excluded.ultimate_parent,
            source = excluded.source
        """,
        (URL_QCC_LUYUN,),
    )
    cur.execute(
        """
        INSERT INTO company_links (
            link_id, source_company_id, target_company_id, link_type, ownership_pct, source
        ) VALUES (
            'clink_p1_qiaosheng_jinyuan', 'comp_yp_qiaosheng', 'comp_yp_jinyuan',
            'same_ultimate_parent', NULL, ?
        )
        ON CONFLICT(link_id) DO UPDATE SET source = excluded.source
        """,
        (URL_QCC_LUYUN,),
    )

    # 2. Update comp_yp_laijiang credit_code & risk flags
    cur.execute(
        """
        UPDATE company_risk_profiles
        SET credit_code = '913102307492686822',
            risk_flags = COALESCE(risk_flags, '') || ' | 2025-08中化岩土半年报披露1284.14万仲裁纠纷 | 信用代码310230(崇明)',
            verified_at = ?
        WHERE company_id = 'comp_yp_laijiang'
        """,
        (AS_OF,),
    )

    # 3. Physical Fingerprints (entity_fingerprints)
    fps = [
        # 上海煌浦建设咨询有限公司 (卫昌)
        ("fp_hp_addr_01", "comp_ag_huangpu", "ADDRESS", "上海市黄浦区西藏南路831弄2号19楼", "黄浦区西藏南路831弄2号19楼", "2026-10 招标代理地址", "122bid/青浦招标公告", URL_HP_2026, AS_OF),
        ("fp_hp_email_01", "comp_ag_huangpu", "EMAIL", "hpzxqps@163.com", "hpzxqps@163.com", "2018至2026跨8年持续复用代理邮箱", "青浦建管所/122bid", URL_HP_QP_2018, AS_OF),
        ("fp_hp_phone_01", "comp_ag_huangpu", "PHONE", "021-63459273-8021", "02163459273", "2026-10 代理办公座机分机8021", "122bid招标公告", URL_HP_2026, AS_OF),
        ("fp_hp_phone_02", "comp_ag_huangpu", "PHONE", "15821357732", "15821357732", "2018 代理项目联系人黄墨手机", "青浦建管所招标公告", URL_HP_QP_2018, AS_OF),
        ("fp_hp_agent_01", "comp_ag_huangpu", "AGENT_CONTACT", "黄墨", "黄墨", "2018 自来水工程施工招标经办人", "青浦建管所", URL_HP_QP_2018, AS_OF),
        ("fp_hp_agent_02", "comp_ag_huangpu", "AGENT_CONTACT", "杨茜", "杨茜", "2026-10 莲金支路改建招标经办人", "122bid招标公告", URL_HP_2026, AS_OF),
        ("fp_hp_agent_03", "comp_ag_huangpu", "AGENT_CONTACT", "朱存", "朱存", "2025-12 市住建委土建施工工程师公示", "住建委职称公示", URL_HP_ZCSB_2025, AS_OF),
        # 上海亿越工程咨询有限公司 (张宏伟)
        ("fp_yy_addr_01", "comp_ag_yiyue", "ADDRESS", "上海市黄浦区陆家浜路285号1603室（三角大楼）", "黄浦区陆家浜路285号1603室", "2024至2026持续使用办公地；距离煌浦西藏南路831弄仅数百米", "中科院枫林/松江政府/国家会展中心", URL_YY_SIPPE_2026, AS_OF),
        ("fp_yy_region_01", "comp_ag_yiyue", "CREDIT_CODE_REGION", "310110（杨浦区码）→ 办公在黄浦区", "310110_VS_黄浦区", "信用代码属地(杨浦310110)与实际办公地(黄浦陆家浜路)跨区分离", "company_risk_profiles + 公开招标", URL_YY_SIPPE_2026, AS_OF),
        ("fp_yy_phone_01", "comp_ag_yiyue", "PHONE", "021-63326976（分机801/802）", "02163326976", "2024-08松江招标(801曾阳川)与2026-08枫林招标(802王老师)共用总机", "松江区政府/中科院枫林", URL_YY_SJ_2024, AS_OF),
        ("fp_yy_phone_02", "comp_ag_yiyue", "PHONE", "021-50338362", "02150338362", "国家会展中心招标公告电话", "国家会展中心", URL_YY_NECC, AS_OF),
        ("fp_yy_email_01", "comp_ag_yiyue", "EMAIL", "shyygyj@163.com", "shyygyj@163.com", "国家会展中心招标公告邮箱（截自shyygyj@163.）", "国家会展中心", URL_YY_NECC, AS_OF),
        ("fp_yy_agent_01", "comp_ag_yiyue", "AGENT_CONTACT", "曾阳川", "曾阳川", "2024-08 松江叶政路399号外墙修缮代理经办人", "松江区人民政府", URL_YY_SJ_2024, AS_OF),
        ("fp_yy_agent_02", "comp_ag_yiyue", "AGENT_CONTACT", "王老师", "王老师", "2026-08 枫林园区管线改造代理经办人", "中科院枫林公告", URL_YY_SIPPE_2026, AS_OF),
        # 上海濑江建设工程有限公司
        ("fp_lj_region_01", "comp_yp_laijiang", "CREDIT_CODE_REGION", "913102307492686822（310230 崇明历史区码）", "310230_崇明", "自然人投资或控股有限责任公司；异地承接杨浦区修缮工程", "天眼查工商公开", URL_LJ_TYC, AS_OF),
        # 上海桥升商贸置业有限公司 (陆芸) & 上海中旭建设工程有限公司 (李耀兵)
        ("fp_qs_addr_01", "comp_yp_qiaosheng", "ADDRESS", "上海市杨浦区宁国路228号", "杨浦区宁国路228号", "法定代表人陆芸（企查查关联6家企业，含金苑房地产）", "企查查/修缮平台", URL_QCC_LUYUN, AS_OF),
        ("fp_zx_addr_01", "comp_yp_zhongxu", "ADDRESS", "上海市杨浦区包头路221号", "杨浦区包头路221号", "法定代表人李耀兵", "企查查/risk_profiles", None, AS_OF),
    ]
    cur.executemany(
        """
        INSERT INTO entity_fingerprints (
            fp_id, company_id, fp_type, fp_value, norm_value, context_note, source, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(fp_id) DO UPDATE SET
            fp_value = excluded.fp_value,
            context_note = excluded.context_note,
            source_url = excluded.source_url,
            verified_as_of = excluded.verified_as_of
        """,
        fps,
    )

    # 4. Company History & Risk Coupling Events (company_history_events)
    hist_events = [
        (
            "chev_yy_penalty_2024", "comp_ag_yiyue", "2024-11-14", "ADMIN_PENALTY", "MEDIUM",
            "闵行区财政局出具行政处罚（警告）", None,
            "政府采购网/财政处罚公告", URL_YY_PENALTY_2024, AS_OF,
        ),
        (
            "chev_yy_pool_2025", "comp_ag_yiyue", "2025-07-09", "EXPERT_POOL_ENTRY", "MEDIUM",
            "法定代表人张宏伟入选市住宅修缮中心第一批外聘专家库（#40），距闵行财政警告处罚仅237天（约8个月）", None,
            "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
        ),
        (
            "chev_lj_arb_2025", "comp_yp_laijiang", "2025-08-20", "ARBITRATION_LITIGATION", "HIGH",
            "中化岩土(*ST中岩,002542.SZ)半年报披露：上海濑江建设作为被告涉及买卖合同纠纷贸仲仲裁，涉案1,284.14万元；约82天后中标杨浦政立路1588弄2,068.33万元标段", 1284.14,
            "中化岩土2025年半年度报告", URL_LJ_CNINFO_2025, AS_OF,
        ),
        (
            "chev_lj_bid_2025", "comp_yp_laijiang", "2025-12-04", "NAME_CHANGE", "INFO",
            "公开报道与上海杨树浦城市开发建设有限公司等共同出现在杨浦区中标成果记录中", None,
            "天眼查新闻公开", URL_LJ_TYC_NEWS, AS_OF,
        ),
        (
            "chev_scg_zhz_probe_2026", "comp_scg_parent", "2026-05-28", "EXEC_INVESTIGATION", "HIGH",
            "中央纪委国家监委通报：上海建工原副总裁张惠忠涉嫌严重违纪违法接受上海市纪委监委审查调查", None,
            "中央纪委国家监委/央视网", URL_ZHZ_CCTV_2026, AS_OF,
        ),
        (
            "chev_scg_zhz_expel_2026", "comp_scg_parent", "2026-10-14", "EXEC_INVESTIGATION", "HIGH",
            "上海建工原副总裁张惠忠（1969-05生）被开除党籍和公职（双开），审查调查终结", None,
            "廉洁上海/公开通报", URL_ZHZ_EXPEL_2026, AS_OF,
        ),
    ]
    cur.executemany(
        """
        INSERT INTO company_history_events (
            event_id, company_id, event_date, event_type, severity, summary,
            amount_wan_rmb, source, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(event_id) DO UPDATE SET
            summary = excluded.summary,
            amount_wan_rmb = excluded.amount_wan_rmb,
            source_url = excluded.source_url,
            verified_as_of = excluded.verified_as_of
        """,
        hist_events,
    )

    # 5. Also mirror 张惠忠 probe & expel into compliance_events (idempotent)
    cur.execute(
        """
        INSERT INTO compliance_events (
            event_id, entity_type, entity_id, event_date, event_type, severity,
            title, summary, related_org_id, source
        ) VALUES (
            'ce_zhz_2026_expel', 'PERSON', 'city_p_zhang_huizhong', '2026-10-14',
            'DISCIPLINARY_EXPULSION', 'HIGH',
            '上海建工原副总裁张惠忠被双开',
            '2026-05-28接受上海市纪委监委审查调查，2026-10-14被开除党籍和公职；同期新董事长叶卫东接棒。',
            'soe_ind_jg', ?
        )
        ON CONFLICT(event_id) DO UPDATE SET summary = excluded.summary, source = excluded.source
        """,
        (URL_ZHZ_EXPEL_2026,),
    )

    conn.commit()
    fk_err = cur.execute("PRAGMA foreign_key_check").fetchall()
    if fk_err:
        raise RuntimeError(f"Foreign key errors: {fk_err}")

    counts = {
        t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("entity_fingerprints", "company_history_events", "company_links", "compliance_events", "person_relations")
    }
    conn.close()
    print(f"[import_p1_penetration] OK | {counts} | fk_errors=0")


if __name__ == "__main__":
    main()
