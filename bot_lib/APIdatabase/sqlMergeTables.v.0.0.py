import sqlite3
import os

# Define the SELECT query
select_query = """

-- SQLite

SELECT DISTINCT
  -- study programs
  sg.id AS "study_program_id",
  sg.name AS "study_program_name",
  st.name AS "study_program_exam_regulation",
  -- ml.semester AS "study_program_current_semester",
  mlg.name AS "study_program_module_group",
  -- mlg.parent AS "study_program_module_group_parent",

  CASE
    WHEN mlg.parent IS NULL THEN mlg.name
    ELSE mlg.parent
  END AS study_program_module_group_combined,

  sg.description AS "study_program_description",
  -- sg.makroturnus AS "study_program_offered_semesters",
  sg.studiengangart AS "study_program_degree_type",
  oe.name AS "study_program_institute",
  -- oe.parent AS "study_program_institute_parent",
  -- st.regelstudienzeit AS "study_program_study_period",

  -- modules
  bmt.title AS "module_title",
  bmt.sprache AS "module_title_language",
  bm.number AS "module_number",
  -- bv.id AS "module_version_id",
  -- bv.versionsnummer AS "module_version_number",
  -- bv.semesterab AS "module_version_validity_from_semester",
  bmsz.modullp AS "module_ects_credit_point",
  
  CASE
    WHEN bmb.addressedLanguages = 'de' THEN 'Deutsch'
    WHEN bmb.addressedLanguages = 'en' THEN 'English'
    WHEN bmb.addressedLanguages =  'de,en' THEN 'Deutsch, English'
    ELSE 'Deutsch, English'
  END AS "module_language",

  bmsz.modulbenotet AS "module_is_graded",
  -- bmsz.modulgewichtung AS "module_weight",
  -- bmsz.makroturnus AS "module_offered_semesters",
  bmsz.bolognamodulpruefungsform AS "module_exam_type",
  bm.verantwortlicher AS "module_contact_person",
  bm.email AS "module_contact_email",
  -- bm.webseite AS "module_website",
  -- oe2.name AS "module_institute",
  -- oe2.parent AS "module_institute_parent",

  bmb.lernergebnissede AS "module_learning_outcome_german",
  CASE
    WHEN bmt.sprache = 'en' THEN 
      CASE
        WHEN bmb2.lernergebnisseen IS NOT NULL THEN bmb2.lernergebnisseen
        ELSE bmb.lernergebnissede
      END
    ELSE bmb2.lernergebnisseen
  END AS "module_learning_outcome_english",

  bmb.lehrinhaltede AS "module_teaching_contents_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN bmb2.lehrinhalteen IS NOT NULL THEN bmb2.lehrinhalteen
        ELSE bmb.lehrinhaltede
      END
    ELSE bmb2.lehrinhalteen
  END AS "module_teaching_contents_english",

  -- bmb.studentenAnzahlbegrenzt AS "module_is_student_limit",
  -- bmb.studentenAnzahlbegrenzung AS "module_student_limit_number",

  bmb.lehrveranstaltungsvoraussetzungende AS "module_prerequisite_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN bmb2.lehrveranstaltungsvoraussetzungenen IS NOT NULL THEN bmb2.lehrveranstaltungsvoraussetzungenen
        ELSE bmb.lehrveranstaltungsvoraussetzungende
      END
    ELSE bmb2.lehrveranstaltungsvoraussetzungenen
  END AS "module_prerequisite_english",

  lit.name AS "module_recommended_literature",

  bmb.anmeldeformalitaetende AS "module_registration_formalities_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN bmb2.anmeldeformalitaetenen IS NOT NULL THEN bmb2.anmeldeformalitaetenen
        ELSE bmb.anmeldeformalitaetende
      END
    ELSE bmb2.anmeldeformalitaetenen
  END AS "module_registration_formalities_english",

  bmb.skriptelektronischbeschreibungde AS "module_lecture_script_electronic_form_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN bmb2.skriptelektronischbeschreibungen IS NOT NULL THEN bmb2.skriptelektronischbeschreibungen
        ELSE bmb.skriptelektronischbeschreibungde
      END
    ELSE bmb2.skriptelektronischbeschreibungen
  END AS "module_lecture_script_electronic_form_english",

  pr.beschreibungde AS "module_exam_description_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN pr.beschreibungen IS NOT NULL THEN pr.beschreibungen
        ELSE pr.beschreibungde
      END
    ELSE pr.beschreibungen
  END AS "module_exam_description_english",

  pr.dauerumfangde AS "module_exam_duration_german",
  CASE
    WHEN bmt.sprache = 'en' THEN
      CASE
        WHEN pr.dauerumfangen IS NOT NULL THEN pr.dauerumfangen
        ELSE pr.dauerumfangde
      END
    ELSE pr.dauerumfangen
  END AS "module_exam_duration_english",

  CASE
    WHEN bmb.addressedLanguages = 'de' THEN 'Deutsch'
    WHEN bmb.addressedLanguages = 'en' THEN 'English'
    WHEN bmb.addressedLanguages =  'de,en' THEN 'Deutsch,English'
    ELSE 'Deutsch, English'
  END AS "module_exam_language",

  pr.bolognamodulportfolioart AS "module_exam_portfolio_type",

  -- courses
  bmbd.name AS "course_name",
  bmbd.lvlehrformat AS "course_format",
  bmbd.lvnummer AS "course_number",
  -- bmbd.lvmakroturnus AS "course_offered_semester_turns",
  -- bmbd.lvsprache AS "course_language",
  -- bmbd.lvsws AS "course_sws",
  -- bmbd.rang AS "course_rang",
  -- bauf.multiplikator AS "course_hour_multiplicator",
  bauf.name AS "course_effort_type",
  bauf.stunden AS "course_hours_per_week",

  -- schedules
  cv.veranstaltungsformat AS "event_format",
  -- cv.calveranstaltungstyp AS "event_type",
  cv.semester AS "event_semester",
  bucg.name AS "event_booking_datetime",
  bucg.ort AS "event_room_location",

  bucg.terminart AS "event_frequency_type",
  -- bucg.startdate AS "event_start_date",
  -- bucg.enddate AS "event_end_date",
  strftime('%H:%M', bucg.startpoint) AS "event_start_hour",
  strftime('%H:%M', bucg.endpoint) AS "event_end_hour",


  'From ' || bucg.startdate || ' to ' || bucg.enddate || ', ' ||
  strftime('%H:%M:%S', bucg.startpoint) || ' to ' || strftime('%H:%M:%S', bucg.endpoint) || ' , ' || bucg.terminart
  AS "event_time_description",

  bucg.event_days_english AS "event_days_english",
  bucg.event_days_german AS "event_days_german",
  bucg.event_start_time_of_day AS "event_start_time_of_day"

FROM studiengangsabbildung AS sa
RIGHT JOIN stupo AS st ON sa.stupo_id = st.id
RIGHT JOIN studiengang AS sg ON sg.id = st.studiengang_id
LEFT JOIN bolognamodulliste AS ml ON ml.studiengangsabbildung_id = sa.id
LEFT JOIN bolognamodullistengruppe AS mlg ON mlg.bolognamodulliste_id = ml.id
LEFT JOIN organisationseinheit AS oe ON sg.organisationseinheit_id = oe.id
LEFT JOIN studiengangsbereich AS sb ON sb.studiengangsabbildung_id = sa.id
LEFT JOIN bolognamodullistenzuordnung AS bmsz ON bmsz.bolognamodullistengruppe_id = mlg.id
LEFT JOIN bolognamodulversion AS bv ON bv.id = bmsz.bolognamodulversion_id
LEFT JOIN bolognamodul AS bm ON bm.id = bv.bolognamodul_id
LEFT JOIN organisationseinheit AS oe2 ON bm.organisationseinheit_id = oe2.id
LEFT JOIN bolognamodulbeschreibung AS bmb ON bv.id = bmb.bolognamodulversion_id
LEFT JOIN bolognamodultitel AS bmt ON bmb.id = bmt.bolognamodulbeschreibung_id
LEFT JOIN bolognamodulpruefung AS pr ON bmb.bolognamodulpruefung_id = pr.id
LEFT JOIN bolognamodulliteratur AS lit ON bmb.id = lit.bolognamodulbeschreibung_id
LEFT JOIN bolognamodulbeschreibung AS bmb2 ON bmb.id = bmb2.id
LEFT JOIN bolognamodulbestandteilgruppe AS bg ON bg.bolognamodulbeschreibung_id = bmb.id
LEFT JOIN bolognamodulbestandteil AS bmbd ON bmbd.bolognamodulbestandteilgruppe_id = bg.id
LEFT JOIN bolognamodulaufwand AS bauf ON bauf.bolognamodulbestandteil_id = bmbd.id
LEFT JOIN lvvorlage AS lv ON bmbd.lvvorlage_id = lv.id
LEFT JOIN kurs AS ks ON lv.kurs_id = ks.id
LEFT JOIN calveranstaltung AS cv ON cv.lvvorlage_id = lv.id
LEFT JOIN buchungsgruppe AS bucg ON cv.id = bucg.calveranstaltung_id

WHERE sg.visible = 'True'
  AND (ml.semester = 'WiSe 2024/25' OR ml.semester = 'SoSe 2025')
  AND (cv.semester = 'WiSe 2024/25' OR cv.semester = 'SoSe 2025')
ORDER BY sg.name


"""

# Connect to the existing database
source_conn = sqlite3.connect(os.getcwd() +'/data/MTS/APIdatabase/mydbfull.db')
source_cursor = source_conn.cursor()

# Execute the select query
source_cursor.execute(select_query)
rows = source_cursor.fetchall()
columns = [description[0] for description in source_cursor.description]

# Connect to the new database (it will be created if it does not exist)
new_conn = sqlite3.connect(os.getcwd() + '/data/MTS/APIdatabase/mydbfinal.db')
new_cursor = new_conn.cursor()

# Use the fetched rows and column names to create a new table in the new database
# Create the table with the appropriate column names
create_table_query = 'CREATE TABLE study_program ({})'.format(
    ', '.join(['{} TEXT'.format(column) for column in columns])
)
new_cursor.execute(create_table_query)

# Insert the rows into the new table
insert_query = 'INSERT INTO study_program ({}) VALUES ({})'.format(
    ', '.join(columns),
    ', '.join(['?'] * len(columns))
)
new_cursor.executemany(insert_query, rows)

# Commit the changes and close the connections
new_conn.commit()
source_conn.close()
new_conn.close()