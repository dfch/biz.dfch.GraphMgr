-- All rows of one shard in id order (= file order), the columns in line key order (M6w read-back).
SELECT id, type, schema_version, created, updated, name, description, ref, attrs
FROM node WHERE shard = :shard ORDER BY id;
