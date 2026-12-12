import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

import socket

import subprocess
import concurrent.futures
import threading
import json
import os
import re
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

DATA_FILE = "devices_db.json"

def get_local_subnet():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = "192.168.1.1"
    finally:
        s.close()
    return ".".join(local_ip.split(".")[:3]) + "."

def ping_ip(ip):
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    res = subprocess.run(
        ["ping", "-n", "1", "-w", "150", ip],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        startupinfo=startupinfo
    )
    return ip if res.returncode == 0 else None

def get_arp_table():
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    output = subprocess.check_output(["arp", "-a"], startupinfo=startupinfo).decode("cp950", errors="ignore")
    arp_dict = {}
    for line in output.splitlines():
        match = re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2})", line)
        if match:
            ip = match.group(1)
            mac = match.group(2).replace("-", ":").upper()
            arp_dict[ip] = mac
    return arp_dict

def get_hostname(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return "未知主機"

import urllib.request

OUI_CACHE = {}
def get_vendor(mac):
    if not mac or mac == "本機或未知":
        return "本機設備"
    prefix = mac[:8].upper()
    if prefix in OUI_CACHE:
        return OUI_CACHE[prefix]
    try:
        req = urllib.request.Request(f"https://api.macvendors.com/{prefix}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            vendor = resp.read().decode("utf-8").strip()
            OUI_CACHE[prefix] = vendor
            return vendor
    except Exception:
        OUI_CACHE[prefix] = "未知品牌"
        return "未知品牌"

def scan_ports(ip):
    common_ports = {22: "SSH", 80: "HTTP", 443: "HTTPS", 445: "SMB(共享)", 554: "RTSP(攝影機)", 3389: "RDP(遠端桌面)", 5000: "NAS/Web", 8080: "Web-Alt"}
    open_services = []
    for port, name in common_ports.items():
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.15)
        try:
            if s.connect_ex((ip, port)) == 0:
                open_services.append(f"{port}({name})")
        except Exception:
            pass
        finally:
            s.close()
    return ", ".join(open_services) if open_services else "無"

class IPManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("區域網路 IP 搜尋與管理工具")
        self.root.geometry("1460x720")
        self.root.configure(bg="#1E1E1E")
        self.db = self.load_db()
        self.stop_event = threading.Event()
        self.show_online_only = tk.BooleanVar(value=False)
        self.last_rows_online = []
        self.last_rows_offline = []
        self.setup_ui()
        self.load_cached_devices()

    def load_db(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def save_db(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self.db, f, ensure_ascii=False, indent=4)

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#252526", foreground="#E0E0E0", fieldbackground="#252526", rowheight=36, font=("Microsoft JhengHei UI", 10), borderwidth=0)
        style.map("Treeview", background=[("selected", "#094771")], foreground=[("selected", "#FFFFFF")])
        style.configure("Treeview.Heading", background="#333333", foreground="#FFFFFF", font=("Microsoft JhengHei UI", 10, "bold"), relief="flat", padding=(5, 8))
        style.map("Treeview.Heading", background=[("active", "#3E3E42")])
        style.configure("Custom.Horizontal.TProgressbar", troughcolor="#2D2D30", background="#0E639C", thickness=8, borderwidth=0)

        top_frame = tk.Frame(self.root, bg="#1E1E1E", pady=12, padx=12)
        top_frame.pack(fill=tk.X)

        self.progress = ttk.Progressbar(self.root, style="Custom.Horizontal.TProgressbar", orient=tk.HORIZONTAL, mode="determinate")
        self.progress.pack(fill=tk.X, padx=12, pady=(0, 8))

        tk.Label(top_frame, text="網段範圍:", bg="#1E1E1E", fg="#CCCCCC", font=("Microsoft JhengHei UI", 10)).pack(side=tk.LEFT)
        self.subnet_var = tk.StringVar(value="192.168.")
        tk.Entry(top_frame, textvariable=self.subnet_var, width=15, bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF", relief="flat", bd=5, font=("Microsoft JhengHei UI", 10)).pack(side=tk.LEFT, padx=5)

        self.scan_btn = tk.Button(top_frame, text="開始掃描全網段", command=self.start_scan, bg="#0E639C", fg="#FFFFFF", activebackground="#1177BB", activeforeground="#FFFFFF", relief="flat", padx=10, pady=5, cursor="hand2", font=("Microsoft JhengHei UI", 10))
        self.scan_btn.pack(side=tk.LEFT, padx=5)

        self.stop_btn = tk.Button(top_frame, text="停止掃描", command=self.stop_scan, state=tk.DISABLED, bg="#A1260D", fg="#FFFFFF", activebackground="#C42B1C", activeforeground="#FFFFFF", relief="flat", padx=10, pady=5, cursor="hand2", font=("Microsoft JhengHei UI", 10))
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        tk.Button(top_frame, text="編輯選取裝置名稱/備註", command=self.edit_note, bg="#3A3D41", fg="#FFFFFF", activebackground="#4B4F54", activeforeground="#FFFFFF", relief="flat", padx=10, pady=5, cursor="hand2", font=("Microsoft JhengHei UI", 10)).pack(side=tk.LEFT, padx=5)
        tk.Button(top_frame, text="開啟網頁 (HTTP)", command=self.open_web, bg="#3A3D41", fg="#FFFFFF", activebackground="#4B4F54", activeforeground="#FFFFFF", relief="flat", padx=10, pady=5, cursor="hand2", font=("Microsoft JhengHei UI", 10)).pack(side=tk.LEFT, padx=5)
        tk.Checkbutton(top_frame, text="僅顯示線上裝置", variable=self.show_online_only, command=self.refresh_table, bg="#1E1E1E", fg="#CCCCCC", selectcolor="#2D2D30", activebackground="#1E1E1E", activeforeground="#FFFFFF", font=("Microsoft JhengHei UI", 10)).pack(side=tk.LEFT, padx=8)

        self.status_var = tk.StringVar(value="就緒")
        tk.Label(top_frame, textvariable=self.status_var, bg="#1E1E1E", fg="#4EC9B0", font=("Microsoft JhengHei UI", 10)).pack(side=tk.RIGHT)

        columns = ("ip", "mac", "vendor", "hostname", "ports", "alias", "status")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("ip", text="IP 位址")
        self.tree.heading("mac", text="MAC 位址")
        self.tree.heading("vendor", text="網卡品牌 / 製造商")
        self.tree.heading("hostname", text="系統主機名稱")
        self.tree.heading("ports", text="開啟服務 (Port)")
        self.tree.heading("alias", text="自訂裝置名稱 / 備註")
        self.tree.heading("status", text="狀態")

        self.tree.column("ip", width=130)
        self.tree.column("mac", width=150)
        self.tree.column("vendor", width=250, minwidth=200)
        self.tree.column("hostname", width=185, minwidth=150)
        self.tree.column("ports", width=260, minwidth=200)
        self.tree.column("alias", width=260)
        self.tree.column("status", width=80, anchor=tk.CENTER)

        self.tree.tag_configure("online", foreground="#4EC9B0")
        self.tree.tag_configure("offline", foreground="#808080")

        scrollbar = ttk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(12, 0), pady=(0, 12))
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 12), pady=(0, 12))

        self.tree.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        item = self.tree.item(selected[0])
        values = item["values"]
        ip, mac, hostname, alias, status = values
        
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="複製 IP", command=lambda: self.copy_text(ip))
        menu.add_command(label="複製 MAC", command=lambda: self.copy_text(mac))
        menu.add_command(label="編輯備註", command=self.edit_note)
        menu.add_command(label="開啟網頁 (HTTP)", command=lambda: self.open_web(ip))
        
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def load_cached_devices(self):
        self.last_rows_online = []
        self.last_rows_offline = []
        for key, info in self.db.items():
            self.last_rows_offline.append((info.get("ip", ""), info.get("mac", ""), info.get("vendor", ""), info.get("hostname", ""), info.get("ports", ""), info.get("alias", ""), "上次紀錄"))
        self.last_rows_offline.sort(key=lambda r: tuple(map(int, r[0].split("."))) if r[0].count(".") == 3 else (999,))
        self.refresh_table()
        if self.last_rows_offline:
            self.status_var.set(f"已載入上次紀錄（共 {len(self.last_rows_offline)} 台設備）")

    def refresh_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for r in self.last_rows_online:
            self.tree.insert("", tk.END, values=r, tags=("online",))
        if not self.show_online_only.get():
            for r in self.last_rows_offline:
                self.tree.insert("", tk.END, values=r, tags=("offline",))

    def stop_scan(self):
        self.stop_event.set()
        self.stop_btn.config(state=tk.DISABLED)
        self.status_var.set("正在中斷掃描並整理已找到的設備...")

    def start_scan(self):
        subnet = self.subnet_var.get().strip()
        if not subnet.endswith("."):
            subnet += "."

        parts = [p for p in subnet.split(".") if p]
        ips = [f"{parts[0]}.{parts[1]}.{x}.{y}" for x in range(256) for y in range(1, 255)] if len(parts) == 2 else [f"{subnet}{i}" for i in range(1, 255)]
        total = len(ips)

        self.stop_event.clear()
        self.scan_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.progress["maximum"] = total
        self.progress["value"] = 0
        self.status_var.set(f"準備掃描共 {total} 個 IP...")

        for item in self.tree.get_children():
            self.tree.delete(item)

        threading.Thread(target=self._scan_worker, args=(ips, total), daemon=True).start()

    def _scan_worker(self, ips, total):
        online_ips = []
        completed = 0

        executor = concurrent.futures.ThreadPoolExecutor(max_workers=300)
        futures = [executor.submit(ping_ip, ip) for ip in ips]
        try:
            for fut in concurrent.futures.as_completed(futures):
                if self.stop_event.is_set():
                    for f in futures:
                        f.cancel()
                    break
                completed += 1
                res = fut.result()
                if res:
                    online_ips.append(res)
                if completed % 100 == 0 or completed == total:
                    pct = int((completed / total) * 100)
                    self.root.after(0, self._update_progress, completed, total, pct, len(online_ips))
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        msg = "掃描已手動停止" if self.stop_event.is_set() else "Ping 完成"
        self.root.after(0, lambda: self.status_var.set(f"{msg} (發現 {len(online_ips)} 台)，正在辨識品牌與服務..."))

        arp_table = get_arp_table()
        online_ips.sort(key=lambda ip: tuple(map(int, ip.split("."))))

        with concurrent.futures.ThreadPoolExecutor(max_workers=30) as ex2:
            hostnames = dict(zip(online_ips, ex2.map(get_hostname, online_ips)))
            ports_map = dict(zip(online_ips, ex2.map(scan_ports, online_ips)))

        rows_online = []
        recorded_macs = set()

        for ip in online_ips:
            mac = arp_table.get(ip, "本機或未知")
            vendor = get_vendor(mac)
            hostname = hostnames.get(ip, "未知主機")
            ports = ports_map.get(ip, "無")

            key = mac if mac != "本機或未知" else ip
            if mac != "本機或未知":
                recorded_macs.add(mac)

            alias = self.db.get(key, {}).get("alias", "")
            self.db[key] = {"ip": ip, "mac": mac, "vendor": vendor, "hostname": hostname, "ports": ports, "alias": alias}
            rows_online.append((ip, mac, vendor, hostname, ports, alias, "線上"))

        rows_offline = []
        for key, info in self.db.items():
            if key not in recorded_macs and info.get("ip") not in online_ips:
                rows_offline.append((info.get("ip", ""), info.get("mac", ""), info.get("vendor", ""), info.get("hostname", ""), info.get("ports", ""), info.get("alias", ""), "離線"))

        self.save_db()
        self.root.after(0, self._finish_scan, rows_online, rows_offline, len(online_ips), self.stop_event.is_set())

    def _update_progress(self, completed, total, pct, found):
        self.progress["value"] = completed
        self.status_var.set(f"掃描進度：{completed} / {total} ({pct}%) ｜ 已發現 {found} 台")

    def _finish_scan(self, rows_online, rows_offline, count, stopped):
        self.last_rows_online = rows_online
        self.last_rows_offline = rows_offline
        self.refresh_table()
        self.scan_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        prefix = "掃描已停止" if stopped else "掃描完成"
        self.status_var.set(f"{prefix}，共發現 {count} 台線上裝置")
    def edit_note(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("提示", "請先選取一個裝置")
            return
        values = self.tree.item(selected[0], "values")
        ip, mac, vendor, hostname, ports, current_alias, status = values
        key = mac if mac != "本機或未知" else ip

        new_alias = simpledialog.askstring("編輯裝置備註", f"請輸入 {ip} ({mac}) 的自訂名稱：", initialvalue=current_alias)
        if new_alias is not None:
            self.db[key] = {"ip": ip, "mac": mac, "vendor": vendor, "hostname": hostname, "ports": ports, "alias": new_alias}
            self.save_db()
            self.tree.item(selected[0], values=(ip, mac, vendor, hostname, ports, new_alias, status))

    def open_web(self, ip=None):
        if not ip:
            selected = self.tree.selection()
            if not selected:
                return
            ip = self.tree.item(selected[0], "values")[0]
        os.startfile(f"http://{ip}")

    def copy_text(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_var.set(f"已複製：{text}")

    def show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        self.tree.selection_set(item)
        values = self.tree.item(item, "values")
        ip, mac = values[0], values[1]
        
        menu = tk.Menu(self.root, tearoff=0, bg="#2D2D30", fg="#FFFFFF", activebackground="#094771", activeforeground="#FFFFFF")
        menu.add_command(label="複製 IP", command=lambda: self.copy_text(ip))
        menu.add_command(label="複製 MAC", command=lambda: self.copy_text(mac))
        menu.add_command(label="編輯備註", command=self.edit_note)
        menu.add_command(label="開啟網頁 (HTTP)", command=lambda: self.open_web(ip))
        menu.tk_popup(event.x_root, event.y_root)

if __name__ == "__main__":
    root = tk.Tk()
    app = IPManagerApp(root)
    root.mainloop()
