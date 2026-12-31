def pick_folder():
    try:
        import tkinter as tk
        from tkinter.filedialog import askdirectory
    except ImportError:
        raise ValueError("Tk is unavailable. Paste the full folder path instead.") from None
    try:
        window = tk.Tk()
        window.withdraw()
        try:
            window.attributes("-topmost", True)
            return (
                askdirectory(parent=window, title="Select a local test workspace", mustexist=True)
                or ""
            )
        finally:
            window.destroy()
    except tk.TclError:
        raise ValueError("No desktop chooser available. Paste a folder path instead.") from None
