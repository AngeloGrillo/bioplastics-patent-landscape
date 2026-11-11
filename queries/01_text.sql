SELECT tls201_appln.docdb_family_id, tls202_appln_title.appln_title, tls203_appln_abstr.appln_abstract 
FROM tls201_appln JOIN tls203_appln_abstr ON tls203_appln_abstr.appln_id = tls201_appln.appln_id LEFT OUTER JOIN tls202_appln_title ON tls202_appln_title.appln_id = tls201_appln.appln_id 
WHERE tls201_appln.docdb_family_id IN (79839, 159406, 168349) AND tls203_appln_abstr.appln_abstract_lg = 'en'
