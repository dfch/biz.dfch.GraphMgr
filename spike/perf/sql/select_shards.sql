-- Recorded stat of every shard file (M6c, M6c-o stat sweep).
SELECT path, size, mtime_ns FROM shard ORDER BY path;
