-- Phase 2 Schema Upgrade Migration (Additive, Backward-Compatible)
-- Target database: data/shanghai_org_graph.db
-- Existing tables preserved untouched: metadata, nodes, node_tags, edges, leaders, tenure_records

PRAGMA foreign_keys = ON;

-- 1. Canonical Person Master (solves same-name collisions, e.g. 王珏 / 刘平)
CREATE TABLE IF NOT EXISTS persons (
    person_id           TEXT PRIMARY KEY,              -- e.g. 'per_0001'
    full_name           TEXT NOT NULL,                 -- canonical name without '(兼)/(代)'
    birth_year_month    TEXT,                          -- optional public resume field: 'YYYY-MM' or 'YYYY'
    gender              TEXT CHECK (gender IS NULL OR gender IN ('男', '女')),
    hometown            TEXT,                          -- optional public resume field (籍贯/出生地)
    highest_rank        TEXT,                          -- e.g. '副省部级', '正厅局级', '副厅局级', '正县处级', '市管国企正职'
    current_status      TEXT NOT NULL DEFAULT '在任'
                        CHECK (current_status IN ('在任', '调离/升任', '退休/卸任', '被查/处分', '待核验')),
    disambiguation_note TEXT,                          -- distinguishes same-name individuals (e.g. '市生态环境局局长')
    public_bio_summary  TEXT,                          -- concise public resume summary
    primary_source      TEXT NOT NULL,                 -- authoritative public source citation
    source_url          TEXT,                          -- verifiable official/media URL
    verified_as_of      TEXT NOT NULL,                 -- 'YYYY-MM-DD'
    created_at          TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 2. Person Aliases & Raw Name Mapping (maps raw strings like '李政(兼)' or '周嵘(代)' to person_id)
CREATE TABLE IF NOT EXISTS person_aliases (
    alias_name  TEXT NOT NULL,
    person_id   TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    org_id      TEXT REFERENCES nodes(id),
    alias_type  TEXT NOT NULL DEFAULT 'display_variant'
                CHECK (alias_type IN ('display_variant', 'former_name', 'romanized')),
    PRIMARY KEY (alias_name, person_id)
);

-- 3. Unified Career History & Promotion Trajectory (superset of tenure_records)
CREATE TABLE IF NOT EXISTS career_history (
    career_id         TEXT PRIMARY KEY,                -- e.g. 'car_0001'
    person_id         TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    org_id            TEXT REFERENCES nodes(id),       -- NULL allowed for external/historical orgs outside 230 nodes
    org_name_raw      TEXT NOT NULL,                   -- exact org name as disclosed in public resume
    org_sector        TEXT NOT NULL DEFAULT '党政机关'
                      CHECK (org_sector IN ('党政机关', '司法机关', '市属国企', '区属国企', '央企/外部企业', '高校/科研院所', '其他')),
    role              TEXT NOT NULL,                   -- e.g. '主任', '党委书记、董事长'
    role_level        TEXT,                            -- e.g. '正厅局级', '副厅局级'
    is_top_leader     INTEGER NOT NULL DEFAULT 0 CHECK (is_top_leader IN (0, 1)),
    start_date        TEXT,                            -- normalized 'YYYY-MM-DD', 'YYYY-MM', or 'YYYY'; NULL if unknown
    start_precision   TEXT NOT NULL DEFAULT 'unknown'
                      CHECK (start_precision IN ('day', 'month', 'year', 'unknown')),
    end_date          TEXT,                            -- NULL if currently active or unknown
    end_precision     TEXT NOT NULL DEFAULT 'unknown'
                      CHECK (end_precision IN ('day', 'month', 'year', 'unknown', 'ongoing')),
    tenure_status     TEXT NOT NULL
                      CHECK (tenure_status IN ('在任', '已卸任', '已卸任(截止待补)', '跨岗升任', '跨部门调任', '政企互转', '被查免职', '辞任')),
    move_type         TEXT
                      CHECK (move_type IS NULL OR move_type IN ('首次核验', '内部提拔', '平级跨部门', '跨区调任', '市区交流', '政转企', '企转政', '退休/辞任', '免职/涉查')),
    change_note       TEXT,
    source            TEXT NOT NULL,
    source_url        TEXT,
    verified_as_of    TEXT NOT NULL,                   -- 'YYYY-MM-DD'
    legacy_tenure_id  TEXT REFERENCES tenure_records(id)
);

-- 4. Optional Public Education Records (weak auxiliary signal only; never sole risk trigger)
CREATE TABLE IF NOT EXISTS education_records (
    edu_id      TEXT PRIMARY KEY,                      -- e.g. 'edu_0001'
    person_id   TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    school      TEXT NOT NULL,
    department  TEXT,
    major       TEXT,
    degree      TEXT,                                  -- e.g. '本科', '硕士', '博士', 'EMBA', '在职研究生'
    start_year  INTEGER,
    end_year    INTEGER,
    source      TEXT NOT NULL,
    source_url  TEXT
);

-- 5. Strictly Gated COI / Publicly Disclosed Related-Party Hook (NO private scraping allowed)
CREATE TABLE IF NOT EXISTS coi_disclosures_hook (
    disclosure_id   TEXT PRIMARY KEY,
    person_id       TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    related_entity  TEXT NOT NULL,                     -- company name, org name, or anonymized declaration token
    relation_type   TEXT NOT NULL
                    CHECK (relation_type IN ('public_related_party', 'board_or_exec_post_exit', 'declared_coi')),
    legal_basis     TEXT NOT NULL
                    CHECK (legal_basis IN ('public_exchange_filing', 'official_bulletin', 'internal_coi_declaration')),
    disclosure_date TEXT,
    source          TEXT NOT NULL,
    notes           TEXT
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_persons_name          ON persons(full_name);
CREATE INDEX IF NOT EXISTS idx_persons_status        ON persons(current_status);
CREATE INDEX IF NOT EXISTS idx_career_person         ON career_history(person_id);
CREATE INDEX IF NOT EXISTS idx_career_org            ON career_history(org_id);
CREATE INDEX IF NOT EXISTS idx_career_dates          ON career_history(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_career_status         ON career_history(tenure_status);
CREATE INDEX IF NOT EXISTS idx_career_move_type      ON career_history(move_type);
CREATE INDEX IF NOT EXISTS idx_edu_person            ON education_records(person_id);
CREATE INDEX IF NOT EXISTS idx_edu_school_year       ON education_records(school, end_year);
CREATE INDEX IF NOT EXISTS idx_coi_person            ON coi_disclosures_hook(person_id);

-- Phase 2 Analytical Views

-- View 1: Chronological career timeline per person
CREATE VIEW IF NOT EXISTS v_person_career_timeline AS
SELECT
    p.person_id,
    p.full_name,
    p.current_status AS person_status,
    c.career_id,
    c.org_id,
    COALESCE(n.short_name, c.org_name_raw) AS org_display_name,
    c.org_sector,
    c.role,
    c.is_top_leader,
    c.start_date,
    c.start_precision,
    c.end_date,
    c.end_precision,
    c.tenure_status,
    c.move_type,
    c.change_note,
    c.source,
    c.verified_as_of
FROM career_history c
JOIN persons p ON p.person_id = c.person_id
LEFT JOIN nodes n ON n.id = c.org_id
ORDER BY
    p.person_id,
    CASE WHEN c.end_precision = 'ongoing' THEN 1 ELSE 0 END,
    COALESCE(c.start_date, '0000-00-00'),
    COALESCE(c.end_date, '9999-99-99');

-- View 2: Co-tenure Overlap Network (共事重叠对)
-- Computes pairs of persons who served in the same org_id with overlapping date ranges.
CREATE VIEW IF NOT EXISTS v_cotenure_pairs AS
WITH normalized AS (
    SELECT
        c.career_id,
        c.person_id,
        p.full_name,
        c.org_id,
        COALESCE(n.short_name, c.org_name_raw) AS org_name,
        c.role,
        CASE
            WHEN c.start_precision = 'day'   THEN c.start_date
            WHEN c.start_precision = 'month' THEN c.start_date || '-01'
            WHEN c.start_precision = 'year'  THEN c.start_date || '-01-01'
            ELSE NULL
        END AS norm_start,
        CASE
            WHEN c.end_precision = 'ongoing' THEN date('now')
            WHEN c.end_precision = 'day'     THEN c.end_date
            WHEN c.end_precision = 'month'   THEN c.end_date || '-28'
            WHEN c.end_precision = 'year'    THEN c.end_date || '-12-31'
            ELSE NULL
        END AS norm_end
    FROM career_history c
    JOIN persons p ON p.person_id = c.person_id
    LEFT JOIN nodes n ON n.id = c.org_id
    WHERE c.org_id IS NOT NULL
)
SELECT
    a.org_id,
    a.org_name,
    a.person_id AS person_a_id,
    a.full_name AS person_a_name,
    a.role      AS person_a_role,
    b.person_id AS person_b_id,
    b.full_name AS person_b_name,
    b.role      AS person_b_role,
    MAX(a.norm_start, b.norm_start) AS overlap_start,
    MIN(a.norm_end,   b.norm_end)   AS overlap_end,
    CAST(julianday(MIN(a.norm_end, b.norm_end)) - julianday(MAX(a.norm_start, b.norm_start)) AS INTEGER) AS overlap_days
FROM normalized a
JOIN normalized b
  ON a.org_id = b.org_id
 AND a.person_id < b.person_id
WHERE a.norm_start IS NOT NULL
  AND a.norm_end   IS NOT NULL
  AND b.norm_start IS NOT NULL
  AND b.norm_end   IS NOT NULL
  AND MAX(a.norm_start, b.norm_start) <= MIN(a.norm_end, b.norm_end);

-- View 3: Revolving Door / Cross-Sector Moves (政企互转与跨部门流转)
CREATE VIEW IF NOT EXISTS v_revolving_door_candidates AS
SELECT
    p.person_id,
    p.full_name,
    COUNT(DISTINCT c.org_sector) AS sector_count,
    COUNT(DISTINCT COALESCE(c.org_id, c.org_name_raw)) AS org_count,
    GROUP_CONCAT(
        COALESCE(n.short_name, c.org_name_raw) || '[' || c.org_sector || ':' || c.role || ']',
        ' -> '
    ) AS sector_trajectory
FROM (
    SELECT * FROM career_history
    ORDER BY person_id, CASE WHEN end_precision = 'ongoing' THEN 1 ELSE 0 END, COALESCE(start_date, '0000-00-00'), COALESCE(end_date, '9999-99-99')
) c
JOIN persons p ON p.person_id = c.person_id
LEFT JOIN nodes n ON n.id = c.org_id
GROUP BY p.person_id, p.full_name
HAVING COUNT(DISTINCT c.org_sector) > 1
    OR SUM(CASE WHEN c.move_type IN ('政转企', '企转政', '跨区调任', '市区交流') THEN 1 ELSE 0 END) > 0;
