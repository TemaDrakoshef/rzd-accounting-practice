import customtkinter as ctk

from .ui import Application


def main() -> None:
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    app = Application()
    app.mainloop()


if __name__ == "__main__":
    main()
