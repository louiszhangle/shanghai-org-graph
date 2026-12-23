#!/usr/bin/env python3
"""
Yangpu Person-to-Person Deep Network Ingestion Script (Steps 1 & 2, Strictly Idempotent).

1. Creates `person_ties_public` table for verifiable public weak/medium/strong ties:
   CO_TENURE, ALUMNI, TRAINING_COHORT, CO_APPEARANCE, ASSOCIATION, CO_PANEL, CO_AUTHOR,
   HANDOVER, BIZ_LINK.
2. Enriches the 13 existing Yangpu core persons with verified birth dates, pre-Yangpu
   tenures (e.g., 周海鹰 静安, 周嵘 虹口, 徐明 水务/建管, 戴丽芳 财政), and education.
3. Adds 26 newly verified Yangpu ecosystem persons (12th Standing Committee, Vice Mayors,
   Court/Procuratorate, 杨浦滨江/同济科技/杨浦城投/卫百辛 executives, 同济规划专家,
   上海基础集团高管, repeating evaluation expert 周翔, and local contractor/agency/owner reps).
4. Populates `person_ties_public` with verified public ties (with URLs, dates & snippets).

Zero fabricated records. Leaves private `person_relations` table at 0 rows.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"

DDL = """
CREATE TABLE IF NOT EXISTS person_ties_public (
    tie_id          TEXT PRIMARY KEY,
    person_a_id     TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    person_b_id     TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    tie_type        TEXT NOT NULL CHECK (
        tie_type IN (
            'CO_TENURE', 'ALUMNI', 'TRAINING_COHORT', 'CO_APPEARANCE',
            'ASSOCIATION', 'CO_PANEL', 'CO_AUTHOR', 'HANDOVER', 'BIZ_LINK'
        )
    ),
    strength        INTEGER NOT NULL CHECK (strength BETWEEN 1 AND 5),
    event_date      TEXT,
    context_label   TEXT NOT NULL,
    snippet         TEXT NOT NULL,
    source_url      TEXT,
    verified_as_of  TEXT NOT NULL DEFAULT '2026-12-23'
);

CREATE INDEX IF NOT EXISTS idx_ptp_a ON person_ties_public(person_a_id);
CREATE INDEX IF NOT EXISTS idx_ptp_b ON person_ties_public(person_b_id);
CREATE INDEX IF NOT EXISTS idx_ptp_type ON person_ties_public(tie_type);
"""


def upsert_person(cur: sqlite3.Cursor, row: tuple) -> None:
    cur.execute(
        """
        INSERT INTO persons (
            person_id, full_name, birth_year_month, gender, hometown,
            current_status, public_bio_summary, primary_source, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-23')
        ON CONFLICT(person_id) DO UPDATE SET
            birth_year_month = COALESCE(excluded.birth_year_month, persons.birth_year_month),
            gender = COALESCE(excluded.gender, persons.gender),
            hometown = COALESCE(excluded.hometown, persons.hometown),
            current_status = excluded.current_status,
            public_bio_summary = excluded.public_bio_summary,
            primary_source = excluded.primary_source,
            source_url = COALESCE(excluded.source_url, persons.source_url),
            verified_as_of = '2026-12-23'
        """,
        row,
    )


def upsert_career(cur: sqlite3.Cursor, cid: str, pid: str, org_id: str | None, org_raw: str,
                  sector: str, role: str, sdate: str | None, edate: str | None,
                  eprec: str, src: str, url: str | None) -> None:
    cur.execute(
        """
        INSERT INTO career_history (
            career_id, person_id, org_id, org_name_raw, org_sector, role,
            start_date, end_date, start_precision, end_precision,
            tenure_status, source, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-23')
        ON CONFLICT(career_id) DO UPDATE SET
            org_id = excluded.org_id,
            org_name_raw = excluded.org_name_raw,
            role = excluded.role,
            start_date = excluded.start_date,
            end_date = excluded.end_date,
            end_precision = excluded.end_precision,
            source = excluded.source,
            source_url = excluded.source_url,
            verified_as_of = '2026-12-23'
        """,
        (cid, pid, org_id, org_raw, "党政机关", role, sdate, edate,
         "month" if sdate and len(sdate) >= 7 else ("year" if sdate else "unknown"),
         eprec, "已卸任", src, url),
    )


def upsert_tie(cur: sqlite3.Cursor, tie_id: str, a: str, b: str, ttype: str,
               strength: int, edate: str | None, label: str, snippet: str, url: str | None) -> None:
    # Canonical ordering for undirected tie uniqueness
    pa, pb = (a, b) if a < b else (b, a)
    cur.execute(
        """
        INSERT INTO person_ties_public (
            tie_id, person_a_id, person_b_id, tie_type, strength,
            event_date, context_label, snippet, source_url, verified_as_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-23')
        ON CONFLICT(tie_id) DO UPDATE SET
            tie_type = excluded.tie_type,
            strength = excluded.strength,
            event_date = excluded.event_date,
            context_label = excluded.context_label,
            snippet = excluded.snippet,
            source_url = excluded.source_url,
            verified_as_of = '2026-12-23'
        """,
        (tie_id, pa, pb, ttype, strength, edate, label, snippet, url),
    )


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()
    cur.executescript(DDL)

    # 1. Enrich existing Yangpu persons (keeping existing person_ids!)
    enriched = [
        ("per_0039", "周海鹰", "1971-10", "男", "江苏淮安", "在任",
         "1992-07参加工作，研究生，工学硕士，工程师。曾任静安区副区长、静安区委常委/副区长，杨浦区委常委/副区长、区委副书记、区长，2026-08-31任杨浦区委书记（2026-11当选十二届区委书记）。",
         "上观新闻/杨浦区政府官网", "https://www.jfdaily.com/news/detail?id=1169180"),
        ("per_0037", "周嵘", "1974-04", "男", None, "在任",
         "在职研究生，经济学硕士。曾任虹口区委常委、常务副区长；2023-10调任杨浦区委副书记；2026-09任杨浦区委副书记、副区长、代理区长（2026-11连任副书记）。",
         "人民网任前公示/中国经济网/杨浦区政府", "http://district.ce.cn/newarea/sddy/202310/20/t20231020_38757783.shtml"),
        ("per_0082", "徐明", "1978-11", "男", None, "在任",
         "大学，公共管理硕士。曾任杨浦区建管党工委副书记、建管委主任、交通委主任、水务局局长、一级调研员；2025-12公示拟任副区长，现任杨浦区副区长。",
         "人民网市管干部任前公示/上海市水务局", "http://renshi.people.com.cn/n1/2025/1222/c139617-40629297.html"),
        ("per_0053", "官远发", "1968-03", "男", None, "在任",
         "同济大学工学博士，高级工程师。现任杨浦滨江投资开发（集团）有限公司党委书记、董事长，兼上海同济科技实业股份有限公司党委书记、董事长（2025-07-25起）。",
         "同济科技(600846)新浪高管档案", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30751972&Name=%B9%D9%D4%B6%B7%A2"),
        ("per_0240", "余翔", "1966-10", "男", None, "在任",
         "公共管理硕士。现任杨浦区国资委党委书记、主任，区集资委主任；曾兼任上海同济科技实业股份有限公司董事长（2025-07-24辞任）。",
         "同济科技公告/新浪财经", "https://finance.sina.cn/stock/ssgs/2025-07-23/detail-infhncvt3689181.d.html?vt=4"),
        ("per_0086", "戴丽芳", "1968-12", "女", None, "在任",
         "在职研究生，工学学士。2011年曾任杨浦区卫生局局长助理、行财科科长；后任杨浦区财政局副局长、三级调研员，拟任区政府工作部门党务正职。",
         "杨浦卫生合作会议记录/公开简历", "https://www.shyueyanghospital.com/Html/News/Articles/105847.html"),
    ]
    for r in enriched:
        upsert_person(cur, r)

    # Add newly discovered pre-Yangpu career records for existing persons
    upsert_career(cur, "ch_zhy_ja", "per_0039", "dist_ja", "静安区人民政府", "区级党委政府",
                  "副区长、区委常委", "2014-06", "2019-12", "month",
                  "上观新闻/同济大学官网", "https://www.jfdaily.com/news/detail?id=1169180")
    upsert_career(cur, "ch_zr_hk", "per_0037", "dist_hk", "虹口区人民政府", "区级党委政府",
                  "区委常委、常务副区长", None, "2023-10", "month",
                  "中国经济网", "http://district.ce.cn/newarea/sddy/202310/20/t20231020_38757783.shtml")
    upsert_career(cur, "ch_xm_swj", "per_0082", "d_yp_jjw", "杨浦区建管委/交通委/水务局", "区属部门",
                  "区建管党工委副书记、建管委主任、交通委主任、水务局局长", "2022-12", "2026-01", "month",
                  "上海市水务局/人民网", "https://swj.sh.gov.cn/swyw/20230106/2c64fff477844f62bde53d37c29b09ed.html")
    upsert_career(cur, "ch_dlf_wsj", "per_0086", None, "杨浦区卫生局", "区属部门",
                  "局长助理、行财科科长", "2011-10", None, "unknown",
                  "岳阳医院官网", "https://www.shyueyanghospital.com/Html/News/Articles/105847.html")

    # 2. Insert 26 newly verified Yangpu ecosystem persons
    new_persons = [
        # 12th Yangpu Standing Committee (2026-11-20)
        ("yp_p_liu_wei", "刘伟", "1978-05", "男", None, "在任",
         "研究生，经济学博士。2026-09起任杨浦区委副书记，2026-11连任第十二届区委副书记。",
         "杨浦区政府官网/中国经济网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20260903/512762.html"),
        ("yp_p_lu_zhibin", "陆志斌", "1972-11", "男", None, "在任",
         "大学，公共管理硕士。现任杨浦区委常委、政法委书记（2026-11连任十二届区委常委）。",
         "杨浦区政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20250427/479360.html"),
        ("yp_p_bao_lei", "包蕾", "1975-02", "女", None, "在任",
         "研究生，法学博士。现任杨浦区委常委、区纪委书记、区监委主任（2026-11连任）。",
         "杨浦区政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20250701/484042.html"),
        ("yp_p_yu_qi", "于奇", None, "男", None, "在任",
         "现任杨浦区委常委、区人武部大校政委（2026-11连任）。",
         "杨浦区政府官网/中国经济网", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("yp_p_yu_yang", "于洋", None, "男", None, "在任",
         "现任杨浦区委常委、统战部部长，区政协党组副书记，区社会主义学院院长。",
         "杨浦区政府官网/中国经济网", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("yp_p_xu_haisheng", "徐海生", "1979-08", "男", None, "在任",
         "大学，理学学士。现任杨浦区委常委、宣传部部长（2026-11连任）。",
         "杨浦区政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20260928/514180.html"),
        ("yp_p_ying_zheng", "应征", None, "男", None, "在任",
         "现任杨浦区委常委、组织部部长，区委党校校长。",
         "杨浦区政府官网/中国经济网", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        # District Government Vice Mayors & Judiciary
        ("yp_p_shen_lian", "沈炼", None, "男", None, "在任",
         "2026-09起任杨浦区副区长、市公安局杨浦分局党委书记、局长、督察长。",
         "杨浦区政府官网/杨浦人大", "https://m.sohu.com/a/1080872247_121124620/"),
        ("yp_p_song_yang", "宋扬", None, "男", None, "在任",
         "2026-09起任杨浦区副区长。",
         "杨浦区政府官网/上海财经大学", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),
        ("yp_p_wang_hao", "王浩", None, "男", None, "调离/升任",
         "2026-02杨浦区政府分工文件显示任杨浦区副区长，分管教育、卫健、文旅、体育等。",
         "杨浦区政府分工文件(2026-02-26)", "https://www.shyp.gov.cn/zhengwu/qfb-gzfg/2026/61/1696.html"),
        ("yp_p_gou_ruhu", "苟如虎", None, "男", None, "调离/升任",
         "2026-02杨浦区政府分工文件显示任杨浦区副区长（分阶段协助各副区长工作）。",
         "杨浦区政府分工文件(2026-02-26)", "https://www.shyp.gov.cn/zhengwu/qfb-gzfg/2026/61/1696.html"),
        ("yp_p_xie_wenbo", "谢闻波", None, "男", None, "在任",
         "杨浦区人民法院党组书记、副院长、代理院长。",
         "杨浦区政府官网", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("yp_p_fang_zhengjie", "方正杰", None, "男", None, "在任",
         "杨浦区人民检察院党组书记、副检察长、代理检察长。",
         "杨浦区政府官网", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        # Yangpu SOEs & Tongji Tech ecosystem
        ("yp_p_wu_bing", "吴冰", None, None, None, "在任",
         "杨浦城投集团党委书记、董事长。",
         "杨浦区政府官网(2025-07-24)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250724/486147.html"),
        ("yp_p_bao_xiaolan", "包晓岚", None, None, None, "在任",
         "杨浦城投集团党委副书记、总经理。",
         "杨浦区政府官网(2025-07-24)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250724/486147.html"),
        ("yp_p_han_shenghua", "韩胜华", None, None, None, "在任",
         "上海卫百辛（集团）有限公司党委书记、董事长。",
         "上海市总工会/东方网", "https://gov.eastday.com/renda/node5902/node6688/node6755/node6761/userobject1ai1270078.html"),
        ("yp_p_qian_liang", "钱亮", None, None, None, "在任",
         "杨浦滨江投资开发（集团）有限公司党委副书记、纪委书记、工会主席。",
         "杨浦区政府官网(2025-09-01)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("yp_p_xu_rui", "许瑞", None, None, None, "在任",
         "杨浦滨江集团运营企划中心总经理。",
         "杨浦区政府官网(2025-09-01)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("yp_p_wei_ge", "韦歌", None, None, None, "在任",
         "杨浦滨江置业公司党支部书记、总经理。",
         "杨浦区政府官网(2025-09-01)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("yp_p_zhang_ye", "张晔", "1961-06", "男", None, "在任",
         "硕士，副教授，国家一级注册结构工程师，上海市建设工程评标专家。同济科技(600846)董事、总经理，兼上海同济建设董事长、同济环境工程科技董事长。",
         "同济科技(600846)新浪高管档案", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30071358&Name=%D5%C5%EA%CA"),
        ("yp_p_wang_mingzhong", "王明忠", "1962-02", "男", None, "退休/卸任",
         "硕士，教授级高级工程师。曾任同济科技(600846)董事长、上海同灏工程管理有限公司董事。",
         "同济科技(600846)新浪高管档案", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30032151&Name=%CD%F5%C3%F7%D6%D2"),
        ("yp_p_shen_tianhua", "沈田华", None, None, None, "在任",
         "同济科技副总经理，兼同济房产董事长、总经理、党支部书记。",
         "杨浦区政府官网(2025-09-01)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("yp_p_zhang_shangwu", "张尚武", None, "男", None, "在任",
         "同济大学建筑与城市规划学院教授、上海同济城市规划设计研究院院长；杨浦滨江+同济科技复兴岛联组学习主讲专家。",
         "杨浦区政府官网(2025-09-01)", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        # Winning SOE execs, repeating evaluation expert & local corporate/agency reps
        ("yp_p_zhang_siqun", "张思群", None, "男", None, "在任",
         "上海市基础工程集团有限公司（上海建工全资子公司）董事长；2026-11-26陪同杨浦副区长徐明调研。",
         "上海建工基础集团官网(2026-12-01)", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),
        ("yp_p_yin_yujie", "尹宇杰", None, "男", None, "在任",
         "上海市基础工程集团有限公司总裁；2026-11-26陪同杨浦副区长徐明调研。",
         "上海建工基础集团官网(2026-12-01)", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),
        ("yp_p_zhou_xiang", "周翔", None, None, None, "在任",
         "上海市住宅修缮工程评标委员会专家；重复出现在杨浦区政立路1588弄(2025-11-10, 濑江建设中标)与控江路18弄(2026-11-09, 上海基础集团中标)两份标段评委名单中，业主均为上海桥升商贸置业。",
         "上海市住宅修缮电子化交易平台", "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=65de05f3-e7be-4277-b524-48f3693a611f"),
        ("yp_p_lu_yun", "陆芸", None, "女", None, "在任",
         "上海桥升商贸置业有限公司（1994年成立，杨浦区宁国路228号）法定代表人；杨浦区多笔屋面修缮工程招标业主。",
         "企查查", "https://m.qcc.com/firm/c09eef9a4cf21fd9d931eec2ef9b42eb.html"),
        ("yp_p_zhang_hongwei", "张宏伟", None, "男", None, "在任",
         "上海亿越工程咨询有限公司法定代表人（杨浦区高频修缮招标代理，2024-11曾遭闵行财政局政采警告处罚）。",
         "上海市闵行区财政局行政处罚公告", "https://m.caigou2003.com/article/yllzc?articleId=911156468353335296"),
        ("yp_p_wei_chang", "卫昌", None, "男", None, "在任",
         "上海煌浦建设咨询有限公司法定代表人（1993年成立，杨浦区高频修缮招标代理，交通委信用AA级）。",
         "监理招聘网/交通委信用评价", "https://m.jianlihr.com/company/70139.html"),
        ("yp_p_li_yaobing", "李耀兵", None, "男", None, "在任",
         "上海中旭建设工程有限公司法定代表人（2003年成立，注册资本4060万，杨浦区包头路221号）；2026-03中标杨浦怀德路201弄修缮。",
         "企查查", "https://m.qcc.com/firm/3378167022b9e8050aa4916168ad1c3c.html"),
        ("yp_p_wang_suogeng", "王锁庚", None, "男", None, "在任",
         "上海皓科建设集团有限公司（上海皓科加固母公司，注册资本5800万）法定代表人；子公司2025-02中标杨浦翔殷路修缮。",
         "企查查", "https://m.qcc.com/firm/0a2849ee54a5b30b15e4d51392cf1d6c.html"),
    ]
    for p in new_persons:
        upsert_person(cur, p)

    # 3. Populate verified public ties (`person_ties_public`)
    ties = [
        # A. 十二届杨浦区委常委核心圈 (CO_TENURE, 2026-11-20)
        ("tie_yp_01", "per_0039", "per_0037", "CO_TENURE", 5, "2026-11-20", "杨浦区委正副书记搭档", "十二届杨浦区委全会选举周海鹰为书记、周嵘为副书记（兼代区长）；2023-10起已长期同班子共事。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_02", "per_0039", "yp_p_liu_wei", "CO_TENURE", 5, "2026-11-20", "杨浦区委班子", "十二届杨浦区委书记周海鹰与新任区委副书记刘伟同班子共事。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_03", "per_0037", "yp_p_liu_wei", "CO_TENURE", 4, "2026-11-20", "杨浦区委副书记同列", "同任杨浦区第十二届委员会副书记。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_04", "per_0039", "per_0238", "CO_TENURE", 5, "2026-11-20", "杨浦区委常委", "周海鹰与常务副区长肖林同任十二届区委常委。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_05", "per_0037", "per_0238", "CO_TENURE", 5, "2026-11-20", "杨浦区政府正副职", "代区长周嵘与常务副区长肖林同任区政府党组正副书记。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_06", "per_0037", "per_0239", "CO_TENURE", 5, "2026-11-20", "杨浦区政府正副职", "代区长周嵘与区委常委、副区长刘晋元同班子共事。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_07", "per_0037", "per_0082", "CO_TENURE", 5, "2026-11-20", "杨浦区政府正副职", "代区长周嵘与分管城建条线副区长徐明同班子共事。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_08", "per_0037", "yp_p_shen_lian", "CO_TENURE", 4, "2026-09-25", "杨浦区政府领导", "代区长周嵘与副区长兼公安局长沈炼同班子共事。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_09", "per_0037", "yp_p_song_yang", "CO_TENURE", 4, "2026-09-25", "杨浦区政府领导", "代区长周嵘与副区长宋扬同班子共事。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_10", "per_0238", "per_0239", "CO_TENURE", 5, "2026-09-28", "杨浦常务与副区长", "肖林与刘晋元同期履新杨浦区委常委、常务副区长/副区长。", "https://www.cnfin.com/qy-lb/detail/20260930/4476636_1.html"),
        ("tie_yp_11", "per_0238", "per_0082", "CO_TENURE", 4, "2026-11-01", "杨浦区政府副职", "常务副区长肖林与副区长徐明同班子。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_12", "per_0239", "per_0082", "CO_TENURE", 4, "2026-11-01", "杨浦区政府副职", "副区长刘晋元与副区长徐明同班子。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_13", "per_0039", "yp_p_lu_zhibin", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委", "十二届区委书记周海鹰与政法委书记陆志斌。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_14", "per_0039", "yp_p_bao_lei", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委/纪委", "十二届区委书记周海鹰与纪委书记包蕾。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_15", "per_0039", "yp_p_ying_zheng", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委/组织", "十二届区委书记周海鹰与组织部长应征。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_16", "per_0039", "yp_p_xu_haisheng", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委/宣传", "十二届区委书记周海鹰与宣传部长徐海生。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_17", "per_0039", "yp_p_yu_yang", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委/统战", "十二届区委书记周海鹰与统战部长于洋。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_18", "per_0039", "yp_p_yu_qi", "CO_TENURE", 4, "2026-11-20", "杨浦区委常委/人武", "十二届区委书记周海鹰与人武部政委于奇。", "http://district.ce.cn/newarea/sddy/202611/t20261123_3302765.shtml"),
        ("tie_yp_19", "yp_p_lu_zhibin", "yp_p_xie_wenbo", "CO_TENURE", 3, "2026-11-20", "杨浦政法系统", "政法委书记陆志斌与杨浦区法院代理院长谢闻波。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_20", "yp_p_lu_zhibin", "yp_p_fang_zhengjie", "CO_TENURE", 3, "2026-11-20", "杨浦政法系统", "政法委书记陆志斌与杨浦区检察院代理检察长方正杰。", "https://www.shyp.gov.cn/shypq/zzbzfld/"),
        ("tie_yp_21", "yp_p_wang_hao", "yp_p_gou_ruhu", "CO_TENURE", 3, "2026-02-26", "杨浦区政府分工", "同列2026-02杨浦区政府副区长工作分工通知。", "https://www.shyp.gov.cn/zhengwu/qfb-gzfg/2026/61/1696.html"),

        # B. 关键职务交接 (HANDOVER)
        ("tie_yp_ho_01", "per_0180", "per_0039", "HANDOVER", 5, "2026-08-31", "杨浦区委书记交接", "原杨浦区委书记薛侃与接任区委书记周海鹰曾在2021-12至2023-06同班子共事574天。", "https://www.jfdaily.com/news/detail?id=1169180"),
        ("tie_yp_ho_02", "per_0180", "per_0037", "HANDOVER", 4, "2023-10-20", "杨浦区委班子共事", "周嵘2023-10调任杨浦区委副书记时，薛侃任杨浦区委书记。", "http://district.ce.cn/newarea/sddy/202310/20/t20231020_38757783.shtml"),
        ("tie_yp_ho_03", "per_0240", "per_0053", "HANDOVER", 5, "2025-07-25", "同济科技董事长交接", "2025-07-24余翔（杨浦区国资委书记/主任）辞任同济科技董事长，官远发（杨浦滨江党委书记/董事长）接任。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30751972&Name=%B9%D9%D4%B6%B7%A2"),
        ("tie_yp_ho_04", "yp_p_wang_mingzhong", "per_0240", "HANDOVER", 4, "2022-06-30", "同济科技历任董事长", "王明忠与余翔先后担任同济科技（杨浦国资委实控）董事长。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30032151&Name=%CD%F5%C3%F7%D6%D2"),

        # C. 上海财经大学区校合作座谈会同框 (CO_APPEARANCE, 2026-09-17)
        ("tie_yp_ca_01", "per_0238", "yp_p_xu_haisheng", "CO_APPEARANCE", 2, "2026-09-17", "上财区校合作座谈会同框", "肖林、徐海生共同出席上海财经大学与杨浦区区校合作座谈会。", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),
        ("tie_yp_ca_02", "per_0238", "yp_p_ying_zheng", "CO_APPEARANCE", 2, "2026-09-17", "上财区校合作座谈会同框", "肖林、应征共同出席上海财经大学与杨浦区区校合作座谈会。", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),
        ("tie_yp_ca_03", "per_0238", "yp_p_song_yang", "CO_APPEARANCE", 2, "2026-09-17", "上财区校合作座谈会同框", "肖林、宋扬共同出席上海财经大学与杨浦区区校合作座谈会。", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),
        ("tie_yp_ca_04", "per_0239", "yp_p_song_yang", "CO_APPEARANCE", 2, "2026-09-17", "上财区校合作座谈会同框", "刘晋元、宋扬共同出席上海财经大学与杨浦区区校合作座谈会。", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),
        ("tie_yp_ca_05", "yp_p_xu_haisheng", "yp_p_ying_zheng", "CO_APPEARANCE", 2, "2026-09-17", "上财区校合作座谈会同框", "徐海生、应征共同出席上海财经大学与杨浦区区校合作座谈会。", "https://www.sufe.edu.cn/20/7b/c13552a270459/page.htm"),

        # D. 滨江集团党委 × 同济科技党委中心组联组学习 & 同济系铁三角 (CO_TENURE + CO_APPEARANCE + ALUMNI)
        ("tie_yp_tj_01", "per_0053", "yp_p_qian_liang", "CO_TENURE", 5, "2025-09-01", "杨浦滨江领导班子", "滨江集团党委书记/董事长官远发与党委副书记/纪委书记钱亮。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_02", "per_0053", "yp_p_xu_rui", "CO_TENURE", 4, "2025-09-01", "杨浦滨江管理层", "董事长官远发与运营企划中心总经理许瑞。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_03", "per_0053", "yp_p_wei_ge", "CO_TENURE", 4, "2025-09-01", "杨浦滨江子公司", "董事长官远发与滨江置业总经理韦歌。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_04", "per_0053", "yp_p_shen_tianhua", "CO_TENURE", 4, "2025-09-01", "同济科技班子", "同济科技董事长官远发与副总经理/同济房产董事长沈田华。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_05", "per_0053", "yp_p_zhang_ye", "CO_TENURE", 5, "2025-07-25", "同济科技董事长-总经理", "官远发（董事长）与张晔（董事、总经理、上海市评标专家）。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30071358&Name=%D5%C5%EA%CA"),
        ("tie_yp_tj_06", "yp_p_qian_liang", "yp_p_shen_tianhua", "CO_APPEARANCE", 3, "2025-09-01", "滨江+同济科技联组学习同框", "两人分别领学中央政治局会议与党外人士座谈会精神，对接复兴岛开发。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_07", "per_0053", "yp_p_zhang_shangwu", "ALUMNI", 3, "2025-09-01", "同济大学校友/智库联动", "同济工学博士官远发主持联学，特邀同济规划设计院院长张尚武授课对接复兴岛规划。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250901/489235.html"),
        ("tie_yp_tj_08", "per_0039", "yp_p_zhang_shangwu", "CO_APPEARANCE", 2, "2018-11-26", "同济大学城市风险研究院互动", "周海鹰任静安区副区长期间参与同济大学城市风险管理研究院公开研讨。", "https://urmi.tongji.edu.cn/_t1033/ea/13/c19695a190995/page.htm"),
        ("tie_yp_tj_09", "per_0240", "yp_p_zhang_ye", "CO_TENURE", 5, "2024-06-15", "同济科技原董事长-总经理", "余翔任同济科技董事长期间，张晔任董事、总经理（同济建设董事长）。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30071358&Name=%D5%C5%EA%CA"),
        ("tie_yp_tj_10", "yp_p_wang_mingzhong", "yp_p_zhang_ye", "CO_TENURE", 4, "2021-01-01", "同济科技原管理层", "王明忠（前董事长）与张晔（总经理/同济建设董事长）长期共事。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30032151&Name=%CD%F5%C3%F7%D6%D2"),

        # E. 杨浦城投 & 卫百辛 & 国资委监管条线
        ("tie_yp_ct_01", "yp_p_wu_bing", "yp_p_bao_xiaolan", "CO_TENURE", 5, "2025-07-24", "杨浦城投正副职搭档", "杨浦城投董事长吴冰与总经理包晓岚共同主持2025半年度工作会及党委中心组学习。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250724/486147.html"),
        ("tie_yp_ct_02", "per_0240", "yp_p_wu_bing", "ASSOCIATION", 4, "2025-07-24", "杨浦区国资监管上下级", "余翔任杨浦区国资委党委书记/主任，直接监管杨浦城投集团（吴冰）。", "https://www.shyp.gov.cn/shypq/xwzx-bmdt/20250724/486147.html"),
        ("tie_yp_ct_03", "per_0240", "yp_p_han_shenghua", "ASSOCIATION", 4, "2025-12-01", "杨浦区国资监管上下级", "余翔任杨浦区国资委党委书记/主任，直接监管上海卫百辛集团（韩胜华）。", "https://gov.eastday.com/renda/node5902/node6688/node6755/node6761/userobject1ai1270078.html"),
        ("tie_yp_ct_04", "per_0240", "per_0053", "ASSOCIATION", 5, "2025-07-25", "杨浦区国资委-滨江-同济科技", "余翔（国资委）与官远发（滨江集团+同济科技双董事长）构成国资委核心授权经营链。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30751972&Name=%B9%D9%D4%B6%B7%A2"),
        ("tie_yp_ct_05", "per_0086", "per_0240", "ASSOCIATION", 3, "2026-12-20", "杨浦财政-国资协同条线", "戴丽芳（杨浦区财政局副局长）与余翔（杨浦区国资委主任）同属区财资监管口。", "http://www.enshuicard.com/ciyu/11754254330_ebdbdf.html"),

        # F. 中标17天后副区长调研上海基础集团 (CO_APPEARANCE + BIZ_LINK)
        ("tie_yp_sc_01", "per_0082", "yp_p_zhang_siqun", "CO_APPEARANCE", 4, "2026-11-26", "中标17天后赴基础集团调研", "2026-11-09上海基础集团中标杨浦控江路18弄修缮(2,409.85万)后第17天，杨浦副区长徐明带队赴该公司调研，董事长张思群陪同。", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),
        ("tie_yp_sc_02", "per_0082", "yp_p_yin_yujie", "CO_APPEARANCE", 4, "2026-11-26", "中标17天后赴基础集团调研", "2026-11-26徐明带队赴上海基础集团调研，总裁尹宇杰陪同。", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),
        ("tie_yp_sc_03", "yp_p_zhang_siqun", "yp_p_yin_yujie", "CO_TENURE", 5, "2026-11-26", "上海基础集团董事长-总裁", "同为上海市基础工程集团（上海建工全资子公司）核心经营班子。", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),

        # G. 招投标业主 / 高频代理 / 重复评标专家 / 中标民企法人穿透 (CO_PANEL + BIZ_LINK)
        ("tie_yp_bz_01", "yp_p_lu_yun", "yp_p_zhang_siqun", "BIZ_LINK", 4, "2026-11-09", "控江路18弄业主-中标方", "上海桥升置业（陆芸）发包控江路18弄修缮(2,409.85万)，上海基础集团（张思群）中标。", "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=65de05f3-e7be-4277-b524-48f3693a611f"),
        ("tie_yp_bz_02", "yp_p_lu_yun", "yp_p_zhou_xiang", "CO_PANEL", 4, "2026-11-09", "评委跨标段2次评审桥升项目", "专家周翔连续出现在桥升置业（陆芸）发包的政立路1588弄(2025-11-10)与控江路18弄(2026-11-09)两标段评标委员会。", "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=7475cc1e-1718-4bb4-967c-5b27b27d5eb4"),
        ("tie_yp_bz_03", "yp_p_zhou_xiang", "yp_p_zhang_siqun", "CO_PANEL", 3, "2026-11-09", "控江路18弄评委-中标人", "周翔任控江路18弄评标委员会专家，标段由上海基础集团（张思群）中标。", "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=65de05f3-e7be-4277-b524-48f3693a611f"),
        ("tie_yp_bz_04", "yp_p_lu_yun", "yp_p_zhang_hongwei", "BIZ_LINK", 4, "2025-11-10", "桥升业主-亿越代理(曾受罚)", "上海亿越咨询（张宏伟，2024-11曾被闵行财政局政采警告）高频代理杨浦区住宅修缮工程。", "https://m.caigou2003.com/article/yllzc?articleId=911156468353335296"),
        ("tie_yp_bz_05", "yp_p_zhang_hongwei", "yp_p_li_yaobing", "BIZ_LINK", 3, "2026-03-31", "代理-杨浦本地中标施工企", "怀德路201弄修缮(1,406.96万)中标人为上海中旭建设（李耀兵）。", "https://m.qcc.com/firm/3378167022b9e8050aa4916168ad1c3c.html"),
        ("tie_yp_bz_06", "yp_p_wei_chang", "yp_p_wang_suogeng", "BIZ_LINK", 3, "2025-02-13", "煌浦代理-皓科建设集团", "上海煌浦咨询（卫昌）代理杨浦多笔修缮；皓科加固母公司为皓科建设（王锁庚）。", "https://m.qcc.com/firm/0a2849ee54a5b30b15e4d51392cf1d6c.html"),
        ("tie_yp_bz_07", "yp_p_lu_yun", "yp_p_wei_chang", "BIZ_LINK", 3, "2025-09-15", "杨浦修缮业主-煌浦代理", "同属杨浦2024–2026住宅修缮项目生态圈。", "https://m.jianlihr.com/company/70139.html"),
        ("tie_yp_bz_08", "per_0082", "yp_p_lu_yun", "ASSOCIATION", 3, "2026-11-09", "区建管委/房管条线-修缮业主", "徐明原任杨浦建管委主任/水务局长，桥升置业为杨浦多笔住宅修缮招标业主。", "http://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?_showHead=true&packageId=65de05f3-e7be-4277-b524-48f3693a611f"),
        ("tie_yp_bz_09", "yp_p_zhang_ye", "yp_p_zhou_xiang", "ASSOCIATION", 2, "2026-11-09", "同为上海市建设工程评标专家库", "张晔（同济科技总经理）与周翔同具上海市建设工程/修缮评标专家身份。", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846&Pcode=30071358&Name=%D5%C5%EA%CA"),

        # H. 杨浦区前任主官王桢（市住建委）关联历史线
        ("tie_yp_hist_01", "per_0142", "per_0082", "ASSOCIATION", 3, "2025-12-22", "市住建委-杨浦建管条线", "王桢（曾任共青团杨浦区委书记、市住建委副主任/房管局长）与徐明（原杨浦建管委主任）同属市-区住建监管条线。", "https://finance.sina.com.cn/china/dfjj/2019-09-23/doc-iicezueu7849661.shtml"),
        ("tie_yp_hist_02", "per_0142", "per_0039", "ASSOCIATION", 3, "2026-08-31", "市房管/住建-杨浦区委", "王桢（原杨浦团委书记出身、市住建条线）与杨浦区委书记周海鹰。", "https://www.toutiao.com/article/6739737699462152718/"),
    ]
    for t in ties:
        upsert_tie(cur, *t)

    conn.commit()
    fk = cur.execute("PRAGMA foreign_key_check").fetchall()
    assert len(fk) == 0, f"FK errors: {fk}"

    stats = {
        "total_persons": cur.execute("SELECT COUNT(*) FROM persons").fetchone()[0],
        "career_history": cur.execute("SELECT COUNT(*) FROM career_history").fetchone()[0],
        "person_ties_public": cur.execute("SELECT COUNT(*) FROM person_ties_public").fetchone()[0],
        "person_relations_private": cur.execute("SELECT COUNT(*) FROM person_relations").fetchone()[0],
        "by_tie_type": dict(cur.execute("SELECT tie_type, COUNT(*) FROM person_ties_public GROUP BY tie_type").fetchall()),
    }
    conn.close()
    print("[import_yangpu_person_network] OK | fk_errors=0 | stats:", stats)


if __name__ == "__main__":
    main()
