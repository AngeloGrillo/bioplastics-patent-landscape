SELECT DISTINCT tls201_appln.docdb_family_id, replace(tls209_appln_ipc.ipc_class_symbol, ' ', '') AS ipc 
FROM tls201_appln JOIN tls209_appln_ipc ON tls201_appln.appln_id = tls209_appln_ipc.appln_id 
WHERE tls201_appln.docdb_family_id IN (191721, 1496578, 1757983)
