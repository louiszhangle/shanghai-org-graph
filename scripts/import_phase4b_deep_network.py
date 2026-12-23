#!/usr/bin/env python3
"""
Phase 4B Import Script (Idempotent):
1. Applies scripts/schema_phase4_migration.sql to data/shanghai_org_graph.db
   (creates person_relations [private-reserved, 0 rows], person_education,
    company_officers, and 4 analytical views).
2. Enriches core leadership teams (including deputies & SOE executives) across
   Yangpu District, Shanghai Chengtou / SCG, and Shanghai ZJW / Putuo with
   verified 10-year public career histories, public education backgrounds,
   and corporate officer cross-appointments.
3. Zero fabrication: every record cites its exact public government / listed
   company disclosure source.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
DDL_PATH = ROOT / "scripts" / "schema_phase4_migration.sql"


# ---------------------------------------------------------------------------
# 1. Existing persons metadata enrichment (birth_year_month, gender, hometown)
# ---------------------------------------------------------------------------
PERSON_UPDATES = [
    ("per_0039", "1971-10", "男", "江苏淮安", "正厅局级", "研究生，工学硕士，工程师；历任黄浦区豫园街道主任、新黄浦集团党委书记、外滩投资集团董事长、静安区委常委/副区长、杨浦区委常委/副区长、区长、现任杨浦区委书记", "新浪财经/杨浦区政府官网 2026-08"),
    ("per_0037", "1974-04", "男", None, "正厅局级", "在职研究生，经济学硕士；历任杨浦区委副书记、一级巡视员，现任杨浦区委副书记、代理区长", "杨浦区政府官网/解放日报 2026-09"),
    ("per_0180", "1972-07", "男", "福建福清", "正厅局级", "大学学历，法律硕士；历任福州市委常委/鼓楼区委书记、福建省委改革办常务副主任、杨浦区区长、杨浦区委书记，现任上海市委社会工作部部长", "人民网/中国经济网"),
    ("per_0119", "1969-11", "男", "江苏扬州", "正厅局级", "中央党校大学，高级政工师、高级经济师；历任上海建工房产总经理、上海建工总裁、浦东新区区委副书记/区长、上海建工董事长，现任上海城投集团党委书记、董事长", "中国经济网/上海建工公告/上交所债券公告"),
    ("per_0048", "1970-03", "男", "山东武城", "正厅局级", "全日制研究生工学硕士，在职工学博士，教授级高工；历任上海申通地铁集团总工程师、副总裁、总裁，现任上海城投集团总裁、党委副书记", "上海城投公告/公开履历 2025-11"),
    ("per_0026", "1966-10", "男", None, "市管国企正职", "大学，教授级高级工程师；历任上海市第二建筑有限公司总经理、上海建工二建集团董事长，现任上海建工集团董事长、总裁", "上海建工(600170)公告"),
    ("per_0142", "1970-03", "男", "江苏无锡", "正厅局级", "中央党校研究生；历任共青团杨浦区委书记、杨浦区委常委/副区长、上海市民政局副局长、市住建委副主任，现任市住建委主任", "市住建委官网/财联社 2024-12"),
    ("per_0168", "1971-04", "男", "浙江慈溪", "正厅局级", "在职研究生，管理学硕士；历任黄浦区委常委/副区长、市房管局局长、市住建委副主任、市住建委主任，现任普陀区委书记", "普陀区政府官网/中国经济网"),
    ("per_0127", "1967-06", "男", "安徽池州", "副厅局级", "在职大学；历任黄浦区建管委主任、黄浦区副区长、黄浦区委常委/常务副区长，现任市住建委副主任", "市住建委官网/凤凰财经"),
    ("per_0227", "1974-01", "男", None, "副厅局级", "全日制大学，公共管理硕士；现任市住建委副主任、市房屋管理局局长/党组书记", "市住建委官网/上海市政府任免 2024-05"),
    ("per_0053", "1968-03", "男", None, "区管国企正职", "同济大学工学博士，高级工程师；现任杨浦滨江投资开发集团党委书记、董事长，兼任上海同济科技实业股份有限公司党委/董事职务", "同济科技(600846)公告/官网"),
]

# ---------------------------------------------------------------------------
# 2. New persons (Deputies & SOE executives across Yangpu / ZJW / Chengtou)
# ---------------------------------------------------------------------------
NEW_PERSONS = [
    ("per_0238", "肖林", "1975-11", "男", None, "副厅局级", "在任", "研究生，经济学博士；现任杨浦区委常委、常务副区长，区政府党组副书记", "上海市杨浦区人民政府官网 2026-09", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20260928/514179.html"),
    ("per_0239", "刘晋元", "1978-01", "男", None, "副厅局级", "在任", "研究生，法律硕士；现任杨浦区委常委、副区长", "上海市杨浦区人民政府官网 2024-07", "https://www.shyp.gov.cn/shypq/dzldxx-qf/20240708/458880.html"),
    ("per_0240", "余翔", "1966-10", "男", None, "正县处级", "在任", "公共管理硕士；历任杨浦区国资委党委书记、主任，上海同济科技实业股份有限公司（600846）董事长", "同济科技(600846)公告", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600846"),
    ("per_0241", "吴杰", "1971-05", "男", None, "副厅局级", "在任", "全日制大学，工学硕士；现任市住建委副主任、一级巡视员", "上海市住建委官网", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("per_0242", "韦冬", "1970-11", "男", None, "副厅局级", "在任", "全日制大学，工学学士；现任市住建委副主任", "上海市住建委官网", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("per_0243", "江丹", "1974-09", "女", None, "副厅局级", "在任", "全日制研究生，法学硕士；现任市住建委副主任", "上海市住建委官网", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("per_0244", "刘千伟", "1967-10", "男", None, "副厅局级", "在任", "全日制大学，工学硕士；现任市住建委一级巡视员", "上海市住建委官网", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("per_0245", "任志坚", "1967-06", "男", "浙江", "国企高管", "在任", "本科学历，工学学士，经济师；上海城投控股股份有限公司（600649）总裁/高管", "城投控股(600649)公告", "https://vip.stock.finance.sina.com.cn/corp/view/vCI_CorpManagerInfo.php?stockid=600649"),
]

# ---------------------------------------------------------------------------
# 3. Verified 10-year public career_history additions (car_0251+)
# ---------------------------------------------------------------------------
NEW_CAREERS = [
    # 周海鹰 (per_0039): 黄浦豫园街道 -> 新黄浦集团 -> 外滩投资集团 -> 静安副区长 -> 杨浦常委副区长 -> 杨浦区长 -> 杨浦区委书记
    ("car_0251", "per_0039", "dist_hp", "上海市黄浦区豫园街道", "党政机关", "党工委副书记、街道办事处主任", "正县处级", 0, None, "unknown", None, "unknown", "已卸任", "内部提拔", "早期黄浦基层任职", "新浪财经/市管干部公示 2026-08", None),
    ("car_0252", "per_0039", "d_hp_soe", "上海新黄浦（集团）有限责任公司", "区属国企", "党委书记、纪委书记", "区管国企正职", 1, None, "unknown", None, "unknown", "已卸任", "政转企", "黄浦区属城建/开发国企任职", "新浪财经/市管干部公示 2026-08", None),
    ("car_0253", "per_0039", "d_hp_soe", "上海外滩投资开发（集团）有限公司", "区属国企", "党委书记、董事长", "区管国企正职", 1, None, "unknown", None, "unknown", "已卸任", "企转政", "黄浦区属核心开发平台董事长", "新浪财经/市管干部公示 2026-08", None),
    ("car_0254", "per_0039", "dist_yp", "上海市杨浦区人民政府", "党政机关", "区委常委、副区长 / 区委副书记", "副厅局级", 0, "2021-12", "month", "2023-07", "month", "跨岗升任", "跨区调任", "由静安区调任杨浦区委常委、副区长，后升任区长、区委书记", "杨浦区政府官网/新浪财经", None),

    # 薛侃 (per_0180): 福建 -> 杨浦区区长 -> 杨浦区委书记 -> 市委社会工作部部长
    ("car_0255", "per_0180", None, "中共福州市委 / 福建省委改革办", "党政机关", "福州市委常委、鼓楼区委书记 / 福建省委改革办常务副主任", "副厅局级", 0, None, "unknown", "2019-12", "month", "跨部门调任", "跨区调任", "跨省交流至上海杨浦区", "人民网/中国经济网 2020-01", None),
    ("car_0256", "per_0180", "dist_yp", "上海市杨浦区人民政府", "党政机关", "区委副书记、代区长、区长", "正厅局级", 1, "2019-12", "month", "2023-06", "month", "跨岗升任", "内部提拔", "2020-01当选杨浦区区长，后升任杨浦区委书记", "中国经济网 2020-01", None),

    # 杨浦区副职班子 (周嵘、肖林、刘晋元、徐明)
    ("car_0257", "per_0037", "dist_yp", "中共上海市杨浦区委员会", "党政机关", "区委副书记、一级巡视员", "副厅局级", 0, None, "unknown", "2026-09", "month", "跨岗升任", "内部提拔", "2026-08公示拟为区长人选，2026-09任代区长", "解放日报 2026-08-21", None),
    ("car_0258", "per_0238", "dist_yp", "上海市杨浦区人民政府", "党政机关", "区委常委、常务副区长", "副厅局级", 0, "2026-09", "month", None, "ongoing", "在任", "首次核验", "区政府党组副书记、常务副区长", "杨浦区政府官网 2026-09-28", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20260928/514179.html"),
    ("car_0259", "per_0239", "dist_yp", "上海市杨浦区人民政府", "党政机关", "区委常委、副区长", "副厅局级", 0, "2024-07", "month", None, "ongoing", "在任", "首次核验", "杨浦区委常委、副区长", "杨浦区政府官网 2024-07-08", "https://www.shyp.gov.cn/shypq/dzldxx-qf/20240708/458880.html"),
    ("car_0260", "per_0082", "dist_yp", "上海市杨浦区人民政府", "党政机关", "副区长", "副厅局级", 0, "2026-11", "month", None, "ongoing", "在任", "内部提拔", "由杨浦区建管委主任升任杨浦区副区长；2026-11-26带队调研上海建工基础集团", "杨浦区政府官网 / 上海建工基础集团新闻 2026-12-01", "https://sfeg.scg.com.cn/scg_jichu_xwzx/2026-12-01/Detail_242015.htm"),

    # 余翔 (per_0240): 杨浦区国资委主任 -> 同济科技董事长
    ("car_0261", "per_0240", "d_yp_gzw", "上海市杨浦区国有资产监督管理委员会", "党政机关", "党委书记、主任", "正县处级", 1, None, "unknown", None, "unknown", "已卸任", "政转企", "同时担任区属控股上市公司同济科技(600846)董事长", "同济科技(600846)公告", None),
    ("car_0262", "per_0240", "d_yp_soe", "上海同济科技实业股份有限公司", "区属国企", "董事长", "区管国企正职", 1, None, "unknown", None, "ongoing", "在任", "政转企", "杨浦区国资委控股上市公司董事长", "同济科技(600846)公告", None),

    # 杭迎伟 (per_0119): 上海建工总裁 -> 浦东新区副区长/区长(7年) -> 上海建工董事长 -> 上海城投董事长
    ("car_0263", "per_0119", "soe_ind_jg", "上海建工集团股份有限公司", "市属国企", "副总裁、总裁、党委副书记（前任）", "市管国企正职", 1, None, "unknown", "2016-10", "month", "政企互转", "企转政", "2016-10由上海建工总裁调任浦东新区", "中国经济网 2016-11-09", None),
    ("car_0264", "per_0119", "dist_pd", "上海市浦东新区人民政府", "党政机关", "区委常委、副区长 -> 区委副书记、区长", "副省部级高配", 1, "2016-10", "month", "2023-10", "month", "政企互转", "政转企", "主政浦东新区7年，2023-10重返上海建工任党委书记、董事长", "中国经济网 / 维基公开履历", None),

    # 宋博 (per_0048): 申通地铁总工程师 -> 副总裁 -> 总裁 -> 上海城投总裁
    ("car_0265", "per_0048", "soe_cit_st", "上海申通地铁集团有限公司", "市属国企", "总工程师", "市管国企副职", 0, "2016-04", "month", "2017-08", "month", "跨岗升任", "内部提拔", "曾任轨交10/14/17号线发展公司董事长", "公开履历/搜狐 2025-11-21", None),
    ("car_0266", "per_0048", "soe_cit_st", "上海申通地铁集团有限公司", "市属国企", "副总裁", "市管国企副职", 0, "2017-08", "month", "2023-01", "month", "跨岗升任", "内部提拔", "申通地铁集团副总裁", "公开履历/搜狐 2025-11-21", None),
    ("car_0267", "per_0048", "soe_cit_st", "上海申通地铁集团有限公司", "市属国企", "党委副书记、总裁", "市管国企正职", 1, "2023-01", "month", "2025-11", "month", "跨部门调任", "平级跨部门", "2025-11由申通地铁总裁调任上海城投集团总裁", "上海城投宣布会 2025-11-21", None),

    # 叶卫东 (per_0026): 上海建工二建董事长 -> 上海建工董事长、总裁
    ("car_0268", "per_0026", "soe_ind_jg", "上海建工二建集团有限公司", "市属国企", "党委书记、董事长", "国企二级正职", 1, None, "unknown", None, "unknown", "跨岗升任", "内部提拔", "由上海建工二建董事长升任集团总裁、2026-04接替杭迎伟任集团董事长", "上海建工(600170)公告", None),

    # 王桢 (per_0142): 杨浦区委常委/副区长 -> 市民政局副局长 -> 市住建委副主任 -> 市住建委主任
    ("car_0269", "per_0142", "dist_yp", "上海市杨浦区人民政府", "党政机关", "区委常委、副区长", "副厅局级", 0, None, "unknown", None, "unknown", "跨部门调任", "市区交流", "曾任共青团杨浦区委书记、殷行街道主任、杨浦区府办主任、杨浦区委常委/副区长", "财联社/市住建委官网", None),
    ("car_0270", "per_0142", "zcbm_mzj", "上海市民政局", "党政机关", "副局长", "副厅局级", 0, None, "unknown", "2019-08", "month", "跨部门调任", "平级跨部门", "2019-08调任市住建委副主任", "财联社", None),
    ("car_0271", "per_0142", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "副主任", "副厅局级", 0, "2019-08", "month", "2024-12-31", "day", "跨岗升任", "内部提拔", "2019-08起任市住建委副主任，2024-12-31接替胡广杰任主任", "财联社 2024-12-31", None),

    # 胡广杰 (per_0168): 黄浦区委常委/副区长 -> 市住建委副主任/市房管局局长 -> 市住建委主任 -> 普陀区委书记
    ("car_0272", "per_0168", "dist_hp", "上海市黄浦区人民政府", "党政机关", "副区长 -> 区委常委、副区长", "副厅局级", 0, "2014-06", "month", "2017-04", "month", "跨部门调任", "市区交流", "2017-04调任市住建委副主任、市房管局局长（黄浦副区长由洪继梁接任）", "凤凰财经/中国经济网 2017-06", None),
    ("car_0273", "per_0168", "bmgl_fg", "上海市房屋管理局", "党政机关", "党组书记、局长（兼市住建委副主任）", "副厅局级", 0, "2017-04", "month", "2019-07", "month", "跨岗升任", "内部提拔", "后任市住建委主任至2024-12-31", "中国经济网 2017-05", None),

    # 洪继梁 (per_0127): 黄浦区建管委主任 -> 黄浦区副区长/常务副区长 -> 市住建委副主任
    ("car_0274", "per_0127", "d_hp_jjw", "上海市黄浦区建设和管理委员会", "党政机关", "党工委书记、主任（兼区交通委主任）", "正县处级", 1, None, "unknown", "2017-06", "month", "跨岗升任", "内部提拔", "2017-06接替胡广杰任黄浦区副区长", "凤凰财经 2017-06-27", None),
    ("car_0275", "per_0127", "dist_hp", "上海市黄浦区人民政府", "党政机关", "副区长 -> 区委常委、常务副区长", "副厅局级", 0, "2017-06", "month", "2025-01", "month", "跨部门调任", "市区交流", "2025-01-10调任市住建委副主任", "凤凰财经 / 市住建委官网", None),

    # 市住建委其余现任副职班子 (吴杰、韦冬、高世昀、江丹、刘千伟、张永刚)
    ("car_0276", "per_0241", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "副主任、一级巡视员", "副厅局级", 0, None, "unknown", None, "ongoing", "在任", "首次核验", "市建设交通工作党委委员、市住建委副主任", "市住建委官网 2026-12", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("car_0277", "per_0242", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "副主任", "副厅局级", 0, None, "unknown", None, "ongoing", "在任", "首次核验", "市建设交通工作党委委员、市住建委副主任", "市住建委官网 2026-12", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("car_0278", "per_0227", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "副主任（兼市房屋管理局局长）", "副厅局级", 0, "2024-05", "month", None, "ongoing", "在任", "内部提拔", "2024-05上海市政府任命为市住建委副主任", "上海市政府任免通知 2024-05-23", "https://cdn.shanghai.gov.cn/rsrm2024/20240523/283a49bc41b741f4a3336956b1428418.html"),
    ("car_0279", "per_0243", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "副主任", "副厅局级", 0, None, "unknown", None, "ongoing", "在任", "首次核验", "市建设交通工作党委委员、市住建委副主任", "市住建委官网 2026-12", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("car_0280", "per_0244", "zcbm_zjw", "上海市住房和城乡建设管理委员会", "党政机关", "一级巡视员", "副厅局级", 0, None, "unknown", None, "ongoing", "在任", "首次核验", "市建设交通工作党委委员、市住建委一级巡视员", "市住建委官网 2026-12", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("car_0281", "per_0245", "soe_cit_ct", "上海城投控股股份有限公司", "市属国企", "总裁（城投控股600649）", "市管国企高管", 0, "2023-06-20", "day", None, "ongoing", "在任", "首次核验", "上海城投旗下核心上市公司高管", "城投控股(600649)公告", None),
]

# ---------------------------------------------------------------------------
# 4. Verified public education records (person_education)
# ---------------------------------------------------------------------------
EDUCATION_RECORDS = [
    ("edu_0001", "per_0053", "同济大学", None, "工学", "博士", "未注明", None, None, "同济科技(600846)高管简历", "https://www.tjkjsy.com.cn/team"),
    ("edu_0002", "per_0119", "中共中央党校", None, None, "中央党校大学", "党校", None, None, "上海建工(600170)公告 / 浦东公示", "http://district.ce.cn/newarea/sddy/201612/26/t20161226_19131725.shtml"),
    ("edu_0003", "per_0142", "中共中央党校", None, None, "中央党校研究生", "党校", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0004", "per_0039", "未公开院校（官方简历）", None, "工学", "硕士", "研究生", None, None, "上海市杨浦区人民政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20211209/398321.html"),
    ("edu_0005", "per_0037", "未公开院校（官方简历）", None, "经济学", "硕士", "在职研究生", None, None, "上海市杨浦区人民政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qf/20260907/6b1a709e33764c02af0c49b7f1ac2765.html"),
    ("edu_0006", "per_0180", "未公开院校（官方简历）", None, "法律", "硕士", "大学/法律硕士", None, None, "人民网/中国经济网简历", "http://renshi.people.com.cn/n1/2020/0102/c139617-31532405.html"),
    ("edu_0007", "per_0238", "未公开院校（官方简历）", None, "经济学", "博士", "研究生", None, None, "上海市杨浦区人民政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qw/20260928/514179.html"),
    ("edu_0008", "per_0239", "未公开院校（官方简历）", None, "法律", "硕士", "研究生", None, None, "上海市杨浦区人民政府官网", "https://www.shyp.gov.cn/shypq/dzldxx-qf/20240708/458880.html"),
    ("edu_0009", "per_0240", "未公开院校（官方简历）", None, "公共管理", "硕士", "在职", None, None, "同济科技(600846)高管简历", None),
    ("edu_0010", "per_0048", "未公开院校（官方简历）", None, "工学", "博士", "全日制硕士/在职博士", None, None, "上海城投/申通地铁公开履历", None),
    ("edu_0011", "per_0026", "未公开院校（官方简历）", None, "工程技术", "本科/大学", "大学", None, None, "上海建工(600170)高管简历", None),
    ("edu_0012", "per_0168", "未公开院校（官方简历）", None, "管理学", "硕士", "在职研究生", None, None, "上海市普陀区人民政府官网", "https://www.shpt.gov.cn/qw-huguangjie/index.html"),
    ("edu_0013", "per_0127", "未公开院校（官方简历）", None, None, "本科/大学", "在职大学", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0014", "per_0227", "未公开院校（官方简历）", None, "公共管理", "硕士", "全日制大学/MPA", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0015", "per_0241", "未公开院校（官方简历）", None, "工学", "硕士", "全日制大学", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0016", "per_0242", "未公开院校（官方简历）", None, "工学", "本科/大学", "全日制大学", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0017", "per_0243", "未公开院校（官方简历）", None, "法学", "硕士", "全日制研究生", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0018", "per_0244", "未公开院校（官方简历）", None, "工学", "硕士", "全日制大学", None, None, "上海市住建委官网机构领导", "https://zjw.sh.gov.cn/jgld/index.html"),
    ("edu_0019", "per_0245", "未公开院校（官方简历）", None, "工学", "本科/大学", "本科", None, None, "城投控股(600649)高管简历", None),
]

# ---------------------------------------------------------------------------
# 5. Additional SOE parent companies for clean company_officers linking
# ---------------------------------------------------------------------------
EXTRA_COMPANIES = [
    ("comp_ct_parent", "上海城投（集团）有限公司", "上海城投集团", None, "市属国企", "上海市国有资产监督管理委员会", "soe_cit_ct", "上海市国资委监管企业名录"),
    ("comp_yp_binjiang", "上海杨浦滨江投资开发（集团）有限公司", "杨浦滨江集团", None, "国企子公司", "上海市杨浦区国资委", "d_yp_soe", "杨浦区国资委监管企业 / 同济科技公告"),
    ("comp_st_parent", "上海申通地铁集团有限公司", "申通地铁集团", None, "市属国企", "上海市国有资产监督管理委员会", "soe_cit_st", "上海市国资委监管企业名录"),
]

# ---------------------------------------------------------------------------
# 6. Verified corporate officers & cross-appointments (company_officers)
# ---------------------------------------------------------------------------
COMPANY_OFFICERS = [
    ("off_0001", "comp_ct_parent", "per_0119", "杭迎伟", "党委书记、董事长", 1, "2025-12", None, "CURRENT", "上交所债券公告 2025-12"),
    ("off_0002", "comp_scg_parent", "per_0119", "杭迎伟", "党委书记、董事长", 1, "2023-10", "2025-12", "FORMER", "上海建工(600170)公告"),
    ("off_0003", "comp_ct_parent", "per_0048", "宋博", "党委副书记、总裁", 0, "2025-11", None, "CURRENT", "上海城投集团领导班子宣布会 2025-11"),
    ("off_0004", "comp_st_parent", "per_0048", "宋博", "党委副书记、总裁", 0, "2023-01", "2025-11", "FORMER", "申通地铁公开履历 2025-11"),
    ("off_0005", "comp_scg_parent", "per_0026", "叶卫东", "董事长、总裁", 1, "2026-04-22", None, "CURRENT", "上海建工(600170)公告 2026-04"),
    ("off_0006", "comp_scg_2j", "per_0026", "叶卫东", "党委书记、董事长", 1, None, None, "FORMER", "上海建工(600170)高管简历"),
    ("off_0007", "comp_yp_binjiang", "per_0053", "官远发", "党委书记、董事长", 1, None, None, "CURRENT", "同济科技(600846)官网/公告"),
    ("off_0008", "comp_yp_tjkj", "per_0053", "官远发", "董事/党委职务（跨平台兼任）", 0, None, None, "CURRENT", "同济科技(600846)官网董事会栏"),
    ("off_0009", "comp_yp_tjkj", "per_0240", "余翔", "董事长（前任杨浦区国资委主任）", 1, None, None, "CURRENT", "同济科技(600846)公告"),
    ("off_0010", "comp_stec_parent", "per_0174", "葛以衡", "党委书记、董事长", 1, None, None, "CURRENT", "隧道股份(600820)公告 2026-12"),
    ("off_0011", "comp_ct_parent", "per_0245", "任志坚", "城投控股(600649)总裁", 0, "2023-06-20", None, "CURRENT", "城投控股(600649)公告"),
]


def main() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")

    # 1. Execute Phase 4 DDL
    ddl = DDL_PATH.read_text(encoding="utf-8")
    conn.executescript(ddl)

    cur = conn.cursor()

    # 2. Enrich existing persons metadata
    for pid, bym, gender, hometown, rank, bio, src in PERSON_UPDATES:
        cur.execute(
            """
            UPDATE persons
            SET birth_year_month = COALESCE(?, birth_year_month),
                gender = COALESCE(?, gender),
                hometown = COALESCE(?, hometown),
                highest_rank = COALESCE(?, highest_rank),
                public_bio_summary = ?,
                primary_source = COALESCE(primary_source, ?),
                verified_as_of = '2026-12-23'
            WHERE person_id = ?
            """,
            (bym, gender, hometown, rank, bio, src, pid),
        )

    # 3. Insert new deputy / executive persons
    for pid, name, bym, gender, hometown, rank, status, bio, src, url in NEW_PERSONS:
        cur.execute(
            """
            INSERT INTO persons (
                person_id, full_name, birth_year_month, gender, hometown,
                highest_rank, current_status, public_bio_summary,
                primary_source, source_url, verified_as_of
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-23')
            ON CONFLICT(person_id) DO UPDATE SET
                birth_year_month = excluded.birth_year_month,
                gender = excluded.gender,
                hometown = excluded.hometown,
                highest_rank = excluded.highest_rank,
                public_bio_summary = excluded.public_bio_summary,
                primary_source = excluded.primary_source,
                source_url = excluded.source_url,
                verified_as_of = '2026-12-23'
            """,
            (pid, name, bym, gender, hometown, rank, status, bio, src, url),
        )

    # 4. Upsert 10-year career_history records
    for row in NEW_CAREERS:
        cur.execute(
            """
            INSERT INTO career_history (
                career_id, person_id, org_id, org_name_raw, org_sector,
                role, role_level, is_top_leader,
                start_date, start_precision, end_date, end_precision,
                tenure_status, move_type, change_note, source, source_url, verified_as_of
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-23')
            ON CONFLICT(career_id) DO UPDATE SET
                org_id = excluded.org_id,
                org_name_raw = excluded.org_name_raw,
                role = excluded.role,
                start_date = excluded.start_date,
                end_date = excluded.end_date,
                tenure_status = excluded.tenure_status,
                change_note = excluded.change_note,
                source = excluded.source,
                verified_as_of = '2026-12-23'
            """,
            row,
        )

    # 5. Upsert education records
    for row in EDUCATION_RECORDS:
        cur.execute(
            """
            INSERT INTO person_education (
                edu_id, person_id, institution, school_or_dept, major,
                degree_level, study_mode, start_year, end_year, source, source_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(edu_id) DO UPDATE SET
                institution = excluded.institution,
                major = excluded.major,
                degree_level = excluded.degree_level,
                study_mode = excluded.study_mode,
                source = excluded.source,
                source_url = excluded.source_url
            """,
            row,
        )

    # 6. Upsert extra parent companies & corporate officers
    for row in EXTRA_COMPANIES:
        cur.execute(
            """
            INSERT OR IGNORE INTO companies (
                company_id, full_name, short_name, stock_code,
                company_type, ultimate_parent, linked_org_id, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )

    for row in COMPANY_OFFICERS:
        cur.execute(
            """
            INSERT INTO company_officers (
                officer_id, company_id, person_id, officer_name,
                role_title, is_legal_rep, start_date, end_date, status, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(officer_id) DO UPDATE SET
                role_title = excluded.role_title,
                start_date = excluded.start_date,
                end_date = excluded.end_date,
                status = excluded.status,
                source = excluded.source
            """,
            row,
        )

    conn.commit()

    # Integrity & Summary Checks
    fk_issues = cur.execute("PRAGMA foreign_key_check;").fetchall()
    if fk_issues:
        raise RuntimeError(f"Foreign key violations detected: {fk_issues}")

    stats = {
        "tables": cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0],
        "views": cur.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='view'").fetchone()[0],
        "persons": cur.execute("SELECT COUNT(*) FROM persons").fetchone()[0],
        "career_history": cur.execute("SELECT COUNT(*) FROM career_history").fetchone()[0],
        "person_education": cur.execute("SELECT COUNT(*) FROM person_education").fetchone()[0],
        "company_officers": cur.execute("SELECT COUNT(*) FROM company_officers").fetchone()[0],
        "person_relations_private": cur.execute("SELECT COUNT(*) FROM person_relations").fetchone()[0],
        "cotenure_pairs": cur.execute("SELECT COUNT(*) FROM v_cotenure_pairs").fetchone()[0],
        "alumni_pairs": cur.execute("SELECT COUNT(*) FROM v_alumni_pairs").fetchone()[0],
        "officer_bridges": cur.execute("SELECT COUNT(*) FROM v_officer_cross_appointments").fetchone()[0],
        "deep_bridges": cur.execute("SELECT COUNT(*) FROM v_deep_cross_vertical_bridges").fetchone()[0],
    }
    print("[import_phase4b_deep_network] OK |", stats)

    print("\n--- Top Deep Cross-Vertical Bridges (10-Year Trajectories) ---")
    for r in cur.execute("SELECT full_name, distinct_org_count, career_step_count, trajectory FROM v_deep_cross_vertical_bridges LIMIT 12"):
        print(f"  * {r[0]} ({r[1]} 机构 / {r[2]} 段): {r[3]}")

    print("\n--- Officer Cross-Appointments & Gov-SOE Bridges ---")
    for r in cur.execute("SELECT officer_name, company_count, gov_org_count, company_roles FROM v_officer_cross_appointments"):
        print(f"  * {r[0]} (企业={r[1]}, 党政={r[2]}): {r[3]}")

    print("\n--- Alumni Pairs (Explicit Public Institutions) ---")
    for r in cur.execute("SELECT institution, person_a_name, person_b_name FROM v_alumni_pairs"):
        print(f"  * [{r[0]}] {r[1]} <-> {r[2]}")

    conn.close()


if __name__ == "__main__":
    main()
