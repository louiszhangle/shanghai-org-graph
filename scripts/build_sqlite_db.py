#!/usr/bin/env python3
"""Build unified SQLite storage layer (data/shanghai_org_graph.db) from Phase 1 + Phase 2 + Phase 3 JSON sources.

Idempotent: builds into a temporary file, validates foreign keys and row counts,
then atomically replaces data/shanghai_org_graph.db.
"""
import json
import os
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SCHEMA_DIR = ROOT_DIR / "schemas"

GRAPH_JSON = DATA_DIR / "shanghai_full_graph_v2.json"
LEADERS_JSON = DATA_DIR / "shanghai_230_top_leaders_master.json"
TENURE_JSON = DATA_DIR / "shanghai_tenure_records.json"
PERSONS_JSON = DATA_DIR / "shanghai_persons_career.json"
PHASE2_SQL = SCHEMA_DIR / "phase2_migration.sql"
PHASE3_JSON = DATA_DIR / "shanghai_phase3_procurements.json"
PHASE3_SQL = SCHEMA_DIR / "phase3_migration.sql"

DB_PATH = DATA_DIR / "shanghai_org_graph.db"
TMP_DB_PATH = DATA_DIR / "shanghai_org_graph.db.tmp"


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE metadata (
    dataset     TEXT PRIMARY KEY,
    title       TEXT,
    as_of_date  TEXT,
    version     TEXT,
    note        TEXT,
    raw_json    TEXT NOT NULL
);

CREATE TABLE nodes (
    id                TEXT PRIMARY KEY,
    node_type         TEXT NOT NULL,
    layer             TEXT NOT NULL,
    name              TEXT NOT NULL,
    short_name        TEXT NOT NULL,
    category          TEXT NOT NULL,
    sub_category      TEXT,
    parent_id         TEXT REFERENCES nodes(id),
    admin_rank        TEXT,
    domain_tags_json  TEXT NOT NULL,
    oversight_focus   TEXT,
    notes             TEXT
);

CREATE TABLE node_tags (
    node_id TEXT NOT NULL REFERENCES nodes(id),
    tag     TEXT NOT NULL,
    PRIMARY KEY (node_id, tag)
);

CREATE TABLE edges (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id    TEXT NOT NULL REFERENCES nodes(id),
    target_id    TEXT NOT NULL REFERENCES nodes(id),
    relation     TEXT NOT NULL,
    edge_type    TEXT NOT NULL,
    is_hierarchy INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE leaders (
    org_id                TEXT PRIMARY KEY REFERENCES nodes(id),
    layer                 TEXT,
    category              TEXT,
    org_name              TEXT,
    short_name            TEXT,
    leader_name           TEXT,
    leader_title          TEXT,
    tenure_start_or_as_of TEXT,
    status                TEXT NOT NULL,
    source                TEXT,
    official_verify_entry TEXT
);

CREATE TABLE tenure_records (
    id          TEXT PRIMARY KEY,
    org_id      TEXT NOT NULL REFERENCES nodes(id),
    org_name    TEXT NOT NULL,
    person      TEXT NOT NULL,
    role        TEXT NOT NULL,
    start_date  TEXT,
    end_date    TEXT,
    status      TEXT NOT NULL,
    change_note TEXT,
    source      TEXT
);

CREATE INDEX idx_nodes_parent     ON nodes(parent_id);
CREATE INDEX idx_nodes_category   ON nodes(category);
CREATE INDEX idx_nodes_type_layer ON nodes(node_type, layer);
CREATE INDEX idx_node_tags_tag    ON node_tags(tag);
CREATE INDEX idx_edges_source     ON edges(source_id);
CREATE INDEX idx_edges_target     ON edges(target_id);
CREATE INDEX idx_edges_type       ON edges(edge_type);
CREATE INDEX idx_leaders_status   ON leaders(status);
CREATE INDEX idx_leaders_name     ON leaders(leader_name);
CREATE INDEX idx_tenure_org       ON tenure_records(org_id);
CREATE INDEX idx_tenure_person    ON tenure_records(person);
CREATE INDEX idx_tenure_status    ON tenure_records(status);

-- Phase 1 Analytical Views
CREATE VIEW v_org_leaders AS
SELECT
    n.id AS org_id,
    n.layer,
    n.category,
    n.sub_category,
    n.name AS org_name,
    n.short_name,
    n.parent_id,
    p.short_name AS parent_short_name,
    n.admin_rank,
    l.leader_name,
    l.leader_title,
    l.tenure_start_or_as_of,
    l.status AS leader_status,
    l.source AS leader_source,
    l.official_verify_entry,
    n.oversight_focus,
    (SELECT COUNT(*) FROM tenure_records t WHERE t.org_id = n.id) AS tenure_record_count
FROM nodes n
LEFT JOIN nodes p ON n.parent_id = p.id
LEFT JOIN leaders l ON n.id = l.org_id
WHERE n.node_type = 'Organization';

CREATE VIEW v_vacant_or_changed_orgs AS
SELECT
    org_id,
    layer,
    category,
    org_name,
    short_name,
    parent_short_name,
    leader_name,
    leader_title,
    tenure_start_or_as_of,
    leader_source,
    oversight_focus
FROM v_org_leaders
WHERE leader_status = '原任已免/待补继任'
ORDER BY layer, category, org_id;

CREATE VIEW v_category_coverage AS
SELECT
    category,
    COUNT(*) AS total_orgs,
    SUM(CASE WHEN status = '已核验' THEN 1 ELSE 0 END) AS verified_active,
    SUM(CASE WHEN status = '原任已免/待补继任' THEN 1 ELSE 0 END) AS verified_changed,
    SUM(CASE WHEN status != '待核验采集' THEN 1 ELSE 0 END) AS verified_total,
    SUM(CASE WHEN status = '待核验采集' THEN 1 ELSE 0 END) AS pending_total,
    ROUND(100.0 * SUM(CASE WHEN status != '待核验采集' THEN 1 ELSE 0 END) / COUNT(*), 1) AS coverage_pct
FROM leaders
GROUP BY category
ORDER BY coverage_pct DESC, total_orgs DESC;

CREATE VIEW v_project_approval_chains AS
SELECT
    proj.id AS project_id,
    proj.short_name AS project_name,
    proj.sub_category AS project_scale,
    e.relation,
    e.edge_type,
    src.id AS actor_id,
    src.node_type AS actor_type,
    src.short_name AS actor_name,
    COALESCE(src_org.id, src.id) AS owner_org_id,
    COALESCE(src_org.short_name, src.short_name) AS owner_org_name,
    l.leader_name AS owner_org_leader,
    l.status AS owner_org_leader_status
FROM nodes proj
JOIN edges e ON e.target_id = proj.id
JOIN nodes src ON e.source_id = src.id
LEFT JOIN nodes src_org ON src.node_type = 'Position' AND src.parent_id = src_org.id
LEFT JOIN leaders l ON l.org_id = COALESCE(src_org.id, src.id)
WHERE proj.node_type = 'Project'
ORDER BY proj.id, e.is_hierarchy DESC, e.edge_type, src.id;

CREATE VIEW v_cross_org_person_moves AS
SELECT
    person,
    COUNT(*) AS record_count,
    COUNT(DISTINCT org_id) AS org_count,
    GROUP_CONCAT(org_name || '(' || role || ':' || status || ')', ' -> ') AS trajectory
FROM (
    SELECT * FROM tenure_records
    ORDER BY person, COALESCE(NULLIF(start_date, ''), '0000-00-00'), COALESCE(NULLIF(end_date, ''), '9999-99-99')
)
GROUP BY person
HAVING COUNT(*) > 1;
"""


def hierarchy_relation(node: dict) -> str:
    if node["node_type"] == "Position":
        return "内设岗位"
    if node["node_type"] == "Project":
        return "建设/发包主体"
    if node["category"] in ("市属国企", "区属城投平台"):
        return "国资监管/出资"
    if node["category"] == "部门管理机构":
        return "部门管理"
    return "隶属/下设"


def build_db() -> None:
    graph = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
    leaders = json.loads(LEADERS_JSON.read_text(encoding="utf-8"))
    tenure = json.loads(TENURE_JSON.read_text(encoding="utf-8"))
    persons_data = json.loads(PERSONS_JSON.read_text(encoding="utf-8")) if PERSONS_JSON.exists() else None
    phase3_data = json.loads(PHASE3_JSON.read_text(encoding="utf-8")) if PHASE3_JSON.exists() else None

    if TMP_DB_PATH.exists():
        TMP_DB_PATH.unlink()

    conn = sqlite3.connect(TMP_DB_PATH)
    try:
        conn.executescript(SCHEMA_SQL)
        if PHASE2_SQL.exists():
            conn.executescript(PHASE2_SQL.read_text(encoding="utf-8"))
        if PHASE3_SQL.exists():
            conn.executescript(PHASE3_SQL.read_text(encoding="utf-8"))

        # 1. Metadata
        meta_rows = [
            (
                "graph_v2",
                graph["metadata"].get("title"),
                None,
                graph["metadata"].get("version"),
                graph["metadata"].get("note"),
                json.dumps(graph["metadata"], ensure_ascii=False),
            ),
            (
                "leaders_master",
                leaders["metadata"].get("title"),
                leaders["metadata"].get("as_of_date"),
                None,
                leaders["metadata"].get("note"),
                json.dumps(leaders["metadata"], ensure_ascii=False),
            ),
            (
                "tenure_records",
                tenure["metadata"].get("title"),
                tenure["metadata"].get("as_of_date"),
                None,
                tenure["metadata"].get("note"),
                json.dumps(tenure["metadata"], ensure_ascii=False),
            ),
        ]
        if persons_data:
            meta_rows.append(
                (
                    "persons_career_v2",
                    persons_data["metadata"].get("title"),
                    persons_data["metadata"].get("as_of_date"),
                    persons_data["metadata"].get("schema_version"),
                    persons_data["metadata"].get("note"),
                    json.dumps(persons_data["metadata"], ensure_ascii=False),
                )
            )
        if phase3_data:
            meta_rows.append(
                (
                    "phase3_procurements",
                    phase3_data["metadata"].get("title"),
                    phase3_data["metadata"].get("as_of_date"),
                    phase3_data["metadata"].get("schema_version"),
                    phase3_data["metadata"].get("compliance_boundary"),
                    json.dumps(phase3_data["metadata"], ensure_ascii=False),
                )
            )
        conn.executemany(
            "INSERT INTO metadata (dataset, title, as_of_date, version, note, raw_json) VALUES (?, ?, ?, ?, ?, ?)",
            meta_rows,
        )

        # 2. Nodes
        conn.execute("PRAGMA foreign_keys = OFF;")
        node_rows = []
        tag_rows = []
        hier_edges = []
        for n in graph["nodes"]:
            tags = n.get("domain_tags") or []
            node_rows.append(
                (
                    n["id"],
                    n["node_type"],
                    n["layer"],
                    n["name"],
                    n["short_name"],
                    n["category"],
                    n.get("sub_category"),
                    n.get("parent_id"),
                    n.get("admin_rank"),
                    json.dumps(tags, ensure_ascii=False),
                    n.get("oversight_focus"),
                    n.get("notes"),
                )
            )
            for tag in dict.fromkeys(tags):
                tag_rows.append((n["id"], tag))
            if n.get("parent_id"):
                hier_edges.append(
                    (n["parent_id"], n["id"], hierarchy_relation(n), "hierarchy", 1)
                )

        conn.executemany(
            """INSERT INTO nodes (
                id, node_type, layer, name, short_name, category, sub_category,
                parent_id, admin_rank, domain_tags_json, oversight_focus, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            node_rows,
        )
        conn.execute("PRAGMA foreign_keys = ON;")

        conn.executemany(
            "INSERT INTO node_tags (node_id, tag) VALUES (?, ?)",
            tag_rows,
        )

        # 3. Edges
        cross_edges = [
            (e["source"], e["target"], e["relation"], e["type"], 0)
            for e in graph["cross_edges"]
        ]
        conn.executemany(
            "INSERT INTO edges (source_id, target_id, relation, edge_type, is_hierarchy) VALUES (?, ?, ?, ?, ?)",
            hier_edges + cross_edges,
        )

        # 4. Leaders
        leader_rows = [
            (
                r["org_id"],
                r.get("layer"),
                r.get("category"),
                r.get("org_name"),
                r.get("short_name"),
                r.get("leader_name"),
                r.get("leader_title"),
                r.get("tenure_start_or_as_of"),
                r["status"],
                r.get("source"),
                r.get("official_verify_entry"),
            )
            for r in leaders["rows"]
        ]
        conn.executemany(
            """INSERT INTO leaders (
                org_id, layer, category, org_name, short_name,
                leader_name, leader_title, tenure_start_or_as_of,
                status, source, official_verify_entry
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            leader_rows,
        )

        # 5. Tenure Records
        tenure_rows = [
            (
                r["id"],
                r["org_id"],
                r["org_name"],
                r["person"],
                r["role"],
                r.get("start_date") or "",
                r.get("end_date") or "",
                r["status"],
                r.get("change_note") or "",
                r.get("source") or "",
            )
            for r in tenure["records"]
        ]
        conn.executemany(
            """INSERT INTO tenure_records (
                id, org_id, org_name, person, role,
                start_date, end_date, status, change_note, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            tenure_rows,
        )

        # 6. Phase 2: Persons, Aliases, Career History, Education Records
        p_rows, alias_rows, car_rows, edu_rows = [], [], [], []
        if persons_data:
            for p in persons_data["persons"]:
                p_rows.append(
                    (
                        p["person_id"],
                        p["full_name"],
                        p.get("birth_year_month"),
                        p.get("gender"),
                        p.get("hometown"),
                        p.get("highest_rank"),
                        p["current_status"],
                        p.get("disambiguation_note"),
                        p.get("public_bio_summary"),
                        p["primary_source"],
                        p.get("source_url"),
                        p["verified_as_of"],
                    )
                )
                for al in p.get("aliases") or []:
                    alias_rows.append((al, p["person_id"], None, "display_variant"))
                for c in p.get("career_history") or []:
                    car_rows.append(
                        (
                            c["career_id"],
                            p["person_id"],
                            c.get("org_id"),
                            c["org_name_raw"],
                            c["org_sector"],
                            c["role"],
                            c.get("role_level"),
                            int(bool(c.get("is_top_leader"))),
                            c.get("start_date"),
                            c["start_precision"],
                            c.get("end_date"),
                            c["end_precision"],
                            c["tenure_status"],
                            c.get("move_type"),
                            c.get("change_note"),
                            c["source"],
                            c.get("source_url"),
                            c["verified_as_of"],
                            c.get("legacy_tenure_id"),
                        )
                    )
                for e in p.get("education_records") or []:
                    edu_rows.append(
                        (
                            e["edu_id"],
                            p["person_id"],
                            e["school"],
                            e.get("department"),
                            e.get("major"),
                            e.get("degree"),
                            e.get("start_year"),
                            e.get("end_year"),
                            e["source"],
                            e.get("source_url"),
                        )
                    )

            conn.executemany(
                """INSERT INTO persons (
                    person_id, full_name, birth_year_month, gender, hometown,
                    highest_rank, current_status, disambiguation_note, public_bio_summary,
                    primary_source, source_url, verified_as_of
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                p_rows,
            )
            conn.executemany(
                "INSERT INTO person_aliases (alias_name, person_id, org_id, alias_type) VALUES (?, ?, ?, ?)",
                alias_rows,
            )
            conn.executemany(
                """INSERT INTO career_history (
                    career_id, person_id, org_id, org_name_raw, org_sector, role,
                    role_level, is_top_leader, start_date, start_precision,
                    end_date, end_precision, tenure_status, move_type, change_note,
                    source, source_url, verified_as_of, legacy_tenure_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                car_rows,
            )
            conn.executemany(
                """INSERT INTO education_records (
                    edu_id, person_id, school, department, major, degree,
                    start_year, end_year, source, source_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                edu_rows,
            )

        # 7. Phase 3: Companies, Company Links, Real Procurements, Procurement Bidders
        comp_rows, clink_rows, proc_rows, bidder_rows = [], [], [], []
        if phase3_data:
            for c in phase3_data.get("companies") or []:
                comp_rows.append(
                    (
                        c["company_id"],
                        c["full_name"],
                        c["short_name"],
                        c.get("stock_code"),
                        c["company_type"],
                        c.get("ultimate_parent"),
                        c.get("linked_org_id"),
                        c["source"],
                    )
                )
            for lk in phase3_data.get("company_links") or []:
                clink_rows.append(
                    (
                        lk["link_id"],
                        lk["source_company_id"],
                        lk["target_company_id"],
                        lk["link_type"],
                        lk.get("ownership_pct"),
                        lk["source"],
                    )
                )
            for pr in phase3_data.get("procurements") or []:
                proc_rows.append(
                    (
                        pr["proc_id"],
                        pr["project_name"],
                        pr.get("project_code"),
                        pr.get("lot_group"),
                        pr["owner_org_id"],
                        pr["owner_entity_raw"],
                        pr.get("district_org_id"),
                        pr.get("agency_company_id"),
                        pr.get("procurement_method", "公开招标"),
                        pr.get("amount_wan_rmb"),
                        pr["award_date"],
                        pr.get("status", "已中标"),
                        int(pr.get("is_simulated", 0)),
                        pr["source"],
                        pr.get("source_url"),
                    )
                )
                for b in pr.get("bidders") or []:
                    bidder_rows.append(
                        (
                            pr["proc_id"],
                            b["company_id"],
                            b["bid_rank"],
                            b.get("bid_amount_wan_rmb"),
                            int(bool(b.get("is_winner"))),
                            b["source"],
                        )
                    )

            conn.executemany(
                """INSERT INTO companies (
                    company_id, full_name, short_name, stock_code,
                    company_type, ultimate_parent, linked_org_id, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                comp_rows,
            )
            conn.executemany(
                """INSERT INTO company_links (
                    link_id, source_company_id, target_company_id,
                    link_type, ownership_pct, source
                ) VALUES (?, ?, ?, ?, ?, ?)""",
                clink_rows,
            )
            conn.executemany(
                """INSERT INTO procurements (
                    proc_id, project_name, project_code, lot_group,
                    owner_org_id, owner_entity_raw, district_org_id, agency_company_id,
                    procurement_method, amount_wan_rmb, award_date, status,
                    is_simulated, source, source_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                proc_rows,
            )
            conn.executemany(
                """INSERT INTO procurement_bidders (
                    proc_id, company_id, bid_rank, bid_amount_wan_rmb, is_winner, source
                ) VALUES (?, ?, ?, ?, ?, ?)""",
                bidder_rows,
            )

        # Integrity verification
        fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert not fk_errors, f"Foreign key check failed: {fk_errors}"

        counts = {
            tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            for tbl in (
                "nodes", "node_tags", "edges", "leaders", "tenure_records",
                "persons", "person_aliases", "career_history",
                "companies", "company_links", "procurements", "procurement_bidders",
            )
        }
        assert counts["nodes"] == len(graph["nodes"]), counts
        assert counts["edges"] == len(hier_edges) + len(cross_edges), counts
        assert counts["leaders"] == len(leaders["rows"]), counts
        assert counts["tenure_records"] == len(tenure["records"]), counts
        assert counts["persons"] == len(p_rows), counts
        assert counts["career_history"] == len(car_rows), counts
        assert counts["companies"] == len(comp_rows), counts
        assert counts["company_links"] == len(clink_rows), counts
        assert counts["procurements"] == len(proc_rows), counts
        assert counts["procurement_bidders"] == len(bidder_rows), counts

        conn.commit()
    finally:
        conn.close()

    os.replace(TMP_DB_PATH, DB_PATH)
    size_kb = DB_PATH.stat().st_size / 1024
    print(f"Built {DB_PATH.relative_to(ROOT_DIR)} ({size_kb:.1f} KB)")
    print(
        f"Phase 1: nodes={counts['nodes']}, edges={counts['edges']} "
        f"(hierarchy={len(hier_edges)}, cross={len(cross_edges)}), "
        f"node_tags={counts['node_tags']}, leaders={counts['leaders']}, "
        f"tenure_records={counts['tenure_records']}"
    )
    print(
        f"Phase 2: persons={counts['persons']}, aliases={counts['person_aliases']}, "
        f"career_history={counts['career_history']}, education={len(edu_rows)}"
    )
    print(
        f"Phase 3: companies={counts['companies']}, company_links={counts['company_links']}, "
        f"procurements={counts['procurements']}, procurement_bidders={counts['procurement_bidders']}"
    )


if __name__ == "__main__":
    build_db()
