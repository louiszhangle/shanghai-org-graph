#!/usr/bin/env python3
"""
Wave 2 city-wide deep public-circle importer:
- Reuses existing person_ids: 冯昕 (per_0014), 任志坚 (per_0245), 李谦 (per_0111), 王华杰 (per_0136), 王靖 (per_0150).
- Adds 12 verified municipal SOE/district/compliance persons:
  刘纯洁, 胡军 (隧道股份), 周浩 (上海机场集团), 沈广军, 张惠忠 (上海建工, 含原副总裁被查记录),
  张辰, 范春羚, 王锋 (城投控股关联董事), 王岚 (原长宁区长/上海城投/市财政局), 郭芳 (奉贤/普陀/徐汇),
  吕鸣 (虹口区长), 曹立强 (徐汇区委书记).
- Adds verified career_history and person_ties_public entries linking Tunnel Co., Airport Group,
  SCG, Chengtou Holding, Hongkou, Xuhui, Changning, Fengxian, and Huangpu/Putuo.
- Keeps private-reserved `person_relations` strictly at 0 rows.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
AS_OF = "2026-12-23"

URL_STEC_HONGKOU_2026 = "https://www.shanghai.gov.cn/nw15343/20261119/f6bb04f104534ff4a47799c33a5017ca.html"
URL_STEC_AIRPORT_2026 = "https://feng.ifeng.com/c/8yjNNq3iHv8"
URL_STEC_CEEC = "https://wap.stec.net/site/newsdetail/6479"
URL_SCG_2026H1 = "https://money.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?stockid=600170&id=12546250"
URL_SCG_ZHANGHUIZHONG = "http://beijing.creb.com.cn/gs/216178.jhtml"
URL_CTKG_2026_RPT = "https://stockmc.xueqiu.com/202603/600649_20260328_KW2V.pdf"
URL_CTKG_2025_AGM = "http://static.cninfo.com.cn/finalpage/2026-06-11/1225363561.PDF"
URL_CNR_2019 = "http://www.cnr.cn/shanghai/tt/20191016/t20191016_524818233.shtml"
URL_SCG_HONGKOU_2024 = "http://www.scmta.org.cn/images/ueditor/jsp/upload/file/20240329/1711724624590075526.pdf"
URL_SCG_XUHUI_2024 = "http://www.xuhuinews.com/news.php?id=9830"

NEW_PERSONS = [
    (
        "city_p_liu_chunjie", "刘纯洁", None, None, None, "市管国企正职", "在任",
        "隧道股份 党委副书记、总裁",
        "2026年与隧道股份党委书记、董事长葛以衡联袂出席与中国能建、上海机场集团的战略合作签约仪式。",
        "隧道股份官网 / 凤凰网", URL_STEC_AIRPORT_2026, AS_OF,
    ),
    (
        "city_p_hu_jun", "胡军", None, None, None, "市管国企副职", "在任",
        "隧道股份 副总裁",
        "出席隧道股份与中国能建战略合作协议签约仪式（与葛以衡、刘纯洁同框）。",
        "隧道股份官网", URL_STEC_CEEC, AS_OF,
    ),
    (
        "city_p_zhou_hao", "周浩", None, None, None, "市管国企正职", "在任",
        "上海机场集团 党委副书记、总裁",
        "2026-12-09与机场集团董事长冯昕共同见证上海机场集团与隧道股份（葛以衡、刘纯洁）签署战略合作协议。",
        "凤凰网公开报道", URL_STEC_AIRPORT_2026, AS_OF,
    ),
    (
        "city_p_shen_guangjun", "沈广军", None, None, None, "市管国企副职", "在任",
        "上海建工 主管会计工作负责人",
        "上海建工集团股份有限公司2026年半年度报告财务报告声明责任人（与董事长叶卫东同列）。",
        "上海建工(600170)2026半年报", URL_SCG_2026H1, AS_OF,
    ),
    (
        "city_p_zhang_huizhong", "张惠忠", None, "男", None, "市管国企副职", "被查/处分",
        "上海建工 原副总裁（2026-06 公开报道被查）",
        "2026-06-05中国房地产网报道上海建工原副总裁张惠忠被查，同期新董事长叶卫东接棒。",
        "中国房地产网", URL_SCG_ZHANGHUIZHONG, AS_OF,
    ),
    (
        "city_p_zhang_chen", "张辰", None, None, None, "市管国企高管", "在任",
        "城投控股(600649) 关联董事",
        "城投控股2025年度日常关联交易公告中作为关联董事回避表决（与任志坚、范春羚、王锋同列）。",
        "城投控股(600649)公告", URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "city_p_fan_chunling", "范春羚", None, "女", None, "市管国企高管", "在任",
        "城投控股(600649) 关联董事",
        "城投控股2025年度日常关联交易公告中作为关联董事回避表决（与张辰、任志坚、王锋同列）。",
        "城投控股(600649)公告", URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "city_p_wang_feng", "王锋", None, None, None, "市管国企高管", "在任",
        "城投控股(600649) 关联董事",
        "城投控股2025年度日常关联交易公告中作为关联董事回避表决（与张辰、任志坚、范春羚同列）。",
        "城投控股(600649)公告", URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "city_p_wang_lan", "王岚", None, "女", None, "正厅局级", "调离/升任",
        "原长宁区区长 / 曾任上海城投副总经济师、市财政局副局长",
        "央广网2019报道：曾任上海市城市建设投资开发总公司副总经济师兼资金财务部总经理、上海市财政局副局长、世纪出版集团总裁，后任长宁区代区长。",
        "央广网公开履历报道", URL_CNR_2019, AS_OF,
    ),
    (
        "city_p_guo_fang", "郭芳", None, "女", None, "正厅局级", "调离/升任",
        "原奉贤区区长 / 曾任普陀、徐汇、黄浦、松江多区及市生态环境局",
        "央广网2019报道：曾在松江、黄浦、普陀、徐汇等多区工作（任普陀统战部长、徐汇组织部长/副书记）及市生态环境局党组书记，后任奉贤区区长。",
        "央广网公开履历报道", URL_CNR_2019, AS_OF,
    ),
    (
        "city_p_lv_ming", "吕鸣", None, "男", None, "正厅局级", "在任",
        "虹口区 党委副书记、区长",
        "2024-03-12与虹口区委书记李谦会见上海建工董事长杭迎伟、总裁叶卫东并签署区企合作备忘录。",
        "上海市建设机械行业协会公开简报", URL_SCG_HONGKOU_2024, AS_OF,
    ),
    (
        "city_p_cao_liqiang", "曹立强", None, "男", None, "正厅局级", "在任",
        "徐汇区 区委书记",
        "2024-09-11与上海建工董事长杭迎伟、总裁叶卫东共同出席徐汇区与上海建工战略合作协议签约仪式。",
        "徐汇区融媒体公开报道", URL_SCG_XUHUI_2024, AS_OF,
    ),
]

NEW_CAREERS = [
    (
        "car_city_w2_01", "city_p_wang_lan", None, "上海城投（集团）有限公司", "市属国企",
        "副总经济师、资金财务部总经理", "市管国企中层/高管", 0, None, "unknown", None, "unknown",
        "已卸任", "企转政", "曾任城投总公司副总经济师、资金财务部总经理，后转任市财政局副局长。",
        "央广网公开履历报道", URL_CNR_2019, AS_OF, None,
    ),
    (
        "car_city_w2_02", "city_p_wang_lan", None, "上海市财政局", "党政机关",
        "副局长", "副厅局级", 0, None, "unknown", None, "unknown",
        "已卸任", "平级跨部门", "从上海城投转任市财政局副局长，后转任世纪出版集团总裁、长宁区长。",
        "央广网公开履历报道", URL_CNR_2019, AS_OF, None,
    ),
    (
        "car_city_w2_03", "city_p_guo_fang", None, "上海市徐汇区人民政府", "党政机关",
        "区委常委、组织部部长、区委副书记", "副厅局级", 0, None, "unknown", None, "unknown",
        "已卸任", "跨区调任", "曾在松江、黄浦、普陀、徐汇等多区任职，后赴市生态环境局及奉贤区。",
        "央广网公开履历报道", URL_CNR_2019, AS_OF, None,
    ),
    (
        "car_city_w2_04", "city_p_zhang_huizhong", None, "上海建工集团股份有限公司", "市属国企",
        "副总裁", "市管国企副职", 0, None, "unknown", "2026-06", "month",
        "被查免职", "免职/涉查", "2026-06公开报道被查。",
        "中国房地产网", URL_SCG_ZHANGHUIZHONG, AS_OF, None,
    ),
]

NEW_TIES = [
    # Tunnel Co. <-> Hongkou <-> Airport Group
    (
        "tie_city_w2_01", "per_0174", "per_0111", "CO_APPEARANCE", 4, "2026-11-18",
        "虹口区与隧道股份战略合作签约",
        "2026-11-18虹口区委书记李谦与隧道股份党委书记、董事长葛以衡出席战略合作协议签约仪式。",
        URL_STEC_HONGKOU_2026, AS_OF,
    ),
    (
        "tie_city_w2_02", "per_0174", "city_p_liu_chunjie", "CO_TENURE", 5, "2026-12-09",
        "隧道股份董事长↔总裁搭档",
        "葛以衡（党委书记、董事长）与刘纯洁（党委副书记、总裁）联袂出席与中国能建、上海机场集团签约。",
        URL_STEC_AIRPORT_2026, AS_OF,
    ),
    (
        "tie_city_w2_03", "city_p_liu_chunjie", "city_p_hu_jun", "CO_TENURE", 4, "2026",
        "隧道股份经营班子",
        "刘纯洁（总裁）与胡军（副总裁）共同出席隧道股份与中国能建战略合作签约。",
        URL_STEC_CEEC, AS_OF,
    ),
    (
        "tie_city_w2_04", "per_0174", "per_0014", "CO_APPEARANCE", 4, "2026-12-09",
        "隧道股份↔上海机场集团战略签约",
        "2026-12-09葛以衡（隧道股份董事长）与冯昕（机场集团董事长）见证签署战略合作协议。",
        URL_STEC_AIRPORT_2026, AS_OF,
    ),
    (
        "tie_city_w2_05", "city_p_liu_chunjie", "city_p_zhou_hao", "CO_APPEARANCE", 4, "2026-12-09",
        "隧道股份↔上海机场集团战略签约",
        "2026-12-09刘纯洁（隧道股份总裁）与周浩（机场集团总裁）共同见证签约。",
        URL_STEC_AIRPORT_2026, AS_OF,
    ),
    (
        "tie_city_w2_06", "per_0014", "city_p_zhou_hao", "CO_TENURE", 5, "2026-12-09",
        "上海机场集团党政一把手搭档",
        "冯昕（党委书记、董事长）与周浩（党委副书记、总裁）共同出席隧道股份战略签约。",
        URL_STEC_AIRPORT_2026, AS_OF,
    ),
    # SCG governance & compliance audit lead
    (
        "tie_city_w2_07", "per_0026", "city_p_shen_guangjun", "CO_TENURE", 4, "2026-08-27",
        "上海建工2026半年报责任高管",
        "叶卫东（董事长/公司负责人）与沈广军（主管会计工作负责人）共同签署2026半年报财务声明。",
        URL_SCG_2026H1, AS_OF,
    ),
    (
        "tie_city_w2_08", "per_0026", "city_p_zhang_huizhong", "CO_TENURE", 4, "2026-06-05",
        "上海建工新董事长↔原副总裁（涉查）",
        "2026-06-05报道上海建工原副总裁张惠忠被查，同期新董事长叶卫东接棒。",
        URL_SCG_ZHANGHUIZHONG, AS_OF,
    ),
    # Chengtou Holding (600649) related-party directors
    (
        "tie_city_w2_09", "per_0119", "city_p_zhang_chen", "CO_TENURE", 4, "2026-03-28",
        "城投集团法人↔城投控股关联董事",
        "城投控股2025年度日常关联交易公告中关联董事张辰、任志坚、范春羚、王锋回避表决，城投集团法人杭迎伟。",
        URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "tie_city_w2_10", "per_0245", "city_p_zhang_chen", "CO_TENURE", 4, "2026-03-28",
        "城投控股回避表决关联董事同列",
        "城投控股(600649)公告：关联董事张辰、任志坚、范春羚、王锋同列回避表决。",
        URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "tie_city_w2_11", "per_0245", "city_p_fan_chunling", "CO_TENURE", 4, "2026-03-28",
        "城投控股回避表决关联董事同列",
        "城投控股(600649)公告：关联董事张辰、任志坚、范春羚、王锋同列回避表决。",
        URL_CTKG_2026_RPT, AS_OF,
    ),
    (
        "tie_city_w2_12", "per_0245", "city_p_wang_feng", "CO_TENURE", 4, "2026-03-28",
        "城投控股回避表决关联董事同列",
        "城投控股(600649)公告：关联董事张辰、任志坚、范春羚、王锋同列回避表决。",
        URL_CTKG_2026_RPT, AS_OF,
    ),
    # District <-> SCG / Chengtou cross-sector historical bridges
    (
        "tie_city_w2_13", "per_0026", "city_p_lv_ming", "CO_APPEARANCE", 4, "2024-03-12",
        "虹口区与上海建工签署区企合作备忘录",
        "2024-03-12上海建工叶卫东、杭迎伟赴虹口与区委书记李谦、区长吕鸣签署合作备忘录。",
        URL_SCG_HONGKOU_2024, AS_OF,
    ),
    (
        "tie_city_w2_14", "per_0111", "city_p_lv_ming", "CO_TENURE", 5, "2024-03-12",
        "虹口区委书记↔区长搭档",
        "李谦（虹口区委书记）与吕鸣（虹口区长）共同出席上海建工合作备忘录签约。",
        URL_SCG_HONGKOU_2024, AS_OF,
    ),
    (
        "tie_city_w2_15", "per_0119", "city_p_cao_liqiang", "CO_APPEARANCE", 4, "2024-09-11",
        "徐汇区与上海建工战略合作签约",
        "2024-09-11杭迎伟、叶卫东与徐汇区委书记曹立强出席战略合作框架协议签约。",
        URL_SCG_XUHUI_2024, AS_OF,
    ),
    (
        "tie_city_w2_16", "per_0026", "city_p_cao_liqiang", "CO_APPEARANCE", 4, "2024-09-11",
        "徐汇区与上海建工战略合作签约",
        "2024-09-11叶卫东与徐汇区委书记曹立强出席战略合作框架协议签约。",
        URL_SCG_XUHUI_2024, AS_OF,
    ),
    (
        "tie_city_w2_17", "city_p_wang_lan", "per_0119", "HANDOVER", 3, "2019-10",
        "上海城投跨体系履历交集",
        "王岚曾任上海城投副总经济师、资金财务部总经理及市财政局副局长，后任长宁区长；与现任城投董事长杭迎伟形成跨期体系交集。",
        URL_CNR_2019, AS_OF,
    ),
    (
        "tie_city_w2_18", "city_p_guo_fang", "per_0168", "CO_TENURE", 3, "2019-10",
        "黄浦/普陀/虹口多区干部交流批次",
        "2019年央广网同期报道郭芳（奉贤区长，原徐汇/普陀/黄浦）与胡广杰（虹口区长，原市住建委/房管/黄浦）履新。",
        URL_CNR_2019, AS_OF,
    ),
]


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    # Update 任志坚 birth_year_month & hometown verified from 2026 AGM PDF
    cur.execute(
        """
        UPDATE persons
        SET birth_year_month = COALESCE(birth_year_month, '1967-06'),
            hometown = COALESCE(hometown, '浙江'),
            updated_at = datetime('now')
        WHERE person_id = 'per_0245'
        """
    )

    cur.executemany(
        """
        INSERT INTO persons (
            person_id, full_name, birth_year_month, gender, hometown, highest_rank,
            current_status, disambiguation_note, public_bio_summary,
            primary_source, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(person_id) DO UPDATE SET
            public_bio_summary = excluded.public_bio_summary,
            source_url = excluded.source_url,
            verified_as_of = excluded.verified_as_of,
            updated_at = datetime('now')
        """,
        NEW_PERSONS,
    )

    cur.executemany(
        """
        INSERT INTO career_history (
            career_id, person_id, org_id, org_name_raw, org_sector, role, role_level,
            is_top_leader, start_date, start_precision, end_date, end_precision,
            tenure_status, move_type, change_note, source, source_url, verified_as_of,
            legacy_tenure_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(career_id) DO UPDATE SET
            change_note = excluded.change_note,
            source_url = excluded.source_url,
            verified_as_of = excluded.verified_as_of
        """,
        NEW_CAREERS,
    )

    cur.executemany(
        """
        INSERT INTO person_ties_public (
            tie_id, person_a_id, person_b_id, tie_type, strength, event_date,
            context_label, snippet, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(tie_id) DO UPDATE SET
            strength = excluded.strength,
            event_date = excluded.event_date,
            context_label = excluded.context_label,
            snippet = excluded.snippet,
            source_url = excluded.source_url,
            verified_as_of = excluded.verified_as_of
        """,
        NEW_TIES,
    )

    conn.commit()
    fk_err = cur.execute("PRAGMA foreign_key_check").fetchall()
    if fk_err:
        raise RuntimeError(f"Foreign key errors: {fk_err}")

    counts = {
        t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("persons", "career_history", "person_ties_public", "person_relations")
    }
    conn.close()
    print(f"[import_city_circle_deep] OK | {counts} | fk_errors=0")


if __name__ == "__main__":
    main()
