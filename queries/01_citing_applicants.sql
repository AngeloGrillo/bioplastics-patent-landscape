SELECT DISTINCT tls228_docdb_fam_citn.docdb_family_id AS citing_family_id, tls206_person.psn_id, tls206_person.psn_name, tls206_person.psn_sector 
FROM tls228_docdb_fam_citn JOIN tls201_appln ON tls201_appln.docdb_family_id = tls228_docdb_fam_citn.docdb_family_id JOIN tls207_pers_appln ON tls207_pers_appln.appln_id = tls201_appln.appln_id JOIN tls206_person ON tls206_person.person_id = tls207_pers_appln.person_id 
WHERE tls228_docdb_fam_citn.cited_docdb_family_id IN (191721, 1496578, 1757983) AND tls207_pers_appln.applt_seq_nr > 0
