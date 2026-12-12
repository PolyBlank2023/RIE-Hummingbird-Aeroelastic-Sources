"""Double-click entry point for the portable wing laboratory (Python 3.13)."""
from pathlib import Path
import sys
import traceback


def main():
    import tkinter as tk
    from tkinter import messagebox

    if sys.version_info[:2] != (3, 13):
        window = tk.Tk()
        window.withdraw()
        messagebox.showerror(
            'Python 3.13 required',
            'Open this launcher with Python 3.13 (64-bit).\n'
            'On Windows, Launch_GUI.cmd selects Python 3.13 for you.', parent=window)
        window.destroy()
        return 1
    from gui.app import main as run_gui
    run_gui()
    return 0


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    try:
        raise SystemExit(main())
    except Exception:
        details = traceback.format_exc()
        try:
            folder = Path(__file__).resolve().parent/'outputs'
            folder.mkdir(exist_ok=True)
            log = folder/'gui-launch-error.txt'
            log.write_text(details, encoding='utf-8')
            import tkinter as tk
            from tkinter import messagebox
            window = tk._default_root or tk.Tk()
            window.withdraw()
            messagebox.showerror('Wing laboratory could not open',
                f'See {log}\n\nInstall Python 3.13 with Tcl/Tk support.\n'
                'The setup guide is docs/GUI.md.', parent=window)
            window.destroy()
        except Exception:
            if sys.stderr is not None:
                sys.stderr.write(details)
        raise SystemExit(1)
