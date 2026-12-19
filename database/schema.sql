PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS account (
  id INTEGER PRIMARY KEY CHECK (id=1), fingerprint TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS samples (
  ts INTEGER PRIMARY KEY,
  rate REAL, accepted INTEGER, rejected INTEGER,
  due INTEGER, paid INTEGER, transactions_count INTEGER,
  price REAL, difficulty INTEGER, reward REAL, daily REAL,
  issues TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS readings (
  ts INTEGER REFERENCES samples(ts) ON DELETE CASCADE,
  name TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('active','inactive','unavailable')),
  rate REAL, accepted INTEGER, rejected INTEGER, last INTEGER,
  PRIMARY KEY(ts, name)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS worker_time ON readings(name, ts);
CREATE TABLE IF NOT EXISTS payments (
  tx TEXT PRIMARY KEY, ts INTEGER NOT NULL, atomic INTEGER NOT NULL CHECK(atomic>0)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS paid_at ON payments(ts);
-- Denominators are stored per poll so fleet charts never scan every worker.
CREATE TABLE IF NOT EXISTS availability (
  ts INTEGER PRIMARY KEY REFERENCES samples(ts) ON DELETE CASCADE,
  active INTEGER NOT NULL, observed INTEGER NOT NULL,
  CHECK (active BETWEEN 0 AND observed)
);
