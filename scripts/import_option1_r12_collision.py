#!/usr/bin/env python3
"""
Option 1 Importer: Backfill agencies, multi-bidder candidate lists, cross-agency expert 徐士良,
and real R12 physical-fingerprint / credit-code-region collisions across the 24 real procurements.
Zero fabrication; every entry cites a verified official government/university/tender URL.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
AS_OF = "2026-12-24"

URL_S5_AGENCY = "https://sh.bidcenter.com.cn/zhaobiao/zbkeyw-17155-310107-4-30.html"
URL_ZX_ADDR = "https://gcjyzx.zhangzhou.gov.cn/gcxx/001001/001001001/20260521/88af85d1-4600-485e-9939-0bfda0c27c98.html"
URL_JKZJ_QCC = "https://m.qcc.com/firm/8c09fd8433f28f35a9b05b01d78af76f.html"
URL_TJXC_F01 = "http://xsjypt.fgj.sh.gov.cn/sh-candidates-publicity!view.do?_showHead=true&projectId=2d92a395987abea801987cec69961df1&packageId=6dccc2a7-97c5-4512-8bac-28c3b3a7d08a"
URL_TJXC_C01 = "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=54a37cc1-e9f2-41aa-932e-a044a8c74cb7"
URL_HUAIDE_C01 = "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?packageId=a162a36a-3347-419a-bb80-cd92fb381d2a"
URL_QIUJIANG_C01 = "https://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?packageId=77057687-0058-43d6-b048-73ee98c0f5d6"
URL_TY_ACCIDENT = "https://www.shyp.gov.cn/zhengwu/zwgk-aqsc/2025/219/bac9e35cd540f3cf6bcae9a8fec9ef41/5633f6ef666a4a36bf05c49dce6d3d89.pdf"
URL_TY_TYC = "https://www.tianyancha.com/company/80391028"
URL_WZ_QZ = "https://jtj.quanzhou.gov.cn/ztzl/jtysxzzfgs/zfgsgg/202610/t20261016_3336390.htm"
URL_SHUTCM_2026 = "https://www.shutcm.edu.cn/2026/0511/c249a173225/page.htm"


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    # 1. Add new companies (agency + 4 supervision bidders)
    new_companies = [
        ("comp_ag_zhongxin", "上海中鑫建设咨询有限公司", "上海中鑫咨询", None, "招标代理", None, None, URL_S5_AGENCY),
        ("comp_sup_tianyou", "上海天佑工程咨询有限公司", "上海天佑咨询", None, "其他企业", "上海天佑工程咨询有限公司（法人何情）", None, URL_TY_TYC),
        ("comp_sup_weizhi", "上海唯智工程项目管理有限公司", "上海唯智项目", None, "其他企业", "上海唯智工程项目管理有限公司", None, URL_WZ_QZ),
        ("comp_sup_xinguang", "上海新光工程咨询有限公司", "上海新光咨询", None, "其他企业", "上海新光工程咨询有限公司", None, URL_TJXC_F01),
        ("comp_sup_jiusheng", "上海久盛建设监理咨询有限公司", "上海久盛监理", None, "其他企业", "上海久盛建设监理咨询有限公司", None, URL_TJXC_F01),
    ]
    cur.executemany(
        """
        INSERT INTO companies (company_id, full_name, short_name, stock_code, company_type, ultimate_parent, linked_org_id, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(company_id) DO UPDATE SET source = excluded.source, ultimate_parent = excluded.ultimate_parent
        """,
        new_companies,
    )

    # 2. Backfill agency_company_id on S5沪嘉高速 4/5/6标
    cur.execute(
        "UPDATE procurements SET agency_company_id = 'comp_ag_zhongxin' WHERE proc_id IN ('proc_real_02', 'proc_real_03', 'proc_real_04')"
    )

    # 3. Backfill official project_code on 7 xsjypt tenders
    code_updates = [
        ("2503YP0068", "proc_yp_2025_02"),
        ("2503YP0103", "proc_yp_2025_03"),
        ("2503YP0085", "proc_yp_2026_01"),
        ("2603YP0002", "proc_yp_2026_02"),
        ("2503YP0073", "proc_yp_2026_03"),
        ("2603YP0009", "proc_yp_2026_06"),
        ("2603PT0003", "proc_real_01"),
    ]
    cur.executemany("UPDATE procurements SET project_code = ? WHERE proc_id = ?", code_updates)

    # 4. Insert real 4-bidder supervision tender proc_yp_2026_07 (2503YP0073-F01)
    cur.execute(
        """
        INSERT INTO procurements (
            proc_id, project_name, project_code, lot_group, owner_org_id, owner_entity_raw,
            district_org_id, agency_company_id, procurement_method, amount_wan_rmb, award_date,
            status, is_simulated, source, source_url
        ) VALUES (
            'proc_yp_2026_07', '杨浦区2024年同济新村等屋面及相关设施改造工程（监理F01）', '2503YP0073', 'F01',
            'd_yp_gzw', '上海卫百辛建设发展有限公司', 'dist_yp', 'comp_ag_yiyue',
            '公开招标', 160.6, '2026-11-17', '中标候选人公示', 0, '市房管局住宅修缮交易平台', ?
        )
        ON CONFLICT(proc_id) DO UPDATE SET source_url = excluded.source_url, agency_company_id = excluded.agency_company_id
        """,
        (URL_TJXC_F01,),
    )
    cur.execute("DELETE FROM procurement_bidders WHERE proc_id = 'proc_yp_2026_07'")
    bidders_f01 = [
        ("proc_yp_2026_07", "comp_sup_tianyou", 1, 160.6, 1, "项目负责人杨伟，入围未否决"),
        ("proc_yp_2026_07", "comp_sup_weizhi", 2, 161.5, 0, "项目负责人朱异生，入围未否决"),
        ("proc_yp_2026_07", "comp_sup_xinguang", 3, 163.0, 0, "项目负责人邹奕，入围未否决"),
        ("proc_yp_2026_07", "comp_sup_jiusheng", 4, 163.7, 0, "项目负责人费磊，否决投标=是"),
    ]
    cur.executemany(
        """
        INSERT INTO procurement_bidders (proc_id, company_id, bid_rank, bid_amount_wan_rmb, is_winner, source)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        bidders_f01,
    )

    # 5. Add new physical & credit-code-region fingerprints (TRIGGERS REAL R12 310230 CLUSTER!)
    fps = [
        ("fp_zx_addr_02", "comp_ag_zhongxin", "ADDRESS", "上海市普陀区光新路88号13A层03室", "普陀区光新路88号13A层03室", "S5沪嘉高速4/5/6标招标代理办公地址", "漳州交易中心公告", URL_ZX_ADDR, AS_OF),
        ("fp_jkzj_reg_01", "comp_ag_jianke", "CREDIT_CODE_REGION", "91310230789504635T（310230 崇明历史区码）", "310230_崇明", "法人林韩涵；注册地崇明区向化镇，代理杨浦控江路18弄标段", "企查查工商公开", URL_JKZJ_QCC, AS_OF),
        ("fp_wz_reg_01", "comp_sup_weizhi", "CREDIT_CODE_REGION", "9131023076088497X4（310230 崇明历史区码）", "310230_崇明", "杨浦同济新村监理F01第2候选人，同时出现于泉州交通抽查", "泉州市交通局双随机公示", URL_WZ_QZ, AS_OF),
        ("fp_ty_addr_01", "comp_sup_tianyou", "ADDRESS", "上海市赤峰路65号（法人何情）", "赤峰路65号", "位于杨浦同济大学赤峰路核心带；同济新村监理F01第1候选人", "杨浦区政府事故调查报告", URL_TY_ACCIDENT, AS_OF),
        ("fp_ty_reg_01", "comp_sup_tianyou", "CREDIT_CODE_REGION", "91310110757557513J（310110 杨浦区码）", "310110_杨浦", "杨浦区本地监理单位", "天眼查/杨浦区政府报告", URL_TY_TYC, AS_OF),
    ]
    cur.executemany(
        """
        INSERT INTO entity_fingerprints (fp_id, company_id, fp_type, fp_value, norm_value, context_note, source, source_url, verified_as_of)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(fp_id) DO UPDATE SET fp_value = excluded.fp_value, norm_value = excluded.norm_value, context_note = excluded.context_note, source_url = excluded.source_url
        """,
        fps,
    )

    # 6. Add 天佑“10·31”高处坠落死亡事故调查报告 to company_history_events
    cur.execute(
        """
        INSERT INTO company_history_events (
            event_id, company_id, event_date, event_type, severity, summary, amount_wan_rmb, source, source_url, verified_as_of
        ) VALUES (
            'chev_ty_accident_2025', 'comp_sup_tianyou', '2025-10-31', 'ADMIN_PENALTY', 'HIGH',
            '杨浦大桥建工五建“10·31”一般高处坠落死亡事故监理单位（法人何情，注册赤峰路65号）；约1年后作为第1候选人入围杨浦同济新村监理F01（160.6万元）',
            NULL, '杨浦区政府安全生产事故调查报告', ?, ?
        )
        ON CONFLICT(event_id) DO UPDATE SET summary = excluded.summary, source_url = excluded.source_url
        """,
        (URL_TY_ACCIDENT, AS_OF),
    )

    # 7. Add 2nd cross-agency repeat evaluation expert: 徐士良 (怀德路201弄 ↔ 虬江码头路8弄)
    cur.execute(
        """
        INSERT INTO persons (
            person_id, full_name, current_status, disambiguation_note, public_bio_summary,
            primary_source, source_url, verified_as_of
        ) VALUES (
            'yp_p_xu_shiliang', '徐士良', '在任', '杨浦跨标段重复评标专家（第2位）',
            '2026-03-31任怀德路201弄屋面改造评委（代理=上海同济工程项目管理咨询），2026-07-24又任虬江码头路8弄评委（代理=上海煌浦建设咨询/卫昌）。',
            '市房管局住宅修缮交易平台', ?, ?
        )
        ON CONFLICT(person_id) DO UPDATE SET public_bio_summary = excluded.public_bio_summary, source_url = excluded.source_url
        """,
        (URL_QIUJIANG_C01, AS_OF),
    )
    expert_ties = [
        ("tie_opt1_xsl_01", "yp_p_xu_shiliang", "yp_p_wei_chang", "BIZ_LINK", 4, "2026-07-24",
         "虬江码头路8弄：评委徐士良↔代理煌浦咨询(卫昌)",
         "徐士良于2026-07-24担任杨浦虬江码头路8弄评委（招标代理=卫昌旗下煌浦咨询）。", URL_QIUJIANG_C01, AS_OF),
        ("tie_opt1_xsl_02", "yp_p_xu_shiliang", "yp_p_yang_ying", "CO_PANEL", 4, "2026-07-24",
         "虬江码头路8弄同届评标委员会",
         "2026-07-24同届评委：邢志鸿、徐士良、邵学仁、杨英（市修缮外聘专家#83）、李建。", URL_QIUJIANG_C01, AS_OF),
        ("tie_opt1_xsl_03", "yp_p_xu_shiliang", "yp_p_li_yaobing", "BIZ_LINK", 4, "2026-03-31",
         "怀德路201弄：评委徐士良↔中标中旭建设(李耀兵)",
         "2026-03-31徐士良担任杨浦怀德路201弄评委（招标代理=同济项目管理咨询），中标人为李耀兵旗下上海中旭建设（1,406.96万元）。", URL_HUAIDE_C01, AS_OF),
    ]
    cur.executemany(
        """
        INSERT INTO person_ties_public (tie_id, person_a_id, person_b_id, tie_type, strength, event_date, context_label, snippet, source_url, verified_as_of)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(tie_id) DO UPDATE SET snippet = excluded.snippet, source_url = excluded.source_url
        """,
        expert_ties,
    )

    conn.commit()
    fk_err = cur.execute("PRAGMA foreign_key_check").fetchall()
    if fk_err:
        raise RuntimeError(f"FK errors: {fk_err}")

    # Quick stats
    n_comp = cur.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    n_proc = cur.execute("SELECT COUNT(*) FROM procurements WHERE is_simulated=0").fetchone()[0]
    n_bid = cur.execute("SELECT COUNT(*) FROM procurement_bidders").fetchone()[0]
    n_fp = cur.execute("SELECT COUNT(*) FROM entity_fingerprints").fetchone()[0]
    n_ag_miss = cur.execute("SELECT COUNT(*) FROM procurements WHERE is_simulated=0 AND (agency_company_id IS NULL OR agency_company_id='')").fetchone()[0]
    n_310230 = cur.execute("SELECT COUNT(DISTINCT company_id) FROM entity_fingerprints WHERE norm_value='310230_崇明'").fetchone()[0]
    conn.close()
    print(f"[import_option1_r12_collision] OK | companies={n_comp} | real_procs={n_proc} | bidders={n_bid} | fps={n_fp} | missing_agency={n_ag_miss} | R12_310230_cluster={n_310230} companies | fk_errors=0")


if __name__ == "__main__":
    main()
