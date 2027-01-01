CREATE TABLE sessions (
  sid TEXT PRIMARY KEY, csrf TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('viewer','reviewer')),
  expires INTEGER NOT NULL
) STRICT;

CREATE TABLE decisions (
  batch TEXT NOT NULL,
  event_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  mark TEXT NOT NULL CHECK(mark IN ('confirmed','flagged')),
  changed INTEGER NOT NULL,
  PRIMARY KEY(batch,event_id,revision),
  FOREIGN KEY(batch,event_id) REFERENCES events(batch,id)
) STRICT;
CREATE TRIGGER review_log AFTER UPDATE OF mark ON events
BEGIN
  INSERT INTO decisions VALUES (NEW.batch,NEW.id,NEW.revision,NEW.mark,NEW.reviewed_at);
END;
