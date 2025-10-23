import socket
import threading
import queue
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
import os
import io
import math
import sys  # <-- for PyInstaller base path

# =============== CONFIG ===============
APP_TITLE  = "ALMC Cloud Logger"
APP_WIDTH  = 600    # tight layout
APP_HEIGHT = 500

DEFAULT_IP   = "10.217.84.96"
DEFAULT_PORT = 8071

RECV_BUF        = 4096
SOCKET_TIMEOUT  = 0.5  # seconds
LOG_DIR         = "logs"

# --- PyInstaller-friendly asset path ---
# When bundled as an exe, assets are extracted under sys._MEIPASS
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LOGO_PATH = os.path.join(BASE_DIR, "ALMC_logo.png")  # embedded via --add-data

# Smaller popups (no wasted space)
SCHEDULES_W, SCHEDULES_H = 420, 180
FILTERED_W,  FILTERED_H  = 720, 420

# Users
USERS = {
    "admin": "admin",
    "user1": "1234",
    "user2": "1234",
}

def ts():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def safe_int(s, default):
    try: return int(s)
    except: return default


# =============== APP ===============
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        # fixed size, centered, not resizable
        self.geometry(f"{APP_WIDTH}x{APP_HEIGHT}+{self._center_x(APP_WIDTH)}+{self._center_y(APP_HEIGHT)}")
        self.resizable(False, False)

        # session/user
        self.current_user = None
        self.current_role = None

        # socket/threads
        self.sock = None
        self.connected = False
        self.stop_event = threading.Event()
        self.recv_thread = None
        self.msg_queue = queue.Queue()

        # logging
        self.live_view_enabled = True
        self.session_file_path = None
        self.file_lock = threading.Lock()

        # pages
        self.container = ttk.Frame(self)
        self.container.pack(fill=tk.BOTH, expand=True)

        self.frames = {}
        for F in (LoginPage, MainPage):
            frame = F(parent=self.container, controller=self)
            self.frames[F.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show("LoginPage")
        self.after(100, self._drain_queue)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # -------- window centering helpers --------
    def _center_x(self, w): return max(0, (self.winfo_screenwidth()  // 2) - (w // 2))
    def _center_y(self, h): return max(0, (self.winfo_screenheight() // 2) - (h // 2))

    def show(self, name):
        self.frames[name].tkraise()

    # ============ CONNECT/DISCONNECT ============
    def do_connect(self, ip, port):
        if self.connected:
            messagebox.showinfo("Connected", f"Already connected to {ip}:{port}")
            return

        os.makedirs(LOG_DIR, exist_ok=True)
        self.session_file_path = os.path.join(LOG_DIR, f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        try:
            with open(self.session_file_path, "w", encoding="utf-8") as f:
                f.write(f"[{ts()}] [INFO] Session started by {self.current_user}\n")
        except Exception as e:
            messagebox.showerror("File error", f"Could not create session log:\n{e}")
            return

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)
            self.sock.connect((ip, port))
            self.sock.settimeout(SOCKET_TIMEOUT)
        except Exception as e:
            self._enqueue(f"[{ts()}] [ERROR] Connect failed: {e}\n")
            try:
                if self.sock: self.sock.close()
            except: pass
            self.sock = None
            return

        self.connected = True
        self._enqueue(f"[{ts()}] [INFO] Connected to {ip}:{port}\n")
        self.stop_event.clear()
        self.recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
        self.recv_thread.start()

        main = self.frames["MainPage"]
        main.set_connect_state(True)

    def do_disconnect(self):
        if not self.connected: return
        self.stop_event.set()
        try:
            if self.sock:
                try: self.sock.shutdown(socket.SHUT_RDWR)
                except: pass
                self.sock.close()
        except: pass
        finally:
            self.sock = None
        self.connected = False
        self._enqueue(f"[{ts()}] [INFO] Disconnected\n")
        main = self.frames["MainPage"]
        main.set_connect_state(False)

    def _recv_loop(self):
        buffer = bytearray()
        while not self.stop_event.is_set():
            try:
                chunk = self.sock.recv(RECV_BUF)
                if not chunk:
                    self._enqueue(f"[{ts()}] [INFO] Connection closed by remote host.\n")
                    break
                buffer.extend(chunk)

                # split on CR/LF; if absent, will dump chunks on next new line
                while b"\n" in buffer or b"\r" in buffer:
                    line, rest = self._splitline(buffer)
                    buffer = rest
                    try: text = line.decode(errors="replace")
                    except: text = str(line)

                    # always store to session file
                    self._append_to_file(f"[{ts()}] {text}\n")
                    # show on screen only when Live is ON
                    if self.live_view_enabled:
                        self._enqueue(f"[{ts()}] {text}\n")

            except socket.timeout:
                continue
            except OSError:
                break
            except Exception as e:
                self._enqueue(f"[{ts()}] [ERROR] Receive error: {e}\n")
                break

        self.connected = False
        self._enqueue("__SET_STATUS_DISCONNECTED__")



    @staticmethod
    def _splitline(buf: bytearray):
        i_n = buf.find(b"\n")
        i_r = buf.find(b"\r")
        idxs = [i for i in (i_n, i_r) if i != -1]
        if not idxs:
            line = bytes(buf)
            return line, bytearray()
        i = min(idxs)
        line = buf[:i]
        j = i
        while j < len(buf) and buf[j] in (10, 13):
            j += 1
        rest = buf[j:]
        return bytes(line), rest

    def _append_to_file(self, text):
        if not self.session_file_path: return
        with self.file_lock:
            with open(self.session_file_path, "a", encoding="utf-8") as f:
                f.write(text)

    # -------- queue -> UI --------
    def _enqueue(self, msg): self.msg_queue.put(msg)

    def _drain_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg == "__SET_STATUS_DISCONNECTED__":
                    main = self.frames["MainPage"]
                    main.set_connect_state(False)
                else:
                    main = self.frames["MainPage"]
                    if isinstance(main, MainPage):
                        main.append_log(msg)
        except queue.Empty:
            pass
        self.after(100, self._drain_queue)

    # -------- schedules helpers --------
    def open_schedules_popup(self):
        SchedulesPopup(self)

    def read_session_for_range(self, start_dt, end_dt):
        if not self.session_file_path or not os.path.exists(self.session_file_path):
            return ""
        out = io.StringIO()
        with open(self.session_file_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.startswith("["):
                    continue
                try:
                    ts_str = line[1:20]  # YYYY-mm-dd HH:MM:SS
                    dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
                except:
                    continue
                if (start_dt is None or dt >= start_dt) and (end_dt is None or dt <= end_dt):
                    out.write(line)
        return out.getvalue()

    def download_range_to_file(self, start_dt, end_dt, suggested_name=None):
        data = self.read_session_for_range(start_dt, end_dt)
        if not data:
            messagebox.showinfo("No data", "No data found for the chosen time range.")
            return
        default_name = suggested_name or f"data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path = filedialog.asksaveasfilename(
            title="Download data as...",
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path: return
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
        messagebox.showinfo("Downloaded", f"Saved: {path}")

    def on_close(self):
        try: self.do_disconnect()
        finally: self.destroy()


# =============== LOGIN PAGE ===============
class LoginPage(ttk.Frame):
    """
    Centered logo (auto-trim & scale), centered single-column form.
    """
    def __init__(self, parent, controller: App):
        super().__init__(parent)
        self.controller = controller

        outer = ttk.Frame(self)
        outer.place(relx=0.5, rely=0.5, anchor="center")

        vstack = ttk.Frame(outer)   # logo + form stack
        vstack.pack()

        # Logo
        self.logo_label = ttk.Label(vstack)
        self.logo_label.pack(pady=(0, 16))
        # Use ~90% of window width to avoid a wide empty band
        max_logo_w = int(APP_WIDTH * 0.9)
        self._load_logo(LOGO_PATH, max_w=max_logo_w, max_h=180)

        # Centered single-column form
        form = ttk.Frame(vstack)
        form.pack()

        ttk.Label(form, text="User").pack(pady=(0, 2))
        self.user_var = tk.StringVar(value="admin")
        user_box = ttk.Combobox(
            form, textvariable=self.user_var,
            values=list(USERS.keys()), width=22,
            state="readonly", justify="center"
        )
        user_box.pack(pady=2)

        ttk.Label(form, text="Password").pack(pady=(8, 2))
        self.pass_var = tk.StringVar(value="")
        pass_entry = ttk.Entry(form, textvariable=self.pass_var,
                               show="*", width=24, justify="center")
        pass_entry.pack(pady=2)

        ttk.Button(form, text="Login", command=self.on_login, width=18).pack(pady=(10, 0))

        self.msg = ttk.Label(form, text="", foreground="crimson")
        self.msg.pack(pady=(6, 0))

    def _load_logo(self, path, max_w=700, max_h=180):
        """
        Try to load via Pillow and crop transparent margins; fallback to tk.PhotoImage.
        """
        try:
            from PIL import Image, ImageTk
            if not os.path.exists(path):
                self.logo_label.configure(text="(Place ALMC_logo.png next to the script)")
                return
            img = Image.open(path).convert("RGBA")
            alpha = img.split()[-1]
            bbox = alpha.getbbox()
            if bbox:
                img = img.crop(bbox)

            w, h = img.size
            scale = max(w / max_w, h / max_h, 1.0)
            if scale > 1.0:
                new_size = (int(w / scale), int(h / scale))
                img = img.resize(new_size, Image.LANCZOS)

            self.logo_img = ImageTk.PhotoImage(img)
            self.logo_label.configure(image=self.logo_img)

        except Exception:
            # Fallback without Pillow
            try:
                if os.path.exists(path):
                    img = tk.PhotoImage(file=path)
                    w, h = img.width(), img.height()
                    scale = max(w / max_w, h / max_h, 1.0)
                    if scale > 1.0:
                        k = max(1, math.ceil(scale))
                        img = img.subsample(k, k)
                    self.logo_img = img
                    self.logo_label.configure(image=self.logo_img)
                else:
                    self.logo_label.configure(text="(Place ALMC_logo.png next to the script)")
            except Exception:
                self.logo_label.configure(text="(Logo load failed)")

    def on_login(self):
        user = self.user_var.get().strip()
        pwd  = self.pass_var.get()
        if user in USERS and USERS[user] == pwd:
            self.controller.current_user = user
            self.controller.current_role = "admin" if user == "admin" else "user"
            self.pass_var.set("")
            self.msg.configure(text="")
            main = self.controller.frames["MainPage"]
            main.set_user_banner(user)
            self.controller.show("MainPage")
        else:
            self.msg.configure(text="Invalid username or password")


# =============== MAIN PAGE ===============
class MainPage(ttk.Frame):
    def __init__(self, parent, controller: App):
        super().__init__(parent)
        self.controller = controller

        # Top bar
        top = ttk.Frame(self, padding=10)
        top.pack(fill=tk.X)

        self.user_banner = ttk.Label(top, text="User: -", font=("Segoe UI", 9))
        self.user_banner.grid(row=0, column=0, sticky="w", padx=(0, 15))

        ttk.Label(top, text="IP").grid(row=0, column=1, sticky="w")
        self.ip_var = tk.StringVar(value=DEFAULT_IP)
        ttk.Entry(top, textvariable=self.ip_var, width=16).grid(row=0, column=2, padx=(5, 15))

        ttk.Label(top, text="Port").grid(row=0, column=3, sticky="w")
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))
        ttk.Entry(top, textvariable=self.port_var, width=8).grid(row=0, column=4, padx=(5, 15))

        self.live_btn = ttk.Button(top, text="Live: ON", command=self.toggle_live)
        self.live_btn.grid(row=0, column=5, padx=(0, 8))

        self.sched_btn = ttk.Button(top, text="Schedules", command=self.controller.open_schedules_popup)
        self.sched_btn.grid(row=0, column=6, padx=(0, 8))

        # The button itself shows status: "Connect" / "Connected"
        self.connect_btn = ttk.Button(top, text="Connect", command=self.on_connect)
        self.connect_btn.grid(row=0, column=7, padx=(0, 8))

        # Let the last grid column stretch so buttons don't crowd
        top.grid_columnconfigure(8, weight=1)

        # Log area (fills fully)
        mid = ttk.Frame(self, padding=(10, 0, 10, 10))
        mid.pack(fill=tk.BOTH, expand=True)

        logwrap = ttk.Frame(mid)
        logwrap.pack(fill=tk.BOTH, expand=True)

        self.text = tk.Text(logwrap, wrap="none", height=30, state="disabled", font=("Consolas", 10))
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        yscroll = ttk.Scrollbar(logwrap, orient="vertical", command=self.text.yview)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.configure(yscrollcommand=yscroll.set)

        xscroll = ttk.Scrollbar(mid, orient="horizontal", command=self.text.xview)
        xscroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.text.configure(xscrollcommand=xscroll.set)

    # ---- helpers ----
    def set_user_banner(self, u):
        self.user_banner.configure(text=f"User: {u}")

    def set_connect_state(self, connected: bool):
        # Status lives on the button text
        self.connect_btn.configure(text=("Connected" if connected else "Connect"))

    def toggle_live(self):
        self.controller.live_view_enabled = not self.controller.live_view_enabled
        self.live_btn.configure(text=f"Live: {'ON' if self.controller.live_view_enabled else 'OFF'}")

    def on_connect(self):
        if self.controller.connected:
            self.controller.do_disconnect()
            self.set_connect_state(False)
        else:
            ip = self.ip_var.get().strip()
            port = safe_int(self.port_var.get().strip(), DEFAULT_PORT)
            if not ip:
                messagebox.showerror("Invalid IP", "Please enter IP")
                return
            self.controller.do_connect(ip, port)
            # Update the button text based on connection result
            self.set_connect_state(self.controller.connected)

    def append_log(self, text):
        self.text.configure(state="normal")
        self.text.insert("end", text)
        self.text.configure(state="disabled")
        self.text.see("end")


# =============== SCHEDULES POPUP ===============
class SchedulesPopup(tk.Toplevel):
    """
    From/To (YYYY-mm-dd HH:MM:SS)
    - Display: open filtered viewer
    - Download data: save filtered results
    """
    def __init__(self, controller: App):
        super().__init__(controller)
        self.title("Schedules")
        self.resizable(False, False)
        self.geometry(f"{SCHEDULES_W}x{SCHEDULES_H}+{controller._center_x(SCHEDULES_W)}+{controller._center_y(SCHEDULES_H)}")
        self.controller = controller

        body = ttk.Frame(self, padding=10)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="From (YYYY-mm-dd HH:MM:SS)").grid(row=0, column=0, sticky="w")
        self.from_var = tk.StringVar(value="")
        ttk.Entry(body, textvariable=self.from_var, width=28).grid(row=0, column=1, padx=(6, 0), pady=(2, 6))

        ttk.Label(body, text="To (YYYY-mm-dd HH:MM:SS)").grid(row=1, column=0, sticky="w")
        self.to_var = tk.StringVar(value="")
        ttk.Entry(body, textvariable=self.to_var, width=28).grid(row=1, column=1, padx=(6, 0), pady=(2, 8))

        btns = ttk.Frame(body)
        btns.grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Button(btns, text="Display", command=self.on_display).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btns, text="Download data", command=self.on_download).grid(row=0, column=1)

        ttk.Label(body, text="Leave From/To empty to include all data.", foreground="gray")\
            .grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _parse_dt(self, s):
        s = s.strip()
        if not s: return None
        try:
            return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        except Exception:
            messagebox.showerror("Invalid datetime",
                                 "Use: YYYY-mm-dd HH:MM:SS  e.g., 2025-09-19 14:05:00")
            return "ERROR"

    def on_display(self):
        start = self._parse_dt(self.from_var.get())
        if start == "ERROR": return
        end = self._parse_dt(self.to_var.get())
        if end == "ERROR": return
        data = self.controller.read_session_for_range(start, end)

        viewer = tk.Toplevel(self)
        viewer.title("Filtered Data")
        viewer.resizable(False, False)
        w, h = FILTERED_W, FILTERED_H
        viewer.geometry(f"{w}x{h}+{self.controller._center_x(w)}+{self.controller._center_y(h)}")

        txt = tk.Text(viewer, wrap="none", font=("Consolas", 10))
        txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        y = ttk.Scrollbar(viewer, orient="vertical", command=txt.yview)
        y.pack(side=tk.RIGHT, fill=tk.Y)
        txt.configure(yscrollcommand=y.set)
        x = ttk.Scrollbar(viewer, orient="horizontal", command=txt.xview)
        x.pack(side=tk.BOTTOM, fill=tk.X)
        txt.configure(xscrollcommand=x.set)
        txt.insert("end", data if data else "(no data)")
        txt.config(state="disabled")

    def on_download(self):
        start = self._parse_dt(self.from_var.get())
        if start == "ERROR": return
        end = self._parse_dt(self.to_var.get())
        if end == "ERROR": return
        self.controller.download_range_to_file(start, end, suggested_name="almc_data.txt")


# =============== MAIN ===============
if __name__ == "__main__":
    app = App()
    app.mainloop()