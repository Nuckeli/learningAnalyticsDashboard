-- 1) Create index ix_module_pres_date
ALTER TABLE `analyse_anonymised`.`student_vle`
ADD INDEX `ix_module_pres_date` 
(`code_module` ASC, `code_presentation` ASC, `date` ASC) VISIBLE;

-- 2) Create index ix_student_module_pres_date
ALTER TABLE `analyse_anonymised`.`student_vle`
ADD INDEX `ix_student_module_pres_date`
(`id_student` ASC, `code_module` ASC, `code_presentation` ASC, `date` ASC) VISIBLE;

-- 3) Create the weekly_clicks table if missing
CREATE TABLE IF NOT EXISTS `analyse_anonymised`.`weekly_clicks` (
  `code_module` VARCHAR(45) NOT NULL,
  `code_presentation` VARCHAR(45) NOT NULL,
  `week` INT NOT NULL,
  `average_clicks` FLOAT NOT NULL,
  PRIMARY KEY (`code_module`,`code_presentation`,`week`)
);

-- 4) Populate weekly_clicks initially
INSERT INTO `analyse_anonymised`.`weekly_clicks` 
  (code_module, code_presentation, week, average_clicks)
SELECT
  code_module,
  code_presentation,
  week,
  AVG(weekly_clicks) AS average_clicks
FROM (
  SELECT
    code_module,
    code_presentation,
    id_student,
    FLOOR(date/7) AS week,
    SUM(sum_click) AS weekly_clicks
  FROM analyse_anonymised.student_vle
  WHERE date >= 0
  GROUP BY code_module, code_presentation, id_student, FLOOR(date/7)
) AS student_weekly
GROUP BY code_module, code_presentation, week;


-- 5) Enable the event scheduler so the event can run
SET GLOBAL event_scheduler = ON;

-- 6) Create the event that updates weekly_clicks daily
CREATE EVENT IF NOT EXISTS `analyse_anonymised`.`update_weekly_clicks`
ON SCHEDULE EVERY 1 DAY
STARTS '2025-01-01 02:30:00'
DO
    INSERT INTO `analyse_anonymised`.`weekly_clicks`
    (code_module, code_presentation, week, average_clicks)
    SELECT
        code_module,
        code_presentation,
        week,
        AVG(weekly_clicks) AS average_clicks
    FROM (
        SELECT
            code_module,
            code_presentation,
            id_student,
            FLOOR(date/7) AS week,
            SUM(sum_click) AS weekly_clicks
        FROM analyse_anonymised.student_vle
        WHERE date >= 0
        GROUP BY code_module, code_presentation, id_student, FLOOR(date/7)
    ) AS student_weekly
    GROUP BY code_module, code_presentation, week
    ON DUPLICATE KEY UPDATE average_clicks = VALUES(average_clicks);