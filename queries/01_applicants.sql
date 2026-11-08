SELECT DISTINCT tls201_appln.docdb_family_id, tls206_person.psn_id, tls206_person.psn_name, tls206_person.psn_sector, trim(tls206_person.person_ctry_code) AS ctry 
FROM tls201_appln JOIN tls207_pers_appln ON tls207_pers_appln.appln_id = tls201_appln.appln_id JOIN tls206_person ON tls206_person.person_id = tls207_pers_appln.person_id 
WHERE tls201_appln.docdb_family_id IN (79839, 159406, 168349) AND tls207_pers_appln.applt_seq_nr > 0
