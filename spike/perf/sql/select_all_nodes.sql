-- All rows in id order, which is file order (shard by shard), with their shard (M6c-o).
SELECT id, shard, type, schema_version, created, updated, name, description, ref, attrs
FROM node ORDER BY id;
