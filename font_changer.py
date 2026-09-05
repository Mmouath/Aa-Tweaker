# Aa Tweaker — Windows system font override tool.
# Licensed under the MIT License (see LICENSE). Copyright (c) 2026 Aa.
import tkinter as tk
from tkinter import ttk, font, messagebox
import winreg
import ctypes
import struct
import random
import ctypes.wintypes as wintypes
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False


LOGFONT_SIZE = 92

NONCLIENT_LOG_FONT_OFFSETS = {
    "CaptionFont": 24,
    "SmCaptionFont": 124,
    "MenuFont": 224,
    "StatusFont": 316,
    "MessageFont": 408,
}

WINDOW_METRICS_PATH = r"Control Panel\Desktop\WindowMetrics"
NONCLIENT_METRICS = "NonclientMetrics"
FONT_SUBSTITUTES_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes"
SYSTEM_FONTS_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
BACKUP_PATH = r"Software\FontChanger"
BACKUP_WM = BACKUP_PATH + r"\WindowMetrics"
BACKUP_SUB = BACKUP_PATH + r"\FontSubstitutes"

SEGOE_VARIANTS = [
    "Segoe UI",
    "Segoe UI Variable",
    "Segoe UI Variable Text",
    "Segoe UI Variable Display",
    "Segoe UI Variable Heading",
    "Segoe UI Variable Small",
    "Segoe UI Variable Large",
    "Segoe UI Variable Caption",
    "Segoe UI Variable Subtitle",
    "Segoe UI Light",
    "Segoe UI Semilight",
    "Segoe UI Semibold",
    "Segoe UI Bold",
    "Segoe UI Black",
    "Segoe UI Italic",
    "Segoe UI Light Italic",
    "Segoe UI Semilight Italic",
    "Segoe UI Semibold Italic",
    "Segoe UI Bold Italic",
]

SECTIONS = [
    {"key": "CaptionFont",   "name": "WINDOW TITLE BARS",  "sample": "Document1 - Notepad"},
    {"key": "SmCaptionFont", "name": "PALETTE / TOOLTIPS", "sample": "Tooltip text / small palette"},
    {"key": "MenuFont",      "name": "MENUS",              "sample": "File  Edit  View  Help"},
    {"key": "StatusFont",    "name": "STATUS BAR / HINTS", "sample": "Ready | Ln 1 | Col 0"},
    {"key": "MessageFont",   "name": "MESSAGE BOXES",      "sample": "Save changes?  [Yes] [No]"},
    {"key": "IconFont",      "name": "DESKTOP / SHELL",    "sample": "This PC - 123 items"},
]

WEIGHTS = {
    "Regular (400)": 400,
    "Light (300)": 300,
    "Semibold (600)": 600,
    "Bold (700)": 700,
    "Black (900)": 900,
}

GLYPHS = list("01 0123456789abcdefABCDEF#<>/=*+?$%&".replace(" ", ""))

SPLASH_STEPS = [
    "booting render engine...",
    "initializing GUI...",
    "enumerating fonts...",
    "caching window metrics...",
    "rendering...",
    "ready.",
]

# ---------- registry helpers ----------

def get_system_fonts():
    return sorted(font.families())


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def logfont_to_dict(data):
    if len(data) < LOGFONT_SIZE:
        return None
    (
        lf_height, lf_width, lf_escapement, lf_orientation, lf_weight,
        lf_italic, lf_underline, lf_strikeout, lf_charset, lf_out_precision,
        lf_clip_precision, lf_quality, lf_pitch_and_family,
    ) = struct.unpack_from("<iiiiibbbbbbbb", data, 0)
    face_name = data[28:92].decode("utf-16-le").rstrip("\x00")
    return {
        "lfHeight": lf_height, "lfWidth": lf_width,
        "lfEscapement": lf_escapement, "lfOrientation": lf_orientation,
        "lfWeight": lf_weight, "lfItalic": lf_italic,
        "lfUnderline": lf_underline, "lfStrikeOut": lf_strikeout,
        "lfCharSet": lf_charset, "lfOutPrecision": lf_out_precision,
        "lfClipPrecision": lf_clip_precision, "lfQuality": lf_quality,
        "lfPitchAndFamily": lf_pitch_and_family, "lfFaceName": face_name,
    }


def dict_to_logfont(d):
    face_name = d.get("lfFaceName", "Segoe UI")
    face_bytes = face_name.encode("utf-16-le")
    face_padded = face_bytes + b"\x00\x00" * (32 - len(face_name))
    buf = struct.pack(
        "<iiiiibbbbbbbb",
        d["lfHeight"], d["lfWidth"], d["lfEscapement"], d["lfOrientation"],
        d["lfWeight"], d["lfItalic"], d["lfUnderline"], d["lfStrikeOut"],
        d["lfCharSet"], d["lfOutPrecision"], d["lfClipPrecision"],
        d["lfQuality"], d["lfPitchAndFamily"],
    )
    return buf + face_padded


def read_reg(key_path, value_name, hive=winreg.HKEY_CURRENT_USER):
    try:
        with winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ) as key:
            return winreg.QueryValueEx(key, value_name)[0]
    except (FileNotFoundError, OSError):
        return None


def write_reg_binary(key_path, value_name, data, hive=winreg.HKEY_CURRENT_USER):
    with winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, value_name, 0, winreg.REG_BINARY, data)


def write_reg_string(key_path, value_name, data, hive=winreg.HKEY_CURRENT_USER):
    with winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, data)


def delete_reg_value(key_path, value_name, hive=winreg.HKEY_CURRENT_USER):
    try:
        with winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, value_name)
    except (FileNotFoundError, OSError):
        pass


def height_from_points(points, dpi=96):
    return -round(points * dpi / 72)


def points_from_height(height):
    return abs(round(height * 72 / 96)) if height else 0


def font_installed(fname):
    if not fname:
        return False
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, SYSTEM_FONTS_PATH) as key:
                i = 0
                while True:
                    try:
                        val_name, val_data, _ = winreg.EnumValue(key, i)
                        i += 1
                        if fname.lower() in val_name.lower() or (
                            isinstance(val_data, str)
                            and fname.lower() in val_data.lower()
                        ):
                            return True
                    except OSError:
                        break
        except OSError:
            continue
    return False


def backup_value(hive, key_path, value_name, backup_root):
    try:
        with winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ) as key:
            data, reg_type = winreg.QueryValueEx(key, value_name)
    except FileNotFoundError:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, backup_root):
            pass
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, backup_root, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, value_name, 0, winreg.REG_NONE, b"")
        return
    except OSError:
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, backup_root):
        pass
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, backup_root, 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, value_name, 0, reg_type, data)


def broadcast_settings_change():
    HWND_BROADCAST = 0xFFFF
    WM_SETTINGCHANGE = 0x001A
    SPI_SETNONCLIENTMETRICS = 0x002A
    ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST, WM_SETTINGCHANGE, SPI_SETNONCLIENTMETRICS,
        0, 0x0002, 5000, None,
    )


def set_window_icon(root):
    here = os.path.dirname(os.path.abspath(__file__)) if not getattr(
        sys, "frozen", False
    ) else sys._MEIPASS
    for name in ("adobe-after-effects-logo-0.ico",):
        path = os.path.join(here, name)
        if os.path.exists(path):
            try:
                root.iconbitmap(path)
                return
            except Exception:
                continue


def default_logfont():
    return {
        "lfHeight": height_from_points(9), "lfWidth": 0,
        "lfEscapement": 0, "lfOrientation": 0, "lfWeight": 400,
        "lfItalic": 0, "lfUnderline": 0, "lfStrikeOut": 0, "lfCharSet": 1,
        "lfOutPrecision": 0, "lfClipPrecision": 0, "lfQuality": 0,
        "lfPitchAndFamily": 0, "lfFaceName": "Segoe UI",
    }


def read_section_font(value_name):
    data = read_reg(WINDOW_METRICS_PATH, value_name)
    lf = logfont_to_dict(data) if data else None
    return lf or default_logfont()


def read_current_shell_font():
    for variant in ("Segoe UI", "Segoe UI Variable"):
        val = read_reg(FONT_SUBSTITUTES_PATH, variant, winreg.HKEY_LOCAL_MACHINE)
        if val:
            return val
    return "Segoe UI"


# ---------- light Matrix theme ----------

BG     = "#000802"
PANEL  = "#010d04"
PANEL2 = "#02170a"
EDGE   = "#0b3d22"
ACCENT = "#00ff41"
ACCENT2= "#9dffb0"
DIMMED = "#1f7f4a"
TXT    = "#c8ffd9"
SUB    = "#3f9e68"
WARN   = "#ff5f56"
MONO   = "Consolas"

FONT_T = ("Segoe UI", 14, "bold")
FONT_S = (MONO, 9)
FONT_XS = (MONO, 8)


class RainCanvas(tk.Canvas):
    """Ultra-light dense Matrix rain with strong motion-blur trails.

    Performance model on the target machine: Tk repaints LONG multiline text
    items brutally slowly (~10+s for a few thousand glyphs), while small
    items (lines/chars) are ~0.01-0.02 ms each. So:
    - the dense glyph field is rasterized ONCE into a PIL PhotoImage
      (repainting the whole image is cheap no matter how dense), then only a
      handful of cells are refreshed every ~350 ms so the background breathes
    - overlooking it, each column gets a bright head char + a thick dim glow
      line + a thin bright streak line = falling rain with motion blur
    - only cheap small items are moved per frame => smooth even with huge
      densities
    - pause automatically when the window loses focus / is minimized
    """

    SPACING = 13
    FONT_PX = 12
    COL_W = 9
    INTERVAL = 40
    GRID_REFRESH_MS = 350
    GRID_MUTATE = 45
    REBUILD_PER_TICK = 2
    SPEED_MIN = 18.0
    SPEED_MAX = 38.0
    HEAD_COLOR = "#d9ffe9"
    LINE_COLOR = ACCENT
    LINE_GLOW = "#0d5029"
    LINE_LEN = 52
    LINE_GLOW_LEN = 84
    GRID_FILLS = ["#12331f", "#174026", "#1b4d2c", "#1f7f4a"]

    def __init__(self, master, width, height):
        super().__init__(
            master, width=width, height=height, bg=BG,
            highlightthickness=0, bd=0,
        )
        self.pack(fill="both", expand=True)
        self._running = True
        self._paused = False
        self._ready = False
        self._cols = []
        self._im = None
        self._draw = None
        self._img = None
        self._grid_item = None
        self._cells = []
        self._fnt = None
        self._period = 1.0
        self._window_h = height
        self._cw = self._ch = 0
        self.bind("<Configure>", self._on_resize)
        self.bind("<FocusIn>", lambda e: self._set_paused(False))
        self.bind("<FocusOut>", lambda e: self._set_paused(True))
        self.bind("<Unmap>", lambda e: self._set_paused(True))
        self.preload(width, height)

    def _set_paused(self, paused):
        if self._ready:
            self._paused = paused

    def mark_ready(self):
        self._ready = True
        self._paused = False

    def _load_font(self):
        if self._fnt is not None:
            return self._fnt
        if not HAVE_PIL:
            return None
        candidates = [
            r"C:\Windows\Fonts\consola.ttf",
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\cour.ttf",
            r"C:\Windows\Fonts\lucon.ttf",
        ]
        for path in candidates:
            try:
                self._fnt = ImageFont.truetype(path, self.FONT_PX)
                return self._fnt
            except Exception:
                continue
        try:
            self._fnt = ImageFont.load_default()
        except Exception:
            self._fnt = None
        return self._fnt

    def preload(self, w, h, frames=4):
        self._build(w, h)
        self._cw, self._ch = w, h
        for _ in range(frames):
            self._advance()
        self.update()
        self.after(self.INTERVAL, self._tick)
        self.after(self.GRID_REFRESH_MS, self._refresh_grid)

    def _on_resize(self, e):
        if e.width > 10 and e.height > 10 and (
            abs(e.width - self._cw) > 20 or abs(e.height - self._ch) > 20
        ):
            self._cw, self._ch = e.width, e.height
            if getattr(self, "_resize_job", None):
                self.after_cancel(self._resize_job)
            self._resize_job = self.after(180, lambda: self._build(e.width, e.height))

    # ---------- dense glyph field (rasterized once) ----------

    def _render_grid_image(self, w, h, ncols, rows):
        if not HAVE_PIL:
            return
        fnt = self._load_font()
        if fnt is None:
            return
        im = Image.new("RGB", (w, h), "#000802")
        d = ImageDraw.Draw(im)
        for i in range(ncols):
            x0 = i * self.SPACING + 2
            for r in range(rows):
                glyph = self._cells[i][r]
                y0 = r * self.FONT_PX
                fill = self.GRID_FILLS[(i * 31 + r * 7) % len(self.GRID_FILLS)]
                d.text((x0, y0), glyph, font=fnt, fill=fill)
        self._im = im
        self._draw = d
        self._img = ImageTk.PhotoImage(im)
        if self._grid_item is None:
            self._grid_item = self.create_image(0, 0, anchor="nw", image=self._img)
        else:
            self.itemconfigure(self._grid_item, image=self._img)

    def _refresh_grid(self):
        if not self._running:
            return
        if not self._paused and self._im is not None and self._cells:
            d = self._draw
            fnt = self._fnt
            ncols = len(self._cells)
            for _ in range(self.GRID_MUTATE):
                i = random.randrange(ncols)
                r = random.randrange(len(self._cells[i]))
                self._cells[i][r] = random.choice(GLYPHS)
                x0 = i * self.SPACING + 2
                y0 = r * self.FONT_PX
                d.rectangle((x0 - 1, y0 - 1, x0 + self.COL_W, y0 + self.FONT_PX),
                            fill="#000802")
                d.text((x0, y0), self._cells[i][r], font=fnt,
                       fill=self.GRID_FILLS[random.randrange(len(self.GRID_FILLS))])
            self._img = ImageTk.PhotoImage(self._im)
            self.itemconfigure(self._grid_item, image=self._img)
        self.after(self.GRID_REFRESH_MS, self._refresh_grid)

    # ---------- falling heads ----------

    def _build(self, w, h):
        self.delete("all")
        self._cols = []
        self._grid_item = None
        self._window_h = h
        rows = max(8, h // self.FONT_PX + 6)
        self._period = rows * self.FONT_PX
        ncols = max(1, w // self.SPACING)
        self._cells = [[random.choice(GLYPHS) for _ in range(rows)]
                       for _ in range(ncols)]
        self._render_grid_image(w, h, ncols, rows)
        ll = self.LINE_LEN
        gl = self.LINE_GLOW_LEN
        for i in range(ncols):
            x = i * self.SPACING + 2
            hy = -random.randint(0, self._period)
            glow = self.create_line(x + 1, hy, x + 1, hy + gl, fill=self.LINE_GLOW, width=5)
            line = self.create_line(x + 1, hy, x + 1, hy + ll, fill=self.LINE_COLOR, width=1)
            head = self.create_text(
                x, hy - 2, text=random.choice(GLYPHS),
                font=(MONO, self.FONT_PX), fill=self.HEAD_COLOR,
            )
            self._cols.append({
                "head": head, "line": line, "glow": glow,
                "x": x, "chars": self._cells[i],
                "hy": hy, "speed": random.uniform(self.SPEED_MIN, self.SPEED_MAX),
            })

    def _advance(self):
        if not self._cols:
            return
        f = self.FONT_PX
        lim = self._window_h + f
        for c in self._cols:
            c["hy"] += c["speed"]
            if c["hy"] > lim:
                c["hy"] = -random.randint(0, self._window_h // 2)
                self.moveto(c["head"], c["x"], c["hy"] - 2)
                self.moveto(c["line"], c["x"] + 1, c["hy"])
                self.moveto(c["glow"], c["x"] + 1, c["hy"])
                self.itemconfigure(c["head"], text=random.choice(GLYPHS))
            else:
                self.moveto(c["head"], c["x"], c["hy"] - 2)
                self.moveto(c["line"], c["x"] + 1, c["hy"])
                self.moveto(c["glow"], c["x"] + 1, c["hy"])

    def _tick(self):
        if not self._running:
            return
        if not self._paused:
            self._advance()
        self.after(self.INTERVAL, self._tick)

    def stop(self):
        self._running = False


def cyber_button(parent, text, command, fg=ACCENT):
    btn = tk.Button(
        parent, text=text, command=command, bg=PANEL2, fg=fg,
        font=("Segoe UI", 10, "bold"), relief="flat", bd=0,
        padx=20, pady=8, cursor="hand2",
        activebackground="#043018", activeforeground=fg,
        highlightthickness=1, highlightbackground=fg,
        highlightcolor=fg,
    )
    btn.bind("<Enter>", lambda e: btn.configure(bg="#043018"))
    btn.bind("<Leave>", lambda e: btn.configure(bg=PANEL2))
    return btn


class SplashScreen:
    """Full-window loading overlay, then fades out via window alpha."""

    def __init__(self, root):
        self.root = root
        self.frame = tk.Frame(root, bg=BG)
        self.frame.place(relwidth=1, relheight=1)

        tk.Label(
            self.frame, text="> LOADING...", bg=BG, fg=ACCENT,
            font=("Segoe UI", 26, "bold"),
        ).pack(expand=True, pady=(0, 6))

        self.status = tk.Label(
            self.frame, text=SPLASH_STEPS[0], bg=BG, fg=ACCENT2,
            font=(MONO, 10),
        )
        self.status.pack(pady=(0, 18))

        bar_bg = tk.Frame(self.frame, bg=EDGE, width=280, height=4)
        bar_bg.pack(pady=(0, 40))
        bar_bg.pack_propagate(False)
        self.bar = tk.Frame(bar_bg, bg=ACCENT, width=0, height=4)
        self.bar.pack(side="left", anchor="w")

        self.frame.update_idletasks()
        self.frame.update()

    def set_progress(self, frac, step_index):
        self.status.configure(text=SPLASH_STEPS[min(step_index, len(SPLASH_STEPS) - 1)])
        w = max(0, int(280 * min(max(frac, 0.0), 1.0)))
        self.bar.configure(width=w)
        self.frame.update_idletasks()

    def remove(self):
        self.frame.place_forget()
        self.frame.destroy()


class FontChangerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SYS:FONT OVERRIDE")
        self.root.configure(bg=BG)
        set_window_icon(root)
        self._center(980, 600)

        # ---- LOADING screen shown first, before any real UI is built ----
        self._splash = SplashScreen(root)
        self.root.update()

        self.rain = RainCanvas(root, 980, 600)
        self._splash.frame.lift()

        self._setup_styles()

        # continue loading while the splash is up
        self._load_data()
        self._splash.set_progress(0.6, 1)

        self._build_ui()
        self._splash.set_progress(1.0, 4)

        # force one clean frame of the fully-built UI before fading in
        self.root.update_idletasks()

        self.fading = True
        self._fade_in()

    def _load_data(self):
        self.fonts = get_system_fonts()
        self.sections = []
        for section in SECTIONS:
            lf = read_section_font(section["key"])
            self.sections.append({
                **section,
                "state": {
                    "font": lf["lfFaceName"],
                    "size": points_from_height(lf["lfHeight"]),
                    "weight": lf["lfWeight"],
                    "italic": bool(lf["lfItalic"]),
                },
            })
        self.shell_font = read_current_shell_font()
        self.current_index = 0

    def _fade_in(self):
        """Slowly raise the window alpha so the ready UI fades in
        instead of blinking. Falls back to hiding the splash only."""
        try:
            self._splash.remove()
            steps = 12
            delay = 15

            def step(i):
                if i >= steps:
                    self.root.attributes("-alpha", 1.0)
                    self.rain.mark_ready()
                    self.fading = False
                    return
                self.root.attributes("-alpha", (i + 1) / steps)
                self.root.after(delay, lambda: step(i + 1))

            self.root.attributes("-alpha", 0.0)
            self.root.deiconify()
            step(0)
        except tk.TclError:
            try:
                self._splash.remove()
            except Exception:
                pass

    @staticmethod
    def _setup_styles():
        try:
            style = ttk.Style()
            style.theme_use("clam")
            style.configure(
                "TCombobox",
                fieldbackground=PANEL2, background=PANEL2,
                foreground=TXT, arrowcolor=ACCENT,
                bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE,
                insertcolor=TXT,
            )
            style.map("TCombobox", fieldbackground=[("readonly", PANEL2)])
            style.configure("TCheckbutton", background=PANEL2,
                            foreground=TXT, font=(MONO, 9))
        except tk.TclError:
            pass

    def _center(self, w, h):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")
        self.root.minsize(820, 520)

    def _build_ui(self):
        outer = tk.Frame(self.rain, bg=PANEL, highlightthickness=1,
                         highlightbackground=EDGE)
        outer.place(relx=0.5, rely=0.5, anchor="center",
                    relwidth=0.94, relheight=0.92)

        # header
        header = tk.Frame(outer, bg=PANEL, height=40)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="> SYS:FONT_OVERRIDE", bg=PANEL, fg=ACCENT,
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=12)

        tk.Label(
            header,
            text="MIT LICENSED GLYPH TOOL :: per-element font control",
            bg=PANEL, fg=SUB, font=FONT_XS,
        ).pack(side="left", padx=(4, 0), pady=(3, 0))

        status = "ELEVATED" if is_admin() else "RUN AS ADMIN"
        tk.Label(
            header, text=f"[{status}]", bg=PANEL, fg=ACCENT2 if is_admin() else WARN,
            font=(MONO, 9, "bold"),
        ).pack(side="right", padx=12)

        # body
        body = tk.Frame(outer, bg=PANEL)
        body.pack(fill="both", expand=True)

        nav = tk.Frame(body, bg=PANEL, width=220)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)

        tk.Label(
            nav, text="-- target --", bg=PANEL, fg=SUB,
            font=(MONO, 8, "bold"),
        ).pack(anchor="w", padx=12, pady=(8, 4))

        self.nav_btns = []
        for i, s in enumerate(self.sections):
            b = tk.Button(
                nav, text=f" * {s['name']}", anchor="w", relief="flat", bd=0,
                font=(MONO, 9), bg=PANEL, fg=SUB, cursor="hand2",
                activebackground=PANEL, activeforeground=ACCENT,
                highlightthickness=0, command=lambda i=i: self._select(i),
            )
            b.pack(fill="x", padx=6, pady=1)
            self.nav_btns.append(b)

        b = tk.Button(
            nav, text=" * SYSTEM-WIDE (SegoeUI)", anchor="w", relief="flat",
            bd=0, font=(MONO, 9, "bold"), bg=PANEL, fg=ACCENT, cursor="hand2",
            activebackground=PANEL, activeforeground=ACCENT,
            highlightthickness=0, command=lambda: self._select(-1),
        )
        b.pack(fill="x", padx=6, pady=(6, 1))
        self.nav_btns.append(b)

        tk.Frame(nav, bg=EDGE, height=1).pack(fill="x", pady=10)

        self.log_label = tk.Label(
            nav, text="", anchor="w", justify="left", bg=PANEL, fg=ACCENT2,
            font=(MONO, 7), wraplength=190,
        )
        self.log_label.pack(fill="x", padx=8, pady=(0, 8))
        self._log_msg = ""
        self._push_log()
        self.after_loop = self.root.after(2600, self._log_loop)

        # main view
        main = tk.Frame(body, bg=PANEL)
        main.pack(side="left", fill="both", expand=True)

        sep = tk.Frame(main, bg=EDGE, height=1)
        sep.pack(fill="x")

        self.content = tk.Frame(main, bg=PANEL)
        self.content.pack(fill="both", expand=True)
        self._select(0)

        # footer
        footer = tk.Frame(outer, bg=PANEL, height=46)
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)

        tk.Label(
            footer, text="sign out / restart to render system-wide",
            bg=PANEL, fg=SUB, font=FONT_XS,
        ).pack(side="left", padx=12)

        btns = tk.Frame(footer, bg=PANEL)
        btns.pack(side="right", padx=8)
        cyber_button(btns, "RESTORE", self._reset_all, fg=WARN).pack(side="left", padx=4)
        cyber_button(btns, "APPLY", self._apply).pack(side="left", padx=4)

    def _log_loop(self):
        self._push_log()
        self.after_loop = self.root.after(2600, self._log_loop)

    def _push_log(self):
        msgs = [
            "scan: windowmetrics...",
            "map: segoe.sub -> active",
            "override: nonclient font",
            "re-route: wm_settingchange",
            "purging raster cache...",
        ]
        self._log_msg = random.choice(msgs)
        self.log_label.configure(text=f"log> {self._log_msg}")

    def _select(self, index):
        if hasattr(self, "font_var"):
            old = self.current_index
            if old >= 0:
                self._save_controls(old)
            else:
                self._shell_font = self.font_var.get()

        self.current_index = index
        for i, b in enumerate(self.nav_btns):
            is_active = (index == -1 and i == len(self.nav_btns) - 1) \
                        or (index == i and index != -1)
            b.configure(
                fg=ACCENT if is_active else SUB,
                font=(MONO, 9, "bold") if is_active else (MONO, 9),
            )

        for w in self.content.winfo_children():
            w.destroy()

        if index == -1:
            self._build_shell()
        else:
            self._build_section(index)

    def _label(self, parent, text, fg=SUB, fnt=None, **kw):
        return tk.Label(
            parent, text=text, bg=PANEL, fg=fg,
            font=fnt or FONT_XS, **kw,
        )

    def _build_section(self, index):
        section = self.sections[index]
        state = section["state"]

        self._label(
            self.content, f"> {section['name']}", fg=ACCENT,
            fnt=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", padx=20, pady=(14, 0))
        self._label(
            self.content, "modulates this element only.",
        ).pack(anchor="w", padx=20, pady=(0, 8))

        form = tk.Frame(self.content, bg=PANEL2)
        form.pack(fill="x", padx=20, pady=4)

        self._label(
            form, "font", fg=ACCENT, fnt=(MONO, 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 3))
        self.font_var = tk.StringVar()
        self.font_combo = ttk.Combobox(
            form, textvariable=self.font_var, values=self.fonts,
            state="readonly", width=38, font=(MONO, 10),
        )
        self.font_combo.grid(row=0, column=2, sticky="w", padx=(0, 12), pady=(12, 3))
        self.font_var.set(state["font"])

        self._label(
            form, "size(pt)", fg=ACCENT, fnt=(MONO, 9, "bold"),
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(6, 3))
        self.size_var = tk.StringVar()
        self.size_combo = ttk.Combobox(
            form, textvariable=self.size_var,
            values=[str(s) for s in range(6, 73)], width=6,
            font=(MONO, 10),
        )
        self.size_combo.grid(row=1, column=2, sticky="w", padx=(0, 12), pady=(6, 3))
        self.size_var.set(str(state["size"]))

        self._label(
            form, "weight", fg=ACCENT, fnt=(MONO, 9, "bold"),
        ).grid(row=2, column=0, sticky="w", padx=12, pady=(6, 3))
        self.weight_var = tk.StringVar()
        weights = list(WEIGHTS.keys())
        self.weight_combo = ttk.Combobox(
            form, textvariable=self.weight_var, values=weights,
            state="readonly", width=16, font=(MONO, 10),
        )
        self.weight_combo.grid(row=2, column=2, sticky="w", padx=(0, 12), pady=(6, 3))
        self.weight_combo.set(
            f"Regular ({state['weight']})"
            if state["weight"] in WEIGHTS.values() else "Regular (400)"
        )

        self.italic_var = tk.BooleanVar(value=state["italic"])
        ttk.Checkbutton(form, text="italic", variable=self.italic_var
                        ).grid(row=3, column=2, sticky="w", padx=(0, 12), pady=(6, 12))

        pv = tk.Frame(self.content, bg=BG)
        pv.pack(fill="x", padx=20, pady=(12, 10))
        self._label(
            pv, "preview>", fg=ACCENT2, fnt=(MONO, 8, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 0))
        self.preview_label = tk.Label(
            pv, text=section["sample"], bg=BG, fg=ACCENT,
            anchor="w", justify="left",
            font=(state["font"], state["size"],
                  *(["italic"] if state["italic"] else [])),
        )
        self.preview_label.pack(fill="x", padx=10, pady=(0, 8))

        self.font_combo.bind("<<ComboboxSelected>>", self._preview)
        self.size_combo.bind("<<ComboboxSelected>>", self._preview)
        self.size_combo.bind("<KeyRelease>", self._preview)
        self.weight_combo.bind("<<ComboboxSelected>>", self._preview)
        self.italic_var.trace_add("write", self._preview)

    def _build_shell(self):
        self._label(
            self.content, "> SYSTEM-WIDE (SegoeUI)", fg=ACCENT,
            fnt=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", padx=20, pady=(14, 0))
        self._label(
            self.content,
            "replaces Segoe UI at OS level: taskbar, start menu, settings,\n"
            "explorer and every app using Segoe UI follows this font.\n"
            "size is OS-managed here.",
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 8))

        form = tk.Frame(self.content, bg=PANEL2)
        form.pack(fill="x", padx=20, pady=4)

        self._label(
            form, "font", fg=ACCENT, fnt=(MONO, 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(12, 12))
        self.font_var = tk.StringVar()
        self.font_combo = ttk.Combobox(
            form, textvariable=self.font_var, values=self.fonts,
            state="readonly", width=38, font=(MONO, 10),
        )
        self.font_combo.grid(row=0, column=2, sticky="w", padx=(0, 12), pady=(12, 12))
        self.font_var.set(self.shell_font)
        self.font_combo.bind("<<ComboboxSelected>>", self._preview)

        self.size_var = tk.StringVar(value="9")
        self.weight_var = tk.StringVar(value="Regular (400)")
        self.italic_var = tk.BooleanVar(value=False)

        pv = tk.Frame(self.content, bg=BG)
        pv.pack(fill="x", padx=20, pady=(12, 10))
        seg = self.font_var.get() or "Segoe UI"
        self._label(
            pv, "preview>", fg=ACCENT2, fnt=(MONO, 8, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 0))
        self.preview_label = tk.Label(
            pv,
            text="Start menu - Taskbar - Settings\nC:\\Windows\\System32",
            bg=BG, fg=ACCENT, anchor="w", justify="left",
            font=(seg, 11),
        )
        self.preview_label.pack(fill="x", padx=10, pady=(0, 8))

    def _preview(self, *a):
        fname = self.font_var.get()
        if self.current_index == -1:
            self.preview_label.configure(font=(fname, 11))
            return
        try:
            sz = int(self.size_var.get())
        except ValueError:
            sz = 9
        sz = max(6, min(72, sz))
        wgt = self.weight_var.get()
        italic = self.italic_var.get()
        if wgt.startswith(("Bold", "Black", "Semibold")):
            fam = (fname, sz, "bold")
        elif italic:
            fam = (fname, sz, "italic")
        else:
            fam = (fname, sz)
        self.preview_label.configure(font=fam)

    def _save_controls(self, index):
        if index == -1:
            self._shell_font = self.font_var.get()
        else:
            section = self.sections[index]
            try:
                size = int(self.size_var.get())
            except ValueError:
                size = 9
            size = max(6, min(72, size))
            section["state"] = {
                "font": self.font_var.get(),
                "size": size,
                "weight": WEIGHTS.get(self.weight_var.get(), 400),
                "italic": bool(self.italic_var.get()),
            }

    # ---------- apply / reset ----------

    def _apply(self):
        self._save_controls(self.current_index)

        if not is_admin():
            messagebox.showerror(
                "ADMIN REQUIRED",
                "Run as administrator to override system fonts.",
            )
            return

        shell_font = self.shell_font
        if not font_installed(shell_font):
            messagebox.showerror("FONT NOT FOUND",
                                 f"'{shell_font}' is not installed.")
            return

        try:
            clear_registry_before_apply(shell_font)
            for section in self.sections:
                st = section["state"]
                key = section["key"]
                backup_value(winreg.HKEY_CURRENT_USER, WINDOW_METRICS_PATH,
                             key, BACKUP_WM)
                base = read_section_font(key)
                lf = {
                    **base,
                    "lfFaceName": st["font"],
                    "lfHeight": height_from_points(st["size"]),
                    "lfWeight": st["weight"],
                    "lfItalic": 1 if st["italic"] else 0,
                }
                write_reg_binary(WINDOW_METRICS_PATH, key, dict_to_logfont(lf))

            metrics = read_reg(WINDOW_METRICS_PATH, NONCLIENT_METRICS)
            if metrics and len(metrics) >= 504:
                for key, offset in NONCLIENT_LOG_FONT_OFFSETS.items():
                    section = next(
                        s for s in self.sections if s["key"] == key
                    )
                    st = section["state"]
                    base_data = metrics[offset:offset + LOGFONT_SIZE]
                    base = logfont_to_dict(base_data) or default_logfont()
                    lf = {
                        **base,
                        "lfFaceName": st["font"],
                        "lfHeight": height_from_points(st["size"]),
                        "lfWeight": st["weight"],
                        "lfItalic": 1 if st["italic"] else 0,
                    }
                    metrics = (
                        metrics[:offset] + dict_to_logfont(lf)
                        + metrics[offset + LOGFONT_SIZE:]
                    )
                write_reg_binary(WINDOW_METRICS_PATH, NONCLIENT_METRICS, metrics)

            if shell_font != "Segoe UI":
                for variant in SEGOE_VARIANTS:
                    cur = read_reg(FONT_SUBSTITUTES_PATH, variant,
                                   winreg.HKEY_LOCAL_MACHINE)
                    if cur != shell_font:
                        backup_value(winreg.HKEY_LOCAL_MACHINE,
                                     FONT_SUBSTITUTES_PATH, variant, BACKUP_SUB)
                        write_reg_string(FONT_SUBSTITUTES_PATH, variant,
                                         shell_font, winreg.HKEY_LOCAL_MACHINE)
            else:
                for key in _read_all_backup_values(BACKUP_SUB):
                    delete_reg_value(FONT_SUBSTITUTES_PATH, key,
                                     winreg.HKEY_LOCAL_MACHINE)
        except Exception as e:
            messagebox.showerror("ERROR", f"override failed:\n{e}")
            return

        broadcast_settings_change()
        messagebox.showinfo(
            "APPLIED",
            "Font override written to the system.\n"
            "Sign out and back in (or restart) to render everywhere.\n"
            "Use RESTORE to roll back anytime.",
        )

    def _reset_all(self):
        if not is_admin():
            messagebox.showerror("ADMIN REQUIRED",
                                 "Run the tool as administrator first.")
            return
        self._restore_backups()
        broadcast_settings_change()
        messagebox.showinfo(
            "RESTORED",
            "Default system fonts restored.\n"
            "Sign out and back in to finalize.",
        )

    def _restore_backups(self):
        def restore(root, target, hive):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as bk:
                    while True:
                        try:
                            name, data, rtype = winreg.EnumValue(bk)
                            if rtype == winreg.REG_NONE or data == b"":
                                delete_reg_value(target, name, hive)
                            else:
                                with winreg.OpenKey(
                                    hive, target, 0, winreg.KEY_SET_VALUE
                                ) as key:
                                    winreg.SetValueEx(key, name, 0, rtype, data)
                            winreg.DeleteValue(bk, name)
                        except OSError:
                            break
            except (FileNotFoundError, OSError):
                pass

        restore(BACKUP_WM, WINDOW_METRICS_PATH, winreg.HKEY_CURRENT_USER)
        restore(BACKUP_SUB, FONT_SUBSTITUTES_PATH, winreg.HKEY_LOCAL_MACHINE)
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, BACKUP_WM)
        except OSError:
            pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, BACKUP_SUB)
        except OSError:
            pass


def _read_all_backup_values(root):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as bk:
            i = 0
            while True:
                try:
                    name, _, _ = winreg.EnumValue(bk, i)
                    yield name
                    i += 1
                except OSError:
                    break
    except OSError:
        return


def clear_registry_before_apply(shell_font):
    """Wipe leftovers from previous sessions before applying:
    - old backup keys (so a fresh, accurate backup is taken now)
    - stale FontSubstitutes values left by an earlier apply of a
      different font (so the registry is spotless when we write).
    """
    for root in (BACKUP_WM, BACKUP_SUB):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, root)
        except OSError:
            pass
    for variant in SEGOE_VARIANTS:
        cur = read_reg(FONT_SUBSTITUTES_PATH, variant,
                       winreg.HKEY_LOCAL_MACHINE)
        if cur and cur != shell_font and cur != variant:
            delete_reg_value(FONT_SUBSTITUTES_PATH, variant,
                             winreg.HKEY_LOCAL_MACHINE)


if __name__ == "__main__":
    root = tk.Tk()
    root.configure(bg=BG)
    app = FontChangerApp(root)
    root.mainloop()
    app.rain.stop()