PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS sessions(
   sid TEXT PRIMARY KEY, uid TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS actions(
   id TEXT PRIMARY KEY, owner TEXT NOT NULL,
   kind TEXT NOT NULL CHECK(kind IN ('expense','ticket')),
   category TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount BETWEEN 0 AND 100000),
   state TEXT NOT NULL CHECK(state IN ('draft','pending','approved','rejected','cancelled','submitted','expired')),
   created INTEGER NOT NULL, updated INTEGER NOT NULL, reviewer TEXT, trace TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_owner ON actions(owner,updated);
CREATE TABLE IF NOT EXISTS receipts(
   action_id TEXT PRIMARY KEY REFERENCES actions(id), receipt TEXT UNIQUE NOT NULL,
   created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit(
   seq INTEGER PRIMARY KEY, time INTEGER NOT NULL, trace TEXT UNIQUE NOT NULL,
   actor TEXT NOT NULL, event TEXT NOT NULL, outcome TEXT NOT NULL,
   reason TEXT NOT NULL, latency INTEGER NOT NULL, masked INTEGER NOT NULL,
   stages TEXT NOT NULL, sources TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_time ON audit(time);
CREATE TRIGGER IF NOT EXISTS frozen_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT,'Append-only audit log'); END;
CREATE TRIGGER IF NOT EXISTS frozen_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT,'Append-only audit log'); END;
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, run_at INTEGER, result TEXT);

