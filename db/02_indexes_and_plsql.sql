-- Run after the load. The primary key already covers lookups by filing and lease.
CREATE INDEX ix_leases_late ON leases (filing_id, days_late);
CREATE INDEX ix_leases_end  ON leases (filing_id, scheduled_end);

CREATE TABLE job_log (
  run_id      NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_name    VARCHAR2(60)   NOT NULL,
  started_at  TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
  ended_at    TIMESTAMP,
  status      VARCHAR2(10)   DEFAULT 'RUNNING' NOT NULL,
  row_count   NUMBER,
  message     VARCHAR2(1000)
);

CREATE OR REPLACE PACKAGE pkg_job AS
  FUNCTION  start_job  (p_name IN VARCHAR2) RETURN NUMBER;
  PROCEDURE finish_job (p_run_id IN NUMBER, p_status IN VARCHAR2, p_rows IN NUMBER, p_message IN VARCHAR2);
END pkg_job;
/

-- Autonomous transactions: a failed job rolls back its work but keeps its log row.
CREATE OR REPLACE PACKAGE BODY pkg_job AS
  FUNCTION start_job (p_name IN VARCHAR2) RETURN NUMBER IS
    PRAGMA AUTONOMOUS_TRANSACTION;
    l_id NUMBER;
  BEGIN
    INSERT INTO job_log (job_name) VALUES (p_name) RETURNING run_id INTO l_id;
    COMMIT;
    RETURN l_id;
  END start_job;

  PROCEDURE finish_job (p_run_id IN NUMBER, p_status IN VARCHAR2, p_rows IN NUMBER, p_message IN VARCHAR2) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    UPDATE job_log
       SET ended_at = SYSTIMESTAMP, status = p_status, row_count = p_rows, message = SUBSTR(p_message, 1, 1000)
     WHERE run_id = p_run_id;
    COMMIT;
  END finish_job;
END pkg_job;
/

BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS(ownname => USER);
END;
/
