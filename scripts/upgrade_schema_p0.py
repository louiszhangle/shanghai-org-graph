#!/usr/bin/env python3
"""
P0 Schema Upgrade & Public/Private Physical Isolation:
1. Updates .gitignore so local private overlay DB/CSVs can NEVER be committed.
2. Upgrades `data/shanghai_org_graph.db`:
   - Creates `entity_fingerprints` (phone, email, address, agent contact, credit-code region)
   - Creates `company_history_events` (penalties, litigation/arbitration, exec probes, changes)
   - Adds `confidence_level` and `disclose_rule` columns to `person_relations` (idempotent)
3. Initializes `.gitignore`-protected `data/private_overlay.db` (0 rows).
4. Creates blank `templates/private_relations_template.csv` for future local-only input.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "shanghai_org_graph.db"
PRIV_DB_PATH = ROOT / "data" / "private_overlay.db"
GITIGNORE_PATH = ROOT / ".gitignore"
TEMPLATE_PATH = ROOT / "templates" / "private_relations_template.csv"

GITIGNORE_BLOCK = """
# Private local-only relationship overlay (NEVER commit to GitHub)
data/private_overlay.db
data/private_overlay*.db
data/private_*.csv
data/private_*.json
private_relations_local.csv
"""


def update_gitignore() -> None:
    cur = GITIGNORE_PATH.read_text(encoding="utf-8") if GITIGNORE_PATH.exists() else ""
    if "data/private_overlay.db" not in cur:
        GITIGNORE_PATH.write_text(cur.rstrip() + "\n" + GITIGNORE_BLOCK, encoding="utf-8")
        print("[P0] Updated .gitignore with private overlay isolation rules")
    else:
        print("[P0] .gitignore already contains private overlay rules")


def upgrade_public_db() -> None:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS entity_fingerprints (
            fp_id          TEXT PRIMARY KEY,
            company_id     TEXT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
            fp_type        TEXT NOT NULL CHECK (
                fp_type IN ('PHONE', 'EMAIL', 'ADDRESS', 'AGENT_CONTACT', 'CREDIT_CODE_REGION', 'SUPERVISOR_HISTORY')
            ),
            fp_value       TEXT NOT NULL,
            norm_value     TEXT NOT NULL,
            context_note   TEXT,
            source         TEXT NOT NULL,
            source_url     TEXT,
            verified_as_of TEXT NOT NULL DEFAULT '2026-12-24'
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS company_history_events (
            event_id       TEXT PRIMARY KEY,
            company_id     TEXT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
            event_date     TEXT NOT NULL,
            event_type     TEXT NOT NULL CHECK (
                event_type IN (
                    'LEGAL_REP_CHANGE', 'SHAREHOLDER_CHANGE', 'CAPITAL_INCREASE',
                    'ADDRESS_CHANGE', 'NAME_CHANGE', 'ADMIN_PENALTY',
                    'ARBITRATION_LITIGATION', 'EXEC_INVESTIGATION', 'EXPERT_POOL_ENTRY'
                )
            ),
            severity       TEXT NOT NULL DEFAULT 'INFO' CHECK (severity IN ('HIGH', 'MEDIUM', 'INFO')),
            summary        TEXT NOT NULL,
            amount_wan_rmb REAL,
            source         TEXT NOT NULL,
            source_url     TEXT,
            verified_as_of TEXT NOT NULL DEFAULT '2026-12-24'
        )
        """
    )

    # Idempotently add confidence_level & disclose_rule to person_relations
    cols = {r[1] for r in cur.execute("PRAGMA table_info(person_relations)").fetchall()}
    if "confidence_level" not in cols:
        cur.execute(
            """
            ALTER TABLE person_relations
            ADD COLUMN confidence_level TEXT NOT NULL DEFAULT 'UNVERIFIED_LEAD'
            """
        )
    if "disclose_rule" not in cols:
        cur.execute(
            """
            ALTER TABLE person_relations
            ADD COLUMN disclose_rule TEXT NOT NULL DEFAULT 'LOCAL_ONLY'
            """
        )

    conn.commit()
    conn.close()
    print("[P0] Upgraded public DB schema (entity_fingerprints, company_history_events, person_relations cols)")


def init_private_overlay_db() -> None:
    PRIV_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(PRIV_DB_PATH))
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS private_relations (
            relation_id      TEXT PRIMARY KEY,
            person_a_name    TEXT NOT NULL,
            person_b_name    TEXT NOT NULL,
            relation_type    TEXT NOT NULL CHECK (
                relation_type IN (
                    'SPOUSE', 'CHILD', 'PARENT', 'SIBLING', 'IN_LAW',
                    'FRIEND', 'SPECIFIC_RELATED', 'BUSINESS_PARTNER', 'NOMINEE'
                )
            ),
            confidence_level TEXT NOT NULL DEFAULT 'UNVERIFIED_LEAD',
            valid_from       TEXT,
            valid_to         TEXT,
            related_company  TEXT,
            source_note      TEXT,
            created_at       TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()
    conn.close()
    print(f"[P0] Initialized isolated local DB: {PRIV_DB_PATH.name} (0 rows, gitignored)")


def write_template_csv() -> None:
    TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not TEMPLATE_PATH.exists():
        TEMPLATE_PATH.write_text(
            "person_a_name,person_b_name,relation_type,confidence_level,related_company,source_note\n",
            encoding="utf-8",
        )
    print(f"[P0] Template ready: {TEMPLATE_PATH.relative_to(ROOT)}")


def main() -> None:
    update_gitignore()
    upgrade_public_db()
    init_private_overlay_db()
    write_template_csv()


if __name__ == "__main__":
    main()
