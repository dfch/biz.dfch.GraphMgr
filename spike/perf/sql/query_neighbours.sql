-- M5 neighbours in SQL (README section 10): distinct nodes at distance 1 over all edge types, both directions,
-- start excluded. One row per visited node id.
SELECT id FROM (
    SELECT dst AS id FROM edge WHERE src = :start
    UNION
    SELECT src AS id FROM edge WHERE dst = :start
)
WHERE id <> :start;
