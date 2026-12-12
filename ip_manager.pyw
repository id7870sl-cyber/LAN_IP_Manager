import concurrent.futures

import tkinter as tk
from tkinter import ttk

class IPManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.configure(bg="#1E1E1E")
        self.root.geometry("900x560")
        self.setup_ui()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        
        # Treeview 样式配置
        style.configure("Treeview",
            background="#252526",
            foreground="#E0E0E0",
            fieldbackground="#252526",
            rowheight=32,
            font=("Microsoft JhengHei UI", 10),
            borderwidth=0
        )
        style.map("Treeview",
            background=[("selected", "#094771")],
            foreground=[("selected", "#FFFFFF")]
        )
        style.configure("Treeview.Heading",
            background="#333333",
            foreground="#FFFFFF",
            font=("Microsoft JhengHei UI", 10, "bold"),
            relief="flat",
            padding=(5, 8)
        )
        style.map("Treeview.Heading",
            background=[("active", "#3E3E42")]
        )
        
        # top_frame 設置
        self.top_frame = tk.Frame(self.root, bg="#1E1E1E", padx=12, pady=12)
        self.top_frame.pack(fill="x")
        
        # 網段輸入框
        self.segment_label = tk.Label(self.top_frame, text="網段前綴:", bg="#1E1E1E", fg="#CCCCCC")
        self.segment_label.pack(side="left")
        
        self.segment_entry = tk.Entry(self.top_frame, bg="#2D2D30", fg="#FFFFFF", insertbackground="#FFFFFF", relief="flat", bd=5, font=("Microsoft JhengHei UI", 10))
        self.segment_entry.pack(side="left", fill="x", expand=True)
        
        # 開始掃描按鈕
        self.scan_button = tk.Button(self.top_frame, text="開始掃描全網段",
            bg="#0E639C", fg="#FFFFFF",
            activebackground="#1177BB", activeforeground="#FFFFFF",
            relief="flat", padx=12, pady=5, cursor="hand2",
            font=("Microsoft JhengHei UI", 10)
        )
        self.scan_button.pack(side="left", padx=10)
        
        # 功能按鈕
        self.edit_button = tk.Button(self.top_frame, text="編輯選取裝置名稱/備註",
            bg="#3A3D41", fg="#FFFFFF",
            activebackground="#4B4F54", activeforeground="#FFFFFF",
            relief="flat", padx=12, pady=5, cursor="hand2",
            font=("Microsoft JhengHei UI", 10)
        )
        self.edit_button.pack(side="left", padx=5)
        
        self.open_button = tk.Button(self.top_frame, text="開啟網頁 (HTTP)",
            bg="#3A3D41", fg="#FFFFFF",
            activebackground="#4B4F54", activeforeground="#FFFFFF",
            relief="flat", padx=12, pady=5, cursor="hand2",
            font=("Microsoft JhengHei UI", 10)
        )
        self.open_button.pack(side="left", padx=5)
        
        # 狀態標籤
        self.status_label = tk.Label(self.root, bg="#1E1E1E", fg="#4EC9B0", font=("Microsoft JhengHei UI", 10))
        self.status_label.pack(pady=10)
        
        # Treeview 設置
        self.tree = ttk.Treeview(self.root, selectmode="browse")
        self.tree.pack(fill="both", expand=True)
        
        # 狀態標籤與斑馬紋
        self.tree.tag_configure("online", foreground="#4EC9B0")
        self.tree.tag_configure("offline", foreground="#808080")
        
    def start_scan(self):
        arp_table = get_arp_table()
        online_ips = [...]  # 假設原有程式碼
        online_ips.sort(...)
        
        # 新增多線程區塊
        with concurrent.futures.ThreadPoolExecutor(max_workers=30) as executor:
            hostnames = dict(zip(online_ips, executor.map(get_hostname, online_ips)))
        
        # 修改原有迴圈
        for ip in online_ips:
            hostname = hostnames.get(ip, "未知主機")
            # 原有程式碼...
            
            # 應用狀態標籤
            if is_online(ip):
                self.tree.insert('', 'end', text=ip, values=(ip, hostname), tags=("online",))
            else:
                self.tree.insert('', 'end', text=ip, values=(ip, hostname), tags=("offline",))

# 假設原有程式碼...