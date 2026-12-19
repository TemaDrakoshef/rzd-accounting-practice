from datetime import datetime

import customtkinter as ctk
from sqlalchemy.exc import SQLAlchemyError

from .clipboard import enable_clipboard
from .database import Session
from .queries import EVENT_STATUS, event_references, save_event
from .theme import FILTER_COLOR, RED, RED_HOVER, TEXT

NO_SHIFT = "Без привязки к смене"


def format_datetime(value):
    if value is None:
        return ""
    pattern = "%d.%m.%Y %H:%M:%S" if value.second else "%d.%m.%Y %H:%M"
    return value.strftime(pattern)


def parse_datetime(value):
    value = value.strip()
    if not value:
        return None
    for pattern in ("%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S"):
        try:
            return datetime.strptime(value, pattern)
        except ValueError:
            continue
    raise ValueError("Введите дату и время в формате ДД.ММ.ГГГГ ЧЧ:ММ.")


class EventDialog(ctk.CTkToplevel):
    def __init__(self, parent, session: Session, on_saved, row=None):
        references = event_references(session.engine)
        super().__init__(parent)
        self.session = session
        self.on_saved = on_saved
        self.row = row
        self.references = references
        self.title("Мероприятие")
        self.geometry("780x690")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.types = {
            f"{item['event_type_id']} · {item['name']}": item["event_type_id"]
            for item in references["types"]
            if item["is_active"]
            or (row and item["event_type_id"] == row["event_type_id"])
        }
        self.departments = {
            f"{item['department_id']} · {item['name']}": item["department_id"]
            for item in references["departments"]
        }
        self.instructors = {
            f"{item['personnel_number']} · {item['employee']}": item[
                "employee_id"
            ]
            for item in references["employees"]
        }

        form = ctk.CTkFrame(self, fg_color="white")
        form.pack(fill="both", expand=True, padx=20, pady=20)
        form.grid_columnconfigure((0, 1), weight=1, uniform="fields")
        heading = (
            "Новое мероприятие" if row is None else "Изменить мероприятие"
        )
        ctk.CTkLabel(
            form, text=heading, font=("Segoe UI", 24, "bold"), text_color=TEXT
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=20, pady=14)

        self.event_type = self.combo(form, "Вид мероприятия", 1, 0, self.types)
        self.department = self.combo(
            form,
            "Подразделение",
            1,
            1,
            self.departments,
            command=self.refresh_shifts,
        )
        self.instructor = self.combo(
            form, "Проводит мероприятие", 2, 0, self.instructors
        )
        self.shift = self.combo(form, "Рабочая смена", 2, 1, [NO_SHIFT])

        self.topic = self.entry(form, "Тема", 3, 0, span=2)
        self.starts_at = self.entry(form, "Начало (ДД.ММ.ГГГГ ЧЧ:ММ)", 4, 0)
        self.ends_at = self.entry(form, "Окончание (при наличии)", 4, 1)
        self.status = self.combo(form, "Статус", 5, 0, EVENT_STATUS.values())
        self.protocol = self.entry(form, "Номер протокола", 5, 1)
        self.location = self.entry(form, "Место проведения", 6, 0)
        self.reason = self.entry(form, "Основание", 6, 1)
        notes_panel = self.field_panel(form, "Примечание", 7, 0, span=2)
        self.notes = ctk.CTkTextbox(notes_panel, height=65, corner_radius=6)
        self.notes.pack(fill="x")
        enable_clipboard(self.notes)

        self.feedback = ctk.CTkLabel(form, text="", text_color=RED)
        self.feedback.grid(row=8, column=0, columnspan=2, sticky="w", padx=20)
        self.save_button = ctk.CTkButton(
            form,
            text="Сохранить",
            command=self.save,
            fg_color=RED,
            hover_color=RED_HOVER,
        )
        self.save_button.grid(
            row=9, column=1, sticky="e", padx=20, pady=(5, 16)
        )
        if row is None:
            self.refresh_shifts()
        else:
            self.fill(row)

    @staticmethod
    def field_panel(parent, label, row, column, span=1):
        panel = ctk.CTkFrame(parent, fg_color="transparent")
        panel.grid(
            row=row,
            column=column,
            columnspan=span,
            sticky="ew",
            padx=20,
            pady=(0, 5),
        )
        ctk.CTkLabel(panel, text=label).pack(anchor="w")
        return panel

    def entry(self, parent, label, row, column, span=1):
        panel = self.field_panel(parent, label, row, column, span)
        entry = ctk.CTkEntry(panel, height=32)
        entry.pack(fill="x")
        enable_clipboard(entry)
        return entry

    def combo(self, parent, label, row, column, values, command=None):
        panel = self.field_panel(parent, label, row, column)
        choices = list(values)
        menu = ctk.CTkComboBox(
            panel,
            values=choices,
            state="readonly",
            command=command,
            button_color="#dce1e6",
            button_hover_color="#c7cfd7",
            border_color=FILTER_COLOR,
        )
        menu.pack(fill="x")
        if choices:
            menu.set(choices[0])
        return menu

    def refresh_shifts(self, _selection=None):
        department_id = self.departments.get(self.department.get())
        self.shifts = {NO_SHIFT: None}
        for item in self.references["shifts"]:
            if item["department_id"] == department_id:
                date = format_datetime(item["starts_at"])
                label = f"{item['shift_id']} · {date} · {item['name']}"
                self.shifts[label] = item["shift_id"]
        self.shift.configure(values=list(self.shifts))
        if self.shift.get() not in self.shifts:
            self.shift.set(NO_SHIFT)

    @staticmethod
    def select_value(widget, mapping, value):
        for label, item_id in mapping.items():
            if item_id == value:
                widget.set(label)
                return

    def fill(self, row):
        self.select_value(self.event_type, self.types, row["event_type_id"])
        self.select_value(
            self.department, self.departments, row["department_id"]
        )
        self.select_value(
            self.instructor, self.instructors, row["instructor_id"]
        )
        self.refresh_shifts()
        self.select_value(self.shift, self.shifts, row["shift_id"])
        self.status.set(EVENT_STATUS[row["status"]])
        self.topic.insert(0, row["topic"])
        self.starts_at.insert(0, format_datetime(row["starts_at"]))
        self.ends_at.insert(0, format_datetime(row["ends_at"]))
        self.location.insert(0, row["location"] or "")
        self.protocol.insert(0, row["protocol_number"] or "")
        self.reason.insert(0, row["reason"] or "")
        self.notes.insert("1.0", row["notes"] or "")

    def validated_data(self):
        event_type_id = self.types.get(self.event_type.get())
        department_id = self.departments.get(self.department.get())
        instructor_id = self.instructors.get(self.instructor.get())
        if None in (event_type_id, department_id, instructor_id):
            raise ValueError("Выберите вид, подразделение и проводящего.")

        topic = self.topic.get().strip()
        starts_at = parse_datetime(self.starts_at.get())
        ends_at = parse_datetime(self.ends_at.get())
        if not topic or starts_at is None:
            raise ValueError("Заполните тему и время начала.")
        if ends_at is not None and ends_at < starts_at:
            raise ValueError("Время окончания не может быть раньше начала.")
        location = self.location.get().strip()
        protocol = self.protocol.get().strip()
        if len(topic) > 255 or len(location) > 150 or len(protocol) > 50:
            raise ValueError(
                "Превышена допустимая длина темы, места или номера."
            )
        status = next(
            key
            for key, title in EVENT_STATUS.items()
            if title == self.status.get()
        )
        return {
            "event_type_id": event_type_id,
            "department_id": department_id,
            "instructor_id": instructor_id,
            "shift_id": self.shifts.get(self.shift.get()),
            "topic": topic,
            "status": status,
            "starts_at": starts_at,
            "ends_at": ends_at,
            "location": location or None,
            "protocol_number": protocol or None,
            "reason": self.reason.get().strip() or None,
            "notes": self.notes.get("1.0", "end-1c").strip() or None,
        }

    def save(self):
        try:
            data = self.validated_data()
            event_id = None if self.row is None else self.row["event_id"]
            save_event(self.session.engine, data, event_id)
        except ValueError as error:
            self.feedback.configure(text=str(error))
            return
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось сохранить мероприятие.")
            return
        self.destroy()
        self.on_saved()
