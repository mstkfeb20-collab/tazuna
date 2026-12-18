CREATE TABLE app_session (
  session_hash  VARCHAR(64) PRIMARY KEY,
  member_id     BIGINT,
  last_access   TIMESTAMP NOT NULL
);
COMMENT ON TABLE app_session IS 'ログインのセッション（S-16-003）';
