from tkinter import ttk

import customtkinter as ctk
from sqlalchemy.exc import SQLAlchemyError

from .database import Session
from .queries import shift_rows, shift_status
from .theme import FILTER_COLOR, FILTER_HOVER, MUTED, RED, RED_HOVER


class ShiftControl(ctk.CTkFrame):
    def __init__(self, parent, session: Session):
        super().__init__(parent, fg_color="transparent")
        self.session = session
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        controls.grid_columnconfigure(1, weight=1)

        self.shifts = {}
        self.load_shifts()
        ctk.CTkLabel(controls, text="Рабочая смена").grid(
            row=0, column=0, padx=(0, 8)
        )
        self.shift = ctk.CTkOptionMenu(
            controls,
            values=list(self.shifts) or ["Нет смен"],
            fg_color=FILTER_COLOR,
            button_color=FILTER_COLOR,
            button_hover_color=FILTER_HOVER,
            dynamic_resizing=False,
        )
        self.shift.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.check_button = ctk.CTkButton(
            controls,
            text="Проверить",
            command=self.refresh,
            width=110,
            height=36,
            fg_color=RED,
            hover_color=RED_HOVER,
        )
        self.check_button.grid(row=0, column=2)

        container = ctk.CTkFrame(self, fg_color="white")
        container.grid(row=1, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(0, weight=1)
        columns = (
            ("Табельный номер", "Таб. №", 80),
            ("Сотрудник", "Сотрудник", 205),
            ("Должность", "Должность", 120),
            ("Вид мероприятия", "Вид мероприятия", 180),
            ("Статус", "Статус", 160),
        )
        self.table = ttk.Treeview(
            container,
            columns=[key for key, _, _ in columns],
            show="headings",
            style="Practice.Treeview",
            selectmode="browse",
        )
        for key, title, width in columns:
            self.table.heading(key, text=title)
            self.table.column(key, width=width, minwidth=40)
        bar = ttk.Scrollbar(
            container, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=bar.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        self.table.tag_configure("even", background="#f5f7fa")
        self.table.tag_configure("attention", foreground="#a51c23")
        self.feedback = ctk.CTkLabel(self, text="", text_color=MUTED)
        self.feedback.grid(row=2, column=0, sticky="w", pady=12)
        if self.shifts:
            self.shift.set(next(iter(self.shifts)))
            self.refresh()
        else:
            self.feedback.configure(text="Нет доступных смен.")

    def load_shifts(self):
        for row in shift_rows(self.session.engine):
            date = row["starts_at"].strftime("%d.%m.%Y %H:%M")
            label = (
                f"№ {row['shift_id']} · {date} · {row['name']} · "
                f"{row['department']}"
            )
            self.shifts[label] = row["shift_id"]

    def refresh(self):
        selected = self.shifts.get(self.shift.get())
        self.table.delete(*self.table.get_children())
        if selected is None:
            self.feedback.configure(text="Выберите рабочую смену.")
            return
        try:
            rows = shift_status(self.session.engine, selected)
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось выполнить проверку.")
            return
        for index, row in enumerate(rows):
            tags = ["even"] if index % 2 == 0 else []
            if row["Статус"] in ("Не пройден", "Нет результата"):
                tags.append("attention")
            self.table.insert(
                "",
                "end",
                tags=tags,
                values=[row[key] for key in self.table["columns"]],
            )
        passed = sum(row["Статус"] == "Пройден" for row in rows)
        attention = sum(
            row["Статус"] in ("Не пройден", "Нет результата") for row in rows
        )
        self.feedback.configure(
            text=f"Записей: {len(rows)} · Пройдено: {passed} · "
            f"Не пройдено или нет результата: {attention}"
        )
