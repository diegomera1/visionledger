-- Asset existence is registered only after R2 acknowledges a verified write.
CREATE TABLE assets (
  hash TEXT PRIMARY KEY CHECK(length(hash)=64),
  size INTEGER NOT NULL CHECK(size>0 AND size<=8388608),
  mime TEXT NOT NULL CHECK(mime IN ('video/mp4','image/jpeg')),
  staged_at INTEGER NOT NULL
) STRICT;
CREATE TABLE batches (
  id TEXT PRIMARY KEY CHECK(length(id)=64),
  model TEXT NOT NULL CHECK(json_valid(model)),
  metrics TEXT NOT NULL CHECK(json_valid(metrics)),
  inserted_at INTEGER NOT NULL
) STRICT;
CREATE TABLE recordings (
  batch TEXT NOT NULL REFERENCES batches(id),
  code TEXT NOT NULL,
  source TEXT NOT NULL REFERENCES assets(hash),
  details TEXT NOT NULL CHECK(json_valid(details)),
  starts INTEGER NOT NULL,
  PRIMARY KEY(batch,code)
) STRICT;
CREATE TABLE events (
  batch TEXT NOT NULL, id TEXT NOT NULL CHECK(length(id)=16),
  code TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('carton','tote','drum')),
  at_ms INTEGER NOT NULL CHECK(at_ms>=0),
  clip TEXT NOT NULL REFERENCES assets(hash),
  still TEXT NOT NULL REFERENCES assets(hash),
  detection TEXT NOT NULL CHECK(json_valid(detection)),
  mark TEXT NOT NULL DEFAULT 'pending' CHECK(mark IN ('pending','confirmed','flagged')),
  revision INTEGER NOT NULL DEFAULT 0,
  reviewed_at INTEGER,
  PRIMARY KEY(batch,id),
  UNIQUE(batch,code,at_ms,kind),
  FOREIGN KEY(batch,code) REFERENCES recordings(batch,code)
) STRICT;
CREATE INDEX timeline ON events(batch,code,at_ms);
CREATE INDEX classification ON events(batch,kind,at_ms);
CREATE INDEX moderation ON events(batch,mark,at_ms);
CREATE INDEX source_asset ON recordings(source);
CREATE INDEX clip_asset ON events(clip);
CREATE INDEX still_asset ON events(still);
CREATE TABLE current_batch (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  batch TEXT NOT NULL REFERENCES batches(id)
) STRICT;
