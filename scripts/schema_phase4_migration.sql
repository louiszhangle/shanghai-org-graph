-- ============================================================================
-- Phase 4 Schema Migration DDL (Idempotent)
-- Adds:
--   1. person_relations   (Private-reserved kinship / conflict declarations)
--   2. person_education   (Public alma mater, degree, discipline)
--   3. company_officers   (Corporate directors, supervisors, legal reps)
--   4. Analytical views:
--        v_alumni_pairs
--        v_officer_cross_appointments
--        v_deep_cross_vertical_bridges
--        v_private_relation_conflicts
-- ============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS person_relations (
    relation_id       TEXT PRIMARY KEY,
    person_a_id       TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    person_b_id       TEXT REFERENCES persons(person_id) ON DELETE SET NULL,
    person_b_name_raw TEXT NOT NULL,
    relation_type     TEXT NOT NULL CHECK (
        relation_type IN (
            'SPOUSE', 'CHILD', 'PARENT', 'SIBLING', 'IN_LAW',
            'SPECIFIC_RELATED', 'BUSINESS_PARTNER'
        )
    ),
    privacy_tier      TEXT NOT NULL DEFAULT 'PRIVATE_LOCAL_ONLY' CHECK (
        privacy_tier IN (
            'PRIVATE_LOCAL_ONLY', 'PUBLIC_JUDICIAL', 'PUBLIC_LISTED_DISCLOSURE'
        )
    ),
    source_type       TEXT NOT NULL CHECK (
        source_type IN (
            'PRIVATE_DECLARATION', 'JUDICIAL_VERDICT', 'LISTED_DISCLOSURE'
        )
    ),
    source_ref        TEXT,
    valid_from        TEXT,
    valid_to          TEXT,
    notes             TEXT,
    created_at        TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_person_relations_a ON person_relations(person_a_id);
CREATE INDEX IF NOT EXISTS idx_person_relations_b ON person_relations(person_b_id);
CREATE INDEX IF NOT EXISTS idx_person_relations_tier ON person_relations(privacy_tier);

CREATE TABLE IF NOT EXISTS person_education (
    edu_id            TEXT PRIMARY KEY,
    person_id         TEXT NOT NULL REFERENCES persons(person_id) ON DELETE CASCADE,
    institution       TEXT NOT NULL,
    school_or_dept    TEXT,
    major             TEXT,
    degree_level      TEXT NOT NULL,
    study_mode        TEXT DEFAULT '未注明',
    start_year        INTEGER,
    end_year          INTEGER,
    source            TEXT NOT NULL,
    source_url        TEXT,
    verified_as_of    TEXT DEFAULT '2026-12-23'
);

CREATE INDEX IF NOT EXISTS idx_person_education_person ON person_education(person_id);
CREATE INDEX IF NOT EXISTS idx_person_education_inst ON person_education(institution);

CREATE TABLE IF NOT EXISTS company_officers (
    officer_id        TEXT PRIMARY KEY,
    company_id        TEXT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    person_id         TEXT REFERENCES persons(person_id) ON DELETE SET NULL,
    officer_name      TEXT NOT NULL,
    role_title        TEXT NOT NULL,
    is_legal_rep      INTEGER NOT NULL DEFAULT 0,
    start_date        TEXT,
    end_date          TEXT,
    status            TEXT NOT NULL DEFAULT 'CURRENT' CHECK (status IN ('CURRENT', 'FORMER')),
    source            TEXT NOT NULL,
    verified_as_of    TEXT DEFAULT '2026-12-23'
);

CREATE INDEX IF NOT EXISTS idx_company_officers_comp ON company_officers(company_id);
CREATE INDEX IF NOT EXISTS idx_company_officers_person ON company_officers(person_id);
CREATE INDEX IF NOT EXISTS idx_company_officers_name ON company_officers(officer_name);

-- ----------------------------------------------------------------------------
-- View 1: Same-institution alumni pairs (excludes unspecified placeholder)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_alumni_pairs;
CREATE VIEW v_alumni_pairs AS
SELECT
    e1.institution,
    e1.person_id AS person_a_id,
    p1.full_name AS person_a_name,
    e1.degree_level AS person_a_degree,
    e2.person_id AS person_b_id,
    p2.full_name AS person_b_name,
    e2.degree_level AS person_b_degree
FROM person_education e1
JOIN person_education e2
  ON e1.institution = e2.institution
 AND e1.person_id < e2.person_id
JOIN persons p1 ON p1.person_id = e1.person_id
JOIN persons p2 ON p2.person_id = e2.person_id
WHERE e1.institution NOT LIKE '未公开院校%';

-- ----------------------------------------------------------------------------
-- View 2: Cross-company or Gov-to-SOE officer bridges
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_officer_cross_appointments;
CREATE VIEW v_officer_cross_appointments AS
SELECT
    COALESCE(o.person_id, o.officer_name) AS entity_key,
    o.person_id,
    o.officer_name,
    COUNT(DISTINCT o.company_id) AS company_count,
    GROUP_CONCAT(DISTINCT c.short_name || '(' || o.role_title || ',' || o.status || ')') AS company_roles,
    (SELECT COUNT(DISTINCT ch.org_id)
     FROM career_history ch
     WHERE ch.person_id = o.person_id AND ch.org_sector = '党政机关') AS gov_org_count
FROM company_officers o
JOIN companies c ON c.company_id = o.company_id
GROUP BY COALESCE(o.person_id, o.officer_name), o.person_id, o.officer_name
HAVING COUNT(DISTINCT o.company_id) >= 2
    OR (SELECT COUNT(DISTINCT ch.org_id)
        FROM career_history ch
        WHERE ch.person_id = o.person_id AND ch.org_sector = '党政机关') >= 1;

-- ----------------------------------------------------------------------------
-- View 3: Deep multi-org career bridges (>= 2 distinct orgs)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_deep_cross_vertical_bridges;
CREATE VIEW v_deep_cross_vertical_bridges AS
SELECT
    p.person_id,
    p.full_name,
    p.birth_year_month,
    p.hometown,
    COUNT(DISTINCT ch.org_id) AS distinct_org_count,
    COUNT(ch.career_id) AS career_step_count,
    GROUP_CONCAT(
        ch.org_name_raw || '[' || ch.role || ']',
        ' -> '
    ) AS trajectory
FROM persons p
JOIN (
    SELECT * FROM career_history
    ORDER BY person_id, COALESCE(start_date, '9999-99-99'), career_id
) ch ON ch.person_id = p.person_id
GROUP BY p.person_id, p.full_name, p.birth_year_month, p.hometown
HAVING COUNT(DISTINCT ch.org_id) >= 2
ORDER BY distinct_org_count DESC, career_step_count DESC;

-- ----------------------------------------------------------------------------
-- View 4: Private-reserved conflict detection (auto-active once populated)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_private_relation_conflicts;
CREATE VIEW v_private_relation_conflicts AS
SELECT
    pr.relation_id,
    pr.privacy_tier,
    pr.relation_type,
    pa.full_name AS official_name,
    ch.org_name_raw AS official_org,
    ch.role AS official_role,
    pr.person_b_name_raw AS related_person_name,
    co.role_title AS related_company_role,
    c.short_name AS company_name,
    proc.proc_id,
    proc.project_name,
    proc.award_date,
    proc.amount_wan_rmb
FROM person_relations pr
JOIN persons pa ON pa.person_id = pr.person_a_id
JOIN career_history ch ON ch.person_id = pr.person_a_id
JOIN company_officers co
  ON (pr.person_b_id IS NOT NULL AND co.person_id = pr.person_b_id)
  OR (pr.person_b_id IS NULL AND co.officer_name = pr.person_b_name_raw)
JOIN companies c ON c.company_id = co.company_id
JOIN procurement_bidders pb ON pb.company_id = c.company_id
JOIN procurements proc ON proc.proc_id = pb.proc_id
WHERE proc.is_simulated = 0
  AND (proc.owner_org_id = ch.org_id OR proc.district_org_id = ch.org_id);
