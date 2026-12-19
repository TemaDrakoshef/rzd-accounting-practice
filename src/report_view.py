import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk

import customtkinter as ctk
from sqlalchemy.exc import SQLAlchemyError

from .clipboard import enable_clipboard
from .database import Session
from .report_export import write_report_pdf
from .reports import REPORT_NAMES, ReportFilter, build_report, report_options
from .theme import FILTER_COLOR, FILTER_HOVER, MUTED, RED, RED_HOVER, TEXT


class ReportView(ctk.CTkFrame):
    def __init__(self, parent, session: Session):
        super().__init__(parent, fg_color="transparent")
        self.session = session
        start, end, self.departments = report_options(session.engine)
        self.generated = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.kind = tk.StringVar(value=REPORT_NAMES[0])
        self.department = tk.StringVar(value=next(iter(self.departments)))
        self.start = tk.StringVar(value=start.strftime("%d.%m.%Y"))
        self.end = tk.StringVar(value=end.strftime("%d.%m.%Y"))

        self.create_filters()
        self.create_heading()
        self.create_table()
        self.create_footer()

        for variable in (self.kind, self.department, self.start, self.end):
            variable.trace_add("write", self.invalidate)
        self.generate()

    def create_filters(self):
        controls = ctk.CTkFrame(self, fg_color="white")
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        controls.grid_columnconfigure((0, 1, 2), weight=1)

        self.option(controls, "Вид отчета", self.kind, REPORT_NAMES, 0, 0, 2)
        self.option(
            controls,
            "Подразделение",
            self.department,
            list(self.departments),
            0,
            2,
            2,
        )
        self.date_input(controls, "Начало периода", self.start, 1, 0)
        self.date_input(controls, "Конец периода", self.end, 1, 1)
        self.generate_button = ctk.CTkButton(
            controls,
            text="Сформировать",
            command=self.generate,
            height=34,
            fg_color=RED,
            hover_color=RED_HOVER,
        )
        self.generate_button.grid(
            row=1,
            column=2,
            columnspan=2,
            sticky="se",
            padx=12,
            pady=(0, 12),
        )

    @staticmethod
    def field(parent, label, row, column, span=1):
        field = ctk.CTkFrame(parent, fg_color="transparent")
        field.grid(
            row=row,
            column=column,
            columnspan=span,
            sticky="ew",
            padx=12,
            pady=(8, 10),
        )
        ctk.CTkLabel(field, text=label, text_color=TEXT).pack(anchor="w")
        return field

    def option(self, parent, label, variable, values, row, column, span):
        field = self.field(parent, label, row, column, span)
        ctk.CTkOptionMenu(
            field,
            variable=variable,
            values=list(values),
            fg_color=FILTER_COLOR,
            button_color=FILTER_COLOR,
            button_hover_color=FILTER_HOVER,
            dynamic_resizing=False,
            height=34,
        ).pack(fill="x")

    def date_input(self, parent, label, variable, row, column):
        field = self.field(parent, label, row, column)
        entry = ctk.CTkEntry(field, height=34, textvariable=variable)
        entry.pack(fill="x")
        enable_clipboard(entry)
        entry.bind("<Return>", lambda _: self.generate())

    def create_heading(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.report_title = ctk.CTkLabel(
            frame, text="", text_color=TEXT, font=("Segoe UI", 19, "bold")
        )
        self.report_title.pack(anchor="w")
        self.period_label = ctk.CTkLabel(frame, text="", text_color=MUTED)
        self.period_label.pack(anchor="w")

    def create_table(self):
        frame = ctk.CTkFrame(self, fg_color="white")
        frame.grid(row=2, column=0, sticky="nsew")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        self.table = ttk.Treeview(
            frame, show="headings", style="Practice.Treeview"
        )
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(
            frame, orient="vertical", command=self.table.yview
        )
        horizontal = ttk.Scrollbar(
            frame, orient="horizontal", command=self.table.xview
        )
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.table.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )
        self.table.tag_configure("even", background="#f5f7fa")
        self.table.tag_configure("total", background="#e8ecf1")

    def create_footer(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        frame.grid_columnconfigure(0, weight=1)
        self.summary = ctk.CTkLabel(
            frame,
            text="",
            text_color=TEXT,
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.summary.grid(row=0, column=0, sticky="w")
        self.export_button = ctk.CTkButton(
            frame,
            text="Сохранить PDF",
            command=self.export,
            width=135,
            height=36,
            fg_color=RED,
            hover_color=RED_HOVER,
            state="disabled",
        )
        self.export_button.grid(
            row=0, column=1, rowspan=2, sticky="e", padx=(10, 0)
        )
        self.feedback = ctk.CTkLabel(
            frame, text="", text_color=MUTED, anchor="w"
        )
        self.feedback.grid(row=1, column=0, sticky="w")

    def invalidate(self, *_):
        self.generated = None
        self.table.delete(*self.table.get_children())
        self.report_title.configure(text="")
        self.period_label.configure(text="")
        self.summary.configure(text="")
        self.feedback.configure(text="Сформируйте отчет с новыми параметрами.")
        self.export_button.configure(state="disabled")

    def filters(self):
        try:
            start = datetime.strptime(self.start.get(), "%d.%m.%Y").date()
            end = datetime.strptime(self.end.get(), "%d.%m.%Y").date()
        except ValueError as error:
            raise ValueError("Введите даты в формате ДД.ММ.ГГГГ.") from error
        return ReportFilter(
            start,
            end,
            self.departments[self.department.get()],
            self.department.get(),
        )

    def generate(self):
        self.invalidate()
        try:
            report = build_report(
                self.session.engine, self.kind.get(), self.filters()
            )
        except ValueError as error:
            self.feedback.configure(text=str(error))
            return
        except SQLAlchemyError:
            self.feedback.configure(text="Не удалось сформировать отчет.")
            return
        self.generated = report
        self.report_title.configure(text=report.title)
        self.period_label.configure(
            text=f"{report.filters.period} · {report.filters.department_name}"
        )
        keys = [str(index) for index in range(len(report.columns))]
        self.table.configure(columns=keys)
        available = max(self.winfo_width() - 24, 765)
        stretch = sum(column.width for column in report.columns) <= available
        for key, column in zip(keys, report.columns):
            self.table.heading(key, text=column.title)
            self.table.column(
                key,
                width=column.width,
                minwidth=40,
                anchor="e" if column.numeric else "w",
                stretch=stretch,
            )
        for index, row in enumerate(report.rows):
            is_total = "Итого" in row[:2]
            tag = "total" if is_total else "even" if index % 2 == 0 else ""
            self.table.insert("", "end", values=row, tags=(tag,))
        self.table.xview_moveto(0)
        self.summary.configure(text=report.summary)
        self.feedback.configure(text="Отчет сформирован.")
        self.export_button.configure(state="normal")

    def export(self):
        if self.generated is None:
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранить отчет",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile=f"{self.generated.title}.pdf",
        )
        if not path:
            return
        try:
            write_report_pdf(self.generated, Path(path))
        except (OSError, ValueError):
            self.feedback.configure(text="Не удалось сохранить PDF.")
            return
        self.feedback.configure(text=f"PDF сохранен: {Path(path).name}")
