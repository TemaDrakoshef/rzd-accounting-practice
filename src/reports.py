from dataclasses import dataclass
from datetime import date, datetime, time

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .queries import EVENT_STATUS


@dataclass(frozen=True)
class ReportFilter:
    start: date
    end: date
    department_id: int | None
    department_name: str

    def __post_init__(self):
        if self.end < self.start:
            raise ValueError("Конец периода не может быть раньше начала.")

    @property
    def period(self) -> str:
        return f"{self.start:%d.%m.%Y} – {self.end:%d.%m.%Y}"

    @property
    def parameters(self) -> dict:
        return {
            "start_at": datetime.combine(self.start, time.min),
            "end_at": datetime.combine(self.end, time.max),
            "department_id": self.department_id,
        }


@dataclass(frozen=True)
class ReportColumn:
    title: str
    width: int
    numeric: bool = False


@dataclass(frozen=True)
class ReportData:
    title: str
    filters: ReportFilter
    columns: tuple[ReportColumn, ...]
    rows: tuple[tuple, ...]
    summary: str


REPORT_NAMES = (
    "Реестр мероприятий",
    "Сводка по категориям",
    "Результаты по сотрудникам",
)


def report_options(engine: Engine) -> tuple[date, date, dict]:
    with engine.connect() as connection:
        start, end = connection.execute(
            text(
                "SELECT DATE(MIN(starts_at)), DATE(MAX(starts_at)) FROM events"
            )
        ).one()
        departments = connection.execute(
            text(
                """
                SELECT department_id, name
                FROM departments ORDER BY department_id
                """
            )
        ).mappings()
        choices = {"Все подразделения": None}
        choices.update(
            {
                f"{item['department_id']} · {item['name']}": item[
                    "department_id"
                ]
                for item in departments
            }
        )
    return start or date.today(), end or date.today(), choices


def event_register(engine: Engine, filters: ReportFilter) -> ReportData:
    statement = text(
        """
        SELECT ev.event_id, ev.starts_at, et.name AS event_type,
               ev.topic, d.name AS department, ev.status,
               COUNT(er.employee_id) AS result_count
        FROM events ev
        JOIN event_types et ON et.event_type_id = ev.event_type_id
        JOIN departments d ON d.department_id = ev.department_id
        LEFT JOIN event_results er ON er.event_id = ev.event_id
        WHERE ev.starts_at BETWEEN :start_at AND :end_at
          AND (:department_id IS NULL OR ev.department_id = :department_id)
        GROUP BY ev.event_id, ev.starts_at, et.name,
                 ev.topic, d.name, ev.status
        ORDER BY ev.starts_at, ev.event_id
        """
    )
    with engine.connect() as connection:
        data = (
            connection.execute(statement, filters.parameters).mappings().all()
        )
    rows = tuple(
        (
            row["event_id"],
            row["starts_at"].strftime("%d.%m.%Y %H:%M"),
            row["event_type"],
            row["topic"],
            row["department"],
            EVENT_STATUS[row["status"]],
            row["result_count"],
        )
        for row in data
    )
    columns = (
        ReportColumn("№", 45, True),
        ReportColumn("Дата начала", 125),
        ReportColumn("Вид мероприятия", 180),
        ReportColumn("Тема", 320),
        ReportColumn("Подразделение", 145),
        ReportColumn("Статус", 115),
        ReportColumn("Результатов", 120, True),
    )
    completed = sum(row["status"] == "held" for row in data)
    summary = (
        f"Мероприятий: {len(rows)} · Проведено: {completed} · "
        f"Записей о результатах: {sum(row[6] for row in rows)}"
    )
    return ReportData(REPORT_NAMES[0], filters, columns, rows, summary)


def category_summary(engine: Engine, filters: ReportFilter) -> ReportData:
    statement = text(
        """
        SELECT ec.name,
               COUNT(ev.event_id) AS total,
               COALESCE(SUM(ev.status = 'held'), 0) AS held,
               COALESCE(SUM(ev.status = 'planned'), 0) AS planned,
               COALESCE(SUM(ev.status = 'cancelled'), 0) AS cancelled
        FROM event_categories ec
        LEFT JOIN event_types et ON et.category_id = ec.category_id
        LEFT JOIN events ev ON ev.event_type_id = et.event_type_id
          AND ev.starts_at BETWEEN :start_at AND :end_at
          AND (:department_id IS NULL OR ev.department_id = :department_id)
        GROUP BY ec.category_id, ec.name
        ORDER BY ec.category_id
        """
    )
    with engine.connect() as connection:
        data = (
            connection.execute(statement, filters.parameters).mappings().all()
        )
    rows = tuple(
        (
            row["name"],
            int(row["total"]),
            int(row["held"]),
            int(row["planned"]),
            int(row["cancelled"]),
        )
        for row in data
    )
    totals = [sum(row[index] for row in rows) for index in range(1, 5)]
    columns = (
        ReportColumn("Категория", 215),
        ReportColumn("Всего", 105, True),
        ReportColumn("Проведено", 130, True),
        ReportColumn("Запланировано", 160, True),
        ReportColumn("Отменено", 125, True),
    )
    summary = (
        f"Всего: {totals[0]} · Проведено: {totals[1]} · "
        f"Запланировано: {totals[2]} · Отменено: {totals[3]}"
    )
    return ReportData(
        REPORT_NAMES[1],
        filters,
        columns,
        rows + (("Итого", *totals),),
        summary,
    )


def employee_summary(engine: Engine, filters: ReportFilter) -> ReportData:
    statement = text(
        """
        SELECT e.personnel_number,
               CONCAT_WS(' ', e.last_name, e.first_name,
                   e.middle_name) AS employee,
               COUNT(*) AS total,
               SUM(er.result = 'completed') AS completed,
               SUM(er.result = 'failed') AS failed,
               SUM(er.result = 'absent') AS absent,
               SUM(er.result = 'pending') AS pending
        FROM event_results er
        JOIN employees e ON e.employee_id = er.employee_id
        JOIN events ev ON ev.event_id = er.event_id
        WHERE ev.starts_at BETWEEN :start_at AND :end_at
          AND (:department_id IS NULL OR ev.department_id = :department_id)
          AND ev.status <> 'cancelled'
        GROUP BY e.employee_id, e.personnel_number, e.last_name,
                 e.first_name, e.middle_name
        ORDER BY e.last_name, e.first_name, e.employee_id
        """
    )
    with engine.connect() as connection:
        data = (
            connection.execute(statement, filters.parameters).mappings().all()
        )
    rows = tuple(
        (
            row["personnel_number"],
            row["employee"],
            int(row["total"]),
            int(row["completed"]),
            int(row["failed"]),
            int(row["absent"]),
            int(row["pending"]),
        )
        for row in data
    )
    totals = [sum(row[index] for row in rows) for index in range(2, 7)]
    columns = (
        ReportColumn("Таб. №", 75),
        ReportColumn("Сотрудник", 235),
        ReportColumn("Всего", 65, True),
        ReportColumn("Пройдено", 95, True),
        ReportColumn("Не пройдено", 105, True),
        ReportColumn("Отсутствовал", 110, True),
        ReportColumn("Ожидает", 90, True),
    )
    summary = (
        f"Сотрудников: {len(rows)} · Результатов: {totals[0]} · "
        f"Пройдено: {totals[1]} · Не пройдено: {totals[2]} · "
        f"Отсутствие: {totals[3]} · Ожидает: {totals[4]}"
    )
    return ReportData(
        REPORT_NAMES[2],
        filters,
        columns,
        rows + (("", "Итого", *totals),),
        summary,
    )


def build_report(
    engine: Engine, name: str, filters: ReportFilter
) -> ReportData:
    builders = {
        REPORT_NAMES[0]: event_register,
        REPORT_NAMES[1]: category_summary,
        REPORT_NAMES[2]: employee_summary,
    }
    return builders[name](engine, filters)
