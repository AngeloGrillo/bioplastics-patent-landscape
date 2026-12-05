SELECT tls201_appln.docdb_family_id, tls201_appln.appln_auth, min(tls201_appln.appln_filing_date) AS first_filing 
FROM tls201_appln 
WHERE tls201_appln.docdb_family_id IN (79839, 159406, 168349) AND tls201_appln.ipr_type = 'PI' AND tls201_appln.appln_id < 900000000 GROUP BY tls201_appln.docdb_family_id, tls201_appln.appln_auth
