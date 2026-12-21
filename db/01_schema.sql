-- Public lease-level data from SEC Form ABS-EE (Regulation AB, Schedule AL, Item 4).
-- Credit score, income and employment fields are in the filings but are not loaded:
-- no report here needs them.
CREATE TABLE filings (
  filing_id   VARCHAR2(20)  PRIMARY KEY,
  issuer      VARCHAR2(80)  NOT NULL,
  period_end  DATE          NOT NULL,
  kind        VARCHAR2(10)  NOT NULL,
  source_url  VARCHAR2(200) NOT NULL
);

-- One row per lease per filing, so months and corrected versions can be compared.
CREATE TABLE leases (
  filing_id            VARCHAR2(20) NOT NULL,
  asset_number         VARCHAR2(40) NOT NULL,
  origination_date     DATE,
  acquisition_cost     NUMBER(14,2),
  original_term        NUMBER(5),
  scheduled_end        DATE,
  vehicle_make         VARCHAR2(60),
  vehicle_model        VARCHAR2(80),
  model_year           NUMBER(4),
  new_used             VARCHAR2(10),
  vehicle_type         VARCHAR2(10),
  vehicle_value        NUMBER(14,2),
  base_rv              NUMBER(14,2),
  contract_rv          NUMBER(14,2),
  state_code           VARCHAR2(40),
  remaining_term       NUMBER(5),
  sec_value_begin      NUMBER(16,4),
  discount_rate        NUMBER(12,8),
  next_payment         NUMBER(14,2),
  balance_end          NUMBER(14,2),
  scheduled_payment    NUMBER(14,2),
  paid_amount          NUMBER(14,2),
  other_collected      NUMBER(14,2),
  sec_value_end        NUMBER(16,4),
  advanced_amount      NUMBER(14,2),
  paid_through         DATE,
  zero_balance_date    DATE,
  zero_balance_code    VARCHAR2(10),
  days_late            NUMBER(6),
  charge_off           NUMBER(14,2),
  months_extended      NUMBER(5),
  termination_code     VARCHAR2(10),
  excess_fees          NUMBER(14,2),
  liquidation_proceeds NUMBER(14,2),
  CONSTRAINT pk_leases PRIMARY KEY (filing_id, asset_number)
);

CREATE TABLE labels (
  label_code  VARCHAR2(20)  NOT NULL,
  lang_code   VARCHAR2(2)   NOT NULL,
  label_text  VARCHAR2(200) NOT NULL,
  CONSTRAINT pk_labels PRIMARY KEY (label_code, lang_code)
);

-- The one place that defines "active" and the late-payment buckets.
-- Every report reads this view, so the definitions cannot drift apart.
CREATE VIEW v_leases AS
SELECT l.*,
       CASE WHEN l.sec_value_end > 0 THEN 1 ELSE 0 END AS is_active,
       CASE WHEN l.sec_value_end > 0 AND l.days_late > 150 THEN 'DQ_151_UP'
            WHEN l.sec_value_end > 0 AND l.days_late > 120 THEN 'DQ_121_150'
            WHEN l.sec_value_end > 0 AND l.days_late > 90  THEN 'DQ_091_120'
            WHEN l.sec_value_end > 0 AND l.days_late > 60  THEN 'DQ_061_090'
            WHEN l.sec_value_end > 0 AND l.days_late > 30  THEN 'DQ_031_060'
       END AS late_bucket
  FROM leases l;
