-- Phase 3 Schema Upgrade Migration (Real Procurements & Corporate Equity Penetration)
-- Target database: data/shanghai_org_graph.db
-- Additive & backward-compatible with Phase 1 (6 tables) and Phase 2 (5 tables)

PRAGMA foreign_keys = ON;

-- 1. Corporate Entities (Winning Bidders, Runner-up Bidders, Bidding Agencies, Ultimate Parents)
CREATE TABLE IF NOT EXISTS companies (
    company_id      TEXT PRIMARY KEY,              -- e.g. 'comp_scg_00'
    full_name       TEXT NOT NULL UNIQUE,
    short_name      TEXT NOT NULL,
    stock_code      TEXT,                          -- e.g. '600170.SH', '600820.SH', '300897.SZ'
    company_type    TEXT NOT NULL
                    CHECK (company_type IN ('市属国企', '央企集团', '央企子公司', '国企子公司', '上市公司', '招标代理', '其他企业')),
    ultimate_parent TEXT,                          -- canonical ultimate controlling group name
    linked_org_id   TEXT REFERENCES nodes(id),     -- optional link to an Organization node in graph v2
    source          TEXT NOT NULL
);

-- 2. Corporate Equity & Group Affiliation Links
CREATE TABLE IF NOT EXISTS company_links (
    link_id           TEXT PRIMARY KEY,
    source_company_id TEXT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    target_company_id TEXT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    link_type         TEXT NOT NULL
                      CHECK (link_type IN ('parent_subsidiary', 'same_ultimate_parent', 'bidding_agency', 'joint_venture')),
    ownership_pct     REAL,                        -- e.g. 100.0 for wholly-owned subsidiary
    source            TEXT NOT NULL
);

-- 3. Real Public Procurement & Bid-Award Announcements
CREATE TABLE IF NOT EXISTS procurements (
    proc_id            TEXT PRIMARY KEY,           -- e.g. 'proc_real_01'
    project_name       TEXT NOT NULL,
    project_code       TEXT,                       -- official registration/bid code if disclosed
    lot_group          TEXT,                       -- groups multi-lot tenders (e.g. 'S5_HUJIA_2026')
    owner_org_id       TEXT NOT NULL REFERENCES nodes(id),
    owner_entity_raw   TEXT NOT NULL,              -- exact tendering entity name in announcement
    district_org_id    TEXT REFERENCES nodes(id),  -- district where project executes (e.g. 'dist_pt')
    agency_company_id  TEXT REFERENCES companies(company_id),
    procurement_method TEXT NOT NULL DEFAULT '公开招标',
    amount_wan_rmb     REAL,                       -- winning / candidate #1 amount in 万元
    award_date         TEXT NOT NULL,              -- 'YYYY-MM-DD'
    status             TEXT NOT NULL DEFAULT '已中标'
                       CHECK (status IN ('已中标', '中标候选人公示', '合同公告')),
    is_simulated       INTEGER NOT NULL DEFAULT 0 CHECK (is_simulated IN (0, 1)),
    source             TEXT NOT NULL,
    source_url         TEXT
);

-- 4. Procurement Bidders (Winners + Disclosed Runner-up Candidates)
CREATE TABLE IF NOT EXISTS procurement_bidders (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    proc_id            TEXT NOT NULL REFERENCES procurements(proc_id) ON DELETE CASCADE,
    company_id         TEXT NOT NULL REFERENCES companies(company_id),
    bid_rank           INTEGER NOT NULL,           -- 1 = winner / 1st candidate, 2 = 2nd candidate
    bid_amount_wan_rmb REAL,
    is_winner          INTEGER NOT NULL DEFAULT 0 CHECK (is_winner IN (0, 1)),
    source             TEXT NOT NULL,
    UNIQUE (proc_id, company_id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_companies_parent     ON companies(ultimate_parent);
CREATE INDEX IF NOT EXISTS idx_companies_org        ON companies(linked_org_id);
CREATE INDEX IF NOT EXISTS idx_comp_links_src       ON company_links(source_company_id);
CREATE INDEX IF NOT EXISTS idx_comp_links_tgt       ON company_links(target_company_id);
CREATE INDEX IF NOT EXISTS idx_proc_owner           ON procurements(owner_org_id);
CREATE INDEX IF NOT EXISTS idx_proc_district        ON procurements(district_org_id);
CREATE INDEX IF NOT EXISTS idx_proc_date            ON procurements(award_date);
CREATE INDEX IF NOT EXISTS idx_proc_lot             ON procurements(lot_group);
CREATE INDEX IF NOT EXISTS idx_bidder_proc          ON procurement_bidders(proc_id);
CREATE INDEX IF NOT EXISTS idx_bidder_comp          ON procurement_bidders(company_id);

-- Phase 3 Analytical Views

-- View 1: Real Procurement Winner & Ultimate Parent Penetration
CREATE VIEW IF NOT EXISTS v_procurement_winner_penetration AS
SELECT
    pr.proc_id,
    pr.project_name,
    pr.lot_group,
    pr.award_date,
    pr.amount_wan_rmb,
    pr.status,
    pr.owner_org_id,
    no.short_name AS owner_org_short,
    lo.leader_name AS owner_org_leader,
    pr.district_org_id,
    nd.short_name AS district_short,
    ld.leader_name AS district_leader,
    pb.bid_rank,
    pb.bid_amount_wan_rmb,
    pb.is_winner,
    c.company_id,
    c.short_name AS bidder_short,
    c.ultimate_parent,
    c.linked_org_id AS bidder_linked_org_id,
    ag.short_name AS agency_short,
    pr.source
FROM procurements pr
JOIN procurement_bidders pb ON pb.proc_id = pr.proc_id
JOIN companies c ON c.company_id = pb.company_id
JOIN nodes no ON no.id = pr.owner_org_id
LEFT JOIN leaders lo ON lo.org_id = pr.owner_org_id
LEFT JOIN nodes nd ON nd.id = pr.district_org_id
LEFT JOIN leaders ld ON ld.org_id = pr.district_org_id
LEFT JOIN companies ag ON ag.company_id = pr.agency_company_id
WHERE pr.is_simulated = 0
ORDER BY pr.award_date DESC, pr.proc_id, pb.bid_rank;

-- View 2: Same-Lot Shared Ultimate Parent Bidder Clusters (同标段同母公司关联投标提示)
CREATE VIEW IF NOT EXISTS v_same_parent_bid_clusters AS
SELECT
    pr.proc_id,
    pr.project_name,
    pr.award_date,
    pr.owner_org_id,
    ca.ultimate_parent AS shared_ultimate_parent,
    ca.short_name AS bidder_a,
    ba.bid_rank AS rank_a,
    ba.bid_amount_wan_rmb AS amount_a_wan,
    cb.short_name AS bidder_b,
    bb.bid_rank AS rank_b,
    bb.bid_amount_wan_rmb AS amount_b_wan,
    ROUND(ABS(COALESCE(ba.bid_amount_wan_rmb, 0) - COALESCE(bb.bid_amount_wan_rmb, 0)) / NULLIF(ba.bid_amount_wan_rmb, 0) * 100.0, 2) AS bid_spread_pct,
    pr.source
FROM procurements pr
JOIN procurement_bidders ba ON ba.proc_id = pr.proc_id
JOIN procurement_bidders bb ON bb.proc_id = pr.proc_id AND ba.bid_rank < bb.bid_rank
JOIN companies ca ON ca.company_id = ba.company_id
JOIN companies cb ON cb.company_id = bb.company_id
WHERE ca.ultimate_parent IS NOT NULL
  AND ca.ultimate_parent != ''
  AND ca.ultimate_parent = cb.ultimate_parent;
