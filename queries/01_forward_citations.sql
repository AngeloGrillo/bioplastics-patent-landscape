SELECT tls228_docdb_fam_citn.cited_docdb_family_id AS docdb_family_id, tls228_docdb_fam_citn.docdb_family_id AS citing_family_id, anon_1.year AS citing_year 
FROM tls228_docdb_fam_citn JOIN (SELECT tls201_appln.docdb_family_id AS family, min(tls201_appln.earliest_filing_year) AS year 
FROM tls201_appln 
WHERE tls201_appln.earliest_filing_year < 9999 GROUP BY tls201_appln.docdb_family_id) AS anon_1 ON anon_1.family = tls228_docdb_fam_citn.docdb_family_id 
WHERE tls228_docdb_fam_citn.cited_docdb_family_id IN (191721, 1496578, 1757983)
