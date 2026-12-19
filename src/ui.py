import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk
from sqlalchemy.exc import SQLAlchemyError

from .clipboard import enable_clipboard
from .database import Session, login
from .event_dialog import EventDialog
from .queries import (
    EVENT_STATUS,
    RESULT_STATUS,
    delete_result,
    event_rows,
    result_rows,
)
from .report_view import ReportView
from .result_dialog import ResultDialog
from .shift_control import ShiftControl
from .theme import (
    BACKGROUND,
    FILTER_COLOR,
    FILTER_HOVER,
    MUTED,
    RED,
    RED_HOVER,
    TEXT,
)


class Application(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Учет инструктажей и аттестаций")
        self.configure(fg_color=BACKGROUND)
        self.session: Session | None = None
        self.protocol("WM_DELETE_WINDOW", self.exit)
        self.show_login()

    def clear(self):
        for child in self.winfo_children():
            child.destroy()

    def show_login(self):
        self.clear()
        self.minsize(520, 545)
        self.geometry("540x565")
        self.login_view = LoginView(self, self.open_session)
        self.login_view.pack(fill="both", expand=True)

    def open_session(self, session: Session):
        self.session = session
        self.clear()
        self.minsize(1000, 620)
        self.geometry("1080x680")
        self.dashboard = Dashboard(self, session, self.logout)
        self.dashboard.pack(fill="both", expand=True)

    def logout(self):
        if self.session is not None:
            self.session.close()
            self.session = None
        self.show_login()

    def exit(self):
        if self.session is not None:
            self.session.close()
        self.destroy()


class LoginView(ctk.CTkFrame):
    def __init__(self, parent, on_login):
        super().__init__(parent, fg_color=BACKGROUND)
        self.on_login = on_login
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        card = ctk.CTkFrame(
            self,
            width=420,
            corner_radius=16,
            fg_color="white",
            border_width=1,
            border_color="#dce0e5",
        )
        card.grid(row=0, column=0, padx=50, pady=50)
        ctk.CTkLabel(
            card,
            text="РЖД Учет",
            text_color=RED,
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w", padx=40, pady=(34, 10))
        ctk.CTkLabel(
            card,
            text="Вход в систему",
            font=("Segoe UI", 28, "bold"),
            text_color=TEXT,
        ).pack(anchor="w", padx=40)
        ctk.CTkLabel(
            card,
            text="Учет инструктажей и аттестаций",
            font=("Segoe UI", 14),
            text_color=MUTED,
        ).pack(anchor="w", padx=40, pady=(4, 24))
        self.username = self.field(card, "Имя пользователя")
        self.password = self.field(card, "Пароль", show="•")
        self.feedback = ctk.CTkLabel(
            card, text="", text_color=RED, wraplength=320, justify="left"
        )
        self.feedback.pack(anchor="w", padx=40, pady=(4, 0))
        self.login_button = ctk.CTkButton(
            card,
            text="Войти",
            width=340,
            height=42,
            fg_color=RED,
            hover_color=RED_HOVER,
            font=("Segoe UI", 14, "bold"),
            command=self.authenticate,
        )
        self.login_button.pack(padx=40, pady=(8, 34))
        self.password.bind("<Return>", lambda _: self.authenticate())
        self.username.focus_set()

    @staticmethod
    def field(parent, label, **options):
        ctk.CTkLabel(
            parent, text=label, font=("Segoe UI", 13, "bold"), text_color=TEXT
        ).pack(anchor="w", padx=40, pady=(0, 4))
        entry = ctk.CTkEntry(
            parent,
            width=340,
            height=40,
            font=("Segoe UI", 14),
            border_color="#cbd2d9",
            **options,
        )
        entry.pack(padx=40, pady=(0, 14))
        enable_clipboard(entry)
        return entry

    def authenticate(self):
        username = self.username.get().strip()
        password = self.password.get()
        if not username or not password:
            self.feedback.configure(text="Введите имя пользователя и пароль.")
            return
        try:
            session = login(username, password)
        except ValueError as error:
            self.feedback.configure(text=str(error))
            return
        except SQLAlchemyError as error:
            code = getattr(getattr(error, "orig", None), "args", (None,))[0]
            if code in (1044, 1045):
                message = "Неверное имя пользователя или пароль."
            else:
                message = "Не удалось подключиться к базе данных."
            self.feedback.configure(text=message)
            return
        self.password.delete(0, "end")
        self.on_login(session)


class Dashboard(ctk.CTkFrame):
    def __init__(self, parent, session: Session, on_logout):
        super().__init__(parent, fg_color=BACKGROUND)
        self.session = session
        self.view = "results"
        self.rows = {}
        self.search = tk.StringVar()
        self.status = tk.StringVar(value="Все результаты")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.sidebar(on_logout)
        self.main = ctk.CTkFrame(self, fg_color=BACKGROUND)
        self.main.grid(row=0, column=1, sticky="nsew", padx=24, pady=24)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(2, weight=1)
        self.build_table_style()
        self.render()

    def sidebar(self, on_logout):
        frame = ctk.CTkFrame(
            self, width=226, corner_radius=0, fg_color="#202832"
        )
        frame.grid(row=0, column=0, sticky="ns")
        frame.pack_propagate(False)
        ctk.CTkLabel(
            frame,
            text="РЖД Учет",
            justify="left",
            text_color="white",
            font=("Segoe UI", 20, "bold"),
        ).pack(anchor="w", padx=20, pady=(28, 22))
        self.navigation = {}
        for key, title in (
            ("events", "Журнал мероприятий"),
            ("results", "Результаты"),
            ("control", "Контроль инструктажей"),
            ("reports", "Отчеты"),
        ):
            button = ctk.CTkButton(
                frame,
                text=title,
                anchor="w",
                height=42,
                fg_color="transparent",
                hover_color=RED_HOVER,
                command=lambda selected=key: self.switch_view(selected),
            )
            button.pack(fill="x", padx=12, pady=3)
            self.navigation[key] = button
        ctk.CTkButton(
            frame,
            text="Выйти",
            fg_color="transparent",
            border_width=1,
            border_color="#728091",
            text_color="white",
            hover_color=RED_HOVER,
            command=on_logout,
        ).pack(side="bottom", padx=20, pady=(8, 24), fill="x")
        ctk.CTkLabel(
            frame,
            text=self.session.role.title,
            text_color="white",
            font=("Segoe UI", 15, "bold"),
            wraplength=185,
        ).pack(side="bottom", anchor="w", padx=20)

    def build_table_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Practice.Treeview",
            background="white",
            fieldbackground="white",
            foreground=TEXT,
            rowheight=32,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Practice.Treeview.Heading",
            background="#e8ecf1",
            foreground=TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Practice.Treeview",
            background=[("selected", "#dce9f8")],
            foreground=[("selected", TEXT)],
        )

    def switch_view(self, view):
        self.view = view
        self.search.set("")
        self.status.set("Все результаты")
        self.render()

    def render(self):
        for child in self.main.winfo_children():
            child.destroy()
        for key, button in self.navigation.items():
            button.configure(
                fg_color=RED if key == self.view else "transparent"
            )
        titles = {
            "results": "Результаты мероприятий",
            "events": "Журнал мероприятий",
            "control": "Контроль инструктажей по сменам",
            "reports": "Отчеты",
        }
        ctk.CTkLabel(
            self.main,
            text=titles[self.view],
            font=("Segoe UI", 28, "bold"),
            text_color=TEXT,
        ).grid(row=0, column=0, sticky="w", pady=(0, 15))

        if self.view == "control":
            try:
                self.shift_control = ShiftControl(self.main, self.session)
                self.shift_control.grid(
                    row=1, column=0, rowspan=3, sticky="nsew"
                )
            except SQLAlchemyError:
                ctk.CTkLabel(
                    self.main,
                    text="Не удалось загрузить список смен.",
                    text_color=RED,
                ).grid(row=1, column=0, sticky="w")
            return

        if self.view == "reports":
            try:
                self.report_view = ReportView(self.main, self.session)
                self.report_view.grid(
                    row=1, column=0, rowspan=3, sticky="nsew"
                )
            except SQLAlchemyError:
                ctk.CTkLabel(
                    self.main,
                    text="Не удалось загрузить параметры отчетов.",
                    text_color=RED,
                ).grid(row=1, column=0, sticky="w")
            return

        filters = ctk.CTkFrame(self.main, fg_color="transparent")
        filters.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        filters.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(filters, text="Поиск", text_color=TEXT).grid(
            row=0, column=0, padx=(0, 8)
        )
        entry = ctk.CTkEntry(
            filters,
            textvariable=self.search,
            height=36,
        )
        entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        entry.bind("<Return>", lambda _: self.refresh())
        enable_clipboard(entry)
        if self.view == "results":
            menu = ctk.CTkOptionMenu(
                filters,
                variable=self.status,
                width=157,
                values=["Все результаты", *RESULT_STATUS.values()],
                command=lambda _: self.refresh(),
                fg_color=FILTER_COLOR,
                button_color=FILTER_COLOR,
                button_hover_color=FILTER_HOVER,
            )
            menu.grid(row=0, column=2, padx=(0, 8))
        ctk.CTkButton(
            filters,
            text="Найти",
            width=85,
            height=36,
            command=self.refresh,
            fg_color=RED,
            hover_color=RED_HOVER,
        ).grid(row=0, column=3)

        self.make_table()
        footer = ctk.CTkFrame(self.main, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        self.feedback = ctk.CTkLabel(footer, text="", text_color=MUTED)
        self.feedback.pack(side="left")
        if self.view == "results":
            role = self.session.role
            self.delete_button = self.action(
                footer, "Удалить", self.remove, role.can_delete
            )
            self.edit_button = self.action(
                footer,
                "Изменить",
                lambda: self.open_dialog(False),
                role.can_register,
            )
            self.add_button = self.action(
                footer,
                "Добавить",
                lambda: self.open_dialog(True),
                role.can_register,
            )
            if not role.can_register:
                self.feedback.configure(text="Доступ только для чтения")
        else:
            allowed = self.session.role.can_manage_events
            self.event_edit_button = self.action(
                footer,
                "Изменить",
                lambda: self.open_event_dialog(False),
                allowed,
            )
            self.event_add_button = self.action(
                footer,
                "Добавить",
                lambda: self.open_event_dialog(True),
                allowed,
            )
        self.refresh()

    @staticmethod
    def action(parent, title, command, allowed):
        button = ctk.CTkButton(
            parent,
            text=title,
            width=99,
            height=36,
            command=command,
            fg_color=RED if allowed else "#d2d7dd",
            hover_color=RED_HOVER,
            state="normal" if allowed else "disabled",
            text_color_disabled="#707984",
        )
        button.pack(side="right", padx=(8, 0))
        return button

    def make_table(self):
        table_frame = ctk.CTkFrame(self.main, fg_color="white")
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(0, weight=1)
        if self.view == "results":
            columns = [
                ("number", "Таб. №", 70),
                ("employee", "Сотрудник", 200),
                ("type", "Вид мероприятия", 185),
                ("date", "Дата начала", 125),
                ("status", "Результат", 130),
            ]
        else:
            columns = [
                ("id", "№", 45),
                ("type", "Вид мероприятия", 180),
                ("topic", "Тема", 340),
                ("date", "Дата начала", 120),
                ("status", "Статус", 100),
            ]
        self.table = ttk.Treeview(
            table_frame,
            columns=[item[0] for item in columns],
            show="headings",
            style="Practice.Treeview",
            selectmode="browse",
        )
        for name, title, width in columns:
            self.table.heading(name, text=title)
            self.table.column(name, width=width, minwidth=40)
        self.table.tag_configure("even", background="#f5f7fa")
        self.table.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=1)
        bar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        bar.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=bar.set)

    def refresh(self):
        self.table.delete(*self.table.get_children())
        self.rows = {}
        try:
            if self.view == "results":
                status = next(
                    (
                        key
                        for key, title in RESULT_STATUS.items()
                        if title == self.status.get()
                    ),
                    "",
                )
                rows = result_rows(
                    self.session.engine, self.search.get(), status
                )
                self.display_results(rows)
            else:
                rows = event_rows(self.session.engine, self.search.get())
                self.display_events(rows)
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось загрузить данные.")
            return
        message = f"Записей: {len(rows)}"
        if self.view == "results" and not self.session.role.can_register:
            message += " · Только чтение"
        elif self.view == "results" and not self.session.role.can_delete:
            message += " · Удаление недоступно"
        elif self.view == "events" and not self.session.role.can_manage_events:
            message += " · Только чтение"
        self.feedback.configure(text=message)

    def display_results(self, rows):
        for index, row in enumerate(rows):
            item = f"{row['event_id']}:{row['employee_id']}"
            self.rows[item] = row
            self.table.insert(
                "",
                "end",
                iid=item,
                tags=("even",) if index % 2 == 0 else (),
                values=(
                    row["personnel_number"],
                    row["employee"],
                    row["event_type"],
                    row["starts_at"].strftime("%d.%m.%Y %H:%M"),
                    RESULT_STATUS[row["result"]],
                ),
            )

    def display_events(self, rows):
        for index, row in enumerate(rows):
            item = str(row["event_id"])
            self.rows[item] = row
            self.table.insert(
                "",
                "end",
                iid=item,
                tags=("even",) if index % 2 == 0 else (),
                values=(
                    row["event_id"],
                    row["event_type"],
                    row["topic"],
                    row["starts_at"].strftime("%d.%m.%Y %H:%M"),
                    EVENT_STATUS[row["status"]],
                ),
            )

    def selected_row(self):
        selection = self.table.selection()
        if selection:
            return self.rows.get(selection[0])
        self.feedback.configure(text="Выберите строку в таблице.")
        return None

    def open_dialog(self, create):
        if not self.session.role.can_register:
            return
        row = None if create else self.selected_row()
        if not create and row is None:
            return
        try:
            self.dialog = ResultDialog(
                self.winfo_toplevel(), self.session, self.refresh, row
            )
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось открыть форму.")

    def open_event_dialog(self, create):
        if not self.session.role.can_manage_events:
            return
        row = None if create else self.selected_row()
        if not create and row is None:
            return
        try:
            self.event_dialog = EventDialog(
                self.winfo_toplevel(), self.session, self.refresh, row
            )
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось открыть форму.")

    def remove(self):
        if not self.session.role.can_delete:
            return
        row = self.selected_row()
        if row is None:
            return
        if not messagebox.askyesno(
            "Удаление записи",
            f"Удалить результат сотрудника {row['employee']}?",
            parent=self,
        ):
            return
        try:
            delete_result(
                self.session.engine, row["event_id"], row["employee_id"]
            )
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось удалить запись.")
            return
        self.refresh()
