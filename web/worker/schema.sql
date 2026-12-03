CREATE TABLE IF NOT EXISTS entries (
  id TEXT PRIMARY KEY, vid TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, lang TEXT NOT NULL, title TEXT NOT NULL,
  text TEXT NOT NULL, url TEXT NOT NULL, vintage TEXT NOT NULL, region TEXT, level TEXT, measure TEXT, status TEXT,
  licence TEXT NOT NULL, hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS entries_region ON entries(region, lang, kind);
CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(title, text, content='entries', content_rowid='rowid',
  tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS entries_ai AFTER INSERT ON entries BEGIN
  INSERT INTO entries_fts(rowid, title, text) VALUES (new.rowid, new.title, new.text);
END;
CREATE TRIGGER IF NOT EXISTS entries_ad AFTER DELETE ON entries BEGIN
  INSERT INTO entries_fts(entries_fts, rowid, title, text) VALUES ('delete', old.rowid, old.title, old.text);
END;
CREATE TRIGGER IF NOT EXISTS entries_au AFTER UPDATE ON entries BEGIN
  INSERT INTO entries_fts(entries_fts, rowid, title, text) VALUES ('delete', old.rowid, old.title, old.text);
  INSERT INTO entries_fts(rowid, title, text) VALUES (new.rowid, new.title, new.text);
END;
