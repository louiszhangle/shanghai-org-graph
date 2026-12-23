#!/usr/bin/env python3
"""Migrate Phase 1 leaders & tenure_records into Phase 2 persons & career_history.

Reads:
  - data/shanghai_full_graph_v2.json
  - data/shanghai_230_top_leaders_master.json
  - data/shanghai_tenure_records.json

Writes:
  - data/shanghai_persons_career.json (conforms to schemas/person_career_record.schema.json)
  - data/shanghai_persons_career.csv  (UTF-8-BOM flat career_history table)
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

GRAPH_JSON = DATA_DIR / "shanghai_full_graph_v2.json"
LEADERS_JSON = DATA_DIR / "shanghai_230_top_leaders_master.json"
TENURE_JSON = DATA_DIR / "shanghai_tenure_records.json"

OUT_JSON = DATA_DIR / "shanghai_persons_career.json"
OUT_CSV = DATA_DIR / "shanghai_persons_career.csv"

AS_OF_DATE = "2026-12-22"

# Known same-name DIFFERENT individuals (keyed by (full_name, org_id)) -> distinct disambiguation key
SAME_NAME_DISAMBIGUATION = {
    ("刘平", "dist_cn"): ("dist_cn", "长宁区区长"),
    ("刘平", "dist_fx"): ("dist_fx", "奉贤区委书记"),
    ("王珏", "zcbm_sthj"): ("zcbm_sthj", "市生态环境局局长"),
    ("王珏", "zcbm_mz"): ("zcbm_mz", "市民族宗教局党组书记"),
}

# Explicit former-leader extraction for the 11 vacant/changed orgs not already in tenure_records
# (zcbm_jxw/张英, zcbm_sjj/刘向民, zcbm_sjj2/邵军 are already covered by tenure_records)
VACANT_FORMER_LEADERS = {
    "sw_zfw": ("朱忠明", "市委政法委书记", "2026-08", "month", "跨部门调任", "平级跨部门", "原书记朱忠明已转任市长"),
    "sw_jmrh": ("彭崧", "常务副主任", "2026-07-21", "day", "被查免职", "免职/涉查", "原常务副主任彭崧 2026-07-21 双开"),
    "zs_xfb": ("盖博华", "主任", "2026-08", "month", "跨部门调任", "平级跨部门", "原主任盖博华转任市机管局"),
    "soe_ind_hj": ("顾伟华", "董事长", "2026-11-21", "day", "辞任", "退休/辞任", "原董事长顾伟华 2026-11-21 因年龄原因辞任"),
    "soe_ind_dhls": ("曹炜", "董事长", None, "unknown", "被查免职", "免职/涉查", "原董事长曹炜被双开"),
    "soe_ind_dfgj": ("童继生", "董事长", "2025", "year", "已卸任", "退休/辞任", "原董事长童继生 2025 免职（沪府任〔2025〕75号）"),
    "soe_cit_nt": ("张国坤", "董事长", "2026-01-16", "day", "被查免职", "免职/涉查", "原董事长张国坤 2026-01 被查、10月公诉"),
    "d_hp_gzw": ("沈丹娜", "党委书记、主任", "2025-02", "month", "跨岗升任", "内部提拔", "原主任沈丹娜 2025-02 升任黄浦区副区长"),
}

# Verified predecessor tenures explicitly cited in master registry (e.g. "接替杭迎伟")
# Tuple: (full_name, org_id, role, end_date, end_precision, status, move_type, change_note, source)
VERIFIED_PREDECESSORS = [
    (
        "杭迎伟",
        "soe_ind_jg",
        "党委书记、董事长",
        "2025-12",
        "month",
        "跨部门调任",
        "平级跨部门",
        "原上海建工集团党委书记、董事长，2025-12 调任上海城投集团党委书记、董事长（由蒋曙杰接替）",
        "上海建工/上海城投官网及 230 机构一把手总表（接替杭迎伟）",
    ),
    (
        "周海鹰",
        "dist_ja",
        "区委常委、副区长",
        "2023-05-25",
        "day",
        "跨岗升任",
        "跨区调任",
        "2023-05-25 由静安区委常委、副区长调任杨浦区代区长（后任区长）",
        "中国经济网/凤凰网 2023-05-26；解放日报 2026-08-31",
    ),
    (
        "周海鹰",
        "dist_yp",
        "区委副书记、区长",
        "2026-09-04",
        "day",
        "跨岗升任",
        "内部提拔",
        "2023-05-25 任杨浦区代区长/区长，2026-08-31 升任杨浦区委书记，2026-09-04 辞去区长职务（由周嵘接任代区长）",
        "解放日报 2026-08-31；澎湃新闻 2026-09-04",
    ),
    (
        "薛侃",
        "dist_yp",
        "区委书记（前任区长）",
        "2026-08-31",
        "day",
        "已卸任",
        "平级跨部门",
        "2023-05-25 辞去杨浦区区长职务任区委书记，2026-08-31 不再担任杨浦区委书记（由周海鹰接任）",
        "中国经济网 2023-05-26；解放日报 2026-08-31",
    ),
]



def map_sector(category: str) -> str:
    if category == "司法机关":
        return "司法机关"
    if category == "市属国企":
        return "市属国企"
    if category == "区属城投平台":
        return "区属国企"
    return "党政机关"


def clean_person_name(raw: str) -> str:
    return re.sub(r"[（(][^）)]*[）)]", "", raw).strip()


def parse_start_date(raw: str) -> tuple[str | None, str]:
    """Parse start_date ONLY when text represents an appointment/start date, not '在任' confirmation."""
    if not raw:
        return None, "unknown"
    s = raw.strip()
    # If text only indicates "as-of active" (e.g. '2026-11在任', '公开报道在任', '官网在任')
    if any(k in s for k in ("公开报道", "官网在任", "变动", "处分")) and not re.search(r"(当选|任命)", s):
        return None, "unknown"
    if re.fullmatch(r"\d{4}-\d{2}在任", s) or re.fullmatch(r"\d{4}-\d{2}\s*/\s*\d{4}-\d{2}在任", s):
        return None, "unknown"
    if "在任" in s and not re.search(r"(当选|任命)", s):
        return None, "unknown"
    # Match exact YYYY-MM-DD, YYYY-MM, or YYYY at beginning
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1), "day"
    m = re.match(r"^(\d{4}-\d{2})(?!\d)", s)
    if m:
        return m.group(1), "month"
    m = re.match(r"^(\d{4})(?!\d)", s)
    if m:
        return m.group(1), "year"
    return None, "unknown"


def parse_date_precision(d: str | None) -> tuple[str | None, str]:
    if not d:
        return None, "unknown"
    d = d.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return d, "day"
    if re.fullmatch(r"\d{4}-\d{2}", d):
        return d, "month"
    if re.fullmatch(r"\d{4}", d):
        return d, "year"
    return None, "unknown"


def infer_move_type(prev_org: dict | None, curr_org: dict | None, status: str) -> str:
    if status == "被查免职":
        return "免职/涉查"
    if status == "辞任":
        return "退休/辞任"
    if not prev_org or not curr_org:
        return "首次核验"
    if prev_org["id"] == curr_org["id"]:
        return "内部提拔"
    prev_sec = map_sector(prev_org["category"])
    curr_sec = map_sector(curr_org["category"])
    if prev_sec == "党政机关" and curr_sec in ("市属国企", "区属国企"):
        return "政转企"
    if prev_sec in ("市属国企", "区属国企") and curr_sec == "党政机关":
        return "企转政"
    if prev_org["layer"] != curr_org["layer"]:
        return "市区交流"
    if prev_org["layer"] == "区级" and curr_org["layer"] == "区级":
        return "跨区调任"
    return "平级跨部门"


def main() -> None:
    graph = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
    leaders = json.loads(LEADERS_JSON.read_text(encoding="utf-8"))["rows"]
    tenures = json.loads(TENURE_JSON.read_text(encoding="utf-8"))["records"]

    nodes_by_id = {n["id"]: n for n in graph["nodes"]}

    # Person accumulator keyed by canonical person_key = (full_name, disambig_tag)
    persons_map: dict[tuple[str, str], dict] = {}
    career_dedup: set[tuple[tuple[str, str], str, str, str]] = set()

    def get_person_key(full_name: str, org_id: str) -> tuple[str, str]:
        if (full_name, org_id) in SAME_NAME_DISAMBIGUATION:
            tag, _ = SAME_NAME_DISAMBIGUATION[(full_name, org_id)]
            return (full_name, tag)
        return (full_name, "default")

    def ensure_person(full_name: str, org_id: str, raw_name: str, source: str, rank: str | None) -> dict:
        pkey = get_person_key(full_name, org_id)
        if pkey not in persons_map:
            disambig = SAME_NAME_DISAMBIGUATION.get((full_name, org_id), (None, None))[1]
            persons_map[pkey] = {
                "full_name": full_name,
                "aliases": set(),
                "highest_rank": rank,
                "current_status": "在任",
                "disambiguation_note": disambig,
                "primary_source": source,
                "verified_as_of": AS_OF_DATE,
                "career_history": [],
            }
        p = persons_map[pkey]
        if raw_name and raw_name != full_name:
            p["aliases"].add(raw_name)
        if not p["highest_rank"] and rank:
            p["highest_rank"] = rank
        return p

    # 1. Load all 39 verified tenure_records first (highest date fidelity)
    tenure_covered_org_person: set[tuple[str, str]] = set()
    for t in tenures:
        org_id = t["org_id"]
        node = nodes_by_id[org_id]
        full_name = clean_person_name(t["person"])
        p = ensure_person(full_name, org_id, t["person"], t["source"], node.get("admin_rank"))
        pkey = get_person_key(full_name, org_id)

        s_date, s_prec = parse_date_precision(t.get("start_date"))
        if t["status"] == "在任":
            e_date, e_prec = None, "ongoing"
        else:
            e_date, e_prec = parse_date_precision(t.get("end_date"))

        is_top = 0 if any(k in t["role"] for k in ("副局长", "副主任", "总裁")) else 1
        rec = {
            "org_id": org_id,
            "org_name_raw": node["name"],
            "org_sector": map_sector(node["category"]),
            "role": t["role"],
            "role_level": node.get("admin_rank"),
            "is_top_leader": bool(is_top),
            "start_date": s_date,
            "start_precision": s_prec,
            "end_date": e_date,
            "end_precision": e_prec,
            "tenure_status": t["status"],
            "move_type": None,
            "change_note": t.get("change_note") or None,
            "source": t["source"],
            "source_url": None,
            "verified_as_of": AS_OF_DATE,
            "legacy_tenure_id": t["id"],
        }
        p["career_history"].append(rec)
        tenure_covered_org_person.add((org_id, full_name))
        career_dedup.add((pkey, org_id, t["role"], t["status"]))

    # 2. Load verified leaders from 230 master registry
    for r in leaders:
        org_id = r["org_id"]
        # Skip composite top summary node 'sh_top' (duplicated by 'sw' and 'szf')
        if org_id == "sh_top":
            continue
        node = nodes_by_id[org_id]

        if r["status"] == "待核验采集":
            continue

        if r["status"] == "原任已免/待补继任":
            if org_id in VACANT_FORMER_LEADERS:
                fname, frole, f_end, f_eprec, f_status, f_move, f_note = VACANT_FORMER_LEADERS[org_id]
                if (org_id, fname) in tenure_covered_org_person:
                    continue
                p = ensure_person(fname, org_id, fname, r["source"], node.get("admin_rank"))
                rec = {
                    "org_id": org_id,
                    "org_name_raw": node["name"],
                    "org_sector": map_sector(node["category"]),
                    "role": frole,
                    "role_level": node.get("admin_rank"),
                    "is_top_leader": True,
                    "start_date": None,
                    "start_precision": "unknown",
                    "end_date": f_end,
                    "end_precision": f_eprec,
                    "tenure_status": f_status,
                    "move_type": f_move,
                    "change_note": f_note,
                    "source": r["source"],
                    "source_url": None,
                    "verified_as_of": AS_OF_DATE,
                    "legacy_tenure_id": None,
                }
                p["career_history"].append(rec)
            continue

        # status == '已核验': split dual leaders only on '/' outside parentheses
        split_outside_parens = lambda text: [x.strip() for x in re.split(r"\s*/\s*(?![^（(]*[）)])", text) if x.strip()]
        raw_names = split_outside_parens(r["leader_name"])
        raw_titles = split_outside_parens(r["leader_title"])
        raw_dates = split_outside_parens(r["tenure_start_or_as_of"])

        for idx, raw_n in enumerate(raw_names):
            full_name = clean_person_name(raw_n)
            if not full_name:
                continue
            # If already covered as active in tenure_records for this exact org_id, enrich role/alias only
            if (org_id, full_name) in tenure_covered_org_person:
                p = ensure_person(full_name, org_id, raw_n, r["source"], node.get("admin_rank"))
                continue

            title = raw_titles[idx] if idx < len(raw_titles) else r["leader_title"]
            # Preserve '(代)' or '(兼)' qualifier in role if present in raw_n
            if "(代)" in raw_n and "代" not in title:
                title = f"{title}（代）"
            if "(兼)" in raw_n and "兼" not in title:
                title = f"{title}（兼）"

            date_hint = raw_dates[idx] if len(raw_names) > 1 and idx < len(raw_dates) else r["tenure_start_or_as_of"]
            s_date, s_prec = parse_start_date(date_hint)

            p = ensure_person(full_name, org_id, raw_n, r["source"], node.get("admin_rank"))
            pkey = get_person_key(full_name, org_id)
            if (pkey, org_id, title, "在任") in career_dedup:
                continue
            rec = {
                "org_id": org_id,
                "org_name_raw": node["name"],
                "org_sector": map_sector(node["category"]),
                "role": title,
                "role_level": node.get("admin_rank"),
                "is_top_leader": True,
                "start_date": s_date,
                "start_precision": s_prec,
                "end_date": None,
                "end_precision": "ongoing",
                "tenure_status": "在任",
                "move_type": None,
                "change_note": f"核验基线：{r['tenure_start_or_as_of']}" if r["tenure_start_or_as_of"] else None,
                "source": r["source"],
                "source_url": None,
                "verified_as_of": AS_OF_DATE,
                "legacy_tenure_id": None,
            }
            p["career_history"].append(rec)
            career_dedup.add((pkey, org_id, title, "在任"))

    # 2b. Add verified predecessors cited in master registry
    for fname, org_id, frole, f_end, f_eprec, f_status, f_move, f_note, f_src in VERIFIED_PREDECESSORS:
        node = nodes_by_id[org_id]
        p = ensure_person(fname, org_id, fname, f_src, node.get("admin_rank"))
        pkey = get_person_key(fname, org_id)
        if (pkey, org_id, frole, f_status) not in career_dedup:
            p["career_history"].append({
                "org_id": org_id,
                "org_name_raw": node["name"],
                "org_sector": map_sector(node["category"]),
                "role": frole,
                "role_level": node.get("admin_rank"),
                "is_top_leader": True,
                "start_date": None,
                "start_precision": "unknown",
                "end_date": f_end,
                "end_precision": f_eprec,
                "tenure_status": f_status,
                "move_type": f_move,
                "change_note": f_note,
                "source": f_src,
                "source_url": None,
                "verified_as_of": AS_OF_DATE,
                "legacy_tenure_id": None,
            })
            career_dedup.add((pkey, org_id, frole, f_status))

    # 3. Sort career histories chronologically, assign move_type, person_status, and deterministic IDs
    persons_out = []
    career_seq = 1

    def sort_key_career(c: dict) -> tuple:
        # Exited records before active records when dates are unknown
        is_ongoing = 1 if c["end_precision"] == "ongoing" else 0
        s = c["start_date"] or "0000-00-00"
        e = c["end_date"] or ("9999-99-99" if is_ongoing else "5000-00-00")
        return (is_ongoing, s, e, c["org_id"] or "")

    for p_idx, pkey in enumerate(sorted(persons_map.keys()), start=1):
        p = persons_map[pkey]
        p["career_history"].sort(key=sort_key_career)

        # Infer move_type across consecutive records
        for i, c in enumerate(p["career_history"]):
            c["career_id"] = f"car_{career_seq:04d}"
            career_seq += 1
            if c["move_type"] is None:
                prev_node = nodes_by_id.get(p["career_history"][i - 1]["org_id"]) if i > 0 else None
                curr_node = nodes_by_id.get(c["org_id"])
                c["move_type"] = infer_move_type(prev_node, curr_node, c["tenure_status"])

        # Determine overall person current_status from latest records
        statuses = [c["tenure_status"] for c in p["career_history"]]
        if "在任" in statuses:
            p["current_status"] = "在任"
        elif "被查免职" in statuses:
            p["current_status"] = "被查/处分"
        elif any(s in statuses for s in ("跨岗升任", "跨部门调任", "政企互转")):
            p["current_status"] = "调离/升任"
        else:
            p["current_status"] = "退休/卸任"

        # Auto-fill disambiguation_note if missing using latest org + role
        latest = p["career_history"][-1]
        if not p["disambiguation_note"]:
            short = nodes_by_id[latest["org_id"]]["short_name"] if latest["org_id"] in nodes_by_id else latest["org_name_raw"]
            p["disambiguation_note"] = f"{short} {latest['role']}"

        persons_out.append({
            "person_id": f"per_{p_idx:04d}",
            "full_name": p["full_name"],
            "aliases": sorted(p["aliases"]),
            "birth_year_month": None,
            "gender": None,
            "hometown": None,
            "highest_rank": p["highest_rank"],
            "current_status": p["current_status"],
            "disambiguation_note": p["disambiguation_note"],
            "public_bio_summary": None,
            "primary_source": p["primary_source"],
            "source_url": None,
            "verified_as_of": p["verified_as_of"],
            "career_history": p["career_history"],
            "education_records": [],
        })

    out_obj = {
        "metadata": {
            "title": "上海市组织架构图谱 Phase 2 人员主档与履历轨迹总表",
            "schema_version": "2.0",
            "as_of_date": AS_OF_DATE,
            "compliance_boundary": "严格基于公开政务、人大任免、权威媒体及上市公司公告整理；严禁编造日期或采集非公开个人隐私。",
            "note": f"由 230 机构一把手总表与 39 条历史任期记录自动迁移生成，共 {len(persons_out)} 位规范化人员、{career_seq - 1} 条履历记录。"
        },
        "persons": persons_out,
    }

    OUT_JSON.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Flat CSV export
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "person_id", "姓名", "人物当前状态", "消歧说明", "career_id",
            "机构ID", "机构名称", "板块", "职务", "是否一把手",
            "开始日期", "开始精度", "结束日期", "结束精度",
            "任职状态", "变动类型", "变动说明", "公开来源", "核验日期"
        ])
        for p in persons_out:
            for c in p["career_history"]:
                w.writerow([
                    p["person_id"], p["full_name"], p["current_status"], p["disambiguation_note"] or "",
                    c["career_id"], c["org_id"] or "", c["org_name_raw"], c["org_sector"],
                    c["role"], "是" if c["is_top_leader"] else "否",
                    c["start_date"] or "", c["start_precision"],
                    c["end_date"] or "", c["end_precision"],
                    c["tenure_status"], c["move_type"] or "",
                    c["change_note"] or "", c["source"], c["verified_as_of"]
                ])

    multi_career = [p for p in persons_out if len(p["career_history"]) > 1]
    print(f"Generated {OUT_JSON.relative_to(ROOT_DIR)} and {OUT_CSV.relative_to(ROOT_DIR)}")
    print(f"Total persons: {len(persons_out)}, total career_history rows: {career_seq - 1}")
    print("Person status breakdown:", dict(Counter(p["current_status"] for p in persons_out)))
    print(f"Persons with >= 2 career records ({len(multi_career)}):", [p["full_name"] for p in multi_career])


if __name__ == "__main__":
    main()
