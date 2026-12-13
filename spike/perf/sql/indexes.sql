-- Shared SQL (README section 8): created after the bulk insert, in one transaction.
CREATE UNIQUE INDEX node_id ON node (id);
CREATE INDEX node_shard ON node (shard, id);
CREATE UNIQUE INDEX edge_id ON edge (id);
CREATE INDEX edge_src ON edge (src, type, dst);
CREATE INDEX edge_dst ON edge (dst, type, src);
CREATE INDEX edge_shard ON edge (shard, id);
CREATE UNIQUE INDEX shard_path ON shard (path);
