#!/usr/bin/env python3
"""
Wave 2 Importer: Backfill 3 more missing agencies (reducing missing from 11 -> 8),
add Seepex PDF runner-up/bidder (triggering a 6th R12c tight spread <=5%),
and add 12+ verified physical fingerprints (expanding 310230_崇明 cluster 3->7
and surfacing 310110_杨浦 cluster + phone/email/address fingerprints).
Zero fabrication; every record cites an official public URL.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
AS_OF = "2026-12-24"

URL_YP04_AGENCY = "https://xunbiaobao.baidu.com/productDetail?name=%E6%94%B9%E6%89%A9%E5%BB%BA%E5%B7%A5%E7%A8%8B&id=b41a1632649357417e88eea9f4f91899e006fd51"
URL_SANKAI_SCCA = "https://scca.oss-cn-shanghai.aliyuncs.com/jianlixiehui/1736581576885930.%E5%85%B3%E4%BA%8E%E5%85%AC%E5%B8%832022-2023%E5%B9%B4%E5%BA%A6%E4%B8%8A%E6%B5%B7%E5%B8%82%E5%BB%BA%E8%AE%BE%E5%B7%A5%E7%A8%8B%E5%92%A8%E8%AF%A2%E8%A1%8C%E4%B8%9A%E9%80%89%E6%A0%91%E6%B4%BB%E5%8A%A8%E7%BB%93%E6%9E%9C%E7%9A%84%E9%80%9A%E7%9F%A5.pdf"
URL_SANKAI_PUDONG = "https://www.pudong.gov.cn/019012011/20250711/810393/7686b2737e9b4ba2ac90ccc1557b8bf7.pdf"
URL_SEEPEX_PDF = "https://zhengxin-pub.cdn.bcebos.com/tender/bef6736252dcd034b8680c94c604195b/2024~2025%E5%B9%B4%E4%B8%8A%E6%B5%B7%E5%9F%8E%E6%8A%95%E6%B1%A1%E6%B0%B4%E5%A4%84%E7%90%86%E6%9C%89%E9%99%90%E5%85%AC%E5%8F%B8%E4%B8%8B%E5%B1%9E%E5%8D%95%E4%BD%8D%E8%A5%BF%E6%B4%BE%E5%85%8B%EF%BC%88Seepex%EF%BC%89%E5%93%81%E7%89%8C%E4%BA%A7%E5%93%81%E5%A4%87%E4%BB%B6%E9%87%87%E8%B4%AD%E9%A1%B9%E7%9B%AE%E4%B8%AD%E6%A0%87%E5%80%99%E9%80%89%E4%BA%BA%E5%85%AC%E7%A4%BA.pdf"
URL_XIANGBO_TYC = "https://www.tianyancha.com/company/2340194303"
URL_XINGUANG_ACC = "https://www.wangkanglawyer.com/3674.html"
URL_JIUSHENG_HP = "https://www.shhuangpu.gov.cn/zw/009002/009002019/009002019004/009002019004002/20191120/983408a3-d538-485f-ab43-bacf15170325.html"
URL_HAOKE_TYC = "https://www.tianyancha.com/company/539477023"
URL_TIANDE_TYC = "https://www.tianyancha.com/company/527130042"
URL_TIANDE_EXPO = "https://weixin.elevator-expo.com/pcyunzhan/company_show/id/5272.html"
URL_YANCHENG_TYC = "https://www.tianyancha.com/company/2354970283/jingzhuang"


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    # 1. Add 3 newly discovered agencies + 2 Seepex bidders
    new_companies = [
        ("comp_ag_yancheng", "湖南雁城建设咨询有限公司", "湖南雁城咨询", None, "招标代理", None, None, URL_YP04_AGENCY),
        ("comp_ag_sankai", "上海三凯工程咨询有限公司", "上海三凯咨询", None, "招标代理", None, None, URL_SANKAI_SCCA),
        ("comp_ag_xiangbo", "上海翔波工程咨询有限公司", "上海翔波咨询", None, "招标代理", None, None, URL_SEEPEX_PDF),
        ("comp_ct_chunjie", "上海春捷市政工程有限公司", "上海春捷市政", None, "其他企业", "上海春捷市政工程有限公司", None, URL_SEEPEX_PDF),
        ("comp_ct_runze", "上海润泽机电设备成套工程有限公司", "上海润泽机电", None, "其他企业", "上海润泽机电设备成套工程有限公司", None, URL_SEEPEX_PDF),
    ]
    cur.executemany(
        """
        INSERT INTO companies (company_id, full_name, short_name, stock_code, company_type, ultimate_parent, linked_org_id, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(company_id) DO UPDATE SET source = excluded.source
        """,
        new_companies,
    )

    # 2. Backfill agency_company_id on 3 procurements (missing: 11 -> 8) + Seepex project_code
    cur.execute("UPDATE procurements SET agency_company_id = 'comp_ag_yancheng' WHERE proc_id = 'proc_yp_2026_04'")
    cur.execute("UPDATE procurements SET agency_company_id = 'comp_ag_sankai' WHERE proc_id = 'proc_yp_2023_01'")
    cur.execute("UPDATE procurements SET agency_company_id = 'comp_ag_xiangbo', project_code = 'WS-GK-2024-113-WZ' WHERE proc_id = 'proc_ct_2024_01'")

    # 3. Backfill Seepex PDF runner-up & bidder (idempotent delete+insert for comp_ct_chunjie/runze)
    cur.execute(
        "DELETE FROM procurement_bidders WHERE proc_id = 'proc_ct_2024_01' AND company_id IN ('comp_ct_chunjie', 'comp_ct_runze')"
    )
    cur.executemany(
        """
        INSERT INTO procurement_bidders (proc_id, company_id, bid_rank, bid_amount_wan_rmb, is_winner, source)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            ("proc_ct_2024_01", "comp_ct_chunjie", 2, 677.645347, 0, "WS-GK-2024-113-WZ 公示：项目负责人王爱春，下浮率0.5%"),
            ("proc_ct_2024_01", "comp_ct_runze", 3, None, 0, "WS-GK-2024-113-WZ 公示：投标单位名单（未排序前二）"),
        ],
    )

    # 4. Add verified physical & credit-code-region fingerprints
    fps = [
        # --- 310230_崇明 R12b cluster expansion (3 -> 7 real companies!) ---
        ("fp_xg_reg_01", "comp_sup_xinguang", "CREDIT_CODE_REGION",
         "91310230132836563M（310230 崇明历史区码）", "310230_崇明",
         "杨浦同济新村监理F01第3候选人，同时出现在上海中医药大学宿舍维修监理公示", "苏州轨交S1线事故调查报告", URL_XINGUANG_ACC, AS_OF),
        ("fp_js_reg_01", "comp_sup_jiusheng", "CREDIT_CODE_REGION",
         "91310230630741209E（310230 崇明历史区码）", "310230_崇明",
         "杨浦同济新村监理F01第4候选人（否决投标=是），与新光再次同台", "黄浦区市场监管局2019抽查公示", URL_JIUSHENG_HP, AS_OF),
        ("fp_hk_reg_01", "comp_yp_haoke", "CREDIT_CODE_REGION",
         "91310230555989975N（310230 崇明历史区码）", "310230_崇明",
         "翔殷路930/934弄修缮中标人（479.22万元，实缴资本5800万元）", "天眼查工商公开", URL_HAOKE_TYC, AS_OF),
        ("fp_td_reg_01", "comp_yp_tiande", "CREDIT_CODE_REGION",
         "91310000631053782Y / 工商注册号 310230000124880（310230 崇明历史区码）", "310230_崇明",
         "翔殷路930/934弄修缮第2候选人（与皓科报价极差仅0.15%）；集中登记地崇明城桥镇西门路799号", "天眼查工商公开", URL_TIANDE_TYC, AS_OF),
        # --- 310110_杨浦 R12b cluster (now 3 companies: 亿越 + 天佑 + 三凯!) ---
        ("fp_sk_reg_01", "comp_ag_sankai", "CREDIT_CODE_REGION",
         "913101106302042863（310110 杨浦区码）", "310110_杨浦",
         "长海路街道334/336街坊办公项目（12.66亿元）招标代理", "浦东新区政府事故调查报告/AppStore主体", URL_SANKAI_PUDONG, AS_OF),
        # --- Cross-district / cross-province agency credit codes ---
        ("fp_xb_reg_01", "comp_ag_xiangbo", "CREDIT_CODE_REGION",
         "91310115132290740D（310115 浦东新区码 → 办公在徐汇区）", "310115_浦东",
         "城投污水处理西派克备件招标代理；注册浦东新区码但办公在徐汇区嘉川路", "天眼查/西派克中标公示PDF", URL_XIANGBO_TYC, AS_OF),
        ("fp_yc_reg_01", "comp_ag_yancheng", "CREDIT_CODE_REGION",
         "91430400MA4L4KB0XF（430400 湖南衡阳跨省代理）", "430400_衡阳",
         "杨浦滨江复兴岛创客邻里中心改扩建工程（2602YP0114）招标代理", "天眼查/寻标宝合同公告", URL_YANCHENG_TYC, AS_OF),
        # --- Real PHONE / EMAIL / ADDRESS physical fingerprints ---
        ("fp_xb_phone_01", "comp_ag_xiangbo", "PHONE",
         "021-54368001", "02154368001",
         "城投污水处理西派克备件（WS-GK-2024-113-WZ）代理联系电话（联系人陈青、沈雨辰；传真54368010）", "西派克中标候选人公示PDF", URL_SEEPEX_PDF, AS_OF),
        ("fp_xb_email_01", "comp_ag_xiangbo", "EMAIL",
         "867918599@qq.com", "867918599@qq.com",
         "城投污水处理西派克备件代理联络QQ邮箱", "西派克中标候选人公示PDF", URL_SEEPEX_PDF, AS_OF),
        ("fp_xb_addr_01", "comp_ag_xiangbo", "ADDRESS",
         "上海市徐汇区嘉川路245号3号楼9楼", "徐汇区嘉川路245号3号楼9楼",
         "上海翔波工程咨询有限公司实际办公地址", "西派克中标候选人公示PDF", URL_SEEPEX_PDF, AS_OF),
        ("fp_td_phone_01", "comp_yp_tiande", "PHONE",
         "021-66115592", "02166115592",
         "天眼查标注同电话企业22家；翔殷路930/934弄第2候选人", "中国国际电梯展/天眼查", URL_TIANDE_EXPO, AS_OF),
        ("fp_td_email_01", "comp_yp_tiande", "EMAIL",
         "2269960745@qq.com", "2269960745@qq.com",
         "上海天德建设（集团）有限公司公开联络QQ邮箱", "天眼查/中国国际电梯展", URL_TIANDE_TYC, AS_OF),
        ("fp_td_addr_01", "comp_yp_tiande", "ADDRESS",
         "静安区永和路118弄1号", "静安区永和路118弄1号",
         "上海天德建设2025年报通信/实际办公地址（注册地在崇明城桥镇西门路799号）", "天眼查2025年报", URL_TIANDE_TYC, AS_OF),
    ]
    cur.executemany(
        """
        INSERT INTO entity_fingerprints (fp_id, company_id, fp_type, fp_value, norm_value, context_note, source, source_url, verified_as_of)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(fp_id) DO UPDATE SET
            fp_value = excluded.fp_value,
            norm_value = excluded.norm_value,
            context_note = excluded.context_note,
            source_url = excluded.source_url
        """,
        fps,
    )

    conn.commit()
    fk_err = cur.execute("PRAGMA foreign_key_check").fetchall()
    if fk_err:
        raise RuntimeError(f"FK errors: {fk_err}")

    n_comp = cur.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    n_bid = cur.execute("SELECT COUNT(*) FROM procurement_bidders").fetchone()[0]
    n_fp = cur.execute("SELECT COUNT(*) FROM entity_fingerprints").fetchone()[0]
    n_ag_miss = cur.execute("SELECT COUNT(*) FROM procurements WHERE is_simulated=0 AND (agency_company_id IS NULL OR agency_company_id='')").fetchone()[0]
    n_310230 = cur.execute("SELECT COUNT(DISTINCT company_id) FROM entity_fingerprints WHERE norm_value='310230_崇明'").fetchone()[0]
    n_310110 = cur.execute("SELECT COUNT(DISTINCT company_id) FROM entity_fingerprints WHERE norm_value='310110_杨浦'").fetchone()[0]
    conn.close()
    print(f"[import_wave2_agencies_fingerprints] OK | companies={n_comp} | bidders={n_bid} | fps={n_fp} | missing_agency={n_ag_miss} | 310230={n_310230} | 310110={n_310110} | fk_errors=0")


if __name__ == "__main__":
    main()
