-- M5 hop3 in SQL (README section 10): distinct nodes at distance 1 to 3 over 'from', 'to' and 'cc' edges,
-- ignoring direction, start excluded. One row per visited node id. walk holds (node, depth) pairs; UNION removes
-- repeated pairs, so every depth level is expanded once per node.
WITH RECURSIVE walk (id, depth) AS (
    SELECT :start, 0
    UNION
    SELECT e.dst, w.depth + 1 FROM walk AS w JOIN edge AS e ON e.src = w.id
    WHERE w.depth < 3 AND e.type IN ('from', 'to', 'cc')
    UNION
    SELECT e.src, w.depth + 1 FROM walk AS w JOIN edge AS e ON e.dst = w.id
    WHERE w.depth < 3 AND e.type IN ('from', 'to', 'cc')
)
SELECT DISTINCT id FROM walk WHERE id <> :start;
