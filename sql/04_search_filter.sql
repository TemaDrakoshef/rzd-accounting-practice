SET NAMES utf8mb4;
USE rzd_training;

-- 1. Поиск сотрудников с неуспешным результатом.
SELECT e.personnel_number AS 'Табельный номер',
    CONCAT_WS(' ', e.last_name, e.first_name,
        e.middle_name) AS 'Сотрудник',
    et.name AS 'Вид мероприятия',
    ev.starts_at AS 'Дата начала',
    er.result AS 'Результат'
FROM event_results er
JOIN employees e ON e.employee_id = er.employee_id
JOIN events ev ON ev.event_id = er.event_id
JOIN event_types et ON et.event_type_id = ev.event_type_id
WHERE er.result = 'failed' AND ev.status = 'held'
ORDER BY ev.starts_at, e.personnel_number;

-- 2. Уточнение примечания к индивидуальному результату.
START TRANSACTION;

SELECT event_id, employee_id, result, notes
FROM event_results
WHERE event_id = 3 AND employee_id = 11;

UPDATE event_results
SET notes = 'Назначить повторный инструктаж'
WHERE event_id = 3 AND employee_id = 11
    AND result = 'failed';

SELECT event_id, employee_id, result, notes
FROM event_results
WHERE event_id = 3 AND employee_id = 11;

ROLLBACK;

-- 3. Сортировка мероприятий по времени начала.
SELECT ev.event_id AS 'Код',
    et.name AS 'Вид мероприятия',
    ev.starts_at AS 'Дата начала',
    ev.status AS 'Статус'
FROM events ev
JOIN event_types et ON et.event_type_id = ev.event_type_id
ORDER BY ev.starts_at DESC, ev.event_id DESC;

-- 4. Группировка мероприятий по категориям.
SELECT ec.name AS 'Категория',
    COUNT(*) AS 'Всего',
    SUM(ev.status = 'held') AS 'Проведено',
    SUM(ev.status = 'planned') AS 'Запланировано',
    SUM(ev.status = 'cancelled') AS 'Отменено'
FROM events ev
JOIN event_types et ON et.event_type_id = ev.event_type_id
JOIN event_categories ec ON ec.category_id = et.category_id
GROUP BY ec.category_id, ec.name
ORDER BY ec.category_id;

-- 5. Соединение мероприятий со справочником видов.
SELECT et.name AS 'Вид мероприятия',
    ev.event_id AS 'Код',
    ev.starts_at AS 'Дата начала',
    ev.status AS 'Статус'
FROM events ev
RIGHT JOIN event_types et
    ON ev.event_type_id = et.event_type_id
ORDER BY et.event_type_id, ev.starts_at, ev.event_id;
