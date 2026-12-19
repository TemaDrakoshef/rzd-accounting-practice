import customtkinter as ctk
from sqlalchemy.exc import SQLAlchemyError

from .clipboard import enable_clipboard
from .database import Session
from .queries import (
    RESULT_STATUS,
    employee_choices,
    event_rows,
    save_result,
)
from .theme import RED, RED_HOVER


class ResultDialog(ctk.CTkToplevel):
    def __init__(self, parent, session: Session, on_saved, row=None):
        super().__init__(parent)
        self.session = session
        self.on_saved = on_saved
        self.row = row
        self.title("Результат мероприятия")
        self.geometry("620x580" if row is None else "620x520")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        panel = ctk.CTkFrame(self, fg_color="white")
        panel.pack(fill="both", expand=True, padx=20, pady=20)
        heading = "Добавить результат" if row is None else "Изменить результат"
        ctk.CTkLabel(panel, text=heading, font=("Segoe UI", 22, "bold")).pack(
            anchor="w", padx=20, pady=(18, 12)
        )

        if row is None:
            events = event_rows(session.engine)
            employees = employee_choices(session.engine)
            self.events = {
                f"{item['event_id']} · {item['topic']}": item["event_id"]
                for item in events
            }
            self.employees = {
                f"{item['personnel_number']} · {item['employee']}": item[
                    "employee_id"
                ]
                for item in employees
            }
            self.event = self.option(panel, "Мероприятие", list(self.events))
            self.employee = self.option(
                panel, "Сотрудник", list(self.employees)
            )
        else:
            self.label(panel, f"Сотрудник: {row['employee']}")
            self.label(
                panel, f"Мероприятие № {row['event_id']} · {row['event_type']}"
            )

        self.status = self.option(
            panel, "Результат", list(RESULT_STATUS.values())
        )
        self.label(panel, "Номер документа")
        self.document = ctk.CTkEntry(panel, height=32)
        self.document.pack(fill="x", padx=20, pady=(0, 5))
        enable_clipboard(self.document)
        self.label(panel, "Примечание")
        self.notes = ctk.CTkTextbox(panel, height=65, corner_radius=6)
        self.notes.pack(fill="x", padx=20)
        enable_clipboard(self.notes)
        self.feedback = ctk.CTkLabel(panel, text="", text_color="#b42318")
        self.feedback.pack(anchor="w", padx=20, pady=(8, 0))
        self.save_button = ctk.CTkButton(
            panel,
            text="Сохранить",
            command=self.save,
            fg_color=RED,
            hover_color=RED_HOVER,
        )
        self.save_button.pack(anchor="e", padx=20, pady=(3, 12))
        if row is not None:
            self.status.set(RESULT_STATUS[row["result"]])
            self.document.insert(0, row["document_number"] or "")
            self.notes.insert("1.0", row["notes"] or "")

    @staticmethod
    def label(parent, text):
        ctk.CTkLabel(parent, text=text).pack(anchor="w", padx=20, pady=(4, 1))

    def option(self, parent, label, values):
        self.label(parent, label)
        menu = ctk.CTkComboBox(
            parent,
            values=values,
            state="readonly",
            button_color="#dce1e6",
            button_hover_color="#c7cfd7",
        )
        menu.pack(fill="x", padx=20, pady=(0, 5))
        if values:
            menu.set(values[0])
        return menu

    def save(self):
        if self.row is None:
            event_id = self.events.get(self.event.get())
            employee_id = self.employees.get(self.employee.get())
            if event_id is None or employee_id is None:
                self.feedback.configure(
                    text="Выберите мероприятие и сотрудника."
                )
                return
        else:
            event_id = self.row["event_id"]
            employee_id = self.row["employee_id"]

        status = next(
            key
            for key, title in RESULT_STATUS.items()
            if title == self.status.get()
        )
        document = self.document.get().strip()
        if len(document) > 50:
            self.feedback.configure(
                text="Номер документа: не более 50 символов."
            )
            return
        data = {
            "event_id": event_id,
            "employee_id": employee_id,
            "result": status,
            "document_number": document or None,
            "notes": self.notes.get("1.0", "end-1c").strip() or None,
        }
        try:
            save_result(self.session.engine, data, create=self.row is None)
        except SQLAlchemyError as error:
            code = getattr(getattr(error, "orig", None), "args", (None,))[0]
            message = {
                1062: "Результат этого сотрудника уже зарегистрирован.",
                1142: "Недостаточно прав для этой операции.",
                1143: "Недостаточно прав для изменения поля.",
            }.get(code, "Не удалось сохранить результат.")
            self.feedback.configure(text=message)
            return
        self.destroy()
        self.on_saved()
