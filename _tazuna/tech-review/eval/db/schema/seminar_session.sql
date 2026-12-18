CREATE TABLE seminar_session (
  session_id   BIGINT PRIMARY KEY,
  capacity     INTEGER NOT NULL CHECK (capacity > 0),
  remaining    INTEGER NOT NULL CHECK (remaining >= 0),
  held_on      DATE NOT NULL
);
COMMENT ON TABLE seminar_session IS 'セミナーの開催回（S-16-001）';
