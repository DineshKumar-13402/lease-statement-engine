-- One row per active lease, with last month beside this month. Main group: G_LEASE.
-- LEFT JOIN: a lease new to the pool still gets a statement, with last month left blank.
-- PAYMENTS_LEFT is our own calculation: monthly payment x months left. The filing's own balance
-- field is the securitization value, which is an investor figure and means nothing to a customer.
SELECT c.asset_number, f.issuer, f.period_end,
       c.model_year, c.vehicle_make, c.vehicle_model, c.vehicle_value,
       c.scheduled_payment, c.paid_amount,
       CASE WHEN c.scheduled_payment > 0 THEN c.scheduled_payment * c.remaining_term END AS payments_left,
       c.days_late, c.paid_through,
       p.scheduled_payment AS prev_scheduled, p.paid_amount AS prev_paid,
       CASE WHEN p.scheduled_payment > 0 THEN p.scheduled_payment * p.remaining_term END AS prev_payments_left, p.days_late AS prev_days_late, p.paid_through AS prev_paid_through,
       c.original_term, c.remaining_term,
       GREATEST(c.original_term - c.remaining_term, 0) AS months_done,
       -- The progress bar in the template has 20 cells.
       ROUND(20 * LEAST(GREATEST(c.original_term - c.remaining_term, 0) / NULLIF(c.original_term, 0), 1), 0) AS bar_cells,
       c.scheduled_end, c.contract_rv,
       CASE WHEN c.days_late > 60 THEN 'RED' WHEN c.days_late > 0 THEN 'AMBER' ELSE 'GREEN' END AS status_colour
  FROM v_leases c
  JOIN filings f       ON f.filing_id = c.filing_id
  LEFT JOIN v_leases p ON p.filing_id = :p_previous AND p.asset_number = c.asset_number
 WHERE c.filing_id = :p_filing
   AND c.is_active = 1
   AND (:p_asset IS NULL OR c.asset_number = :p_asset)
 ORDER BY c.asset_number
