SELECT id, type, src, dst, directed, schema_version, created, updated, attrs
FROM edge WHERE shard = :shard ORDER BY id;
