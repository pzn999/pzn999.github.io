import os
import queue
import tkinter as tk
from pathlib import Path
from PIL import ImageGrab


def _virtual_screen():
    """Return virtual desktop bounds (left, top, width, height)."""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        left = user32.GetSystemMetrics(76)
        top = user32.GetSystemMetrics(77)
        width = user32.GetSystemMetrics(78)
        height = user32.GetSystemMetrics(79)
        if width > 0 and height > 0:
            return left, top, width, height
    except Exception:
        pass
    return 0, 0, 0, 0


class CaptureOverlay:
    """Full-desktop overlay allowing the user to select a screenshot rectangle."""

    def __init__(self, parent, on_captured, on_cancelled=None):
        self.parent = parent
        self.on_captured = on_captured
        self.on_cancelled = on_cancelled
        self.start_x = None
        self.start_y = None
        self.rect = None

        left, top, width, height = _virtual_screen()
        if not width or not height:
            width = parent.winfo_screenwidth()
            height = parent.winfo_screenheight()
            left = top = 0
        self.bounds = (left, top, width, height)

        self.window = tk.Toplevel(parent)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.geometry(f"{width}x{height}{left:+d}{top:+d}")
        self.window.configure(bg="black")
        self.window.attributes("-alpha", 0.30)

        self.canvas = tk.Canvas(
            self.window, cursor="crosshair", bg="black", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(
            20, 20, anchor="nw",
            text="Trascina per selezionare il segnale  •  ESC per annullare",
            fill="white", font=("Segoe UI", 13, "bold")
        )
        self.canvas.bind("<ButtonPress-1>", self._start)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._finish)
        self.window.bind("<Escape>", self._cancel)
        self.window.focus_force()

    def _start(self, event):
        self.start_x, self.start_y = event.x, event.y
        if self.rect:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="#00ff66", width=3
        )

    def _drag(self, event):
        if self.rect is not None:
            self.canvas.coords(
                self.rect, self.start_x, self.start_y, event.x, event.y
            )

    def _finish(self, event):
        if self.start_x is None:
            return
        x1, x2 = sorted((self.start_x, event.x))
        y1, y2 = sorted((self.start_y, event.y))
        left, top, _, _ = self.bounds
        if x2 - x1 < 5 or y2 - y1 < 5:
            self._cancel()
            return

        bbox = (left + x1, top + y1, left + x2, top + y2)
        self.window.withdraw()
        try:
            image = ImageGrab.grab(bbox=bbox, all_screens=True)
            self.window.destroy()
            self.on_captured(image)
        except Exception as exc:
            self.window.destroy()
            self.parent.deiconify()
            self.parent.bell()
            if self.on_cancelled:
                self.on_cancelled(f"Errore durante la cattura: {exc}")

    def _cancel(self, _event=None):
        if self.window.winfo_exists():
            self.window.destroy()
        if self.on_cancelled:
            self.on_cancelled("Cattura annullata")


class CaptureWindow:
    """Small control window that launches the signal-area capture."""

    def __init__(self, output_path):
        self.output_path = Path(output_path).resolve()
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.root = tk.Tk()
        self._ui_queue = queue.Queue()
        self.root.title("Trading Signals Bot")
        self.root.geometry("340x155")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        tk.Label(
            self.root, text="Trading Signals Bot",
            font=("Segoe UI", 13, "bold")
        ).pack(pady=(14, 8))
        self.capture_button = tk.Button(
            self.root, text="Cattura segnale",
            font=("Segoe UI", 11, "bold"), width=22, height=2,
            command=self.start_capture
        )
        self.capture_button.pack()
        self.status = tk.StringVar(value="Pronto")
        tk.Label(
            self.root, textvariable=self.status,
            font=("Segoe UI", 9), fg="#555555"
        ).pack(pady=(8, 0))
        self.root.after(100, self._drain_ui_queue)

    def start_capture(self):
        self.root.withdraw()
        self.root.after(150, lambda: CaptureOverlay(
            self.root, self._save_capture, self._capture_status
        ))

    def _save_capture(self, image):
        try:
            temp_path = self.output_path.with_name(
                self.output_path.stem + ".capture.tmp.jpg"
            )
            image.convert("RGB").save(temp_path, format="JPEG", quality=95)
            os.replace(temp_path, self.output_path)
            self.status.set(f"Immagine acquisita: {self.output_path.name}")
        except Exception as exc:
            self.status.set(f"Errore salvataggio: {exc}")
        finally:
            self.root.deiconify()
            self.root.lift()

    def _capture_status(self, message):
        self.status.set(message)
        self.root.deiconify()
        self.root.lift()

    def call_soon(self, callback):
        """Schedule a UI operation safely from the watcher thread."""
        self._ui_queue.put(callback)

    def _drain_ui_queue(self):
        try:
            while True:
                callback = self._ui_queue.get_nowait()
                callback()
        except queue.Empty:
            pass
        self.root.after(100, self._drain_ui_queue)

    def run(self):
        self.root.mainloop()
