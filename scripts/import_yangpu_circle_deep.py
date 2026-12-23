#!/usr/bin/env python3
"""
Idempotent deep "朋友圈" (social/professional circle) importer for Yangpu District:
- Updates pre-Yangpu public career details for 周嵘 (per_0037), 刘晋元 (per_0239), 陆芸 (yp_p_lu_yun).
- Adds 13 newly verified Yangpu-ecosystem persons (reusing existing per_0174 葛以衡).
- Adds 20 verified public ties into person_ties_public with exact official source URLs.
- Keeps private-reserved `person_relations` untouched at 0 rows.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
AS_OF = "2026-12-23"

URL_ZHOUNRONG_2016 = "http://news.ifeng.com/a/20161009/50074454_0.shtml"
URL_LIUJINYUAN_2024 = "http://renshi.people.com.cn/n1/2024/0612/c139617-40254830.html"
URL_LUYUN_QCC = "https://m.qcc.com/firm/c09eef9a4cf21fd9d931eec2ef9b42eb.html"
URL_NDRC_2008 = "https://www.ndrc.gov.cn/xxgk/zcfb/gg/200803/W020190905487766947394.pdf"
URL_ZHENGLI_2025 = "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=7475cc1e-1718-4bb4-967c-5b27b27d5eb4"
URL_QIUJIANG_2026 = "https://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?packageId=77057687-0058-43d6-b048-73ee98c0f5d6"
URL_EXPERT_POOL_2025 = "https://xsjypt.fgj.sh.gov.cn/news-center-info!showView.do?SID=2d92a39597e4097d0197ecffbf225acb"
URL_YIYUE_PENALTY_2024 = "https://m.caigou2003.com/article/yllzc?articleId=911156468353335296"
URL_JINGAN_2016 = "https://www.jingan.gov.cn/govxxgk/JA0/2016-10-28/ae032b7f-a1df-4843-bf66-ba1c0c5582e0.html"
URL_RENSHI_20251222 = "http://renshi.people.com.cn/n1/2025/1222/c139617-40629297.html"
URL_SH_TRAFFIC_2023 = "https://www.shanghai.gov.cn/gwk/search/content/69b0516d414f4f2081df90d9a413fe50"
URL_SCG_TONGJI_2026 = "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-06-16/Detail_241127.htm"
URL_YP_TUNNEL_2025 = "https://www.shyp.gov.cn/shypq/xwzx-ypyw/20250930/491409.html"

NEW_PERSONS = [
    (
        "yp_p_dong_luo", "董珞", "1970-11", "男", None, "市管国企正职", "在任",
        "上海久事集团副总裁 → 2025-12-22 拟任市管企业经理班子正职",
        "中央党校研究生学历；2016年任静安区发改委主任（与时任副区长周海鹰同在环上大国际影视园区管委会）；2025-12-22与杨浦区建管委主任徐明同榜上海市管干部任前公示。",
        "上海市委组织部任前公示 / 静安区政府公开文件", URL_RENSHI_20251222, AS_OF,
    ),
    (
        "yp_p_yang_guangquan", "杨光全", None, "男", None, None, "在任",
        "上海煌浦建设咨询有限公司注册建筑专家 / 评标专家",
        "2008年国家发改委公告登记单位与卫昌同为上海煌浦建设咨询有限公司；2025-11-10担任杨浦区政立路1588弄等屋面改造工程评标委员会成员（招标人上海桥升商贸置业/陆芸，中标人上海濑江建设含16条处罚）。",
        "国家发改委2008公告 / 市房管局修缮交易平台", URL_ZHENGLI_2025, AS_OF,
    ),
    (
        "yp_p_yang_ying", "杨英", None, None, None, None, "在任",
        "上海沪中建设工程造价咨询有限公司 / 市住宅修缮外聘专家#83",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#83）；2026-07-24担任杨浦区虬江码头路8弄屋面改造工程评委（招标代理为卫昌旗下上海煌浦建设咨询）。",
        "市住宅修缮工程质量事务中心 / 修缮交易平台", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_wu_tao", "吴涛", None, None, None, None, "在任",
        "上海建工四建集团有限公司 / 市住宅修缮外聘专家#86",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#86），与#40张宏伟（亿越咨询）、#83杨英（沪中造价）同库；建工四建于2026-12中标杨浦5,121.14万元项目。",
        "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_shen_jie", "沈劼", None, None, None, None, "在任",
        "上海同济工程咨询有限公司 / 市住宅修缮外聘专家#59",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#59），属同济系工程咨询专家。",
        "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_liu_shuang", "刘爽", None, None, None, None, "在任",
        "上海同济工程项目管理咨询有限公司 / 市住宅修缮外聘专家#90",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#90），与#59沈劼同属同济工程咨询系。",
        "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_lu_rongxin", "陆荣欣", None, None, None, None, "在任",
        "上海建科工程咨询有限公司 / 市住宅修缮外聘专家#5",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#5），属上海建科咨询系。",
        "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_zhou_hongbo", "周红波", None, None, None, None, "在任",
        "上海建科咨询集团股份有限公司 / 市住宅修缮外聘专家#27",
        "入选2025-07-09市住宅修缮工程质量事务中心第一批外聘专家名单（#27），与#5陆荣欣同属上海建科咨询系。",
        "市住宅修缮工程质量事务中心公示", URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "yp_p_ye_yuanxin", "叶源新", None, None, None, None, "在任",
        "上海城投集团 / 第二批上海市交通建设市场相关聘任人员",
        "2023-10-10与上海基础工程集团总裁尹宇杰同批出现在上海市政府公开的交通建设市场聘任/专家名单中。",
        "上海市人民政府信息公开", URL_SH_TRAFFIC_2023, AS_OF,
    ),
    (
        "yp_p_lv_peiming", "吕培明", None, None, None, "副厅局级", "在任",
        "同济大学常务副校长",
        "2026-06-15出席上海基础工程集团与同济大学土木工程学院战略合作签约活动。",
        "上海建工基础集团新闻中心", URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "yp_p_chen_xiaoming", "陈晓明", None, None, None, None, "在任",
        "上海建工集团总工程师",
        "2026-06-15出席上海基础工程集团与同济大学土木工程学院战略合作签约活动。",
        "上海建工基础集团新闻中心", URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "yp_p_zhu_jianming", "朱建明", None, None, None, None, "在任",
        "上海建工集团副总工程师",
        "2026-06-15出席上海基础工程集团与同济大学土木工程学院战略合作签约活动。",
        "上海建工基础集团新闻中心", URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "yp_p_zhu_wei", "朱玮", None, None, None, None, "在任",
        "杨浦政立路1588弄屋面改造工程评标委员会成员",
        "2025-11-10与周翔、杨光全共同担任杨浦区政立路1588弄等屋面及相关设施改造工程评标委员会成员。",
        "市房管局修缮交易平台", URL_ZHENGLI_2025, AS_OF,
    ),
]

NEW_CAREERS = [
    (
        "car_yp_deep_01", "per_0037", None, "上海市交通委员会", "党政机关",
        "办公室主任", "正县处级", 0, None, "unknown", "2016-10", "month",
        "已卸任", "跨区调任", "2016-10拟推荐为虹口区副区长人选，此前任市交委办公室主任。",
        "2016-10-08 上海市委组织部任前公示", URL_ZHOUNRONG_2016, AS_OF, None,
    ),
    (
        "car_yp_deep_02", "per_0239", None, "上海市科学技术委员会", "党政机关",
        "创新服务处处长、一级调研员", "正县处级", 0, None, "unknown", "2024-06", "month",
        "已卸任", "跨区调任", "2024-06拟为地区副区长人选，后任杨浦区副区长、区委常委。",
        "2024-06-12 上海市委组织部任前公示", URL_LIUJINYUAN_2024, AS_OF, None,
    ),
    (
        "car_yp_deep_03", "yp_p_dong_luo", None, "静安区发展和改革委员会", "党政机关",
        "主任", "正县处级", 1, "2016-10", "month", None, "unknown",
        "已卸任", "政转企", "2016-10作为静安区发改委主任兼任环上大国际影视园区管委会成员（主任为副区长周海鹰）。",
        "静安区政府文件(2016-10-28)", URL_JINGAN_2016, AS_OF, None,
    ),
    (
        "car_yp_deep_04", "yp_p_dong_luo", None, "上海久事（集团）有限公司", "市属国企",
        "副总裁", "市管国企副职", 0, None, "unknown", "2025-12", "month",
        "在任", "内部提拔", "2025-12-22任前公示拟任市管企业经理班子正职。",
        "上海市委组织部任前公示(2025-12-22)", URL_RENSHI_20251222, AS_OF, None,
    ),
]

NEW_TIES = [
    # Bombshell #1: 杨光全 (上海煌浦建设咨询) <-> 卫昌 <-> 陆芸 (桥升置业) / 周翔 / 朱玮
    (
        "tie_yp_d01", "yp_p_yang_guangquan", "yp_p_wei_chang", "ASSOCIATION", 5, "2008-03",
        "同属上海煌浦建设咨询有限公司",
        "国家发改委2008年3月公告并列记录：112卫昌（上海煌浦建设咨询有限公司）、113杨光全（上海煌浦建设咨询有限公司）。",
        URL_NDRC_2008, AS_OF,
    ),
    (
        "tie_yp_d02", "yp_p_yang_guangquan", "yp_p_lu_yun", "BIZ_LINK", 5, "2025-11-10",
        "政立路1588弄：煌浦系专家评审桥升项目",
        "杨光全（原注册于卫昌旗下煌浦咨询）担任招标人上海桥升商贸置业（法人陆芸）政立路1588弄屋面改造评委，中标人上海濑江建设含16条行政处罚。",
        URL_ZHENGLI_2025, AS_OF,
    ),
    (
        "tie_yp_d03", "yp_p_yang_guangquan", "yp_p_zhou_xiang", "CO_PANEL", 4, "2025-11-10",
        "政立路1588弄同届评标委员会",
        "2025-11-10杨浦区政立路1588弄等屋面改造工程评委：周翔、朱玮、储汇东、吴雪君、杨光全。",
        URL_ZHENGLI_2025, AS_OF,
    ),
    (
        "tie_yp_d04", "yp_p_yang_guangquan", "yp_p_zhu_wei", "CO_PANEL", 3, "2025-11-10",
        "政立路1588弄同届评标委员会",
        "2025-11-10杨浦区政立路1588弄等屋面改造工程评委：周翔、朱玮、储汇东、吴雪君、杨光全。",
        URL_ZHENGLI_2025, AS_OF,
    ),
    (
        "tie_yp_d05", "yp_p_zhou_xiang", "yp_p_zhu_wei", "CO_PANEL", 3, "2025-11-10",
        "政立路1588弄同届评标委员会",
        "2025-11-10杨浦区政立路1588弄等屋面改造工程同组评委。",
        URL_ZHENGLI_2025, AS_OF,
    ),
    # Bombshell #2: 2025-07-09 市住宅修缮中心第一批外聘专家库（99人）三重撞库
    (
        "tie_yp_d06", "yp_p_zhang_hongwei", "yp_p_wu_tao", "CO_PANEL", 4, "2025-07-09",
        "市住宅修缮中心外聘专家同库（#40↔#86）",
        "张宏伟（亿越咨询，2024-11-14闵行财政行政处罚警告后8个月入库）与吴涛（上海建工四建）同列2025-07-09首批99人专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "tie_yp_d07", "yp_p_zhang_hongwei", "yp_p_yang_ying", "CO_PANEL", 4, "2025-07-09",
        "市住宅修缮中心外聘专家同库（#40↔#83）",
        "张宏伟（#40，亿越咨询）与杨英（#83，沪中造价）同列2025-07-09市住宅修缮中心第一批外聘专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "tie_yp_d08", "yp_p_yang_ying", "yp_p_wei_chang", "BIZ_LINK", 5, "2026-07-24",
        "虬江码头路8弄：专家#83评审煌浦代理项目",
        "杨英（沪中造价，市修缮中心外聘专家#83）任杨浦虬江码头路8弄屋面改造评委（442.50万元），该标段招标代理为卫昌旗下上海煌浦建设咨询。",
        URL_QIUJIANG_2026, AS_OF,
    ),
    (
        "tie_yp_d09", "yp_p_zhang_hongwei", "yp_p_shen_jie", "ASSOCIATION", 3, "2025-07-09",
        "市住宅修缮中心外聘专家同库（#40↔#59）",
        "张宏伟（#40，亿越咨询）与沈劼（#59，上海同济工程咨询）同列2025-07-09首批专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "tie_yp_d10", "yp_p_shen_jie", "yp_p_liu_shuang", "ASSOCIATION", 4, "2025-07-09",
        "同济咨询系外聘专家同库（#59↔#90）",
        "沈劼（上海同济工程咨询）与刘爽（上海同济工程项目管理咨询）同列2025-07-09市住宅修缮中心第一批外聘专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "tie_yp_d11", "yp_p_zhang_hongwei", "yp_p_lu_rongxin", "ASSOCIATION", 3, "2025-07-09",
        "市住宅修缮中心外聘专家同库（#40↔#5）",
        "张宏伟（#40，亿越咨询）与陆荣欣（#5，上海建科工程咨询）同列2025-07-09首批专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    (
        "tie_yp_d12", "yp_p_lu_rongxin", "yp_p_zhou_hongbo", "ASSOCIATION", 4, "2025-07-09",
        "上海建科系外聘专家同库（#5↔#27）",
        "陆荣欣（上海建科工程咨询）与周红波（上海建科咨询集团）同列2025-07-09市住宅修缮中心第一批外聘专家库。",
        URL_EXPERT_POOL_2025, AS_OF,
    ),
    # Bombshell #3: 周海鹰 2016 静安老搭档 董珞 <-> 徐明 2025-12-22 同榜任前公示
    (
        "tie_yp_d13", "per_0039", "yp_p_dong_luo", "CO_TENURE", 4, "2016-10-28",
        "静安区环上大国际影视园区管委会共事",
        "2016-10-28静安区政府通知成立环上大国际影视园区管委会：主任周海鹰（副区长）、成员董珞（静安区发改委主任）。",
        URL_JINGAN_2016, AS_OF,
    ),
    (
        "tie_yp_d14", "yp_p_dong_luo", "per_0082", "CO_APPEARANCE", 3, "2025-12-22",
        "上海市委组织部市管干部任前公示同榜",
        "2025-12-22同批公示：董珞（久事集团副总裁→拟任市管企业正职）与徐明（杨浦区建管委主任→拟任副区长）。",
        URL_RENSHI_20251222, AS_OF,
    ),
    # SOE / Tongji / Tunnel Co. Strategic Ties
    (
        "tie_yp_d15", "yp_p_yin_yujie", "yp_p_ye_yuanxin", "ASSOCIATION", 4, "2023-10-10",
        "第二批上海市交通建设市场同批聘任",
        "尹宇杰（上海基础工程集团总裁）与叶源新（上海城投集团）同批出现在2023-10-10市政府公开交通建设市场相关名单中。",
        URL_SH_TRAFFIC_2023, AS_OF,
    ),
    (
        "tie_yp_d16", "yp_p_zhang_siqun", "yp_p_lv_peiming", "CO_APPEARANCE", 4, "2026-06-15",
        "基础集团↔同济大学土木学院战略签约",
        "2026-06-15张思群（基础集团党委书记、董事长）与吕培明（同济大学常务副校长）共同出席战略合作签约仪式。",
        URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "tie_yp_d17", "yp_p_zhang_siqun", "yp_p_chen_xiaoming", "CO_TENURE", 4, "2026-06-15",
        "上海建工体系↔基础集团技术条线协同",
        "2026-06-15张思群与上海建工集团总工程师陈晓明共同出席与同济土木学院的战略合作签约。",
        URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "tie_yp_d18", "yp_p_chen_xiaoming", "yp_p_zhu_jianming", "CO_TENURE", 4, "2026-06-15",
        "上海建工集团总工办同班子",
        "陈晓明（上海建工集团总工程师）与朱建明（副总工程师）共同出席2026-06-15基础集团与同济大学战略合作签约。",
        URL_SCG_TONGJI_2026, AS_OF,
    ),
    (
        "tie_yp_d19", "per_0039", "per_0174", "CO_APPEARANCE", 4, "2025-09-29",
        "杨浦区政府与隧道股份战略合作签约",
        "2025-09-29周海鹰与葛以衡（隧道股份党委书记、董事长）共同出席杨浦区政府与上海隧道工程股份有限公司战略合作签约。",
        URL_YP_TUNNEL_2025, AS_OF,
    ),
    (
        "tie_yp_d20", "per_0180", "per_0174", "CO_APPEARANCE", 4, "2025-09-29",
        "杨浦区政府与隧道股份战略合作签约",
        "2025-09-29薛侃与葛以衡（隧道股份党委书记、董事长）共同出席杨浦区政府与上海隧道工程股份有限公司战略合作签约。",
        URL_YP_TUNNEL_2025, AS_OF,
    ),
]


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    # 1. Enrich existing core persons (周嵘, 刘晋元, 陆芸)
    cur.execute(
        """
        UPDATE persons
        SET birth_year_month = COALESCE(birth_year_month, '1974-04'),
            hometown = COALESCE(hometown, '江苏滨海'),
            public_bio_summary = CASE
                WHEN public_bio_summary IS NULL OR public_bio_summary NOT LIKE '%江苏滨海%'
                THEN COALESCE(public_bio_summary, '') || ' 【补充】籍贯江苏滨海，1996-07参加工作，2003-06入党；来虹口任副区长前任上海市交通委员会办公室主任（2016-10任前公示）。'
                ELSE public_bio_summary
            END,
            updated_at = datetime('now')
        WHERE person_id = 'per_0037'
        """
    )
    cur.execute(
        """
        UPDATE persons
        SET birth_year_month = COALESCE(birth_year_month, '1978-01'),
            public_bio_summary = CASE
                WHEN public_bio_summary IS NULL OR public_bio_summary NOT LIKE '%市科委创新服务处%'
                THEN COALESCE(public_bio_summary, '') || ' 【补充】法律硕士；2024-06任前公示显示来杨浦前任市科委创新服务处处长、一级调研员。'
                ELSE public_bio_summary
            END,
            updated_at = datetime('now')
        WHERE person_id = 'per_0239'
        """
    )
    cur.execute(
        """
        UPDATE persons
        SET public_bio_summary = CASE
                WHEN public_bio_summary IS NULL OR public_bio_summary NOT LIKE '%上海金苑房地产%'
                THEN COALESCE(public_bio_summary, '') || ' 【补充】企查查显示关联6家企业，含上海金苑房地产有限公司（对外投资12家）。'
                ELSE public_bio_summary
            END,
            updated_at = datetime('now')
        WHERE person_id = 'yp_p_lu_yun'
        """
    )

    # 2. Insert new persons (idempotent)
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

    # 3. Insert new career history rows (idempotent)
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

    # 4. Insert new public ties (idempotent)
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
    yp_nodes = cur.execute(
        "SELECT COUNT(*) FROM (SELECT person_a_id AS id FROM person_ties_public UNION SELECT person_b_id AS id FROM person_ties_public)"
    ).fetchone()[0]
    conn.close()
    print(f"[import_yangpu_circle_deep] OK | {counts} | subgraph_nodes={yp_nodes} | fk_errors=0")


if __name__ == "__main__":
    main()
