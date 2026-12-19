from sqlalchemy import text
from sqlalchemy.engine import Engine

EVENT_STATUS = {
    "planned": "Запланировано",
    "held": "Проведено",
    "cancelled": "Отменено",
}
RESULT_STATUS = {
    "pending": "Ожидает результата",
    "completed": "Пройден",
    "failed": "Не пройден",
    "absent": "Отсутствовал",
}


def event_rows(engine: Engine, search: str = "") -> list[dict]:
    statement = text(
        """
        SELECT ev.event_id, ev.event_type_id, ev.department_id,
               ev.instructor_id, et.name AS event_type, ev.topic,
               ev.starts_at, ev.ends_at, ev.status, ev.reason,
               ev.location, ev.protocol_number, ev.notes, es.shift_id,
               CONCAT_WS(' ', e.last_name, e.first_name,
                   e.middle_name) AS instructor
        FROM events ev
        JOIN event_types et ON et.event_type_id = ev.event_type_id
        JOIN employees e ON e.employee_id = ev.instructor_id
        LEFT JOIN event_shifts es ON es.event_id = ev.event_id
        WHERE CONCAT_WS(' ', ev.topic, et.name, e.last_name)
            LIKE CONCAT('%', :search, '%')
        ORDER BY ev.starts_at DESC, ev.event_id DESC
        """
    )
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                statement, {"search": search}
            ).mappings()
        ]


def result_rows(
    engine: Engine, search: str = "", status: str = ""
) -> list[dict]:
    statement = text(
        """
        SELECT er.event_id, er.employee_id, e.personnel_number,
               CONCAT_WS(' ', e.last_name, e.first_name,
                   e.middle_name) AS employee,
               et.name AS event_type, ev.starts_at, er.result,
               er.document_number, er.notes
        FROM event_results er
        JOIN employees e ON e.employee_id = er.employee_id
        JOIN events ev ON ev.event_id = er.event_id
        JOIN event_types et ON et.event_type_id = ev.event_type_id
        WHERE CONCAT_WS(' ', e.personnel_number, e.last_name,
                e.first_name, e.middle_name, et.name)
            LIKE CONCAT('%', :search, '%')
          AND (:status = '' OR er.result = :status)
        ORDER BY ev.starts_at DESC, er.event_id, e.last_name
        """
    )
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                statement, {"search": search, "status": status}
            ).mappings()
        ]


def employee_choices(engine: Engine) -> list[dict]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT employee_id, personnel_number,
                    CONCAT_WS(' ', last_name, first_name,
                        middle_name) AS employee
                FROM employees
                ORDER BY last_name, first_name
                """
            )
        ).mappings()
        return [dict(row) for row in rows]


def event_references(engine: Engine) -> dict[str, list[dict]]:
    statements = {
        "types": """
            SELECT event_type_id, name, is_active
            FROM event_types
            ORDER BY category_id, event_type_id
        """,
        "departments": """
            SELECT department_id, name
            FROM departments
            ORDER BY department_id
        """,
    }
    with engine.connect() as connection:
        references = {
            key: [
                dict(row) for row in connection.execute(text(sql)).mappings()
            ]
            for key, sql in statements.items()
        }
    references["employees"] = employee_choices(engine)
    references["shifts"] = shift_rows(engine)
    return references


def shift_rows(engine: Engine) -> list[dict]:
    statement = text(
        """
        SELECT s.shift_id, s.department_id, s.name, s.starts_at,
               s.ends_at, d.name AS department
        FROM shifts s
        JOIN departments d ON d.department_id = s.department_id
        ORDER BY s.starts_at DESC, s.shift_id DESC
        """
    )
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(statement).mappings()]


def shift_status(engine: Engine, shift_id: int) -> list[dict]:
    with engine.connect() as connection:
        result = connection.execute(
            text("CALL get_shift_briefing_status(:shift_id)"),
            {"shift_id": shift_id},
        )
        return [dict(row) for row in result.mappings()]


def save_event(engine: Engine, data: dict, event_id: int | None) -> int:
    values = {key: value for key, value in data.items() if key != "shift_id"}
    with engine.begin() as connection:
        shift_id = data["shift_id"]
        if shift_id is not None:
            department = connection.execute(
                text("SELECT department_id FROM shifts WHERE shift_id=:id"),
                {"id": shift_id},
            ).scalar_one_or_none()
            if department != values["department_id"]:
                raise ValueError(
                    "Выбранная смена относится к другому участку."
                )
        if event_id is None:
            result = connection.execute(
                text(
                    """
                    INSERT INTO events (
                        event_type_id, department_id, instructor_id, topic,
                        reason, starts_at, ends_at, location, status,
                        protocol_number, notes
                    ) VALUES (
                        :event_type_id, :department_id, :instructor_id, :topic,
                        :reason, :starts_at, :ends_at, :location, :status,
                        :protocol_number, :notes
                    )
                    """
                ),
                values,
            )
            event_id = result.lastrowid
        else:
            updated = connection.execute(
                text(
                    """
                    UPDATE events
                    SET event_type_id=:event_type_id,
                        department_id=:department_id,
                        instructor_id=:instructor_id, topic=:topic,
                        reason=:reason, starts_at=:starts_at,
                        ends_at=:ends_at, location=:location, status=:status,
                        protocol_number=:protocol_number, notes=:notes
                    WHERE event_id=:event_id
                    """
                ),
                {**values, "event_id": event_id},
            )
            if updated.rowcount == 0:
                raise ValueError("Мероприятие больше не существует.")
        if shift_id is None:
            connection.execute(
                text("DELETE FROM event_shifts WHERE event_id=:event_id"),
                {"event_id": event_id},
            )
        else:
            existing = connection.execute(
                text("SELECT shift_id FROM event_shifts WHERE event_id=:id"),
                {"id": event_id},
            ).scalar_one_or_none()
            if existing is None:
                connection.execute(
                    text(
                        """
                        INSERT INTO event_shifts (event_id, shift_id)
                        VALUES (:event_id, :shift_id)
                        """
                    ),
                    {"event_id": event_id, "shift_id": shift_id},
                )
            elif existing != shift_id:
                connection.execute(
                    text(
                        """
                        UPDATE event_shifts SET shift_id=:shift_id
                        WHERE event_id=:event_id
                        """
                    ),
                    {"event_id": event_id, "shift_id": shift_id},
                )
    return event_id


def save_result(engine: Engine, data: dict, *, create: bool) -> None:
    if create:
        statement = text(
            """
            INSERT INTO event_results (
                event_id, employee_id, result, document_number, notes
            ) VALUES (
                :event_id, :employee_id, :result,
                :document_number, :notes
            )
            """
        )
    else:
        statement = text(
            """
            UPDATE event_results
            SET result = :result, document_number = :document_number,
                notes = :notes, recorded_at = CURRENT_TIMESTAMP
            WHERE event_id = :event_id AND employee_id = :employee_id
            """
        )
    with engine.begin() as connection:
        connection.execute(statement, data)


def delete_result(engine: Engine, event_id: int, employee_id: int) -> None:
    statement = text(
        """
        DELETE FROM event_results
        WHERE event_id = :event_id AND employee_id = :employee_id
        """
    )
    with engine.begin() as connection:
        connection.execute(
            statement, {"event_id": event_id, "employee_id": employee_id}
        )
