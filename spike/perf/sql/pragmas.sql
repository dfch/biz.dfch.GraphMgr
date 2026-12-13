-- Shared SQL (README section 8): executed once right after opening a connection, before any other statement,
-- outside a transaction; the same for building and querying, for :memory: and file databases.
-- journal_mode = WAL applies to file databases; on :memory: SQLite keeps journal mode 'memory'.
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA temp_store = MEMORY;
PRAGMA cache_size = -262144;
PRAGMA foreign_keys = OFF;
