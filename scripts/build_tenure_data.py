import json
import csv
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

OUT_JSON = DATA_DIR / "shanghai_tenure_records.json"
OUT_CSV = DATA_DIR / "shanghai_tenure_records.csv"

records = [
    # 市发改委
    {"id": "ten_01", "org_id": "zcbm_fgw", "org_name": "市发改委", "person": "顾军", "role": "主任", "start_date": "", "end_date": "2026-03-31", "status": "已卸任", "change_note": "2026-03-31 市十六届人大常委会第29次会议决定免去", "source": "解放日报/澎湃新闻 2026-03-31"},
    {"id": "ten_02", "org_id": "zcbm_fgw", "org_name": "市发改委", "person": "刘健", "role": "主任", "start_date": "2026-03-31", "end_date": "", "status": "在任", "change_note": "接替顾军；市十六届人大常委会第29次会议决定任命（兼市政府副秘书长）", "source": "解放日报 2026-03-31"},
    {"id": "ten_03", "org_id": "zcbm_fgw", "org_name": "市发改委", "person": "陈彦峰", "role": "副主任", "start_date": "2024-03-01", "end_date": "", "status": "在任", "change_note": "市政府任免信息公布任命", "source": "澎湃新闻 2024-03-01"},
    # 市住建委
    {"id": "ten_04", "org_id": "zcbm_zjw", "org_name": "市住建委", "person": "胡广杰", "role": "主任", "start_date": "", "end_date": "2024-12-31", "status": "已卸任", "change_note": "2024-12-31 市十六届人大常委会第18次会议决定免去", "source": "界面新闻 2024-12-31"},
    {"id": "ten_05", "org_id": "zcbm_zjw", "org_name": "市住建委", "person": "王桢", "role": "主任", "start_date": "2024-12-31", "end_date": "", "status": "在任", "change_note": "接替胡广杰；市十六届人大常委会第18次会议决定任命", "source": "解放日报/财联社 2024-12-31"},
    {"id": "ten_06", "org_id": "zcbm_zjw", "org_name": "市住建委", "person": "洪继梁", "role": "副主任", "start_date": "2025-01-10", "end_date": "", "status": "在任", "change_note": "上海市人民政府文件任命", "source": "shanghai.gov.cn 2025-01-17"},
    # 市规资局
    {"id": "ten_07", "org_id": "zcbm_gzj", "org_name": "市规资局", "person": "张玉鑫", "role": "局长", "start_date": "", "end_date": "2026-11-20", "status": "已卸任", "change_note": "2026-11-20 市十六届人大常委会第35次会议决定免去", "source": "解放日报/上观新闻 2026-11-20"},
    {"id": "ten_08", "org_id": "zcbm_gzj", "org_name": "市规资局", "person": "孙珊", "role": "局长", "start_date": "2026-11-20", "end_date": "", "status": "在任", "change_note": "接替张玉鑫；市十六届人大常委会第35次会议决定任命", "source": "解放日报/澎湃新闻 2026-11-20"},
    {"id": "ten_09", "org_id": "zcbm_gzj", "org_name": "市规资局", "person": "宋唯", "role": "副局长", "start_date": "2025-04-10", "end_date": "", "status": "在任", "change_note": "市政府人事任免公开披露（公开报道日）", "source": "解放日报 2025-04-10"},
    {"id": "ten_10", "org_id": "zcbm_gzj", "org_name": "市规资局", "person": "李玉梅", "role": "副局长（挂职）", "start_date": "2025-10-14", "end_date": "", "status": "在任", "change_note": "市政府通知挂职任命", "source": "shanghai.gov.cn 2025-10-20"},
    # 市财政局
    {"id": "ten_11", "org_id": "zcbm_czj", "org_name": "市财政局", "person": "王华杰", "role": "局长", "start_date": "", "end_date": "2024-08-21", "status": "已卸任", "change_note": "2024-08-21 市十六届人大常委会决定免去", "source": "界面新闻 2024-08-21"},
    {"id": "ten_12", "org_id": "zcbm_czj", "org_name": "市财政局", "person": "王蔚静", "role": "局长", "start_date": "2024-08-21", "end_date": "", "status": "在任", "change_note": "接替王华杰；市十六届人大常委会决定任命", "source": "界面新闻 2024-08-21"},
    {"id": "ten_13", "org_id": "zcbm_czj", "org_name": "市财政局", "person": "申红", "role": "副局长", "start_date": "2024-04-08", "end_date": "", "status": "在任", "change_note": "上海市人民政府通知任命", "source": "shanghai.gov.cn 2024-04-22"},
    {"id": "ten_14", "org_id": "zcbm_czj", "org_name": "市财政局", "person": "沈洁", "role": "副局长", "start_date": "2024-12-05", "end_date": "", "status": "在任", "change_note": "上海市人民政府通知任命", "source": "shanghai.gov.cn 2024-12-16"},
    # 市国资委
    {"id": "ten_15", "org_id": "ts_gzw", "org_name": "市国资委", "person": "贺青", "role": "党委书记、主任", "start_date": "2023-11", "end_date": "2026-07-06", "status": "跨岗升任", "change_note": "2026-03 升任上海市副市长，兼任市国资委主任至 2026-07-06", "source": "证券时报/中国经济网 2026-07-06"},
    {"id": "ten_16", "org_id": "ts_gzw", "org_name": "市国资委", "person": "周小全", "role": "党委书记、主任", "start_date": "2026-07-06", "end_date": "", "status": "在任", "change_note": "接替贺青；2026-07-06 市国资委系统干部大会宣布", "source": "gzw.sh.gov.cn/中国经济网 2026-07-06"},
    # 市交通委
    {"id": "ten_17", "org_id": "zcbm_jtw", "org_name": "市交通委", "person": "于福林", "role": "主任", "start_date": "", "end_date": "2025-11-26", "status": "已卸任", "change_note": "2025-11-26 市十六届人大常委会第25次会议决定免去", "source": "中国交通新闻网 2025-11-28"},
    {"id": "ten_18", "org_id": "zcbm_jtw", "org_name": "市交通委", "person": "肖辉", "role": "副主任", "start_date": "2025-02", "end_date": "2025-11-26", "status": "跨岗升任", "change_note": "原青浦区副区长；2025-11 升任市交通委主任", "source": "zgjtqx.org.cn 2025-11-27"},
    {"id": "ten_19", "org_id": "zcbm_jtw", "org_name": "市交通委", "person": "肖辉", "role": "党组书记、主任", "start_date": "2025-11-26", "end_date": "", "status": "在任", "change_note": "接替于福林；市十六届人大常委会第25次会议决定任命", "source": "解放日报 2025-11-26"},
    # 市审计局
    {"id": "ten_20", "org_id": "zcbm_sjj", "org_name": "市审计局", "person": "刘向民", "role": "局长", "start_date": "2020-10-27", "end_date": "2026-11-20", "status": "已卸任", "change_note": "2026-11-20 市十六届人大常委会第35次会议决定免去（公开信息暂未见继任者）", "source": "澎湃新闻 2020-10-27 / 凤凰网 2026-11-20"},
    {"id": "ten_21", "org_id": "zcbm_sjj", "org_name": "市审计局", "person": "杜娟", "role": "副局长", "start_date": "2025-04-25", "end_date": "2026-10-19", "status": "已卸任", "change_note": "2026-10-19 市政府发布免去通知", "source": "shanghai.gov.cn 2025-05-22 / 澎湃新闻 2026-10-19"},
    {"id": "ten_22", "org_id": "zcbm_sjj", "org_name": "市审计局", "person": "薛波", "role": "副局长（挂职）", "start_date": "2026-10-26", "end_date": "", "status": "在任", "change_note": "市政府通知挂职任命", "source": "shanghai.gov.cn 2026-11-06"},
    # 市数据局 & 市科委（含跨部门调动轨迹）
    {"id": "ten_23", "org_id": "zcbm_sjj2", "org_name": "市数据局", "person": "徐惠丽", "role": "局长（首任）", "start_date": "2024-01-18", "end_date": "", "status": "已卸任(截止待补)", "change_note": "2024-01-18 首任任命；后续由邵军接任，具体卸任日期未在本次检索结果明确", "source": "财联社/中国经济网 2024-01-18"},
    {"id": "ten_24", "org_id": "zcbm_sjj2", "org_name": "市数据局", "person": "邵军", "role": "局长", "start_date": "", "end_date": "2026-11-20", "status": "跨部门调任", "change_note": "2026-11-20 免去市数据局局长职务，同日转任市科委主任", "source": "中国经济网/解放日报 2026-11-20"},
    {"id": "ten_25", "org_id": "zcbm_sjj2", "org_name": "市数据局", "person": "钱晓", "role": "副局长", "start_date": "2025-04-11", "end_date": "", "status": "在任", "change_note": "市政府通知任命", "source": "shanghai.gov.cn 2025-04-25"},
    {"id": "ten_26", "org_id": "zcbm_sjj2", "org_name": "市数据局", "person": "翁轶丛", "role": "副局长", "start_date": "2025-04-11", "end_date": "", "status": "在任", "change_note": "市政府通知任命", "source": "shanghai.gov.cn 2025-04-25"},
    {"id": "ten_27", "org_id": "zcbm_kw", "org_name": "市科委", "person": "骆大进", "role": "主任", "start_date": "", "end_date": "2026-11-20", "status": "跨部门调任", "change_note": "2026-11-20 免去市科委主任职务，转任浦东新区区委副书记、区政府党组书记", "source": "上观新闻/国际金融报 2026-11-20"},
    {"id": "ten_28", "org_id": "zcbm_kw", "org_name": "市科委", "person": "邵军", "role": "主任", "start_date": "2026-11-20", "end_date": "", "status": "在任", "change_note": "接替骆大进；由市数据局局长转任", "source": "解放日报/国际金融报 2026-11-20"},
    # 市市场监管局 & 市药监局
    {"id": "ten_29", "org_id": "zcbm_scjg", "org_name": "市市场监管局", "person": "李泽龙", "role": "局长", "start_date": "2026-01-30", "end_date": "", "status": "在任", "change_note": "市十六届人大常委会第28次会议决定任命", "source": "解放日报/界面新闻 2026-01-30"},
    {"id": "ten_30", "org_id": "zcbm_scjg", "org_name": "市市场监管局", "person": "崔浩", "role": "副局长（兼市药监局局长）", "start_date": "2026-10-19", "end_date": "", "status": "在任", "change_note": "2026-10-19 公开任免，同时任命为市药品监督管理局局长", "source": "澎湃新闻 2026-10-19"},
    # 市经信委
    {"id": "ten_31", "org_id": "zcbm_jxw", "org_name": "市经信委", "person": "张英", "role": "主任", "start_date": "2023-11-23", "end_date": "2025-09-25", "status": "已卸任", "change_note": "2025-09-25 市十六届人大常委会第24次会议决定免去", "source": "中国经济网/人民网 2025-09-26"},
    {"id": "ten_32", "org_id": "zcbm_jxw", "org_name": "市经信委", "person": "潘焱", "role": "副主任", "start_date": "2025-09-18", "end_date": "", "status": "在任", "change_note": "市政府通知任命", "source": "shanghai.gov.cn 2025-09-26"},
    {"id": "ten_33", "org_id": "zcbm_jxw", "org_name": "市经信委", "person": "葛东波", "role": "副主任", "start_date": "", "end_date": "2026-10-19", "status": "已卸任", "change_note": "2026-10-19 市政府发布免去通知", "source": "上观新闻 2026-10-20"},
    {"id": "ten_34", "org_id": "zcbm_jxw", "org_name": "市经信委", "person": "俞文杰", "role": "副主任（挂职）", "start_date": "2026-05-22", "end_date": "", "status": "在任", "change_note": "市政府通知挂职任命", "source": "shanghai.gov.cn 2026-05-27"},
    {"id": "ten_35", "org_id": "zcbm_jxw", "org_name": "市经信委", "person": "裘薇", "role": "副主任", "start_date": "2026-11-20", "end_date": "", "status": "在任", "change_note": "市政府通知任命", "source": "shanghai.gov.cn / 解放日报 2026-11-21"},
    # 市城投集团
    {"id": "ten_36", "org_id": "soe_cit_ct", "org_name": "市城投集团", "person": "蒋曙杰", "role": "党委书记、董事长", "start_date": "", "end_date": "2025-09-26", "status": "被查免职", "change_note": "2025-08-18 通报接受审查调查；2025-09-26 市政府免职（后双开）", "source": "财新网 2025-08-18 / 北京日报 2025-09-26"},
    {"id": "ten_37", "org_id": "soe_cit_ct", "org_name": "市城投集团", "person": "杭迎伟", "role": "董事长", "start_date": "2025-12", "end_date": "", "status": "在任", "change_note": "沪府任〔2025〕135号，上交所债券公告披露变动", "source": "上交所公告 2025-12-16"},
    {"id": "ten_38", "org_id": "soe_cit_ct", "org_name": "市城投集团", "person": "宋博", "role": "总裁", "start_date": "2025-12-12", "end_date": "", "status": "在任", "change_note": "2025-12-12 公开人事任免报道", "source": "大河财立方 2025-12-12"},
    # 市委金融办
    {"id": "ten_39", "org_id": "sw_jrb", "org_name": "市委金融办", "person": "李俊杰", "role": "常务副主任（兼地方金融监管局长）", "start_date": "2026-07-05", "end_date": "", "status": "在任", "change_note": "2026-07-05 市委金融办领导班子宣布会", "source": "中国经济网 2026-07-06"},
]

out = {
    "metadata": {
        "title": "上海市重点部门公开人事任职时间轴与变动记录（核验版）",
        "as_of_date": "2026-12-22",
        "note": "仅收录已通过官方公告或权威财经/党政媒体公开核验的任职起止日期；未核验的部门及起始日期留空（绝不编造），支持继续导入补全。",
        "count": len(records)
    },
    "records": records
}

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "机构ID", "机构简称", "姓名", "职务", "任职开始日期", "任职结束日期", "当前状态", "变动说明", "公开来源"])
    for r in records:
        w.writerow([r["id"], r["org_id"], r["org_name"], r["person"], r["role"], r["start_date"] or "未披露/待补", r["end_date"] or "至今(在任)" if r["status"]=="在任" else (r["end_date"] or "待补"), r["status"], r["change_note"], r["source"]])

print(f"Saved {len(records)} verified tenure records.")
print("By org:", dict(Counter(r["org_name"] for r in records)))
print("By status:", dict(Counter(r["status"] for r in records)))
