from __future__ import annotations

import ctypes
import json
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import winreg
except ImportError:
    winreg = None

APP_MODULE_DIR = Path(__file__).resolve().parent
if str(APP_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(APP_MODULE_DIR))

from app_metadata import AppInfo, load_app_info, resolve_metadata_file


def _find_python() -> str:
    """Retorna o executável Python do sistema.

    Quando empacotado como .exe pelo PyInstaller, sys.executable aponta para
    o próprio .exe, não para o Python. Nesse caso procura o interpretador no PATH.
    """
    if not getattr(sys, "frozen", False):
        return sys.executable  # modo normal: usa o Python que iniciou o script

    # Modo frozen: procura no PATH
    for candidate in ("python", "py", "python3"):
        found = shutil.which(candidate)
        if found:
            return found

    # Fallback: locais comuns de instalação no Windows
    for fallback in (
        Path(sys.executable).parent / "python.exe",   # pasta do .exe (pouco provável)
        Path.home() / "AppData" / "Local" / "Programs" / "Python" / "Python313" / "python.exe",
        Path("C:/Python313/python.exe"),
    ):
        if fallback.exists():
            return str(fallback)

    raise RuntimeError(
        "Python não encontrado no sistema.\n"
        "Instale o Python 3 em https://python.org e reinicie o Autoprproj."
    )

MODEL_TEMPLATE_YOUTUBE = "00_TEMPLATE_YOUTUBE.prproj"
MODEL_TEMPLATE_REELS = "00_TEMPLATE_REELS.prproj"


def _is_windows_dark_mode() -> bool:
    if not sys.platform.startswith("win") or winreg is None:
        return False

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return value == 0
    except Exception:
        return False


def _set_windows_app_mode(dark_mode: bool) -> None:
    if not sys.platform.startswith("win"):
        return

    try:
        uxtheme = ctypes.WinDLL("uxtheme")
        preferred_mode = 2 if dark_mode else 3

        set_preferred_app_mode = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)((135, uxtheme))
        flush_menu_themes = ctypes.WINFUNCTYPE(None)((136, uxtheme))

        set_preferred_app_mode(preferred_mode)
        flush_menu_themes()
    except Exception:
        pass


def _apply_native_window_theme(window: tk.Misc, dark_mode: bool) -> None:
    if not sys.platform.startswith("win"):
        return

    try:
        window.update_idletasks()
        hwnd = ctypes.c_void_p(window.winfo_id())
        value = ctypes.c_int(1 if dark_mode else 0)
        dwmapi = ctypes.WinDLL("dwmapi")

        for attribute in (20, 19):
            result = dwmapi.DwmSetWindowAttribute(
                hwnd,
                ctypes.c_uint(attribute),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if result == 0:
                break

        try:
            uxtheme = ctypes.WinDLL("uxtheme")
            allow_dark_mode_for_window = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_bool)((133, uxtheme))
            allow_dark_mode_for_window(hwnd, dark_mode)
        except Exception:
            pass
    except Exception:
        pass


class SplashScreen:
    def __init__(self, root: tk.Tk, app_info: AppInfo, logo_png: Path, logo_ico: Path) -> None:
        self.root = root
        self.app_info = app_info
        self.logo_png = logo_png
        self.logo_ico = logo_ico
        self.log_lines: list[str] = []

        self.colors = {
            "bg": "#101014",
            "panel": "#18181E",
            "panel_alt": "#21212A",
            "text": "#F3F4F7",
            "muted": "#A4A8B3",
            "accent": "#6E4DFF",
            "accent_soft": "#9C89FF",
            "border": "#2E3340",
        }

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.configure(bg=self.colors["bg"])
        self.win.attributes("-topmost", True)
        self._center_window(660, 440)

        try:
            if self.logo_ico.exists():
                self.win.iconbitmap(str(self.logo_ico))
        except Exception:
            pass

        self._build_progress_style()
        self._build_layout()

    def _center_window(self, width: int, height: int) -> None:
        screen_width = self.win.winfo_screenwidth()
        screen_height = self.win.winfo_screenheight()
        x = max((screen_width - width) // 2, 0)
        y = max((screen_height - height) // 2, 0)
        self.win.geometry(f"{width}x{height}+{x}+{y}")

    def _build_progress_style(self) -> None:
        style = ttk.Style(self.win)
        style.theme_use("clam")
        style.configure(
            "Splash.Horizontal.TProgressbar",
            troughcolor=self.colors["panel_alt"],
            background=self.colors["accent"],
            darkcolor=self.colors["accent"],
            lightcolor=self.colors["accent_soft"],
            bordercolor=self.colors["panel_alt"],
            thickness=10,
        )

    def _build_layout(self) -> None:
        shell = tk.Frame(
            self.win,
            bg=self.colors["panel"],
            highlightbackground=self.colors["border"],
            highlightthickness=1,
            bd=0,
        )
        shell.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Frame(shell, bg=self.colors["accent"], height=6).pack(fill="x")

        content = tk.Frame(shell, bg=self.colors["panel"], padx=28, pady=24)
        content.pack(fill="both", expand=True)

        top = tk.Frame(content, bg=self.colors["panel"])
        top.pack(fill="x")

        if self.logo_png.exists():
            try:
                self.logo_image = tk.PhotoImage(file=str(self.logo_png)).subsample(7, 7)
                tk.Label(top, image=self.logo_image, bg=self.colors["panel"]).pack(side="left", padx=(0, 16))
            except Exception:
                self.logo_image = None

        identity = tk.Frame(top, bg=self.colors["panel"])
        identity.pack(side="left", fill="x", expand=True)

        tk.Label(
            identity,
            text=self.app_info.name,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 24),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            identity,
            text=f"Versao {self.app_info.version}   •   Atualizado em {self.app_info.last_update}",
            bg=self.colors["panel"],
            fg=self.colors["accent_soft"],
            font=("Segoe UI Semibold", 10),
            anchor="w",
        ).pack(anchor="w", pady=(2, 8))
        tk.Label(
            identity,
            text=self.app_info.description,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            justify="left",
            anchor="w",
        ).pack(anchor="w")

        meta = tk.Frame(content, bg=self.colors["panel_alt"], padx=16, pady=12)
        meta.pack(fill="x", pady=(18, 16))
        tk.Label(
            meta,
            text=f"Desenvolvedor: {self.app_info.developer_name}",
            bg=self.colors["panel_alt"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 10),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            meta,
            text=f"Email: {self.app_info.developer_email}    •    Pix: {self.app_info.developer_pix}",
            bg=self.colors["panel_alt"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        self.status_var = tk.StringVar(value="Preparando inicializacao...")
        self.detail_var = tk.StringVar(value="Aguarde enquanto o ambiente e carregado.")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.percent_var = tk.StringVar(value="0%")

        status_row = tk.Frame(content, bg=self.colors["panel"])
        status_row.pack(fill="x")
        tk.Label(
            status_row,
            textvariable=self.status_var,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 11),
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
        tk.Label(
            status_row,
            textvariable=self.percent_var,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Consolas", 10),
            anchor="e",
        ).pack(side="right")

        tk.Label(
            content,
            textvariable=self.detail_var,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(4, 10))

        ttk.Progressbar(
            content,
            style="Splash.Horizontal.TProgressbar",
            orient="horizontal",
            mode="determinate",
            maximum=100.0,
            variable=self.progress_var,
        ).pack(fill="x")

        files_panel = tk.Frame(content, bg="#131319", padx=14, pady=12)
        files_panel.pack(fill="both", expand=True, pady=(16, 0))
        tk.Label(
            files_panel,
            text="Arquivos e componentes carregados",
            bg="#131319",
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 10),
            anchor="w",
        ).pack(fill="x")

        self.log_text = tk.Text(
            files_panel,
            height=6,
            bg="#131319",
            fg=self.colors["muted"],
            insertbackground=self.colors["text"],
            relief="flat",
            borderwidth=0,
            padx=0,
            pady=6,
            font=("Consolas", 9),
            wrap="word",
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True)

    def update_progress(self, percent: int, status: str, detail: str = "") -> None:
        bounded = max(0, min(percent, 100))
        self.progress_var.set(float(bounded))
        self.status_var.set(status)
        self.percent_var.set(f"{bounded}%")

        if detail:
            self.detail_var.set(detail)
            self._append_log(detail)

        self.win.update_idletasks()

    def _append_log(self, detail: str) -> None:
        cleaned = detail.strip()
        if not cleaned:
            return

        self.log_lines.append(f"• {self._shorten_path(cleaned)}")
        self.log_lines = self.log_lines[-6:]

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("1.0", "\n".join(self.log_lines))
        self.log_text.configure(state="disabled")

    def _shorten_path(self, value: str) -> str:
        if len(value) <= 84:
            return value
        return f"...{value[-81:]}"

    def destroy(self) -> None:
        if self.win.winfo_exists():
            self.win.destroy()


class ContentFactoryApp(tk.Tk):
    """Aplicativo visual para criar estrutura base e novos projetos de video."""

    def __init__(self) -> None:
        super().__init__()
        self.withdraw()
        self.metadata_file = resolve_metadata_file()
        self.app_info = load_app_info()
        self.system_dark_mode = True
        _set_windows_app_mode(self.system_dark_mode)
        self.title(self.app_info.name)
        self._apply_initial_window_size()

        self._configure_runtime_paths()
        self.startup_splash = SplashScreen(self, self.app_info, self.logo_png, self.logo_ico)
        self._startup_step(8, "Carregando metadados do aplicativo", self.metadata_file)
        self._startup_step(14, "Verificando scripts principais", self.setup_script)
        self._startup_step(18, "Verificando scripts principais", self.project_script)
        self._startup_step(22, "Verificando scripts principais", self.model_script)

        # Garante a estrutura completa premiere/TYPE/{PROJECT,AUDIO,FOOTAGE,THUMB}.
        for _ptype in ("YOUTUBE", "REELS"):
            for _psub in ("PROJECT", "AUDIO", "FOOTAGE", "THUMB"):
                (self.model_assets_root / _ptype / _psub).mkdir(parents=True, exist_ok=True)
        self.app_logo_image: tk.PhotoImage | None = None
        self.project_file_groups: dict[str, list[str]] = {
            "main": [],
            "insert": [],
            "images": [],
            "audio": [],
        }

        self._configure_app_icon()
        self._startup_step(30, "Carregando identidade visual", self.logo_png)

        self._build_theme()
        self._startup_step(46, "Aplicando tema e componentes visuais", self.logo_ico)
        self._build_menubar()
        self._startup_step(60, "Registrando comandos da interface", self.config_file)
        self._build_layout()
        self._startup_step(78, "Montando o workspace principal", self.seed_template_youtube_file)
        self._startup_step(86, "Montando o workspace principal", self.seed_template_reels_file)
        self._startup_step(94, "Verificando projeto modelo e assets", self.model_assets_root)
        self.deiconify()
        self.update_idletasks()
        self.state("zoomed")
        self.after(0, self._apply_system_window_theme)
        self.after(180, self._finish_startup)

    def _configure_runtime_paths(self) -> None:
        # Quando empacotado pelo PyInstaller (frozen), os arquivos de dados ficam
        # em sys._MEIPASS e o .exe fica em sys.executable. Scripts Python são
        # extraídos em _MEIPASS/scripts; assets em _MEIPASS/assets.
        # No modo normal (.pyw), a estrutura é: app/ scripts/ assets/ na raiz.
        frozen = getattr(sys, "frozen", False)
        if frozen:
            _data_root = Path(sys._MEIPASS)  # type: ignore[attr-defined]
            _exe_dir = Path(sys.executable).resolve().parent
            self.app_dir = _exe_dir
            self.project_root = _exe_dir
            self.setup_script = _data_root / "scripts" / "setup_content_factory.py"
            self.project_script = _data_root / "scripts" / "create_project.py"
            self.model_script = _data_root / "scripts" / "set_project_model.py"
            self.config_file = _exe_dir / "config" / ".content_factory_gui.json"
            self.logo_png = _data_root / "assets" / "icons" / "icone_autoprproj.png"
            self.logo_ico = _data_root / "assets" / "icons" / "autoprproj_icon.ico"
            self.seed_template_youtube_file = _exe_dir / "templates" / "premiere" / "YOUTUBE" / "PROJECT" / MODEL_TEMPLATE_YOUTUBE
            self.seed_template_reels_file = _exe_dir / "templates" / "premiere" / "REELS" / "PROJECT" / MODEL_TEMPLATE_REELS
            self.model_templates_root = _exe_dir / "templates"
            self.model_assets_root = _exe_dir / "templates" / "premiere"
            exe_plugin_dir = _exe_dir / "plugin" / "Autoprproj"
            data_plugin_dir = _data_root / "plugin" / "Autoprproj"
            self.uxp_plugin_source = exe_plugin_dir if exe_plugin_dir.exists() else data_plugin_dir
            return

        self.app_dir = Path(__file__).resolve().parent
        self.project_root = self.app_dir.parent
        self.setup_script = self.project_root / "scripts" / "setup_content_factory.py"
        self.project_script = self.project_root / "scripts" / "create_project.py"
        self.model_script = self.project_root / "scripts" / "set_project_model.py"
        self.config_file = self.project_root / "config" / ".content_factory_gui.json"
        self.logo_png = self.project_root / "assets" / "icons" / "icone_autoprproj.png"
        self.logo_ico = self.project_root / "assets" / "icons" / "autoprproj_icon.ico"
        self.seed_template_youtube_file = self.project_root / "templates" / "premiere" / "YOUTUBE" / "PROJECT" / MODEL_TEMPLATE_YOUTUBE
        self.seed_template_reels_file = self.project_root / "templates" / "premiere" / "REELS" / "PROJECT" / MODEL_TEMPLATE_REELS
        self.model_templates_root = self.project_root / "templates"
        self.model_assets_root = self.project_root / "templates" / "premiere"
        self.uxp_plugin_source = self.project_root / "plugin" / "Autoprproj"

    def _startup_step(self, percent: int, status: str, item: Path | str | None = None) -> None:
        if self.startup_splash is None:
            return

        detail = ""
        if item is not None:
            if isinstance(item, Path):
                try:
                    detail = str(item.relative_to(self.project_root))
                except Exception:
                    detail = str(item)
            else:
                detail = item

        self.startup_splash.update_progress(percent, status, detail)

    def _finish_startup(self) -> None:
        self._startup_step(100, "Inicializacao concluida", self.project_root)
        if self.startup_splash is not None:
            self.startup_splash.destroy()
            self.startup_splash = None

    def _apply_initial_window_size(self) -> None:
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = max(1260, min(int(screen_width * 0.86), 1680))
        height = max(860, min(int(screen_height * 0.88), 1080))
        self.geometry(f"{width}x{height}")
        self.minsize(1180, 820)

    def _configure_app_icon(self) -> None:
        # Define AppUserModelID no Windows para melhorar identidade na taskbar.
        if sys.platform.startswith("win"):
            try:
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("autoprproj.content.factory")
            except Exception:
                pass

        # Prioriza .ico para melhor compatibilidade; usa PNG como fallback.
        try:
            if self.logo_ico.exists():
                self.iconbitmap(default=str(self.logo_ico))
        except Exception:
            pass

        try:
            if self.logo_png.exists():
                self.app_logo_image = tk.PhotoImage(file=str(self.logo_png))
                self.iconphoto(True, self.app_logo_image)
        except Exception:
            pass

    def _apply_system_window_theme(self) -> None:
        _set_windows_app_mode(self.system_dark_mode)
        _apply_native_window_theme(self, self.system_dark_mode)

    def _build_theme(self) -> None:
        self.colors = {
            "bg": "#1A1A1D",
            "panel": "#232329",
            "panel_alt": "#2B2B33",
            "text": "#F1F1F3",
            "muted": "#A8A8B5",
            "accent": "#6E4DFF",
            "accent_hover": "#7E62FF",
            "danger": "#D94F4F",
            "input": "#30303A",
            "border": "#3E3E4D",
        }

        self.configure(bg=self.colors["bg"])

        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=self.colors["bg"])
        style.configure("Card.TFrame", background=self.colors["panel"], relief="flat")
        style.configure("Header.TLabel", background=self.colors["bg"], foreground=self.colors["text"], font=("Segoe UI Semibold", 22))
        style.configure("Sub.TLabel", background=self.colors["bg"], foreground=self.colors["muted"], font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background=self.colors["panel"], foreground=self.colors["text"], font=("Segoe UI Semibold", 13))
        style.configure("CardText.TLabel", background=self.colors["panel"], foreground=self.colors["muted"], font=("Segoe UI", 10))
        style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["text"], font=("Segoe UI", 10))
        style.configure(
            "TEntry",
            fieldbackground=self.colors["input"],
            background=self.colors["input"],
            foreground=self.colors["text"],
            bordercolor=self.colors["border"],
            lightcolor=self.colors["border"],
            darkcolor=self.colors["border"],
            insertcolor=self.colors["text"],
            padding=7,
        )
        style.map("TEntry", fieldbackground=[("focus", self.colors["panel_alt"])])
        style.configure(
            "TCombobox",
            fieldbackground=self.colors["input"],
            background=self.colors["input"],
            foreground=self.colors["text"],
            arrowcolor=self.colors["text"],
            bordercolor=self.colors["border"],
            lightcolor=self.colors["border"],
            darkcolor=self.colors["border"],
            padding=6,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", self.colors["input"]), ("!disabled", self.colors["input"])],
            background=[("readonly", self.colors["input"])],
            foreground=[("readonly", self.colors["text"])],
            selectbackground=[("readonly", self.colors["input"])],
            selectforeground=[("readonly", self.colors["text"])],
        )

        # Mantem o dropdown do combobox com o mesmo tema escuro.
        self.option_add("*TCombobox*Listbox.background", self.colors["panel_alt"])
        self.option_add("*TCombobox*Listbox.foreground", self.colors["text"])
        self.option_add("*TCombobox*Listbox.selectBackground", self.colors["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

        style.configure(
            "Primary.TButton",
            background=self.colors["accent"],
            foreground="#FFFFFF",
            borderwidth=0,
            focusthickness=0,
            padding=(14, 9),
            font=("Segoe UI Semibold", 10),
        )
        style.map(
            "Primary.TButton",
            background=[("active", self.colors["accent_hover"]), ("pressed", self.colors["accent_hover"])],
        )

        style.configure(
            "Secondary.TButton",
            background=self.colors["panel_alt"],
            foreground=self.colors["text"],
            borderwidth=0,
            focusthickness=0,
            padding=(12, 8),
            font=("Segoe UI", 10),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#383846"), ("pressed", "#3F3F4E")],
        )

        style.configure("TCheckbutton", background=self.colors["panel"], foreground=self.colors["text"], font=("Segoe UI", 10))
        style.configure(
            "Load.Horizontal.TProgressbar",
            background=self.colors["accent"],
            troughcolor=self.colors["input"],
            bordercolor=self.colors["border"],
            lightcolor=self.colors["accent_hover"],
            darkcolor=self.colors["accent"],
            thickness=12,
        )

    def _build_menubar(self) -> None:
        _set_windows_app_mode(True)
        menubar = tk.Menu(
            self,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            activebackground=self.colors["accent"],
            activeforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
        )
        plugins_menu = tk.Menu(
            menubar,
            tearoff=False,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            activebackground=self.colors["accent"],
            activeforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
        )
        plugins_menu.add_command(
            label="Abrir plugin no UXP Developer Tools",
            command=self._open_uxp_plugin_from_menu,
        )
        menubar.add_cascade(label="Plugins", menu=plugins_menu)

        help_menu = tk.Menu(
            menubar,
            tearoff=False,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            activebackground=self.colors["accent"],
            activeforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
        )
        help_menu.add_command(label=f"Sobre o {self.app_info.name}", command=self._show_about)
        menubar.add_cascade(label="Ajuda", menu=help_menu)
        self.config(menu=menubar)

    def _is_running_as_admin(self) -> bool:
        if not sys.platform.startswith("win"):
            return False
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def _find_uxp_developer_tools_executable(self) -> Path | None:
        """Tenta localizar o executavel do Adobe UXP Developer Tools no Windows."""
        candidates: list[Path] = []

        local_programs = Path.home() / "AppData" / "Local" / "Programs"
        candidates.extend(
            [
                Path("C:/Program Files/Adobe/Adobe UXP Developer Tools/Adobe UXP Developer Tools.exe"),
                Path("C:/Program Files (x86)/Adobe/Adobe UXP Developer Tools/Adobe UXP Developer Tools.exe"),
                local_programs / "Adobe UXP Developer Tool" / "Adobe UXP Developer Tool.exe",
                local_programs / "Adobe UXP Developer Tool" / "Adobe UXP Developer Tools.exe",
                Path("C:/Program Files/Adobe/Adobe UXP Developer Tool/Adobe UXP Developer Tool.exe"),
                Path("C:/Program Files/Adobe/Adobe UXP Developer Tool/Adobe UXP Developer Tools.exe"),
                Path("C:/Program Files/Adobe/UXP Developer Tool/UXP Developer Tool.exe"),
                Path("C:/Program Files (x86)/Adobe/Adobe UXP Developer Tool/Adobe UXP Developer Tool.exe"),
            ]
        )

        for name in (
            "Adobe UXP Developer Tool.exe",
            "Adobe UXP Developer Tools.exe",
            "UXP Developer Tool.exe",
        ):
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))

        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                return candidate

        return None

    def _open_uxp_plugin_workflow(self) -> tuple[bool, str]:
        if not self.uxp_plugin_source.exists() or not self.uxp_plugin_source.is_dir():
            return False, f"Pasta do plugin UXP nao encontrada: {self.uxp_plugin_source}"

        self._open_folder_in_explorer(self.uxp_plugin_source)
        uxp_tool = self._find_uxp_developer_tools_executable()

        if uxp_tool is None:
            return False, (
                "Pasta do plugin aberta.\n\n"
                "Adobe UXP Developer Tools nao encontrado neste computador.\n"
                "Instale o Adobe UXP Developer Tools para carregar o plugin, "
                "arraste o manifest.json da pasta do plugin e execute no Premiere."
            )

        try:
            subprocess.Popen([str(uxp_tool)])
        except Exception as exc:
            return False, f"Pasta do plugin aberta, mas nao foi possivel iniciar o Adobe UXP Developer Tools: {exc}"

        return True, "Pasta do plugin aberta e Adobe UXP Developer Tools iniciado."

    def _open_uxp_plugin_from_menu(self) -> None:
        ok, message = self._open_uxp_plugin_workflow()
        if ok:
            self._log(f"[PLUGIN] {message}")
            messagebox.showinfo(
                "Plugins",
                "Pasta do plugin aberta e Adobe UXP Developer Tools iniciado.\n\n"
                "Agora arraste o manifest.json da pasta do plugin para o UXP Developer Tools.",
            )
        else:
            self._log(f"[PLUGIN][WARN] {message}")
            if "nao encontrado" in message.lower():
                messagebox.showwarning("Plugins", message)
            else:
                messagebox.showerror("Plugins", message)

    def _show_about(self) -> None:
        win = tk.Toplevel(self)
        win.title(f"Sobre — {self.app_info.name}")
        win.geometry("460x420")
        win.resizable(False, False)
        win.configure(bg=self.colors["bg"])
        win.transient(self)
        win.grab_set()

        # Centraliza sobre a janela principal.
        self.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() - 460) // 2
        y = self.winfo_y() + (self.winfo_height() - 420) // 2
        win.geometry(f"460x420+{x}+{y}")

        # Tenta carregar icone na janela Sobre.
        try:
            if self.logo_ico.exists():
                win.iconbitmap(str(self.logo_ico))
        except Exception:
            pass

        self.after(0, lambda: _apply_native_window_theme(win, self.system_dark_mode))

        outer = tk.Frame(win, bg=self.colors["bg"])
        outer.pack(fill="both", expand=True, padx=28, pady=24)

        # Logo sutil no topo.
        if self.logo_png.exists():
            try:
                about_logo = tk.PhotoImage(file=str(self.logo_png)).subsample(8, 8)
                win._about_logo = about_logo  # evita garbage collection.
                tk.Label(outer, image=about_logo, bg=self.colors["bg"]).pack(pady=(0, 10))
            except Exception:
                pass

        # Nome e versao.
        tk.Label(
            outer, text=self.app_info.name,
            bg=self.colors["bg"], fg=self.colors["text"],
            font=("Segoe UI Semibold", 20),
        ).pack()
        tk.Label(
            outer, text=f"Versao  {self.app_info.version}",
            bg=self.colors["bg"], fg=self.colors["accent"],
            font=("Segoe UI", 10),
        ).pack(pady=(2, 0))
        tk.Label(
            outer, text=f"Ultima atualizacao: {self.app_info.last_update}",
            bg=self.colors["bg"], fg=self.colors["muted"],
            font=("Segoe UI", 9),
        ).pack(pady=(2, 12))

        # Descricao.
        tk.Label(
            outer, text=self.app_info.description,
            bg=self.colors["bg"], fg=self.colors["muted"],
            font=("Segoe UI", 10), justify="center",
        ).pack(pady=(0, 16))

        # Separador.
        tk.Frame(outer, bg=self.colors["border"], height=1).pack(fill="x", pady=(0, 16))

        # Bloco do desenvolvedor.
        dev_frame = tk.Frame(outer, bg=self.colors["panel"], padx=18, pady=14)
        dev_frame.pack(fill="x")

        def _row(label: str, value: str, clickable: bool = False) -> None:
            row = tk.Frame(dev_frame, bg=self.colors["panel"])
            row.pack(fill="x", pady=3)
            tk.Label(
                row, text=label,
                bg=self.colors["panel"], fg=self.colors["muted"],
                font=("Segoe UI", 9), width=14, anchor="w",
            ).pack(side="left")
            color = self.colors["accent"] if clickable else self.colors["text"]
            lbl = tk.Label(
                row, text=value,
                bg=self.colors["panel"], fg=color,
                font=("Segoe UI", 9, "underline" if clickable else ""),
                anchor="w", cursor="hand2" if clickable else "",
            )
            lbl.pack(side="left")
            if clickable:
                lbl.bind("<Button-1>", lambda _e, v=value: webbrowser.open(f"mailto:{v}"))

        _row("Desenvolvedor", self.app_info.developer_name)
        _row("Email", self.app_info.developer_email, clickable=True)
        _row("Pix", self.app_info.developer_pix)

        # Botao fechar.
        tk.Button(
            outer,
            text="Fechar",
            command=win.destroy,
            bg=self.colors["accent"],
            fg="#FFFFFF",
            activebackground=self.colors["accent_hover"],
            activeforeground="#FFFFFF",
            relief="flat",
            padx=24, pady=7,
            font=("Segoe UI Semibold", 10),
            cursor="hand2",
            bd=0,
        ).pack(pady=(18, 0))

    def _build_layout(self) -> None:
        container = ttk.Frame(self, padding=(24, 18, 24, 18), style="TFrame")
        container.pack(fill="both", expand=True)

        header = ttk.Frame(container, style="TFrame")
        header.pack(fill="x", pady=(0, 14))
        header_left = ttk.Frame(header, style="TFrame")
        header_left.pack(side="left", fill="x", expand=True)

        ttk.Label(header_left, text=self.app_info.name, style="Header.TLabel").pack(anchor="w")

        if self.logo_png.exists():
            try:
                logo_img = tk.PhotoImage(file=str(self.logo_png)).subsample(10, 10)
                self.header_logo_image = logo_img
                tk.Label(
                    header,
                    image=self.header_logo_image,
                    bg=self.colors["bg"],
                    bd=0,
                    highlightthickness=0,
                ).pack(side="right", anchor="e")
            except Exception:
                pass

        ttk.Label(
            header_left,
            text="Crie estrutura completa e novos projetos sem usar terminal.",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        dashboard_host = ttk.Frame(container, style="TFrame")
        dashboard_host.pack(fill="both", expand=True)
        dashboard_host.columnconfigure(0, weight=1)
        dashboard_host.rowconfigure(0, weight=1)

        self.dashboard_canvas = tk.Canvas(
            dashboard_host,
            bg=self.colors["bg"],
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        dashboard_scrollbar = ttk.Scrollbar(
            dashboard_host,
            orient="vertical",
            command=self.dashboard_canvas.yview,
        )
        self.dashboard_canvas.configure(yscrollcommand=dashboard_scrollbar.set)
        self.dashboard_canvas.grid(row=0, column=0, sticky="nsew")
        dashboard_scrollbar.grid(row=0, column=1, sticky="ns")

        dashboard_content = ttk.Frame(self.dashboard_canvas, style="TFrame")
        self.dashboard_window = self.dashboard_canvas.create_window((0, 0), window=dashboard_content, anchor="nw")
        dashboard_content.bind(
            "<Configure>",
            lambda _event: self.dashboard_canvas.configure(scrollregion=self.dashboard_canvas.bbox("all")),
        )
        self.dashboard_canvas.bind("<Configure>", self._resize_dashboard_content)
        self.dashboard_canvas.bind("<Enter>", self._bind_dashboard_mousewheel)
        self.dashboard_canvas.bind("<Leave>", self._unbind_dashboard_mousewheel)

        cards = ttk.Frame(dashboard_content, style="TFrame")
        cards.pack(fill="both", expand=True)
        cards.columnconfigure(0, weight=4, minsize=360)
        cards.columnconfigure(1, weight=7, minsize=620)

        self._build_setup_card(cards, row=0, column=0, padx=(0, 10), pady=(0, 10))
        self._build_project_card(cards, row=0, column=1, rowspan=2, padx=(10, 0), pady=(0, 0))
        self._build_model_card(cards, row=1, column=0, padx=(0, 10), pady=(10, 0))

        output_frame = ttk.Frame(container, style="Card.TFrame", padding=14)
        output_frame.pack(fill="x", pady=(14, 0))
        ttk.Label(output_frame, text="Saida", style="CardTitle.TLabel").pack(anchor="w")

        output_body = ttk.Frame(output_frame, style="Card.TFrame")
        output_body.pack(fill="both", expand=True, pady=(8, 0))

        self.output = tk.Text(
            output_body,
            height=10,
            bg="#17171B",
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            relief="flat",
            padx=10,
            pady=10,
            font=("Consolas", 10),
            wrap="word",
        )
        output_scrollbar = ttk.Scrollbar(output_body, orient="vertical", command=self.output.yview)
        self.output.configure(yscrollcommand=output_scrollbar.set)
        self.output.pack(side="left", fill="x", expand=True)
        output_scrollbar.pack(side="right", fill="y")
        self._log("Aplicativo pronto.")

    def _resize_dashboard_content(self, event: tk.Event) -> None:
        self.dashboard_canvas.itemconfigure(self.dashboard_window, width=event.width)

    def _bind_dashboard_mousewheel(self, _event: tk.Event) -> None:
        self.bind_all("<MouseWheel>", self._on_dashboard_mousewheel)

    def _unbind_dashboard_mousewheel(self, _event: tk.Event) -> None:
        self.unbind_all("<MouseWheel>")

    def _on_dashboard_mousewheel(self, event: tk.Event) -> None:
        if getattr(event, "delta", 0):
            self.dashboard_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _build_setup_card(
        self,
        parent: ttk.Frame,
        *,
        row: int,
        column: int,
        padx: tuple[int, int] = (0, 0),
        pady: tuple[int, int] = (0, 0),
        rowspan: int = 1,
    ) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(row=row, column=column, rowspan=rowspan, sticky="nsew", padx=padx, pady=pady)

        ttk.Label(card, text="Criar toda a estrutura de producao do zero", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            card,
            text="Selecione uma pasta base. O programa criara CONTENT_FACTORY dentro dela.",
            style="CardText.TLabel",
        ).pack(anchor="w", pady=(6, 12))

        self.setup_base_var = tk.StringVar(value=str(Path.home()))
        line = ttk.Frame(card, style="Card.TFrame")
        line.pack(fill="x")
        setup_entry = ttk.Entry(line, textvariable=self.setup_base_var)
        setup_entry.pack(side="left", fill="x", expand=True)
        setup_entry.bind("<Return>", self._on_enter_setup)
        ttk.Button(line, text="Escolher pasta", style="Secondary.TButton", command=self._choose_setup_base).pack(side="left", padx=(8, 0))

        ttk.Button(
            card,
            text="Criar Estrutura",
            style="Primary.TButton",
            command=self._run_setup_structure,
        ).pack(anchor="w", pady=(12, 0))

    def _build_project_card(
        self,
        parent: ttk.Frame,
        *,
        row: int,
        column: int,
        padx: tuple[int, int] = (0, 0),
        pady: tuple[int, int] = (0, 0),
        rowspan: int = 1,
    ) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(row=row, column=column, rowspan=rowspan, sticky="nsew", padx=padx, pady=pady)

        ttk.Label(card, text="Criar novo projeto", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            card,
            text="Defina tipo do projeto e nome. A pasta CONTENT_FACTORY e detectada automaticamente.",
            style="CardText.TLabel",
        ).pack(anchor="w", pady=(6, 12))

        self.project_type_var = tk.StringVar(value="Reels")
        self.project_name_var = tk.StringVar()
        self.open_after_var = tk.BooleanVar(value=True)
        self.main_files_var = tk.StringVar(value="Nenhum arquivo selecionado")
        self.insert_files_var = tk.StringVar(value="Nenhum arquivo selecionado")
        self.image_files_var = tk.StringVar(value="Nenhum arquivo selecionado")
        self.audio_files_var = tk.StringVar(value="Nenhum arquivo selecionado")

        resolved_base = self._resolve_content_factory_path()
        base_text = str(resolved_base) if resolved_base is not None else "CONTENT_FACTORY nao encontrado"
        self.project_base_info_var = tk.StringVar(value=f"Base detectada: {base_text}")
        ttk.Label(
            card,
            textvariable=self.project_base_info_var,
            style="CardText.TLabel",
            justify="left",
            wraplength=640,
        ).pack(anchor="w", fill="x")

        controls = ttk.Frame(card, style="Card.TFrame")
        controls.pack(fill="x", pady=(10, 0))

        ttk.Label(controls, text="Tipo").grid(row=0, column=0, sticky="w")
        type_combo = ttk.Combobox(
            controls,
            textvariable=self.project_type_var,
            values=("Reels", "YouTube"),
            state="readonly",
            width=14,
        )
        type_combo.grid(row=1, column=0, sticky="w", pady=(4, 0))

        ttk.Label(controls, text="Nome do projeto").grid(row=0, column=1, sticky="w", padx=(16, 0))
        project_name_entry = ttk.Entry(controls, textvariable=self.project_name_var)
        project_name_entry.grid(row=1, column=1, sticky="ew", padx=(16, 0), pady=(4, 0))
        project_name_entry.bind("<Return>", self._on_enter_project)
        controls.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            card,
            text="Abrir projeto no Premiere apos criar",
            variable=self.open_after_var,
        ).pack(anchor="w", pady=(12, 0))

        self.open_uxp_workflow_on_project_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            card,
            text="Abrir pasta do plugin e UXP Developer Tools ao concluir",
            variable=self.open_uxp_workflow_on_project_var,
        ).pack(anchor="w", pady=(8, 0))

        files_frame = ttk.Frame(card, style="Card.TFrame")
        files_frame.pack(fill="x", pady=(14, 0))
        ttk.Label(files_frame, text="Arquivos para importar no projeto", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            files_frame,
            text="Selecione multiplos arquivos. Eles serao movidos para as pastas corretas do projeto.",
            style="CardText.TLabel",
        ).pack(anchor="w", pady=(4, 10))
        selectors_grid = ttk.Frame(files_frame, style="Card.TFrame")
        selectors_grid.pack(fill="x")
        selectors_grid.columnconfigure(0, weight=1)
        selectors_grid.columnconfigure(1, weight=1)

        self._build_file_selector_row(
            selectors_grid,
            "Video principal",
            self.main_files_var,
            lambda: self._choose_project_files("main", "Selecione o video principal"),
            lambda: self._clear_project_files("main"),
            row=0,
            column=0,
            padx=(0, 10),
        )
        self._build_file_selector_row(
            selectors_grid,
            "Videos para insercoes",
            self.insert_files_var,
            lambda: self._choose_project_files("insert", "Selecione os videos para insercoes"),
            lambda: self._clear_project_files("insert"),
            row=0,
            column=1,
            padx=(10, 0),
        )
        self._build_file_selector_row(
            selectors_grid,
            "Imagens",
            self.image_files_var,
            lambda: self._choose_project_files("images", "Selecione as imagens"),
            lambda: self._clear_project_files("images"),
            row=1,
            column=0,
            padx=(0, 10),
        )
        self._build_file_selector_row(
            selectors_grid,
            "Sons e trilhas sonoras",
            self.audio_files_var,
            lambda: self._choose_project_files("audio", "Selecione sons e trilhas sonoras"),
            lambda: self._clear_project_files("audio"),
            row=1,
            column=1,
            padx=(10, 0),
        )

        ttk.Button(
            card,
            text="Criar Projeto",
            style="Primary.TButton",
            command=self._run_create_project,
        ).pack(anchor="w", pady=(14, 0))

    def _build_model_card(
        self,
        parent: ttk.Frame,
        *,
        row: int,
        column: int,
        padx: tuple[int, int] = (0, 0),
        pady: tuple[int, int] = (0, 0),
        rowspan: int = 1,
    ) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(row=row, column=column, rowspan=rowspan, sticky="nsew", padx=padx, pady=pady)

        ttk.Label(card, text="Definir projeto modelo", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            card,
            text="Escolha um projeto existente para substituir o modelo padrao de YouTube ou Reels. O ultimo modelo anterior sera salvo em Backup.",
            style="CardText.TLabel",
            justify="left",
            wraplength=360,
        ).pack(anchor="w", fill="x", pady=(6, 12))

        self.model_project_folder_var = tk.StringVar(value="")
        self.model_type_var = tk.StringVar(value="Reels")

        folder_line = ttk.Frame(card, style="Card.TFrame")
        folder_line.pack(fill="x")
        ttk.Entry(folder_line, textvariable=self.model_project_folder_var).pack(side="left", fill="x", expand=True)
        ttk.Button(
            folder_line,
            text="Escolher projeto",
            style="Secondary.TButton",
            command=self._choose_model_project_folder,
        ).pack(side="left", padx=(8, 0))

        model_controls = ttk.Frame(card, style="Card.TFrame")
        model_controls.pack(fill="x", pady=(10, 0))
        ttk.Label(model_controls, text="Tipo do modelo").grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            model_controls,
            textvariable=self.model_type_var,
            values=("Reels", "YouTube"),
            state="readonly",
            width=14,
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        ttk.Button(
            card,
            text="Definir como Modelo",
            style="Primary.TButton",
            command=self._run_set_project_model,
        ).pack(anchor="w", pady=(14, 0))

    def _build_file_selector_row(
        self,
        parent: ttk.Frame,
        label_text: str,
        summary_var: tk.StringVar,
        choose_command: object,
        clear_command: object,
        *,
        row: int,
        column: int,
        padx: tuple[int, int] = (0, 0),
    ) -> None:
        tile = ttk.Frame(parent, style="Card.TFrame")
        tile.grid(row=row, column=column, sticky="nsew", padx=padx, pady=(0, 10))
        ttk.Label(tile, text=label_text).pack(anchor="w")
        ttk.Label(
            tile,
            textvariable=summary_var,
            style="CardText.TLabel",
            justify="left",
            wraplength=280,
        ).pack(anchor="w", fill="x", pady=(2, 4))
        buttons = ttk.Frame(tile, style="Card.TFrame")
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Selecionar arquivos", style="Secondary.TButton", command=choose_command).pack(side="left")
        ttk.Button(buttons, text="Limpar", style="Secondary.TButton", command=clear_command).pack(side="left", padx=(8, 0))

    def _format_file_summary(self, paths: list[str]) -> str:
        if not paths:
            return "Nenhum arquivo selecionado"
        if len(paths) == 1:
            return Path(paths[0]).name
        return f"{len(paths)} arquivos selecionados"

    def _refresh_project_file_summaries(self) -> None:
        self.main_files_var.set(self._format_file_summary(self.project_file_groups["main"]))
        self.insert_files_var.set(self._format_file_summary(self.project_file_groups["insert"]))
        self.image_files_var.set(self._format_file_summary(self.project_file_groups["images"]))
        self.audio_files_var.set(self._format_file_summary(self.project_file_groups["audio"]))

    def _choose_project_files(self, group_key: str, title: str) -> None:
        selected = filedialog.askopenfilenames(title=title)
        if selected:
            self.project_file_groups[group_key] = list(selected)
            self._refresh_project_file_summaries()

    def _clear_project_files(self, group_key: str) -> None:
        self.project_file_groups[group_key] = []
        self._refresh_project_file_summaries()

    def _choose_model_project_folder(self) -> None:
        selected = filedialog.askdirectory(title="Escolha a pasta do projeto que sera usado como modelo")
        if selected:
            self.model_project_folder_var.set(selected)

    def _choose_setup_base(self) -> None:
        selected = filedialog.askdirectory(title="Escolha a pasta base para criar CONTENT_FACTORY")
        if selected:
            self.setup_base_var.set(selected)

    def _on_enter_setup(self, _event: tk.Event) -> str:
        # Enter no campo de setup executa a mesma acao do botao "Criar Estrutura".
        self._run_setup_structure()
        return "break"

    def _on_enter_project(self, _event: tk.Event) -> str:
        # Enter no campo de nome executa a mesma acao do botao "Criar Projeto".
        self._run_create_project()
        return "break"

    def _load_saved_content_factory(self) -> Path | None:
        if not self.config_file.exists():
            return None

        try:
            data = json.loads(self.config_file.read_text(encoding="utf-8"))
            path_value = data.get("content_factory_path", "")
            candidate = Path(path_value).expanduser()
            if candidate.exists() and candidate.is_dir() and candidate.name.upper() == "CONTENT_FACTORY":
                return candidate
        except Exception:
            return None

        return None

    def _save_content_factory(self, content_factory_path: Path) -> None:
        try:
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {"content_factory_path": str(content_factory_path)}
            self.config_file.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
        except Exception:
            # Se nao conseguir salvar, o app segue funcionando com deteccao local.
            pass

    def _resolve_content_factory_path(self) -> Path | None:
        # Ordem de prioridade: ultimo caminho salvo, pasta local do app, pasta atual.
        saved = self._load_saved_content_factory()
        if saved is not None:
            return saved

        local_candidate = self.project_root / "CONTENT_FACTORY"
        if local_candidate.exists() and local_candidate.is_dir():
            return local_candidate

        cwd_candidate = Path.cwd() / "CONTENT_FACTORY"
        if cwd_candidate.exists() and cwd_candidate.is_dir():
            return cwd_candidate

        return None

    def _refresh_detected_base_info(self) -> None:
        detected = self._resolve_content_factory_path()
        text = str(detected) if detected is not None else "CONTENT_FACTORY nao encontrado"
        self.project_base_info_var.set(f"Base detectada: {text}")

    def _open_folder_in_explorer(self, folder_path: Path) -> None:
        # Abre a pasta no gerenciador de arquivos sem interromper o fluxo em caso de falha.
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", str(folder_path)])
            else:
                subprocess.Popen(["xdg-open", str(folder_path)])
        except Exception as exc:
            self._log(f"[SETUP][WARN] Nao foi possivel abrir a pasta automaticamente: {exc}")

    def _show_loading_dialog(self, title: str, initial_status: str) -> dict[str, object]:
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry("520x220")
        win.resizable(False, False)
        win.configure(bg=self.colors["bg"])
        win.transient(self)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", lambda: None)
        self.after(0, lambda: _apply_native_window_theme(win, self.system_dark_mode))

        # Centraliza sobre a janela principal.
        self.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() - 520) // 2
        y = self.winfo_y() + (self.winfo_height() - 220) // 2
        win.geometry(f"520x220+{x}+{y}")

        panel = tk.Frame(win, bg=self.colors["panel"], highlightbackground=self.colors["border"], highlightthickness=1)
        panel.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(
            panel,
            text=title,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 14),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(16, 4))

        status_var = tk.StringVar(value=initial_status)
        tk.Label(
            panel,
            textvariable=status_var,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            anchor="w",
            justify="left",
        ).pack(fill="x", padx=16, pady=(0, 14))

        progress_var = tk.DoubleVar(value=0.0)
        progress_bar = ttk.Progressbar(
            panel,
            style="Load.Horizontal.TProgressbar",
            orient="horizontal",
            mode="determinate",
            maximum=100.0,
            variable=progress_var,
        )
        progress_bar.pack(fill="x", padx=16)

        percent_var = tk.StringVar(value="0%")
        tk.Label(
            panel,
            textvariable=percent_var,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 11),
            anchor="e",
        ).pack(fill="x", padx=16, pady=(8, 0))

        self.update_idletasks()
        return {
            "window": win,
            "status_var": status_var,
            "progress_var": progress_var,
            "percent_var": percent_var,
        }

    def _set_loading_progress(self, dialog: dict[str, object], percent: int, status: str) -> None:
        progress_var = dialog["progress_var"]
        percent_var = dialog["percent_var"]
        status_var = dialog["status_var"]
        if not isinstance(progress_var, tk.DoubleVar):
            return
        if not isinstance(percent_var, tk.StringVar):
            return
        if not isinstance(status_var, tk.StringVar):
            return

        target = max(0, min(100, percent))
        current = int(progress_var.get())
        if target < current:
            target = current

        steps = max(1, min(8, target - current))
        for idx in range(1, steps + 1):
            value = current + int((target - current) * idx / steps)
            progress_var.set(value)
            percent_var.set(f"{value}%")
            self.update_idletasks()

        status_var.set(status)
        self.update_idletasks()

    def _close_loading_dialog(self, dialog: dict[str, object]) -> None:
        win = dialog.get("window")
        if isinstance(win, tk.Toplevel) and win.winfo_exists():
            try:
                win.grab_release()
            except Exception:
                pass
            win.destroy()
            self.update_idletasks()

    def _parse_progress_line(self, line: str) -> tuple[int, str] | None:
        # Formato esperado: PROGRESS:<percentual>:<mensagem>
        match = re.search(r"PROGRESS:(\d{1,3}):(.*)$", line.strip())
        if not match:
            return None

        percent = int(match.group(1))
        status = match.group(2).strip() or "Processando..."
        return max(0, min(100, percent)), status

    def _run_command_with_loading(
        self,
        command: list[str],
        cwd: Path,
        log_prefix: str,
        dialog_title: str,
        initial_status: str,
    ) -> tuple[int, str]:
        dialog = self._show_loading_dialog(dialog_title, initial_status)
        self._set_loading_progress(dialog, 2, initial_status)

        captured_lines: list[str] = []
        last_percent = 2
        parsed_any_progress = False

        try:
            process = subprocess.Popen(
                command,
                cwd=str(cwd),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )

            if process.stdout is None:
                returncode = process.wait()
                if returncode == 0 and last_percent < 100:
                    self._set_loading_progress(dialog, 100, "Concluido")
                return returncode, ""

            line_queue: queue.Queue[str | None] = queue.Queue()

            def _reader_thread(pipe: object) -> None:
                stream = pipe
                try:
                    if stream is None:
                        return
                    for raw_line in stream:
                        line_queue.put(raw_line)
                finally:
                    line_queue.put(None)

            reader = threading.Thread(target=_reader_thread, args=(process.stdout,), daemon=True)
            reader.start()

            finished_reading = False
            last_tick = time.monotonic()
            dot_cycle = 0

            while True:
                while True:
                    try:
                        raw_line = line_queue.get_nowait()
                    except queue.Empty:
                        break

                    if raw_line is None:
                        finished_reading = True
                        continue

                    line = raw_line.strip()
                    if not line:
                        continue

                    parsed = self._parse_progress_line(line)
                    if parsed is not None:
                        parsed_any_progress = True
                        percent, status = parsed
                        last_percent = max(last_percent, percent)
                        self._set_loading_progress(dialog, last_percent, status)
                    else:
                        captured_lines.append(line)
                        self._log(f"[{log_prefix}] {line}")

                now = time.monotonic()
                if process.poll() is None and (now - last_tick) >= 0.18:
                    last_tick = now
                    dot_cycle = (dot_cycle + 1) % 4
                    dots = "." * dot_cycle

                    if parsed_any_progress:
                        # Mantem sensação de fluxo mesmo entre etapas reais.
                        auto_target = min(96, last_percent + 1)
                        auto_status = f"Processando{dots}"
                    else:
                        # Se ainda nao chegou sinal real, evita barra parada no inicio.
                        auto_target = min(35, last_percent + 1)
                        auto_status = f"{initial_status}{dots}"

                    if auto_target > last_percent:
                        last_percent = auto_target
                        self._set_loading_progress(dialog, last_percent, auto_status)

                try:
                    self.update_idletasks()
                    self.update()
                except tk.TclError:
                    break

                if process.poll() is not None and finished_reading and line_queue.empty():
                    break

            returncode = process.wait()
            if returncode == 0 and last_percent < 100:
                self._set_loading_progress(dialog, 100, "Concluido")

            return returncode, "\n".join(captured_lines)
        finally:
            self._close_loading_dialog(dialog)

    def _run_setup_structure(self) -> None:
        if not self.setup_script.exists():
            messagebox.showerror("Erro", f"Script nao encontrado: {self.setup_script}")
            return

        selected_base = Path(self.setup_base_var.get()).expanduser()
        if not selected_base.exists() or not selected_base.is_dir():
            messagebox.showerror("Erro", "Selecione uma pasta base valida.")
            return

        content_factory_path = selected_base / "CONTENT_FACTORY"
        is_first_creation = not content_factory_path.exists()

        self._log(f"[SETUP] Criando estrutura em: {selected_base}")

        try:
            python_exe = _find_python()
        except RuntimeError as exc:
            messagebox.showerror("Python não encontrado", str(exc))
            return

        command = [
            python_exe,
            "-u",
            str(self.setup_script),
        ]
        returncode, output_text = self._run_command_with_loading(
            command=command,
            cwd=selected_base,
            log_prefix="SETUP",
            dialog_title="Criando Estrutura",
            initial_status="Preparando estrutura de producao...",
        )

        if returncode != 0:
            error_text = (output_text or "Falha ao executar setup.").strip()
            self._log(f"[SETUP][ERRO] {error_text}")
            messagebox.showerror("Erro na criacao da estrutura", error_text)
            return

        final_text = output_text.strip() or "Estrutura criada com sucesso"
        self._log(f"[SETUP] {final_text}")
        self._save_content_factory(content_factory_path)
        self._refresh_detected_base_info()

        if is_first_creation and content_factory_path.exists():
            self._open_folder_in_explorer(content_factory_path)

        messagebox.showinfo("Concluido", "Estrutura de producao criada com sucesso.")

    def _is_protected_path(self, path: Path) -> bool:
        """Retorna True se o caminho fica em Program Files (requer admin para escrita)."""
        try:
            normalized = str(path).replace("\\", "/").lower()
            return normalized.startswith(("c:/program files/", "c:/program files (x86)/"))
        except Exception:
            return False

    def _run_python_elevated(self, python_exe: str, script_args: list[str]) -> tuple[int, str]:
        """Executa um script Python com elevacao UAC e captura a saida via arquivo temporario."""
        import tempfile
        import uuid

        run_id = uuid.uuid4().hex[:8]
        tmp_dir = Path(tempfile.gettempdir())
        output_file = tmp_dir / f"autoprproj_out_{run_id}.txt"
        exit_file = tmp_dir / f"autoprproj_exit_{run_id}.txt"
        inner_ps1 = tmp_dir / f"autoprproj_run_{run_id}.ps1"

        def ps_quote(s: str) -> str:
            return "'" + s.replace("'", "''") + "'"

        all_args = [python_exe] + script_args
        ps_cmd = " ".join(ps_quote(a) for a in all_args)
        out_path_ps = str(output_file).replace("\\", "\\\\")
        exit_path_ps = str(exit_file).replace("\\", "\\\\")

        # $ErrorActionPreference = Continue evita NativeCommandError quando Python retorna != 0.
        # UTF-8 BOM garante leitura correta de caminhos com caracteres acentuados pelo PS 5.1.
        inner_content = (
            "$ErrorActionPreference = 'Continue'\n"
            f"$out = & {ps_cmd} 2>&1 | Out-String\n"
            f"$ec = $LASTEXITCODE\n"
            f"[System.IO.File]::WriteAllText('{out_path_ps}', $out, [System.Text.Encoding]::UTF8)\n"
            f"[System.IO.File]::WriteAllText('{exit_path_ps}', $ec.ToString(), [System.Text.Encoding]::UTF8)\n"
            f"exit $ec\n"
        )
        # Escreve o PS1 com UTF-8 BOM para que o PowerShell 5.1 interprete acentos corretamente
        inner_ps1.write_bytes(b"\xef\xbb\xbf" + inner_content.encode("utf-8"))

        inner_ps1_ps = str(inner_ps1).replace("'", "''")
        launcher_cmd = (
            f"$p = Start-Process -FilePath 'powershell.exe' "
            f"-ArgumentList @('-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File','{inner_ps1_ps}') "
            f"-Verb RunAs -Wait -PassThru; "
            f"if ($null -eq $p) {{ exit 3 }}; "
            f"exit $p.ExitCode"
        )

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", launcher_cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except Exception as exc:
            return 1, f"Erro ao solicitar elevacao UAC: {exc}"
        finally:
            try:
                inner_ps1.unlink(missing_ok=True)
            except Exception:
                pass

        output_text = ""
        if output_file.exists():
            output_text = output_file.read_text(encoding="utf-8", errors="replace")

        exit_code_text = ""
        if exit_file.exists():
            exit_code_text = exit_file.read_text(encoding="utf-8", errors="replace").strip()

        for f in (output_file, exit_file):
            try:
                f.unlink(missing_ok=True)
            except Exception:
                pass

        if result.returncode == 3:
            return 3, "Operacao cancelada pelo usuario no prompt de administrador (UAC)."

        try:
            exit_code = int(exit_code_text) if exit_code_text else result.returncode
        except ValueError:
            exit_code = result.returncode

        return exit_code, output_text

    def _run_set_project_model(self) -> None:
        if not self.model_script.exists():
            messagebox.showerror("Erro", f"Script nao encontrado: {self.model_script}")
            return

        selected_project = Path(self.model_project_folder_var.get()).expanduser()
        if not selected_project.exists() or not selected_project.is_dir():
            messagebox.showerror("Erro", "Escolha uma pasta de projeto valida para usar como modelo.")
            return

        project_type = self._resolve_project_type_value(self.model_type_var.get())
        if project_type not in {"youtube", "reels"}:
            messagebox.showerror("Erro", "Tipo de modelo invalido.")
            return

        try:
            python_exe = _find_python()
        except RuntimeError as exc:
            messagebox.showerror("Python não encontrado", str(exc))
            return

        script_args = [
            "-u",
            str(self.model_script),
            "--project-folder",
            str(selected_project),
            "--type",
            project_type,
            "--templates-root",
            str(self.model_templates_root),
        ]

        self._log(f"[MODEL] Atualizando modelo {project_type}: {selected_project}")

        needs_uac = self._is_protected_path(self.model_templates_root) and not self._is_running_as_admin()
        if needs_uac:
            self._log("[MODEL] Pasta protegida detectada — solicitando permissao de administrador (UAC).")
            messagebox.showinfo(
                "Permissao necessaria",
                "A pasta de templates fica em Arquivos de Programas e requer permissao de administrador.\n\n"
                "Um prompt do Windows (UAC) sera exibido. Clique em 'Sim' para continuar.",
            )
            returncode, output_text = self._run_python_elevated(python_exe, script_args)
        else:
            returncode, output_text = self._run_command_with_loading(
                command=[python_exe] + script_args,
                cwd=self.project_root,
                log_prefix="MODEL",
                dialog_title="Atualizando Modelo",
                initial_status="Preparando backup e copiando novo modelo...",
            )

        if returncode != 0:
            if returncode == 3:
                self._log("[MODEL] Operacao cancelada pelo usuario.")
                messagebox.showwarning("Cancelado", "Operacao cancelada.")
                return
            error_text = (output_text or "Falha ao atualizar modelo.").strip()
            self._log(f"[MODEL][ERRO] {error_text}")
            messagebox.showerror("Erro ao atualizar modelo", error_text)
            return

        self._log(f"[MODEL] {output_text.strip()}")
        messagebox.showinfo("Modelo atualizado", "Projeto modelo atualizado com sucesso.")

    def _run_create_project(self) -> None:
        if not self.project_script.exists():
            messagebox.showerror("Erro", f"Script nao encontrado: {self.project_script}")
            return

        base_path = self._resolve_content_factory_path()
        if base_path is None:
            messagebox.showerror(
                "Erro",
                "CONTENT_FACTORY nao encontrado. Crie a estrutura primeiro na opcao de setup.",
            )
            return

        project_name = self.project_name_var.get().strip()
        if not project_name:
            messagebox.showerror("Erro", "Informe um nome para o projeto.")
            return

        project_type = self._resolve_project_type_value(self.project_type_var.get())
        if project_type not in {"youtube", "reels"}:
            messagebox.showerror("Erro", "Tipo de projeto invalido.")
            return

        try:
            python_exe = _find_python()
        except RuntimeError as exc:
            messagebox.showerror("Python não encontrado", str(exc))
            return

        command = [
            python_exe,
            "-u",
            str(self.project_script),
            project_type,
            project_name,
            "--base-path",
            str(base_path),
            "--seed-youtube-template",
            str(self.seed_template_youtube_file),
            "--seed-reels-template",
            str(self.seed_template_reels_file),
            "--model-root",
            str(self.model_assets_root),
        ]
        if self.project_file_groups["main"]:
            command.extend(["--main-files", *self.project_file_groups["main"]])
        if self.project_file_groups["insert"]:
            command.extend(["--insert-files", *self.project_file_groups["insert"]])
        if self.project_file_groups["images"]:
            command.extend(["--image-files", *self.project_file_groups["images"]])
        if self.project_file_groups["audio"]:
            command.extend(["--audio-files", *self.project_file_groups["audio"]])
        if self.open_after_var.get():
            command.append("--open")

        self._log(f"[PROJECT] Criando projeto {project_type}: {project_name}")

        returncode, output_text = self._run_command_with_loading(
            command=command,
            cwd=self.project_root,
            log_prefix="PROJECT",
            dialog_title="Criando Projeto",
            initial_status="Preparando arquivos e templates do projeto...",
        )

        if returncode != 0:
            error_text = (output_text or "Falha ao criar projeto.").strip()
            self._log(f"[PROJECT][ERRO] {error_text}")
            messagebox.showerror("Erro na criacao do projeto", error_text)
            return

        self._log(f"[PROJECT] {output_text.strip()}")
        self._refresh_detected_base_info()
        self._clear_project_files("main")
        self._clear_project_files("insert")
        self._clear_project_files("images")
        self._clear_project_files("audio")

        plugin_workflow_note = ""
        if self.open_uxp_workflow_on_project_var.get():
            ok, message = self._open_uxp_plugin_workflow()
            if ok:
                self._log(f"[PLUGIN] {message}")
                plugin_workflow_note = (
                    "\n\nPasta do plugin aberta e Adobe UXP Developer Tools iniciado."
                    "\nArraste o manifest.json no UXP Developer Tools para carregar o plugin."
                )
            else:
                self._log(f"[PLUGIN][WARN] {message}")
                plugin_workflow_note = "\n\n" + message

        messagebox.showinfo("Projeto criado", "Projeto criado com sucesso." + plugin_workflow_note)

    def _log(self, message: str) -> None:
        self.output.insert("end", message + "\n")
        self.output.see("end")

    def _resolve_project_type_value(self, selected_value: str) -> str:
        value = selected_value.strip().lower()
        if "youtube" in value:
            return "youtube"
        if "reels" in value or "instagram" in value:
            return "reels"
        return value


def main() -> None:
    app = ContentFactoryApp()
    app.mainloop()


if __name__ == "__main__":
    main()
