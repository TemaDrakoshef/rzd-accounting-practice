SET NAMES utf8mb4;
USE rzd_training;

DROP PROCEDURE IF EXISTS get_shift_briefing_status;
DROP TRIGGER IF EXISTS trg_supervisor_before_insert;
DROP TRIGGER IF EXISTS trg_supervisor_before_update;

DELIMITER //

CREATE PROCEDURE get_shift_briefing_status(
    IN p_shift_id INT UNSIGNED
)
READS SQL DATA
BEGIN
    SELECT
        e.personnel_number AS 'Табельный номер',
        CONCAT_WS(' ', e.last_name, e.first_name,
            e.middle_name) AS 'Сотрудник',
        p.name AS 'Должность',
        et.name AS 'Вид мероприятия',
        CASE
            WHEN se.attendance_status = 'absent'
                THEN 'Отсутствовал в смене'
            WHEN se.attendance_status = 'planned'
                THEN 'Явка не подтверждена'
            WHEN r.completed = 1 THEN 'Пройден'
            WHEN r.failed = 1 THEN 'Не пройден'
            WHEN r.absent = 1 THEN 'Отсутствовал на мероприятии'
            WHEN r.pending = 1 THEN 'Ожидает результата'
            ELSE 'Нет результата'
        END AS 'Статус'
    FROM shifts s
    JOIN shift_employees se ON se.shift_id = s.shift_id
    JOIN employees e ON e.employee_id = se.employee_id
    JOIN positions p ON p.position_id = e.position_id
    JOIN position_requirements pr
        ON pr.position_id = e.position_id
        AND pr.frequency_type = 'per_shift'
        AND pr.effective_from <= DATE(s.starts_at)
    JOIN event_types et ON et.event_type_id = pr.event_type_id
    LEFT JOIN (
        SELECT er.employee_id, ev.event_type_id,
            MAX(er.result = 'completed') AS completed,
            MAX(er.result = 'failed') AS failed,
            MAX(er.result = 'absent') AS absent,
            MAX(er.result = 'pending') AS pending
        FROM event_shifts es
        JOIN events ev ON ev.event_id = es.event_id
        JOIN event_results er ON er.event_id = ev.event_id
        WHERE es.shift_id = p_shift_id AND ev.status = 'held'
        GROUP BY er.employee_id, ev.event_type_id
    ) r ON r.employee_id = e.employee_id
        AND r.event_type_id = pr.event_type_id
    WHERE s.shift_id = p_shift_id
    ORDER BY e.last_name, e.first_name, e.employee_id,
        et.name;
END//

CREATE TRIGGER trg_supervisor_before_insert
BEFORE INSERT ON employee_supervisors
FOR EACH ROW
BEGIN
    IF NEW.employee_id = NEW.supervisor_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Сотрудник не может руководить собой';
    END IF;
END//

CREATE TRIGGER trg_supervisor_before_update
BEFORE UPDATE ON employee_supervisors
FOR EACH ROW
BEGIN
    IF NEW.employee_id = NEW.supervisor_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Сотрудник не может руководить собой';
    END IF;
END//

DELIMITER ;
