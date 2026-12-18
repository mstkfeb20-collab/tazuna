CREATE TABLE application (
  application_id BIGINT PRIMARY KEY,
  member_id      BIGINT NOT NULL,
  session_id     BIGINT NOT NULL REFERENCES seminar_session(session_id),
  status         VARCHAR(10) NOT NULL CHECK (status IN ('APPLIED', 'CANCELLED')),
  created_at     TIMESTAMP NOT NULL
);
CREATE UNIQUE INDEX application_one_per_member ON application(member_id, session_id) WHERE status = 'APPLIED';
COMMENT ON TABLE application IS 'セミナーへの申込（S-16-002）';
