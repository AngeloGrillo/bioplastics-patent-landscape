-- Sector applications: CPC codes OR keywords in title/abstract.
-- Placeholders ({cpc_condition}, {keyword_condition}, {year_start}, {year_end})
-- are filled by src/01_extract.py from config/sector.yaml.

SELECT DISTINCT
    a.appln_id,
    a.docdb_family_id,
    a.appln_auth,
    a.appln_filing_year,
    a.earliest_filing_year,
    a.granted
FROM tls201_appln a
LEFT JOIN tls224_appln_cpc c ON c.appln_id = a.appln_id
LEFT JOIN tls202_appln_title t ON t.appln_id = a.appln_id
LEFT JOIN tls203_appln_abstr ab ON ab.appln_id = a.appln_id
WHERE a.earliest_filing_year BETWEEN {year_start} AND {year_end}
  AND ({cpc_condition} OR {keyword_condition});
