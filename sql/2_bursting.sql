-- Bursting definition for a BI Publisher server. Split and deliver by /DATA_DS/G_LEASE/ASSET_NUMBER.
-- The filings hold no contact details, so documents are written to a folder.
-- For EMAIL or SFTP only DEL_CHANNEL and the parameters change.
SELECT c.asset_number AS "KEY",
       'lease_statement' AS template,
       CASE :p_lang WHEN 'FR' THEN 'fr-FR' ELSE 'en-US' END AS locale,
       'PDF' AS output_format,
       'FILE' AS del_channel,
       'true' AS save_output,
       'statement_' || c.asset_number AS output_name,
       '/outbound/statements/' || LOWER(c.filing_id) AS parameter1,
       'statement_' || c.asset_number || '.pdf' AS parameter2
  FROM v_leases c
 WHERE c.filing_id = :p_filing
   AND c.is_active = 1
   AND (:p_asset IS NULL OR c.asset_number = :p_asset)
 ORDER BY c.asset_number
