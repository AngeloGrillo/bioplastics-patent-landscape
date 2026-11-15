SELECT tls206_person.psn_id, min(tls201_appln.earliest_filing_year) AS first_patent_year 
FROM tls206_person JOIN tls207_pers_appln ON tls207_pers_appln.person_id = tls206_person.person_id JOIN tls201_appln ON tls201_appln.appln_id = tls207_pers_appln.appln_id 
WHERE tls206_person.psn_id IN (1306, 11498, 14836) AND tls207_pers_appln.applt_seq_nr > 0 AND tls201_appln.earliest_filing_year < 9999 GROUP BY tls206_person.psn_id
