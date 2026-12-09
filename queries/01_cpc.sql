SELECT DISTINCT tls201_appln.docdb_family_id, replace(tls224_appln_cpc.cpc_class_symbol, ' ', '') AS cpc 
FROM tls201_appln JOIN tls224_appln_cpc ON tls201_appln.appln_id = tls224_appln_cpc.appln_id 
WHERE tls201_appln.docdb_family_id IN (191721, 1496578, 1757983)
