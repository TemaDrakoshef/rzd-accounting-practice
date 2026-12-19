import tkinter as tk

KEY_ACTIONS = {
    "c": "<<Copy>>",
    "v": "<<Paste>>",
    "x": "<<Cut>>",
    "a": "<<SelectAll>>",
    "cyrillic_es": "<<Copy>>",
    "cyrillic_em": "<<Paste>>",
    "cyrillic_che": "<<Cut>>",
    "cyrillic_ef": "<<SelectAll>>",
}

WINDOWS_KEY_ACTIONS = {
    65: "<<SelectAll>>",
    67: "<<Copy>>",
    86: "<<Paste>>",
    88: "<<Cut>>",
}


def _select_all(widget):
    if isinstance(widget, tk.Text):
        widget.tag_add("sel", "1.0", "end-1c")
    else:
        widget.selection_range(0, "end")


def _perform(widget, action):
    if action == "<<SelectAll>>":
        _select_all(widget)
    else:
        widget.event_generate(action)


def _handle_shortcut(event):
    action = KEY_ACTIONS.get(event.keysym.lower())
    if (
        action is None
        and event.widget.tk.call("tk", "windowingsystem") == "win32"
    ):
        action = WINDOWS_KEY_ACTIONS.get(event.keycode)
    if action is not None:
        _perform(event.widget, action)
        return "break"
    return None


def _show_menu(event):
    widget = event.widget
    widget.focus_set()
    menu = getattr(widget, "_clipboard_menu", None)
    if menu is None:
        menu = tk.Menu(widget, tearoff=False)
        widget._clipboard_menu = menu
        for label, action in (
            ("Вырезать", "<<Cut>>"),
            ("Копировать", "<<Copy>>"),
            ("Вставить", "<<Paste>>"),
            ("Выделить всё", "<<SelectAll>>"),
        ):
            menu.add_command(
                label=label,
                command=lambda selected=action: _perform(widget, selected),
            )
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()
    return "break"


def enable_clipboard(widget):
    """Поддерживает сочетания клавиш в русской и английской раскладках."""
    widget.bind("<Control-KeyPress>", _handle_shortcut, add="+")
    widget.bind("<Button-3>", _show_menu, add="+")
