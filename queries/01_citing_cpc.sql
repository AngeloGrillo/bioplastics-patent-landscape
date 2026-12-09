SELECT DISTINCT tls228_docdb_fam_citn.cited_docdb_family_id AS docdb_family_id, tls228_docdb_fam_citn.docdb_family_id AS citing_family_id, substr(tls224_appln_cpc.cpc_class_symbol, 1, 4) AS subclass 
FROM tls228_docdb_fam_citn JOIN tls201_appln ON tls201_appln.docdb_family_id = tls228_docdb_fam_citn.docdb_family_id JOIN tls224_appln_cpc ON tls224_appln_cpc.appln_id = tls201_appln.appln_id 
WHERE tls228_docdb_fam_citn.cited_docdb_family_id IN (191721, 1496578, 1757983)
