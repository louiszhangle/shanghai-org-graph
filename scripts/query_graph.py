#!/usr/bin/env python3
"""CLI query utility for data/shanghai_org_graph.db (read-only).

Examples:
  python3 scripts/query_graph.py summary
  python3 scripts/query_graph.py search 城投
  python3 scripts/query_graph.py neighbors zcbm_zjw --hops 2
  python3 scripts/query_graph.py chain proj_01
  python3 scripts/query_graph.py vacant
  python3 scripts/query_graph.py person 邵军
  python3 scripts/query_graph.py cotenure
  python3 scripts/query_graph.py revolving
  python3 scripts/query_graph.py sql "SELECT * FROM v_category_coverage"
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "shanghai_org_graph.db"


def open_ro(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        print(f"Database not found: {db_path}. Run `python3 scripts/build_sqlite_db.py` first.", file=sys.stderr)
        sys.exit(1)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def emit(rows, as_json: bool = False, title: str | None = None) -> None:
    dicts = [dict(r) for r in rows]
    if as_json:
        print(json.dumps(dicts, ensure_ascii=False, indent=2))
        return
    if title:
        print(f"=== {title} ({len(dicts)}) ===")
    if not dicts:
        print("(no results)")
        return
    headers = list(dicts[0].keys())
    print(" | ".join(headers))
    print("-" * min(120, sum(len(h) for h in headers) + 3 * len(headers)))
    for d in dicts:
        print(" | ".join("" if d.get(h) is None else str(d.get(h)) for h in headers))


def cmd_summary(conn: sqlite3.Connection, as_json: bool) -> None:
    overview = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM nodes) AS total_nodes,
            (SELECT COUNT(*) FROM nodes WHERE node_type='Organization') AS org_nodes,
            (SELECT COUNT(*) FROM edges) AS total_edges,
            (SELECT COUNT(*) FROM leaders WHERE status='已核验') AS leaders_verified,
            (SELECT COUNT(*) FROM leaders WHERE status='原任已免/待补继任') AS leaders_changed,
            (SELECT COUNT(*) FROM leaders WHERE status='待核验采集') AS leaders_pending,
            (SELECT COUNT(*) FROM tenure_records) AS tenure_records,
            (SELECT COUNT(*) FROM persons) AS persons_count,
            (SELECT COUNT(*) FROM career_history) AS career_rows,
            (SELECT COUNT(*) FROM v_revolving_door_candidates) AS revolving_moves,
            (SELECT COUNT(*) FROM v_cotenure_pairs) AS cotenure_pairs
        """
    ).fetchall()
    coverage = conn.execute("SELECT * FROM v_category_coverage").fetchall()
    if as_json:
        print(
            json.dumps(
                {
                    "overview": dict(overview[0]),
                    "category_coverage": [dict(r) for r in coverage],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        emit(overview, title="数据库总览（Phase 1 + Phase 2）")
        print()
        emit(coverage, title="机构分类核验覆盖率")


def cmd_search(conn: sqlite3.Connection, keyword: str, as_json: bool) -> None:
    like = f"%{keyword}%"
    rows = conn.execute(
        """
        SELECT
            n.id, n.node_type, n.layer, n.category, n.short_name,
            COALESCE(l.leader_name, '') AS leader_name,
            COALESCE(l.status, '') AS leader_status,
            n.oversight_focus
        FROM nodes n
        LEFT JOIN leaders l ON n.id = l.org_id
        WHERE n.id LIKE ?
           OR n.name LIKE ?
           OR n.short_name LIKE ?
           OR n.oversight_focus LIKE ?
           OR COALESCE(l.leader_name, '') LIKE ?
           OR COALESCE(l.leader_title, '') LIKE ?
        ORDER BY n.node_type, n.layer, n.id
        """,
        (like, like, like, like, like, like),
    ).fetchall()
    emit(rows, as_json=as_json, title=f"检索结果: {keyword}")


def cmd_neighbors(conn: sqlite3.Connection, node_id: str, hops: int, as_json: bool) -> None:
    rows = conn.execute(
        """
        WITH RECURSIVE walk(hop, src_id, dst_id, relation, edge_type, direction, path) AS (
            SELECT 1, e.source_id, e.target_id, e.relation, e.edge_type, 'OUT',
                   ',' || e.source_id || ',' || e.target_id || ','
            FROM edges e WHERE e.source_id = :nid
            UNION ALL
            SELECT 1, e.target_id, e.source_id, e.relation, e.edge_type, 'IN',
                   ',' || e.target_id || ',' || e.source_id || ','
            FROM edges e WHERE e.target_id = :nid
            UNION ALL
            SELECT w.hop + 1, e.source_id, e.target_id, e.relation, e.edge_type, 'OUT',
                   w.path || e.target_id || ','
            FROM walk w
            JOIN edges e ON e.source_id = w.dst_id
            WHERE w.hop < :max_hops AND instr(w.path, ',' || e.target_id || ',') = 0
            UNION ALL
            SELECT w.hop + 1, e.target_id, e.source_id, e.relation, e.edge_type, 'IN',
                   w.path || e.source_id || ','
            FROM walk w
            JOIN edges e ON e.target_id = w.dst_id
            WHERE w.hop < :max_hops AND instr(w.path, ',' || e.source_id || ',') = 0
        )
        SELECT DISTINCT
            w.hop,
            w.direction,
            w.src_id,
            ns.short_name AS src_name,
            w.relation,
            w.edge_type,
            w.dst_id,
            nd.short_name AS dst_name,
            COALESCE(l.leader_name, '') AS dst_leader,
            COALESCE(l.status, '') AS dst_leader_status
        FROM walk w
        JOIN nodes ns ON ns.id = w.src_id
        JOIN nodes nd ON nd.id = w.dst_id
        LEFT JOIN leaders l ON l.org_id = w.dst_id
        ORDER BY w.hop, w.direction, w.edge_type, w.dst_id
        """,
        {"nid": node_id, "max_hops": max(1, min(hops, 4))},
    ).fetchall()
    emit(rows, as_json=as_json, title=f"节点 {node_id} 的 {hops} 跳关联")


def cmd_chain(conn: sqlite3.Connection, project_id: str | None, as_json: bool) -> None:
    if project_id:
        rows = conn.execute(
            "SELECT * FROM v_project_approval_chains WHERE project_id = ?",
            (project_id,),
        ).fetchall()
        title = f"项目审批与监督链: {project_id}"
    else:
        rows = conn.execute("SELECT * FROM v_project_approval_chains").fetchall()
        title = "全部项目审批与监督链"
    emit(rows, as_json=as_json, title=title)


def cmd_vacant(conn: sqlite3.Connection, as_json: bool) -> None:
    rows = conn.execute("SELECT * FROM v_vacant_or_changed_orgs").fetchall()
    emit(rows, as_json=as_json, title="原任已免/待补继任机构清单")


def cmd_person(conn: sqlite3.Connection, name: str, as_json: bool) -> None:
    like = f"%{name}%"
    persons = conn.execute(
        """
        SELECT person_id, full_name, current_status, highest_rank, disambiguation_note, primary_source
        FROM persons
        WHERE full_name LIKE ?
           OR person_id IN (SELECT person_id FROM person_aliases WHERE alias_name LIKE ?)
        ORDER BY person_id
        """,
        (like, like),
    ).fetchall()
    timeline = conn.execute(
        """
        SELECT person_id, full_name, org_id, org_display_name, org_sector, role,
               start_date, start_precision, end_date, end_precision,
               tenure_status, move_type, change_note, source
        FROM v_person_career_timeline
        WHERE full_name LIKE ?
           OR person_id IN (SELECT person_id FROM person_aliases WHERE alias_name LIKE ?)
        """,
        (like, like),
    ).fetchall()
    if as_json:
        print(
            json.dumps(
                {
                    "persons": [dict(r) for r in persons],
                    "career_timeline": [dict(r) for r in timeline],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        emit(persons, title=f"人员主档匹配（Phase 2）: {name}")
        print()
        emit(timeline, title=f"规范化履历轨迹: {name}")


def cmd_cotenure(conn: sqlite3.Connection, org_id: str | None, as_json: bool) -> None:
    if org_id:
        rows = conn.execute(
            "SELECT * FROM v_cotenure_pairs WHERE org_id = ? ORDER BY overlap_days DESC",
            (org_id,),
        ).fetchall()
        title = f"机构 {org_id} 共事重叠对"
    else:
        rows = conn.execute(
            "SELECT * FROM v_cotenure_pairs ORDER BY overlap_days DESC"
        ).fetchall()
        title = "全库共事重叠网络（v_cotenure_pairs）"
    emit(rows, as_json=as_json, title=title)


def cmd_revolving(conn: sqlite3.Connection, as_json: bool) -> None:
    rows = conn.execute(
        "SELECT * FROM v_revolving_door_candidates ORDER BY sector_count DESC, org_count DESC, person_id"
    ).fetchall()
    emit(rows, as_json=as_json, title="政企互转与跨区/市区交流轨迹（v_revolving_door_candidates）")


def cmd_sql(conn: sqlite3.Connection, query: str, as_json: bool) -> None:
    rows = conn.execute(query).fetchall()
    emit(rows, as_json=as_json, title="自定义只读 SQL 查询")


def main() -> None:
    parser = argparse.ArgumentParser(description="Query shanghai_org_graph.db")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("summary", help="Show database summary & category coverage")

    p_search = sub.add_parser("search", help="Search nodes and leaders by keyword")
    p_search.add_argument("keyword")

    p_nbr = sub.add_parser("neighbors", help="Multi-hop graph neighborhood query")
    p_nbr.add_argument("node_id")
    p_nbr.add_argument("--hops", type=int, default=1, help="Number of hops (1-4)")

    p_chain = sub.add_parser("chain", help="Inspect project approval/supervision chain")
    p_chain.add_argument("project_id", nargs="?", default=None)

    sub.add_parser("vacant", help="List organizations with vacant/changed leaders")

    p_person = sub.add_parser("person", help="Trace a person across Phase 2 persons & career_history")
    p_person.add_argument("name")

    p_co = sub.add_parser("cotenure", help="Show co-tenure overlap pairs")
    p_co.add_argument("org_id", nargs="?", default=None)

    sub.add_parser("revolving", help="Show cross-sector / revolving-door / cross-district trajectories")

    p_sql = sub.add_parser("sql", help="Run a read-only SQL SELECT query")
    p_sql.add_argument("query")

    args = parser.parse_args()
    conn = open_ro(DB_PATH)
    try:
        if args.cmd == "summary":
            cmd_summary(conn, args.json)
        elif args.cmd == "search":
            cmd_search(conn, args.keyword, args.json)
        elif args.cmd == "neighbors":
            cmd_neighbors(conn, args.node_id, args.hops, args.json)
        elif args.cmd == "chain":
            cmd_chain(conn, args.project_id, args.json)
        elif args.cmd == "vacant":
            cmd_vacant(conn, args.json)
        elif args.cmd == "person":
            cmd_person(conn, args.name, args.json)
        elif args.cmd == "cotenure":
            cmd_cotenure(conn, args.org_id, args.json)
        elif args.cmd == "revolving":
            cmd_revolving(conn, args.json)
        elif args.cmd == "sql":
            cmd_sql(conn, args.query, args.json)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
