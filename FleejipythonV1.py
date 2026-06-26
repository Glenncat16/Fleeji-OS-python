import os
import sys
import time
import subprocess
import webbrowser
import json
import hashlib
import binascii
import hmac
import getpass
import tkinter as tk
from tkinter import ttk, filedialog

try:
    import winreg
except ImportError:
    winreg = None

try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    Image = None
    ImageTk = None
    ImageDraw = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None
    DND_FILES = None

BaseTk = TkinterDnD.Tk if TkinterDnD else tk.Tk

# Simple account system: username + password with per-account settings saved to JSON.
ACCOUNTS_FILE = os.path.join(os.path.dirname(__file__), "accounts.json")


def load_accounts():
    try:
        with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_accounts(accounts: dict):
    try:
        with open(ACCOUNTS_FILE, "w", encoding="utf-8") as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _hash_password(password: str, salt: bytes | None = None):
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return binascii.hexlify(salt).decode("ascii"), binascii.hexlify(dk).decode("ascii")


def verify_password(password: str, salt_hex: str, dk_hex: str) -> bool:
    salt = binascii.unhexlify(salt_hex)
    expected = binascii.unhexlify(dk_hex)
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return hmac.compare_digest(expected, candidate)


def register_interactive() -> str:
    accounts = load_accounts()
    while True:
        username = input("Choose a username: ").strip()
        if not username:
            print("Username cannot be empty.")
            continue
        if username in accounts:
            print("That username is already taken; please try another.")
            continue
        password = getpass.getpass("Choose a password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Passwords do not match.")
            continue
        salt_hex, dk_hex = _hash_password(password)
        accounts[username] = {
            "salt": salt_hex,
            "hash": dk_hex,
            "settings": {"theme": "light", "notifications": True},
        }
        save_accounts(accounts)
        print(f"Account '{username}' created and saved.")
        return username


def login_interactive() -> str | None:
    accounts = load_accounts()
    for _ in range(3):
        username = input("Username: ").strip()
        password = getpass.getpass("Password: ")
        if username in accounts and verify_password(password, accounts[username]["salt"], accounts[username]["hash"]):
            print(f"Welcome back, {username}!")
            return username
        print("Invalid username or password. Try again.")
    print("Failed to login after 3 attempts.")
    return None


def apply_user_settings(app, username: str):
    accounts = load_accounts()
    user = accounts.get(username, {})
    settings = user.get("settings", {})
    # Apply a couple of example settings to the app if present.
    theme = settings.get("theme")
    if theme == "dark":
        app.configure(bg="#150606")
        app.theme_color = "#150606"
    elif theme == "light":
        app.configure(bg="#2a0808")
        app.theme_color = "#9a0d0d"
    # Store the logged-in username on the app for later use.
    setattr(app, "logged_in_user", username)



class FleejiOS(BaseTk):
    def __init__(self):
        super().__init__()
        self.title("Fleeji OS")
        self.geometry("1280x800")
        self.minsize(1100, 700)
        self.configure(bg="#2a0808")

        self.executable_paths = []
        self.current_explorer_path = os.getcwd()
        self.wallpaper_path = None
        self.wallpaper_image = None
        self.animated_wallpaper = False
        self.hacker_phase = 0
        self.theme_color = "#9a0d0d"
        self.dev_mode = False
        self.performance_mode = False
        self.code_file_path = os.path.abspath(sys.argv[0])
        self.dev_menu_item = {"label": "Dev Tools", "callback": self.open_dev_tools}
        self.base_font_family = "Segoe UI"
        self.base_font_size = 10
        self.option_add("*Font", (self.base_font_family, self.base_font_size))
        self.browser_quick_links = [
            ("YouTube", "https://www.youtube.com"),
            ("Google", "https://www.google.com"),
            ("Python", "https://docs.python.org/3/"),
            ("JavaScript", "https://developer.mozilla.org/en-US/docs/Web/JavaScript"),
            ("OpenGL", "https://www.khronos.org/opengl/"),
            ("WebGL", "https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API"),
            ("GLSL", "https://www.khronos.org/opengl/wiki/Core_Language_(GLSL)"),
            ("Website", "https://sites.google.com/view/fleeji/home"),
            ("VS Code", "vscode-app"),
            ("Steam", "https://store.steampowered.com"),
            ("Epic Games", "https://www.epicgames.com/store/en-US/"),
            ("Game Hub", "https://sites.google.com/view/arcadeu/home"),
        ]
        self.start_menu_builtins = [
            {"label": "Explorer", "callback": self.open_explorer},
            {"label": "FBrowse", "callback": self.open_browser},
            {"label": "Paint Studio", "callback": self.open_paint},
            {"label": "YouTube", "callback": self.open_youtube},
            {"label": "VS Code", "callback": self.open_vs_code},
            {"label": "Website", "callback": lambda: self.open_browser("https://sites.google.com/view/fleeji/home")},
            {"label": "Search", "callback": self.open_search},
            {"label": "Terminal", "callback": self.open_terminal},
            {"label": "Steam", "callback": lambda: self.open_browser("https://store.steampowered.com")},
            {"label": "Epic Games", "callback": lambda: self.open_browser("https://www.epicgames.com/store/en-US/")},
            {"label": "Game Hub", "callback": self.open_game_hub},
            {"label": "Settings", "callback": self.open_settings},
            {"label": "Help", "callback": self.open_help},
            {"label": "About Fleeji", "callback": self.open_about},
        ]
        self.custom_start_menu_items = []
        self.start_menu_options = list(self.start_menu_builtins)
        self.desktop_icon_container = None

        self.logo_image = self.find_logo_image()
        if self.logo_image:
            self.iconphoto(False, self.logo_image)

        self.background = tk.Canvas(self, highlightthickness=0, bg="#2a0808")
        self.background.pack(fill="both", expand=True)
        self.background.bind("<Configure>", self.draw_background)

        self.taskbar = tk.Frame(self, bg="#470808", height=48)
        self.taskbar.pack(side="bottom", fill="x")

        self.create_taskbar()
        self.create_desktop()
        self.create_start_menu()

        self.after(1000, self.update_clock)
        self.after(200, self.add_to_startup)

    def find_logo_image(self):
        # Prefer a custom red & white logo to avoid using the default Windows icon
        # which may be present in the working directory. Return our generated
        # logo first.
        default = self.create_default_logo_image()
        if default:
            return default

        candidates = [
            "fleejiicon.png",
            "Fleeji.png",
            "fleeji.png",
            "logo.png",
            "Fleeji.ico",
            "logo.ico",
            "fleeji_logo.png",
        ]
        extra = []
        for entry in os.listdir(os.getcwd()):
            name = entry.lower()
            if name.endswith((".png", ".gif", ".ico", ".jpg", ".jpeg")) and ("fleeji" in name or "logo" in name):
                extra.append(entry)
        candidates.extend(extra)

        for path in candidates:
            if not os.path.exists(path):
                continue
            try:
                if Image and ImageTk:
                    image = Image.open(path)
                    image = image.resize((48, 48), Image.LANCZOS)
                    return ImageTk.PhotoImage(image)
                return tk.PhotoImage(file=path)
            except Exception:
                continue
        return self.create_default_logo_image()

    def create_default_logo_image(self):
        if Image and ImageTk:
            try:
                image = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
                draw = ImageDraw.Draw(image)
                draw.ellipse((3, 3, 44, 44), fill="#d32f2f")
                draw.polygon([(14, 24), (24, 10), (34, 24), (24, 38)], fill="#ffffff")
                draw.ellipse((20, 18, 28, 26), fill="#d32f2f")
                return ImageTk.PhotoImage(image)
            except Exception:
                pass
        img = tk.PhotoImage(width=48, height=48)
        img.put("#d32f2f", to=(0, 0, 48, 48))
        img.put("#FFFFFF", to=(14, 14, 34, 34))
        return img

    def draw_background(self, event):
        self.background.delete("bg")
        width = event.width
        height = event.height

        if self.performance_mode:
            self.background.create_rectangle(0, 0, width, height, fill="#150606", outline="", tags="bg")
            self.background.create_text(
                80,
                120,
                text="Dev performance mode active.",
                fill="#d0ffb2",
                font=("Segoe UI", 14, "bold"),
                anchor="w",
                tags="bg",
            )
            return

        if self.wallpaper_path and os.path.exists(self.wallpaper_path):
            if self.wallpaper_image is None or self.wallpaper_image.width() != width or self.wallpaper_image.height() != height:
                self.set_wallpaper(self.wallpaper_path)
            if self.wallpaper_image:
                self.background.create_image(0, 0, image=self.wallpaper_image, anchor="nw", tags="bg")
                self.background.create_rectangle(
                    0,
                    0,
                    width,
                    height,
                    fill="#000000",
                    outline="",
                    stipple="gray25",
                    tags="bg",
                )
        else:
            for i in range(height):
                mix = i / max(height - 1, 1)
                r = int(30 + (110 - 30) * mix)
                g = int(8 + (20 - 8) * mix)
                b = int(8 + (24 - 8) * mix)
                color = f"#{r:02x}{g:02x}{b:02x}"
                self.background.create_line(0, i, width, i, fill=color, tags="bg")

        self.background.create_oval(
            width * 0.54,
            height * 0.08,
            width * 0.92,
            height * 0.38,
            fill="#d32f2f",
            outline="",
            stipple="gray25",
            tags="bg",
        )
        self.background.create_oval(
            width * 0.12,
            height * 0.44,
            width * 0.38,
            height * 0.72,
            fill="#ffffff",
            outline="",
            stipple="gray25",
            tags="bg",
        )
        self.background.create_text(
            80,
            70,
            text="Fleeji OS",
            fill="#ffffff",
            font=("Segoe UI", 34, "bold"),
            anchor="w",
            tags="bg",
        )
        self.background.create_text(
            80,
            120,
            text="A custom Fleeji desktop made by glenn with  a startmenu, fresh branding, and a modern app-driven experience.",
            fill="#ffdcdc",
            font=("Segoe UI", 14),
            anchor="w",
            tags="bg",
        )

        if self.logo_image:
            self.background.create_image(40, 32, image=self.logo_image, anchor="nw", tags="bg")
        else:
            self.background.create_oval(36, 32, 84, 80, fill="#d32f2f", outline="", tags="bg")
            self.background.create_text(
                60,
                56,
                text="F",
                fill="#fff",
                font=("Segoe UI", 24, "bold"),
                tags="bg",
            )

    def draw_hacker_background(self):
        width = getattr(self, "background_width", self.winfo_width()) or 1
        height = getattr(self, "background_height", self.winfo_height()) or 1
        if self.performance_mode:
            self.background.delete("bg")
            self.background.create_rectangle(0, 0, width, height, fill="#150606", outline="", tags="bg")
            self.background.create_text(
                80,
                120,
                text="Dev performance mode active.",
                fill="#d0ffb2",
                font=("Segoe UI", 14, "bold"),
                anchor="w",
                tags="bg",
            )
            return
        self.background.delete("bg")
        self.hacker_phase = (self.hacker_phase + 1) % 100
        self.background.create_rectangle(0, 0, width, height, fill="#020402", outline="", tags="bg")
        for column in range(0, width, 18):
            intensity = 32 + (column // 18) * 6
            self.background.create_line(column, 0, column, height, fill=f"#{intensity:02x}ff{intensity:02x}", tags="bg")
            offset = (self.hacker_phase * 6 + column) % (height + 120) - 120
            for y in range(offset, height, 26):
                self.background.create_text(
                    column + 4,
                    y,
                    text="1010",
                    fill="#39ff39",
                    font=("Consolas", 8),
                    anchor="nw",
                    tags="bg",
                )
        self.background.create_text(
            80,
            120,
            text="Hacker mode active — dev experience ready.",
            fill="#85ff85",
            font=("Segoe UI", 14, "bold"),
            anchor="w",
            tags="bg",
        )
        self.background.create_text(
            80,
            150,
            text="Search code, launch apps, and use the terminal like a real development workspace.",
            fill="#b9ffb9",
            font=("Segoe UI", 11),
            anchor="w",
            tags="bg",
        )
        if self.animated_wallpaper:
            self.after(120, self.draw_hacker_background)

    def create_desktop(self):
        icon_frame = tk.Frame(self.background, bg="", bd=0)
        self.background.create_window(80, 220, anchor="nw", window=icon_frame, tags="bg")

        apps = [
            ("Explorer", self.open_explorer),
            ("FBrowse", self.open_browser),
            ("Paint Studio", self.open_paint),
            ("YouTube", self.open_youtube),
            ("VS Code", self.open_vs_code),
            ("Terminal", self.open_terminal),
            ("Store", self.open_microsoft_store),
            ("Polytoria", self.open_polytoria),
            ("Game Hub", self.open_game_hub),
            ("Settings", self.open_settings),
            ("About", self.open_about),
        ]

        for name, callback in apps:
            btn = tk.Button(
                icon_frame,
                text=name,
                command=callback,
                width=18,
                height=4,
                bg="#6f1212",
                fg="#ffe9e9",
                bd=0,
                activebackground="#a02424",
                activeforeground="#ffffff",
                font=("Segoe UI", 10, "bold"),
            )
            btn.pack(pady=8, anchor="w")

        self.desktop_icon_container = tk.Frame(self.background, bg="", bd=0)
        self.background.create_window(520, 220, anchor="nw", window=self.desktop_icon_container, tags="bg")
        tk.Label(
            self.desktop_icon_container,
            text="Installed Apps",
            bg="#2a0808",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")
        self.desktop_icon_grid = tk.Frame(self.desktop_icon_container, bg="")
        self.desktop_icon_grid.pack(pady=(8, 0))
        self.refresh_desktop_icons()

    def refresh_desktop_icons(self):
        if not hasattr(self, "desktop_icon_grid"):
            return
        for widget in self.desktop_icon_grid.winfo_children():
            widget.destroy()

        for path in self.executable_paths[-8:]:
            name = os.path.splitext(os.path.basename(path))[0]
            btn = tk.Button(
                self.desktop_icon_grid,
                text=name,
                command=lambda p=path: self.run_executable(p),
                width=12,
                height=2,
                bg="#631010",
                fg="#fff7f7",
                bd=0,
                activebackground="#8d1d1d",
                activeforeground="#ffffff",
                font=("Segoe UI", 9, "bold"),
            )
            btn.pack(side="left", padx=4, pady=4)

    def run_executable(self, path):
        try:
            os.startfile(path)
        except Exception:
            pass

    def create_taskbar(self):
        self.start_button = tk.Button(
            self.taskbar,
            text="Fleeji OS",
            image=self.logo_image,
            compound="left",
            command=self.toggle_start_menu,
            bg="#6a1212",
            fg="#ffe9e9",
            bd=0,
            activebackground="#8d1d1d",
            activeforeground="#ffffff",
            padx=12,
            pady=10,
            font=self.get_font(10, True),
        )
        self.start_button.pack(side="left", padx=8)

        spacer = tk.Frame(self.taskbar, bg="#470808")
        spacer.pack(side="left", fill="x", expand=True)

        self.clock_label = tk.Label(
            self.taskbar,
            text="",
            bg="#470808",
            fg="#ffdcdc",
            font=self.get_font(10),
        )
        self.clock_label.pack(side="right", padx=16)

    def create_start_menu(self):
        self.start_menu = tk.Toplevel(self)
        self.start_menu.withdraw()
        self.start_menu.overrideredirect(True)
        self.start_menu.configure(bg="#3c0d0d")

        self.start_menu.geometry("300x380")

        header = tk.Label(
            self.start_menu,
            text="Start",
            bg="#5f1414",
            fg="#ffe9e9",
            font=self.get_font(12, True),
            pady=12,
        )
        header.pack(fill="x")

        container = tk.Frame(self.start_menu, bg="#3c0d0d")
        container.pack(fill="both", expand=True, pady=(8, 0))

        canvas = tk.Canvas(container, bg="#3c0d0d", highlightthickness=0)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        self.start_menu_option_frame = tk.Frame(canvas, bg="#3c0d0d")
        canvas.create_window((0, 0), window=self.start_menu_option_frame, anchor="nw")

        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        self.start_menu_option_frame.bind("<Configure>", on_frame_configure)

        def on_mouse_wheel(event):
            delta = -1 if event.delta > 0 else 1
            canvas.yview_scroll(delta, "units")

        canvas.bind("<Enter>", lambda event: canvas.bind_all("<MouseWheel>", on_mouse_wheel))
        canvas.bind("<Leave>", lambda event: canvas.unbind_all("<MouseWheel>"))

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.refresh_start_menu()

    def run_start_command(self, callback):
        self.toggle_start_menu()
        callback()

    def toggle_start_menu(self):
        if self.start_menu.state() == "withdrawn":
            x = self.winfo_x() + 12
            y = self.winfo_y() + self.winfo_height() - 398
            self.start_menu.geometry(f"300x380+{x}+{y}")
            self.start_menu.deiconify()
            self.start_menu.lift()
        else:
            self.start_menu.withdraw()

    def update_clock(self):
        self.clock_label.config(text=time.strftime("%I:%M %p"))
        self.after(1000, self.update_clock)

    def add_to_startup(self):
        if sys.platform != "win32" or winreg is None:
            return
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE,
            )
            exe_path = sys.executable
            script_path = os.path.abspath(sys.argv[0])
            startup_value = f'"{exe_path}" "{script_path}"'
            winreg.SetValueEx(key, "FleejiOS", 0, winreg.REG_SZ, startup_value)
            winreg.CloseKey(key)
        except Exception:
            pass

    def set_wallpaper(self, path):
        self.wallpaper_path = path
        try:
            if Image and ImageTk:
                width = self.background.winfo_width() or self.winfo_width()
                height = self.background.winfo_height() or self.winfo_height()
                image = Image.open(path)
                image = image.resize((max(width, 1), max(height, 1)), Image.LANCZOS)
                self.wallpaper_image = ImageTk.PhotoImage(image)
            else:
                self.wallpaper_image = tk.PhotoImage(file=path)
        except Exception:
            self.wallpaper_image = None

    def get_font(self, size=None, bold=False):
        size = self.base_font_size if size is None else size
        if bold:
            return (self.base_font_family, size, "bold")
        return (self.base_font_family, size)

    def refresh_start_menu(self):
        self.start_menu_options = list(self.start_menu_builtins) + list(self.custom_start_menu_items)
        if not hasattr(self, "start_menu_option_frame"):
            return
        for widget in self.start_menu_option_frame.winfo_children():
            widget.destroy()
        for item in self.start_menu_options:
            btn = tk.Button(
                self.start_menu_option_frame,
                text=item["label"],
                command=lambda cb=item["callback"]: self.run_start_command(cb),
                bg="#500f0f",
                fg="#ffe9e9",
                bd=0,
                activebackground="#7a1717",
                activeforeground="#ffffff",
                anchor="w",
                padx=14,
                pady=10,
                font=self.get_font(10),
            )
            btn.pack(fill="x", padx=12, pady=4)

    def add_browser_quick_link(self, label, url):
        url = url.strip()
        if not url:
            return
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.browser_quick_links.append((label or url, url))

    def add_start_menu_button(self, label, target):
        target = target.strip()
        if not target:
            return
        if not label:
            label = target
        if os.path.exists(target):
            callback = lambda path=target: os.startfile(path)
        else:
            if not target.startswith(("http://", "https://")):
                target = "https://" + target
            callback = lambda url=target: self.open_browser(url)
        self.custom_start_menu_items.append({"label": label, "callback": callback, "target": target})

    def open_youtube(self):
        self.open_browser("https://www.youtube.com")

    def find_vs_code_executable(self):
        candidates = []
        local_app = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("ProgramFiles", "")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", "")
        candidates.extend([
            os.path.join(local_app, "Programs", "Microsoft VS Code", "Code.exe"),
            os.path.join(program_files, "Microsoft VS Code", "Code.exe"),
            os.path.join(program_files_x86, "Microsoft VS Code", "Code.exe"),
            os.path.join(local_app, "Programs", "Microsoft VS Code Insiders", "Code - Insiders.exe"),
            os.path.join(program_files, "Microsoft VS Code Insiders", "Code - Insiders.exe"),
            os.path.join(program_files_x86, "Microsoft VS Code Insiders", "Code - Insiders.exe"),
        ])
        for path in candidates:
            if path and os.path.isfile(path):
                return path
        return None

    def open_vs_code(self):
        path = self.find_vs_code_executable()
        if path:
            try:
                subprocess.Popen([path])
                return
            except Exception:
                pass
        try:
            subprocess.Popen(["code"])
            return
        except Exception:
            webbrowser.open_new_tab("https://code.visualstudio.com/")

    def open_game_hub(self):
        self.open_browser("https://www.microsoft.com/en-us/store/top-free/games")

    def open_search(self):
        win = tk.Toplevel(self)
        win.title("Fleeji Search")
        win.geometry("640x420+180+140")
        win.configure(bg="#2a0808")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Fleeji Search",
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            body,
            textvariable=search_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=("Segoe UI", 10),
        )
        search_entry.pack(fill="x", pady=(0, 10), ipady=6)

        result_list = tk.Listbox(
            body,
            bg="#170909",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=("Segoe UI", 10),
        )
        result_list.pack(fill="both", expand=True)

        search_results = []

        def update_results(event=None):
            query = search_var.get().strip().lower()
            result_list.delete("0", "end")
            search_results.clear()
            if not query:
                return

            for item in self.start_menu_options:
                if query in item["label"].lower():
                    search_results.append(item["callback"])
                    result_list.insert("end", item["label"])

            for path in self.executable_paths:
                name = os.path.splitext(os.path.basename(path))[0]
                if query in name.lower():
                    search_results.append(lambda p=path: self.run_executable(p))
                    result_list.insert("end", f"App: {name}")

            if query.startswith("http://") or query.startswith("https://"):
                search_results.append(lambda q=query: webbrowser.open_new_tab(q))
                result_list.insert("end", f"Open URL {query}")
            else:
                search_results.append(lambda q=query: webbrowser.open_new_tab(f"https://www.google.com/search?q={q}"))
                result_list.insert("end", f"Search web for {query}")

        def activate_result(event=None):
            selection = result_list.curselection()
            if not selection:
                return
            callback = search_results[selection[0]]
            try:
                callback()
            except Exception:
                pass

        search_entry.bind("<Return>", update_results)
        result_list.bind("<Double-Button-1>", activate_result)

        tk.Button(
            body,
            text="Search",
            command=update_results,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(10, 0))

    def open_window(self, title, content):
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry("640x420+140+110")
        win.configure(bg="#3a0d0d")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text=title,
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Text(
            win,
            bg="#2e0a0a",
            fg="#ffdcdc",
            bd=0,
            wrap="word",
            font=("Segoe UI", 10),
        )
        body.insert("1.0", content)
        body.configure(state="disabled")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        win.focus_force()

    def open_explorer(self):
        win = tk.Toplevel(self)
        win.title("Fleeji Explorer")
        win.geometry("900x540+120+90")
        win.configure(bg="#2a0808")
        win.minsize(760, 520)

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Fleeji Explorer",
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        left_panel = tk.Frame(body, bg="#3e0e0e")
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 8))

        path_frame = tk.Frame(left_panel, bg="#3e0e0e")
        path_frame.pack(fill="x", pady=(0, 8))
        tk.Label(
            path_frame,
            text="Current folder:",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        path_label = tk.Label(
            path_frame,
            text=self.current_explorer_path,
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 9),
            wraplength=500,
            justify="left",
            anchor="w",
        )
        path_label.pack(fill="x", pady=(2, 8))

        folder_label = tk.Label(
            left_panel,
            text="Folder Tree",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10, "bold"),
        )
        folder_label.pack(anchor="w")

        folder_tree = ttk.Treeview(left_panel, show="tree", height=8)
        folder_tree.pack(fill="x", pady=(0, 8))

        listbox = tk.Listbox(
            left_panel,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=("Segoe UI", 10),
        )
        listbox.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(left_panel, command=listbox.yview)
        scrollbar.pack(side="right", fill="y")
        listbox.config(yscrollcommand=scrollbar.set)

        right_panel = tk.Frame(body, bg="#3e0e0e")
        right_panel.pack(side="right", fill="y", ipadx=4)

        exec_label = tk.Label(
            right_panel,
            text="Executable Launcher",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10, "bold"),
        )
        exec_label.pack(anchor="w", pady=(0, 8))

        exec_listbox = tk.Listbox(
            right_panel,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            width=30,
            height=8,
            font=("Segoe UI", 10),
        )
        exec_listbox.pack(fill="y")

        pinned_label = tk.Label(
            right_panel,
            text="Pinned Apps",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10, "bold"),
        )
        pinned_label.pack(anchor="w", pady=(12, 8))

        pinned_listbox = tk.Listbox(
            right_panel,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            width=30,
            height=5,
            font=("Segoe UI", 10),
        )
        pinned_listbox.pack(fill="y")

        def update_explorer(path):
            self.current_explorer_path = path
            path_label.config(text=path)
            listbox.delete(0, "end")
            if os.path.dirname(path) != path:
                listbox.insert("end", "..")
            try:
                entries = sorted(os.listdir(path), key=lambda name: name.lower())
            except PermissionError:
                entries = []
            for entry in entries:
                listbox.insert("end", entry)
            populate_tree(path)

        def safe_open(path):
            try:
                if os.path.isdir(path):
                    update_explorer(path)
                elif path.lower().endswith((".py", ".pyw")):
                    subprocess.Popen([sys.executable, path])
                else:
                    os.startfile(path)
            except Exception:
                return

        def on_item_activate(event):
            selection = listbox.curselection()
            if not selection:
                return
            item = listbox.get(selection[0])
            if item == "..":
                parent = os.path.dirname(self.current_explorer_path)
                update_explorer(parent)
                return
            target = os.path.join(self.current_explorer_path, item)
            safe_open(target)

        def update_executable_list():
            exec_listbox.delete(0, "end")
            pinned_listbox.delete(0, "end")
            for path in self.executable_paths:
                exec_listbox.insert("end", os.path.basename(path))
                pinned_listbox.insert("end", os.path.basename(path))

        def add_executable(path=None):
            if not path:
                path = filedialog.askopenfilename(
                    title="Add executable",
                    filetypes=[("Executable files", "*.exe;*.bat;*.cmd;*.py;*.pyw"), ("Python files", "*.py;*.pyw"), ("All files", "*")],
                )
            if not path:
                return
            if os.path.isfile(path) and path.lower().endswith((".exe", ".bat", ".cmd", ".py", ".pyw")):
                if path not in self.executable_paths:
                    self.executable_paths.append(path)
                update_executable_list()
                self.refresh_desktop_icons()

        def launch_selected_executable(event=None):
            widget = event.widget if event else exec_listbox
            selection = widget.curselection()
            if not selection:
                return
            path = self.executable_paths[selection[0]]
            try:
                if path.lower().endswith((".py", ".pyw")):
                    subprocess.Popen([sys.executable, path])
                else:
                    os.startfile(path)
            except Exception:
                pass

        def populate_tree(path):
            folder_tree.delete(*folder_tree.get_children())
            root = folder_tree.insert("", "end", path, text=os.path.basename(path) or path, open=True)
            try:
                for entry in sorted(os.listdir(path), key=str.lower):
                    full = os.path.join(path, entry)
                    if os.path.isdir(full):
                        folder_tree.insert(root, "end", full, text=entry)
            except PermissionError:
                pass

        def on_tree_select(event):
            selection = folder_tree.focus()
            if selection and os.path.isdir(selection):
                update_explorer(selection)

        listbox.bind("<Double-Button-1>", on_item_activate)
        folder_tree.bind("<Double-Button-1>", on_tree_select)

        button_frame = tk.Frame(right_panel, bg="#3e0e0e")
        button_frame.pack(fill="x", pady=(8, 0))

        add_button = tk.Button(
            button_frame,
            text="Add EXE",
            command=add_executable,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        )
        add_button.pack(fill="x", pady=(0, 8))

        run_button = tk.Button(
            button_frame,
            text="Run Selected",
            command=launch_selected_executable,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        )
        run_button.pack(fill="x")

        drop_label = tk.Label(
            right_panel,
            text="Drop .exe files here",
            bg="#4f1111",
            fg="#ffdcdc",
            font=("Segoe UI", 9),
            relief="groove",
            bd=1,
            padx=8,
            pady=10,
            wraplength=220,
            justify="center",
        )
        drop_label.pack(fill="x", pady=(12, 0))

        def handle_drop(event):
            paths = self.tk.splitlist(event.data)
            for path in paths:
                add_executable(path)

        if DND_FILES:
            try:
                drop_label.drop_target_register(DND_FILES)
                drop_label.dnd_bind("<<Drop>>", handle_drop)
            except Exception:
                pass

        exec_listbox.bind("<Double-Button-1>", launch_selected_executable)
        pinned_listbox.bind("<Double-Button-1>", launch_selected_executable)
        update_executable_list()
        update_explorer(self.current_explorer_path)

    def open_paint(self):
        win = tk.Toplevel(self)
        win.title("Fleeji Paint Studio")
        win.geometry("1080x740+120+90")
        win.configure(bg="#2a0808")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Fleeji Paint Studio",
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        toolbar = tk.Frame(body, bg="#3e0e0e", width=220)
        toolbar.pack(side="left", fill="y", padx=(0, 8))

        canvas_frame = tk.Frame(body, bg="#2a0808")
        canvas_frame.pack(side="left", fill="both", expand=True)

        template_panel = tk.Frame(body, bg="#3e0e0e", width=220)
        template_panel.pack(side="right", fill="y", padx=(8, 0))

        current_tool = tk.StringVar(value="brush")
        brush_size = tk.IntVar(value=10)
        color_var = tk.StringVar(value="#f2f2f2")
        text_value = tk.StringVar(value="Fleeji")
        show_grid = tk.BooleanVar(value=False)
        last_x = None
        last_y = None
        preview_item = None
        undo_stack = []
        canvas_bg = "#1d0b0b"
        paint_width = 800
        paint_height = 560

        if Image and ImageTk:
            paint_image = Image.new("RGBA", (paint_width, paint_height), canvas_bg)
            paint_draw = ImageDraw.Draw(paint_image)
        else:
            paint_image = None
            paint_draw = None

        paint_canvas = tk.Canvas(
            canvas_frame,
            width=paint_width,
            height=paint_height,
            bg=canvas_bg,
            bd=0,
            highlightthickness=1,
            highlightbackground="#5c0e0e",
        )
        paint_canvas.pack(fill="both", expand=True)

        if paint_image:
            photo = ImageTk.PhotoImage(paint_image)
            canvas_image = paint_canvas.create_image(0, 0, image=photo, anchor="nw")
            paint_canvas.image = photo
        else:
            canvas_image = None

        def push_undo():
            nonlocal undo_stack, paint_image, paint_draw
            if not paint_image:
                return
            if len(undo_stack) >= 20:
                undo_stack.pop(0)
            undo_stack.append(paint_image.copy())

        def refresh_canvas():
            if paint_image and canvas_image is not None:
                photo = ImageTk.PhotoImage(paint_image)
                paint_canvas.itemconfigure(canvas_image, image=photo)
                paint_canvas.image = photo
            if show_grid.get():
                paint_canvas.delete("grid")
                for x in range(0, paint_width, 40):
                    paint_canvas.create_line(x, 0, x, paint_height, fill="#442222", tags="grid")
                for y in range(0, paint_height, 40):
                    paint_canvas.create_line(0, y, paint_width, y, fill="#442222", tags="grid")
            else:
                paint_canvas.delete("grid")

        def clear_preview():
            nonlocal preview_item
            if preview_item is not None:
                paint_canvas.delete(preview_item)
                preview_item = None

        def set_tool(tool):
            current_tool.set(tool)
            status_label.config(text=f"Selected tool: {tool.replace('_', ' ').title()}")
            clear_preview()

        def change_color(value):
            color_var.set(value)
            color_display.config(bg=value)

        def draw_brush(x1, y1, x2, y2, color, size):
            if paint_image:
                paint_draw.line((x1, y1, x2, y2), fill=color, width=size)
                paint_draw.ellipse((x2 - size // 2, y2 - size // 2, x2 + size // 2, y2 + size // 2), fill=color, outline=color)
                refresh_canvas()
            else:
                paint_canvas.create_line(x1, y1, x2, y2, fill=color, width=size, capstyle="round", smooth=True)

        def fill_canvas(color):
            nonlocal paint_image, paint_draw
            if paint_image:
                paint_draw.rectangle((0, 0, paint_width, paint_height), fill=color)
                refresh_canvas()
            else:
                paint_canvas.delete("all")
                paint_canvas.create_rectangle(0, 0, paint_width, paint_height, fill=color, outline="")

        def draw_shape(x1, y1, x2, y2, color, size, shape_type):
            if paint_image:
                if shape_type == "line":
                    paint_draw.line((x1, y1, x2, y2), fill=color, width=size)
                elif shape_type == "rectangle":
                    paint_draw.rectangle((x1, y1, x2, y2), outline=color, width=size)
                elif shape_type == "oval":
                    paint_draw.ellipse((x1, y1, x2, y2), outline=color, width=size)
                refresh_canvas()
            else:
                if shape_type == "line":
                    paint_canvas.create_line(x1, y1, x2, y2, fill=color, width=size)
                elif shape_type == "rectangle":
                    paint_canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=size)
                elif shape_type == "oval":
                    paint_canvas.create_oval(x1, y1, x2, y2, outline=color, width=size)

        def draw_text(x, y, text, color, size):
            if paint_image:
                font_size = max(12, size * 2)
                try:
                    paint_draw.text((x, y), text, fill=color)
                except Exception:
                    paint_draw.text((x, y), text, fill=color)
                refresh_canvas()
            else:
                paint_canvas.create_text(x, y, text=text, fill=color, anchor="nw", font=("Segoe UI", max(10, size)))

        def apply_image_filter(filter_name):
            nonlocal paint_image, paint_draw
            if not paint_image:
                status_label.config(text="PIL required for filters.")
                return
            push_undo()
            try:
                if filter_name == "grayscale":
                    paint_image = paint_image.convert("L").convert("RGBA")
                elif filter_name == "invert":
                    paint_image = Image.eval(paint_image, lambda px: 255 - px)
                elif filter_name == "blur":
                    from PIL import ImageFilter
                    paint_image = paint_image.filter(ImageFilter.GaussianBlur(2))
                else:
                    return
                paint_draw = ImageDraw.Draw(paint_image)
                refresh_canvas()
                status_label.config(text=f"Applied {filter_name.replace('_', ' ')} filter.")
            except Exception:
                status_label.config(text="Unable to apply filter.")

        def load_template(name):
            nonlocal paint_image, paint_draw
            push_undo()
            if paint_image:
                paint_image = Image.new("RGBA", (paint_width, paint_height), canvas_bg)
                paint_draw = ImageDraw.Draw(paint_image)
                if name == "Grid":
                    paint_draw.rectangle((0, 0, paint_width, paint_height), fill="#171212")
                    for x in range(0, paint_width, 40):
                        paint_draw.line((x, 0, x, paint_height), fill="#4b1f1f", width=1)
                    for y in range(0, paint_height, 40):
                        paint_draw.line((0, y, paint_width, y), fill="#4b1f1f", width=1)
                    paint_draw.text((24, 24), "GRID STUDIO", fill="#ffdcdc")
                elif name == "Neon":
                    paint_draw.rectangle((0, 0, paint_width, paint_height), fill="#09050a")
                    paint_draw.line((50, 520, 750, 80), fill="#76d4ff", width=6)
                    paint_draw.ellipse((540, 80, 760, 300), outline="#ff53d4", width=6)
                    paint_draw.text((42, 42), "NEON NIGHTS", fill="#8cffdb")
                elif name == "Galaxy":
                    for y in range(paint_height):
                        blue = int(15 + 140 * y / paint_height)
                        paint_draw.line((0, y, paint_width, y), fill=(10, 10, blue))
                    for _ in range(120):
                        x = int(paint_width * os.urandom(1)[0] / 255)
                        y = int(paint_height * os.urandom(1)[0] / 255)
                        paint_draw.ellipse((x, y, x + 2, y + 2), fill="#ffffff")
                    paint_draw.text((28, 28), "GALAXY DREAM", fill="#d5d5ff")
                elif name == "Retro":
                    paint_draw.rectangle((0, 0, paint_width, paint_height), fill="#1c0815")
                    paint_draw.rectangle((80, 80, 320, 240), outline="#ff9f43", width=6)
                    paint_draw.rectangle((420, 120, 760, 340), outline="#6e7bff", width=6)
                    paint_draw.text((36, 520), "RETRO WAVE", fill="#ffcb77")
                elif name == "Sketch":
                    paint_draw.rectangle((0, 0, paint_width, paint_height), fill="#2a1d16")
                    paint_draw.line((110, 120, 690, 420), fill="#dcd0c0", width=2)
                    paint_draw.text((40, 42), "SKETCHBOARD", fill="#f4f1e7")
                refresh_canvas()
                status_label.config(text=f"Loaded template: {name}.")
            else:
                if name == "Grid":
                    fill_canvas("#171212")
                elif name == "Neon":
                    fill_canvas("#09050a")
                elif name == "Galaxy":
                    fill_canvas("#0a0a24")
                elif name == "Retro":
                    fill_canvas("#1c0815")
                elif name == "Sketch":
                    fill_canvas("#2a1d16")
                status_label.config(text=f"Loaded template: {name}.")

        def save_image():
            if paint_image:
                path = filedialog.asksaveasfilename(
                    title="Save drawing",
                    defaultextension=".png",
                    filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg;*.jpeg"), ("All files", "*")],
                )
                if not path:
                    return
                try:
                    paint_image.save(path)
                    status_label.config(text=f"Saved {os.path.basename(path)}.")
                except Exception:
                    status_label.config(text="Unable to save image.")
            else:
                path = filedialog.asksaveasfilename(
                    title="Save drawing",
                    defaultextension=".ps",
                    filetypes=[("PostScript", "*.ps"), ("All files", "*")],
                )
                if not path:
                    return
                try:
                    paint_canvas.postscript(file=path)
                    status_label.config(text=f"Saved {os.path.basename(path)}.")
                except Exception:
                    status_label.config(text="Unable to save drawing.")

        def undo_action():
            nonlocal paint_image, paint_draw
            if paint_image and undo_stack:
                paint_image = undo_stack.pop()
                paint_draw = ImageDraw.Draw(paint_image)
                refresh_canvas()
                status_label.config(text="Undo completed.")

        def reset_canvas():
            nonlocal paint_image, paint_draw
            push_undo()
            if paint_image:
                paint_image = Image.new("RGBA", (paint_width, paint_height), canvas_bg)
                paint_draw = ImageDraw.Draw(paint_image)
                refresh_canvas()
            else:
                paint_canvas.delete("all")
                paint_canvas.create_rectangle(0, 0, paint_width, paint_height, fill=canvas_bg, outline="")
            status_label.config(text="Canvas reset.")

        def on_press(event):
            nonlocal last_x, last_y, preview_item
            last_x, last_y = event.x, event.y
            tool = current_tool.get()
            if tool == "fill":
                push_undo()
                fill_canvas(color_var.get())
                return
            if tool in ("brush", "eraser"):
                push_undo()
                color = canvas_bg if tool == "eraser" else color_var.get()
                draw_brush(event.x, event.y, event.x, event.y, color, brush_size.get())
            elif tool == "text":
                push_undo()
                draw_text(event.x, event.y, text_value.get(), color_var.get(), brush_size.get())
            else:
                clear_preview()
                if tool == "line":
                    preview_item = paint_canvas.create_line(last_x, last_y, event.x, event.y, fill=color_var.get(), width=brush_size.get(), dash=(4, 2))
                elif tool == "rectangle":
                    preview_item = paint_canvas.create_rectangle(last_x, last_y, event.x, event.y, outline=color_var.get(), width=brush_size.get(), dash=(4, 2))
                elif tool == "oval":
                    preview_item = paint_canvas.create_oval(last_x, last_y, event.x, event.y, outline=color_var.get(), width=brush_size.get(), dash=(4, 2))

        def on_move(event):
            nonlocal last_x, last_y, preview_item
            tool = current_tool.get()
            if tool == "brush":
                draw_brush(last_x, last_y, event.x, event.y, color_var.get(), brush_size.get())
                last_x, last_y = event.x, event.y
            elif tool == "eraser":
                draw_brush(last_x, last_y, event.x, event.y, canvas_bg, brush_size.get())
                last_x, last_y = event.x, event.y
            elif tool in ("line", "rectangle", "oval") and preview_item is not None:
                paint_canvas.coords(preview_item, last_x, last_y, event.x, event.y)

        def on_release(event):
            nonlocal last_x, last_y, preview_item
            tool = current_tool.get()
            if tool in ("line", "rectangle", "oval"):
                if preview_item is not None:
                    if paint_image:
                        draw_shape(last_x, last_y, event.x, event.y, color_var.get(), brush_size.get(), tool)
                        clear_preview()
                    else:
                        clear_preview()
                        draw_shape(last_x, last_y, event.x, event.y, color_var.get(), brush_size.get(), tool)
                preview_item = None
            last_x, last_y = None, None

        paint_canvas.bind("<ButtonPress-1>", on_press)
        paint_canvas.bind("<B1-Motion>", on_move)
        paint_canvas.bind("<ButtonRelease-1>", on_release)

        tool_label = tk.Label(
            toolbar,
            text="Tools",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        )
        tool_label.pack(anchor="w", pady=(0, 8))

        tools = [
            ("brush", "Brush"),
            ("eraser", "Eraser"),
            ("line", "Line"),
            ("rectangle", "Rectangle"),
            ("oval", "Oval"),
            ("text", "Text"),
            ("fill", "Fill"),
        ]
        for tool, label in tools:
            tk.Button(
                toolbar,
                text=label,
                command=lambda value=tool: set_tool(value),
                bg="#6f1212",
                fg="#ffe9e9",
                bd=0,
                activebackground="#a02424",
                activeforeground="#ffffff",
                font=("Segoe UI", 10),
                padx=12,
                pady=8,
            ).pack(fill="x", pady=4)

        size_label = tk.Label(
            toolbar,
            text="Brush Size",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        )
        size_label.pack(anchor="w", pady=(12, 4))

        tk.Scale(
            toolbar,
            variable=brush_size,
            from_=2,
            to=40,
            orient="horizontal",
            bg="#3e0e0e",
            fg="#ffdcdc",
            troughcolor="#4f1111",
            highlightthickness=0,
        ).pack(fill="x", pady=(0, 12))

        color_label = tk.Label(
            toolbar,
            text="Colors",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        )
        color_label.pack(anchor="w", pady=(0, 8))

        palette = ["#ffffff", "#ff3b3b", "#ffcb05", "#4de1ff", "#7cff9d", "#c97cff", "#ff8c00", "#70a0ff"]
        swatch_frame = tk.Frame(toolbar, bg="#3e0e0e")
        swatch_frame.pack(fill="x", pady=(0, 8))
        for color in palette:
            tk.Button(
                swatch_frame,
                bg=color,
                activebackground=color,
                width=2,
                bd=0,
                command=lambda value=color: change_color(value),
            ).pack(side="left", padx=2, pady=2)

        tk.Label(
            toolbar,
            text="Current Color",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(4, 4))

        color_display = tk.Label(
            toolbar,
            bg=color_var.get(),
            width=12,
            height=2,
            bd=1,
            relief="solid",
        )
        color_display.pack(anchor="w", pady=(0, 12))

        custom_color_entry = tk.Entry(
            toolbar,
            textvariable=color_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=("Segoe UI", 10),
        )
        custom_color_entry.pack(fill="x", pady=(0, 8))

        tk.Button(
            toolbar,
            text="Set Custom Color",
            command=lambda: change_color(custom_color_entry.get()),
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(0, 12))

        tk.Label(
            toolbar,
            text="Text Tool",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        tk.Entry(
            toolbar,
            textvariable=text_value,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=("Segoe UI", 10),
        ).pack(fill="x", pady=(0, 12))

        action_frame = tk.Frame(toolbar, bg="#3e0e0e")
        action_frame.pack(fill="x")

        tk.Button(
            action_frame,
            text="Undo",
            command=undo_action,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            action_frame,
            text="Clear",
            command=reset_canvas,
            bg="#5c0e0e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#7f1515",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        tk.Button(
            toolbar,
            text="Save Image",
            command=save_image,
            bg="#6f1212",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a02424",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(12, 0))

        tk.Button(
            toolbar,
            text="Download Image",
            command=save_image,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(8, 0))

        tk.Label(
            template_panel,
            text="Templates",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 8), padx=12)

        template_listbox = tk.Listbox(
            template_panel,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=("Segoe UI", 10),
            height=8,
        )
        template_listbox.pack(fill="x", padx=12)

        template_names = ["Grid", "Neon", "Galaxy", "Retro", "Sketch"]
        for name in template_names:
            template_listbox.insert("end", name)

        def apply_selected_template():
            selection = template_listbox.curselection()
            if not selection:
                return
            name = template_names[selection[0]]
            load_template(name)

        tk.Button(
            template_panel,
            text="Apply Template",
            command=apply_selected_template,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", padx=12, pady=(8, 0))

        filter_label = tk.Label(
            template_panel,
            text="Filters",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 11, "bold"),
        )
        filter_label.pack(anchor="w", pady=(16, 8), padx=12)

        tk.Button(
            template_panel,
            text="Grayscale",
            command=lambda: apply_image_filter("grayscale"),
            bg="#6f1212",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a02424",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", padx=12, pady=(0, 4))

        tk.Button(
            template_panel,
            text="Invert",
            command=lambda: apply_image_filter("invert"),
            bg="#6f1212",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a02424",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", padx=12, pady=(0, 4))

        tk.Button(
            template_panel,
            text="Blur",
            command=lambda: apply_image_filter("blur"),
            bg="#6f1212",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a02424",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(fill="x", padx=12, pady=(0, 8))

        status_label = tk.Label(
            template_panel,
            text="Pick a tool, choose a color, and draw.",
            bg="#3e0e0e",
            fg="#ffdcdc",
            font=("Segoe UI", 10),
            wraplength=200,
            justify="left",
        )
        status_label.pack(fill="x", padx=12, pady=(12, 0))

        refresh_canvas()

    def open_browser(self, launch_url="https://www.google.com"):
        win = tk.Toplevel(self)
        win.title("FBrowse")
        win.geometry("760x540+140+100")
        win.configure(bg="#2a0808")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="FBrowse",
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        url_frame = tk.Frame(body, bg="#2a0808")
        url_frame.pack(fill="x", pady=(0, 12))
        url_var = tk.StringVar(value=launch_url)
        url_entry = tk.Entry(
            url_frame,
            textvariable=url_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=("Segoe UI", 10),
        )
        url_entry.pack(side="left", fill="x", expand=True, ipady=6)

        status_label = tk.Label(
            body,
            text="Browse fast and keep your pages inside Fleeji. Use Go or the quick links.",
            bg="#2a0808",
            fg="#ffdcdc",
            font=("Segoe UI", 10),
            anchor="w",
            justify="left",
        )
        status_label.pack(fill="x", pady=(0, 8))

        def open_url():
            url = url_var.get().strip()
            if not url:
                return
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            try:
                webbrowser.open_new_tab(url)
                status_label.config(text=f"Opened {url} in Fleeji browser.")
            except Exception:
                status_label.config(text="Unable to open the page. Please try a different address.")

        tk.Button(
            url_frame,
            text="Go",
            command=open_url,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(side="left", padx=(8, 0))

        quick_frame = tk.Frame(body, bg="#2a0808")
        quick_frame.pack(fill="x", pady=(0, 12))

        quick_links = list(self.browser_quick_links)
        for label, link in quick_links:
            if label == "VS Code" and link == "vscode-app":
                command = self.open_vs_code
            else:
                command = lambda link=link: webbrowser.open_new_tab(link)
            tk.Button(
                quick_frame,
                text=label,
                command=command,
                bg="#6d1212",
                fg="#ffe9e9",
                bd=0,
                activebackground="#8f1b1b",
                activeforeground="#ffffff",
                font=("Segoe UI", 10),
                padx=10,
                pady=8,
            ).pack(side="left", padx=4)

        preview_box = tk.Text(
            body,
            bg="#1f0a0a",
            fg="#e8dcdc",
            bd=0,
            wrap="word",
            font=("Segoe UI", 10),
            height=12,
            state="normal",
        )
        preview_box.insert(
            "1.0",
            "Welcome to Fleeji browser. Use the address bar to open any web page, watch YouTube, or learn programming languages and graphics APIs.",
        )
        preview_box.configure(state="disabled")
        preview_box.pack(fill="both", expand=True)

        url_entry.bind("<Return>", lambda event: open_url())

    def open_terminal(self):
        win = tk.Toplevel(self)
        win.title("Fleeji Terminal")
        win.geometry("760x520+130+100")
        win.configure(bg="#2a0808")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Fleeji Terminal",
            bg="#5f1414",
            fg="#ffe9e9",
            font=("Segoe UI", 12, "bold"),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        output = tk.Text(
            body,
            bg="#170909",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            bd=0,
            wrap="word",
            font=("Consolas", 10),
            state="disabled",
        )
        output.pack(fill="both", expand=True)

        command_frame = tk.Frame(body, bg="#2a0808")
        command_frame.pack(fill="x", pady=(8, 0))

        command_var = tk.StringVar()
        command_entry = tk.Entry(
            command_frame,
            textvariable=command_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=("Consolas", 10),
        )
        command_entry.pack(side="left", fill="x", expand=True, ipady=6)

        def append_output(text):
            output.configure(state="normal")
            output.insert("end", text)
            output.see("end")
            output.configure(state="disabled")

        def run_command(event=None):
            command = command_var.get().strip()
            if not command:
                return
            append_output(f"> {command}\n")
            command_var.set("")

            normalized = command.lower().strip()
            if normalized in ("store", "microsoft store", "ms store"):
                self.open_microsoft_store()
                append_output("Opening Microsoft Store...\n")
                return
            if normalized in ("polytoria", "open polytoria"):
                self.open_polytoria()
                append_output("Opening Polytoria...\n")
                return
            if normalized in ("clear", "cls"):
                output.configure(state="normal")
                output.delete("1.0", "end")
                output.configure(state="disabled")
                return

            try:
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    stdin=subprocess.PIPE,
                    text=True,
                )
                stdout, stderr = process.communicate(timeout=15)
                if stdout:
                    append_output(stdout)
                if stderr:
                    append_output(stderr)
            except subprocess.TimeoutExpired:
                process.kill()
                append_output("Command timed out.\n")
            except Exception as exc:
                append_output(f"Error: {exc}\n")

        command_entry.bind("<Return>", run_command)

        tk.Button(
            command_frame,
            text="Run",
            command=run_command,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
        ).pack(side="left", padx=(8, 0))

        helper = tk.Label(
            body,
            text="Use Windows commands directly. Type 'store' or 'polytoria' to open them.",
            bg="#2a0808",
            fg="#ffdcdc",
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        )
        helper.pack(fill="x", pady=(6, 0))

    def open_microsoft_store(self):
        try:
            os.startfile("ms-windows-store:")
        except Exception:
            webbrowser.open_new_tab("https://www.microsoft.com/store")

    def open_polytoria(self):
        webbrowser.open_new_tab("https://polytoria.com")

    def open_settings(self):
        win = tk.Toplevel(self)
        win.title("Fleeji Settings")
        win.geometry("640x480+180+140")
        win.configure(bg="#2a0808")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Fleeji Settings",
            bg="#5f1414",
            fg="#ffe9e9",
            font=self.get_font(12, True),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#2a0808")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        content_frame = tk.Frame(body, bg="#2a0808")
        content_frame.pack(fill="both", expand=True)

        left_col = tk.Frame(content_frame, bg="#2a0808")
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 8))

        right_col = tk.Frame(content_frame, bg="#2a0808")
        right_col.pack(side="right", fill="both", expand=True, padx=(8, 0))

        tk.Label(
            left_col,
            text="Wallpaper",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(0, 8))

        current_wallpaper = tk.Label(
            left_col,
            text=os.path.basename(self.wallpaper_path) if self.wallpaper_path else "Using default Fleeji theme",
            bg="#2a0808",
            fg="#dcdcdc",
            font=self.get_font(10),
            anchor="w",
            justify="left",
        )
        current_wallpaper.pack(fill="x", pady=(0, 12))

        animated_var = tk.BooleanVar(value=self.animated_wallpaper)

        def choose_wallpaper():
            path = filedialog.askopenfilename(
                title="Choose wallpaper",
                filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.gif"), ("All files", "*")],
            )
            if not path:
                return
            self.animated_wallpaper = False
            animated_var.set(False)
            self.set_wallpaper(path)
            current_wallpaper.config(text=os.path.basename(path))

        def reset_wallpaper():
            self.animated_wallpaper = False
            animated_var.set(False)
            self.wallpaper_path = None
            self.wallpaper_image = None
            current_wallpaper.config(text="Using default Fleeji theme")
            event = tk.Event()
            event.width = self.background.winfo_width() or self.winfo_width()
            event.height = self.background.winfo_height() or self.winfo_height()
            self.draw_background(event)

        def toggle_hacker_mode():
            self.animated_wallpaper = animated_var.get()
            if self.animated_wallpaper:
                self.wallpaper_path = None
                self.wallpaper_image = None
                current_wallpaper.config(text="Hacker mode animated wallpaper")
                self.draw_hacker_background()
            else:
                current_wallpaper.config(text=os.path.basename(self.wallpaper_path) if self.wallpaper_path else "Using default Fleeji theme")
                event = tk.Event()
                event.width = self.background.winfo_width() or self.winfo_width()
                event.height = self.background.winfo_height() or self.winfo_height()
                self.draw_background(event)

        tk.Checkbutton(
            left_col,
            text="Hacker Mode Wallpaper",
            variable=animated_var,
            command=toggle_hacker_mode,
            bg="#2a0808",
            fg="#ffdcdc",
            selectcolor="#2a0808",
            activebackground="#3d0d0d",
            activeforeground="#ffffff",
            font=self.get_font(10),
        ).pack(fill="x", pady=(12, 0))

        btn_frame = tk.Frame(left_col, bg="#2a0808")
        btn_frame.pack(fill="x")

        tk.Button(
            btn_frame,
            text="Choose Wallpaper",
            command=choose_wallpaper,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            btn_frame,
            text="Reset Wallpaper",
            command=reset_wallpaper,
            bg="#5c0e0e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#7f1515",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left")

        tk.Label(
            left_col,
            text="Font",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(16, 8))

        font_family_var = tk.StringVar(value=self.base_font_family)
        font_size_var = tk.IntVar(value=self.base_font_size)

        tk.OptionMenu(
            left_col,
            font_family_var,
            "Segoe UI",
            "Arial",
            "Calibri",
            "Verdana",
            "Tahoma",
            "Consolas",
            "Courier New",
            "Times New Roman",
        ).config(
            bg="#4f1111",
            fg="#ffdcdc",
            bd=0,
            activebackground="#6a1212",
            activeforeground="#ffffff",
            font=self.get_font(10),
            highlightthickness=0,
        )
        font_menu = tk.OptionMenu(
            left_col,
            font_family_var,
            "Segoe UI",
            "Arial",
            "Calibri",
            "Verdana",
            "Tahoma",
            "Consolas",
            "Courier New",
            "Times New Roman",
        )
        font_menu.config(
            bg="#4f1111",
            fg="#ffdcdc",
            bd=0,
            activebackground="#6a1212",
            activeforeground="#ffffff",
            font=self.get_font(10),
            highlightthickness=0,
        )
        font_menu.pack(fill="x", pady=(0, 8))

        size_frame = tk.Frame(left_col, bg="#2a0808")
        size_frame.pack(fill="x", pady=(0, 12))

        tk.Label(
            size_frame,
            text="Size:",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(10),
        ).pack(side="left")

        tk.Spinbox(
            size_frame,
            from_=8,
            to=24,
            textvariable=font_size_var,
            width=5,
            bg="#4f1111",
            fg="#ffdcdc",
            bd=0,
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        ).pack(side="left", padx=(8, 0))

        def apply_font_settings():
            self.base_font_family = font_family_var.get()
            self.base_font_size = font_size_var.get()
            self.option_add("*Font", self.get_font())
            self.start_button.config(font=self.get_font(10, True))
            self.clock_label.config(font=self.get_font(10))
            self.refresh_start_menu()

        tk.Button(
            left_col,
            text="Apply Font",
            command=apply_font_settings,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(fill="x")

        tk.Label(
            right_col,
            text="Browser Quick Links",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(0, 8))

        quick_links_listbox = tk.Listbox(
            right_col,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=self.get_font(10),
            height=8,
        )
        quick_links_listbox.pack(fill="both", expand=True, pady=(0, 8))

        quick_label_var = tk.StringVar()
        quick_url_var = tk.StringVar()

        tk.Entry(
            right_col,
            textvariable=quick_label_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 4))

        tk.Entry(
            right_col,
            textvariable=quick_url_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 8))

        def refresh_quick_links():
            quick_links_listbox.delete(0, "end")
            for label, link in self.browser_quick_links:
                quick_links_listbox.insert("end", f"{label} - {link}")

        def add_quick_link():
            label = quick_label_var.get().strip()
            url = quick_url_var.get().strip()
            if not url:
                return
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            self.browser_quick_links.append((label or url, url))
            quick_label_var.set("")
            quick_url_var.set("")
            refresh_quick_links()

        def remove_quick_link():
            selection = quick_links_listbox.curselection()
            if not selection:
                return
            index = selection[0]
            del self.browser_quick_links[index]
            refresh_quick_links()

        quick_button_frame = tk.Frame(right_col, bg="#2a0808")
        quick_button_frame.pack(fill="x")

        tk.Button(
            quick_button_frame,
            text="Add Quick Link",
            command=add_quick_link,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            quick_button_frame,
            text="Remove Selected",
            command=remove_quick_link,
            bg="#5c0e0e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#7f1515",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        tk.Label(
            right_col,
            text="Start Menu Buttons",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(16, 8))

        start_menu_listbox = tk.Listbox(
            right_col,
            bg="#4f1111",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=self.get_font(10),
            height=6,
        )
        start_menu_listbox.pack(fill="both", expand=True, pady=(0, 8))

        start_label_var = tk.StringVar()
        start_target_var = tk.StringVar()

        tk.Entry(
            right_col,
            textvariable=start_label_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 4))

        tk.Entry(
            right_col,
            textvariable=start_target_var,
            bg="#4f1111",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 8))

        def refresh_start_buttons():
            start_menu_listbox.delete(0, "end")
            for item in self.custom_start_menu_items:
                start_menu_listbox.insert("end", f"{item['label']} -> {item['target']}")

        def add_start_button():
            label = start_label_var.get().strip()
            target = start_target_var.get().strip()
            if not target:
                return
            self.add_start_menu_button(label, target)
            start_label_var.set("")
            start_target_var.set("")
            refresh_start_buttons()
            self.refresh_start_menu()

        def remove_start_button():
            selection = start_menu_listbox.curselection()
            if not selection:
                return
            index = selection[0]
            del self.custom_start_menu_items[index]
            refresh_start_buttons()
            self.refresh_start_menu()

        start_button_frame = tk.Frame(right_col, bg="#2a0808")
        start_button_frame.pack(fill="x")

        tk.Button(
            start_button_frame,
            text="Add Button",
            command=add_start_button,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            start_button_frame,
            text="Remove Selected",
            command=remove_start_button,
            bg="#5c0e0e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#7f1515",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        tk.Label(
            right_col,
            text="Developer Settings",
            bg="#2a0808",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(16, 8))

        dev_mode_var = tk.BooleanVar(value=self.dev_mode)
        perf_mode_var = tk.BooleanVar(value=self.performance_mode)

        dev_status_label = tk.Label(
            right_col,
            text="Enable developer mode to unlock Dev Tools and faster rendering.",
            bg="#2a0808",
            fg="#dcdcdc",
            font=self.get_font(10),
            wraplength=260,
            justify="left",
        )
        dev_status_label.pack(fill="x", pady=(0, 8))

        def toggle_performance_mode():
            self.performance_mode = perf_mode_var.get()
            if self.performance_mode:
                dev_status_label.config(text="Performance boost enabled for dev mode.")
            else:
                dev_status_label.config(text="Standard desktop rendering enabled.")
            event = tk.Event()
            event.width = self.background.winfo_width() or self.winfo_width()
            event.height = self.background.winfo_height() or self.winfo_height()
            self.draw_background(event)

        def toggle_dev_mode():
            self.dev_mode = dev_mode_var.get()
            if self.dev_mode:
                if self.dev_menu_item not in self.start_menu_builtins:
                    self.start_menu_builtins.insert(0, self.dev_menu_item)
                perf_mode_var.set(True)
                self.performance_mode = True
                dev_status_label.config(text="Dev mode enabled. Dev Tools added to Start menu.")
            else:
                self.start_menu_builtins[:] = [item for item in self.start_menu_builtins if item is not self.dev_menu_item]
                dev_status_label.config(text="Dev mode disabled.")
            self.refresh_start_menu()
            toggle_performance_mode()

        tk.Checkbutton(
            right_col,
            text="Enable Dev Mode",
            variable=dev_mode_var,
            command=toggle_dev_mode,
            bg="#2a0808",
            fg="#ffdcdc",
            selectcolor="#2a0808",
            activebackground="#3d0d0d",
            activeforeground="#ffffff",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 4))

        tk.Checkbutton(
            right_col,
            text="Performance Boost",
            variable=perf_mode_var,
            command=toggle_performance_mode,
            bg="#2a0808",
            fg="#ffdcdc",
            selectcolor="#2a0808",
            activebackground="#3d0d0d",
            activeforeground="#ffffff",
            font=self.get_font(10),
        ).pack(fill="x", pady=(0, 12))

        refresh_quick_links()
        refresh_start_buttons()

    def open_help(self):
        self.open_window(
            "Fleeji Help",
            "Welcome to Fleeji OS Help.\n\nUse the Start menu to launch Explorer, FBrowse, Paint Studio, Search, Terminal, Settings, and more.\n\nIn Explorer, double-click folders to navigate and files to open them. Use the executable launcher to add and run apps.\n\nIf a page or app does not open, ensure the target is available, then try again.\n\nFor support, visit the Fleeji website or community resources.",
        )

    def open_about(self):
        self.open_window(
            "About Fleeji",
            "Fleeji OS is a custom OS  created in Python.\n\nIt features a unique Fleeji interface with a paint studio, a start menu, browser, and quick access applications.\n\nEnjoy the branding, the animations, and the desktop experience.",
        )

    def open_dev_tools(self):
        win = tk.Toplevel(self)
        win.title("Dev Tools")
        win.geometry("820x560+140+100")
        win.configure(bg="#1d1414")

        header = tk.Frame(win, bg="#5f1414")
        header.pack(fill="x")
        tk.Label(
            header,
            text="Dev Tools",
            bg="#5f1414",
            fg="#ffe9e9",
            font=self.get_font(12, True),
            padx=12,
            pady=10,
        ).pack(side="left")

        body = tk.Frame(win, bg="#1c1212")
        body.pack(fill="both", expand=True, padx=12, pady=12)

        left_panel = tk.Frame(body, bg="#2f1b1b", width=280)
        left_panel.pack(side="left", fill="y", padx=(0, 8))
        left_panel.pack_propagate(False)

        right_panel = tk.Frame(body, bg="#2f1b1b")
        right_panel.pack(side="right", fill="both", expand=True)

        status_frame = tk.Frame(left_panel, bg="#2f1b1b")
        status_frame.pack(fill="x", pady=(0, 12))

        tk.Label(
            status_frame,
            text="Status",
            bg="#2f1b1b",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(0, 8))

        dev_mode_text = "Enabled" if self.dev_mode else "Disabled"
        perf_mode_text = "Enabled" if self.performance_mode else "Disabled"

        for label, value in [
            ("Dev Mode:", dev_mode_text),
            ("Performance Boost:", perf_mode_text),
            ("Current Path:", os.getcwd()),
            ("Script:", os.path.basename(self.code_file_path)),
        ]:
            tk.Label(
                status_frame,
                text=f"{label} {value}",
                bg="#2f1b1b",
                fg="#dcdcdc",
                font=self.get_font(10),
                anchor="w",
                justify="left",
                wraplength=260,
            ).pack(fill="x", pady=(0, 4))

        tk.Button(
            status_frame,
            text="Refresh Status",
            command=lambda: self._refresh_dev_tools_status(win),
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(fill="x", pady=(8, 0))

        tk.Label(
            left_panel,
            text="Start Menu Items",
            bg="#2f1b1b",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(16, 8))

        start_menu_list = tk.Listbox(
            left_panel,
            bg="#331c1c",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=self.get_font(10),
            height=10,
        )
        start_menu_list.pack(fill="both", expand=True)

        for item in self.start_menu_builtins + self.custom_start_menu_items:
            start_menu_list.insert("end", item["label"])

        tk.Label(
            left_panel,
            text="Quick Links",
            bg="#2f1b1b",
            fg="#ffdcdc",
            font=self.get_font(11, True),
        ).pack(anchor="w", pady=(16, 8))

        quick_link_list = tk.Listbox(
            left_panel,
            bg="#331c1c",
            fg="#ffdcdc",
            selectbackground="#8c2020",
            activestyle="none",
            font=self.get_font(10),
            height=6,
        )
        quick_link_list.pack(fill="both", expand=True)

        for label, url in self.browser_quick_links:
            quick_link_list.insert("end", f"{label} -> {url}")

        command_frame = tk.Frame(right_panel, bg="#2f1b1b")
        command_frame.pack(fill="x", pady=(0, 8))

        command_var = tk.StringVar()
        command_entry = tk.Entry(
            command_frame,
            textvariable=command_var,
            bg="#3c1d1d",
            fg="#ffdcdc",
            insertbackground="#ffdcdc",
            font=self.get_font(10),
        )
        command_entry.pack(side="left", fill="x", expand=True, ipady=6)

        def run_dev_command():
            command = command_var.get().strip()
            if not command:
                return
            try:
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    stdin=subprocess.PIPE,
                    text=True,
                )
                stdout, stderr = process.communicate(timeout=15)
                output_text.configure(state="normal")
                if stdout:
                    output_text.insert("end", f"$ {command}\n{stdout}\n")
                if stderr:
                    output_text.insert("end", f"ERR: {stderr}\n")
                if not stdout and not stderr:
                    output_text.insert("end", f"$ {command}\n(no output)\n")
                output_text.see("end")
                output_text.configure(state="disabled")
            except subprocess.TimeoutExpired:
                output_text.configure(state="normal")
                output_text.insert("end", f"$ {command}\nCommand timed out.\n")
                output_text.configure(state="disabled")
                output_text.see("end")
            except Exception as exc:
                output_text.configure(state="normal")
                output_text.insert("end", f"$ {command}\nError: {exc}\n")
                output_text.configure(state="disabled")
                output_text.see("end")

        tk.Button(
            command_frame,
            text="Run",
            command=run_dev_command,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(side="left", padx=(8, 0))

        output_text = tk.Text(
            right_panel,
            bg="#120f0f",
            fg="#d7d7d7",
            bd=0,
            wrap="word",
            font=self.get_font(10),
            state="normal",
        )
        output_text.insert("1.0", "Developer console ready. Enter a shell command above and press Run.\n")
        output_text.configure(state="disabled")
        output_text.pack(fill="both", expand=True)

        def open_script_folder():
            script_folder = os.path.dirname(self.code_file_path)
            try:
                os.startfile(script_folder)
            except Exception:
                webbrowser.open_new_tab(f"file:///{script_folder}")

        bottom_frame = tk.Frame(right_panel, bg="#2f1b1b")
        bottom_frame.pack(fill="x", pady=(8, 0))
        tk.Button(
            bottom_frame,
            text="Reveal Script Folder",
            command=open_script_folder,
            bg="#7b1e1e",
            fg="#ffe9e9",
            bd=0,
            activebackground="#a22d2d",
            activeforeground="#ffffff",
            font=self.get_font(10),
            padx=14,
            pady=8,
        ).pack(fill="x")

        command_entry.bind("<Return>", lambda event: run_dev_command())

    def _refresh_dev_tools_status(self, window):
        # Rebuild the window if status changes after opening dev tools.
        if window.winfo_exists():
            window.destroy()
            self.open_dev_tools()


if __name__ == "__main__":
    selected_user = None
    try:
        if sys.stdin.isatty():
            print("Account system: (L)ogin, (R)egister, (S)kip")
            while True:
                choice = input("Choose [L/R/S]: ").strip().lower()
                if choice == "r":
                    selected_user = register_interactive()
                    break
                if choice == "l":
                    selected_user = login_interactive()
                    break
                if choice == "s" or choice == "":
                    break
                print("Please enter L, R, or S.")
    except Exception:
        # Non-interactive environment or input error: continue without account.
        selected_user = None

    app = FleejiOS()
    if selected_user:
        try:
            apply_user_settings(app, selected_user)
        except Exception:
            pass
    app.mainloop()
