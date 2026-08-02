# STANDALONE_GIT_HANDLER.py
import os
import sys
import subprocess
import tkinter as tk
from tkinter import simpledialog, scrolledtext, filedialog, messagebox
import tkinter.ttk as ttk
import webbrowser
import shlex
import threading
import queue
import re
import json

class GitOperativeUI:
    def __init__(self, master):
        self.master = master
        master.title("Git Interface - Tactical Command Matrix")
        master.geometry("1450x950")
        master.configure(bg="#1e1e1e")

        # Establish Base Coordinates and Compartmentalized Persistence
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            self.script_dir = os.path.dirname(sys.executable)
        else:
            # Running as raw script
            self.script_dir = os.path.dirname(os.path.abspath(__file__))
            
        self.global_config_file = os.path.join(os.path.expanduser("~"), ".git_ui_global_config")
        self.local_config_filename = ".git_ui_local_config.json"
        self.local_settings = {}
        
        self.current_working_dir = self.load_global_config()

        # Concurrency and Telemetry Infrastructure
        self.active_operation = None
        self.output_queue = queue.Queue()
        
        # Intent Staging Arrays & Session Memory
        self.pending_adds = set()
        self.pending_ignores = set()
        self.session_asset_states = {}
        self.MAX_FILE_SIZE = 99 * 1024 * 1024 # 99 MB hard limit
        self.is_refreshing_tree = False

        # Directory Targeting Array - Top Section (Global)
        dir_frame = tk.Frame(master, bg="#1e1e1e")
        dir_frame.pack(pady=(15, 5), padx=10, fill=tk.X)

        tk.Label(
            dir_frame, 
            text="Operational Directory:", 
            bg="#1e1e1e", 
            fg="#cccccc", 
            font=("Arial", 10, "bold")
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.dir_var = tk.StringVar(value=self.current_working_dir)
        self.dir_entry = tk.Entry(
            dir_frame, 
            textvariable=self.dir_var, 
            bg="#333333", 
            fg="white", 
            font=("Arial", 10), 
            state='readonly', 
            width=50
        )
        self.dir_entry.pack(side=tk.LEFT, padx=5)

        tk.Button(
            dir_frame, 
            text="Change Directory", 
            command=self.change_directory, 
            bg="#444444", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            dir_frame, 
            text="Target current parent directory of this app", 
            command=self.reset_directory, 
            bg="#663333", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(side=tk.LEFT, padx=5)

        # Identity Protocol - Top Right
        def create_outlined_button(parent, text, command):
            border_frame = tk.Frame(parent, bg="#ff0000")
            border_frame.pack(side=tk.RIGHT, padx=5)
            btn = tk.Button(
                border_frame, 
                text=text, 
                command=command, 
                bg="#222222", 
                fg="white", 
                font=("Arial", 9, "bold"),
                relief=tk.FLAT, 
                bd=0,
                padx=10,
                pady=2
            )
            btn.pack(padx=1, pady=1)
            return btn

        create_outlined_button(dir_frame, "Purge Credentials", self.purge_credentials)
        create_outlined_button(dir_frame, "Check Identity", self.check_identity)
        create_outlined_button(dir_frame, "Set Local Alias", self.set_local_identity)

        # Timeline Protocol - Branch Management (Global)
        self.timeline_frame = tk.Frame(master, bg="#1e1e1e")
        self.timeline_frame.pack(pady=(0, 10), padx=10, fill=tk.X)

        tk.Label(
            self.timeline_frame, 
            text="Active Timeline (Branch):", 
            bg="#1e1e1e", 
            fg="#cccccc", 
            font=("Arial", 10, "bold")
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.branch_var = tk.StringVar()
        self.branch_dropdown = tk.OptionMenu(self.timeline_frame, self.branch_var, "")
        self.branch_dropdown.config(bg="#333333", fg="white", font=("Arial", 9, "bold"), highlightthickness=0, relief=tk.RAISED, bd=2)
        self.branch_dropdown["menu"].config(bg="#333333", fg="white", font=("Arial", 9))
        self.branch_dropdown.pack(side=tk.LEFT, padx=5)

        tk.Button(
            self.timeline_frame, 
            text="New Branch", 
            command=self.create_new_branch, 
            bg="#444444", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            self.timeline_frame, 
            text="Refresh", 
            command=self.refresh_branches, 
            bg="#444444", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(side=tk.LEFT, padx=5)

        # Target URL Display
        tk.Label(
            self.timeline_frame, 
            text=" | Target URL:", 
            bg="#1e1e1e", 
            fg="#cccccc", 
            font=("Arial", 10, "bold")
        ).pack(side=tk.LEFT, padx=(10, 5))

        self.url_var = tk.StringVar(value="[UNASSIGNED]")
        self.url_entry = tk.Entry(
            self.timeline_frame, 
            textvariable=self.url_var, 
            bg="#333333", 
            fg="#5599ff", 
            font=("Courier", 9), 
            state='readonly', 
            width=55
        )
        self.url_entry.pack(side=tk.LEFT, padx=5)

        # Split Interface: Asset Tree (Left) | Command Matrix (Right)
        self.paned_window = tk.PanedWindow(master, orient=tk.HORIZONTAL, bg="#1e1e1e", bd=0, sashwidth=6)
        self.paned_window.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # --- LEFT FLANK: Asset Tracking Tree ---
        self.asset_frame = tk.Frame(self.paned_window, bg="#1e1e1e")
        self.paned_window.add(self.asset_frame, minsize=350)

        tk.Label(
            self.asset_frame, 
            text="Assets to be tracked for commits:", 
            bg="#1e1e1e", 
            fg="#cccccc", 
            font=("Arial", 10, "bold")
        ).pack(pady=(0, 5), anchor="w")

        tk.Button(
            self.asset_frame, 
            text="Refresh Asset Tree", 
            command=self.refresh_asset_tree, 
            bg="#444444", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(fill=tk.X, pady=(0, 5))

        # Configure Treeview Style for Dark Mode
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#2a2a2a", foreground="#cccccc", fieldbackground="#2a2a2a", borderwidth=0, font=("Courier", 10))
        style.map("Treeview", background=[("selected", "#444444")], foreground=[("selected", "white")])

        tree_scroll = tk.Scrollbar(self.asset_frame)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree = ttk.Treeview(self.asset_frame, show="tree", selectmode="none", yscrollcommand=tree_scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll.config(command=self.tree.yview)

        self.tree.bind("<Button-1>", self.on_tree_click)

        # --- RIGHT FLANK: Command Matrix ---
        self.matrix_frame = tk.Frame(self.paned_window, bg="#1e1e1e")
        self.paned_window.add(self.matrix_frame, minsize=800)

        # Custom Dual-Tier Tabbed Infrastructure
        self.tab_bar_row1 = tk.Frame(self.matrix_frame, bg="#1e1e1e")
        self.tab_bar_row1.pack(fill=tk.X, pady=(0, 0))
        
        self.tab_bar_row2 = tk.Frame(self.matrix_frame, bg="#1e1e1e")
        self.tab_bar_row2.pack(fill=tk.X, pady=(2, 10))

        self.content_area = tk.Frame(self.matrix_frame, bg="#1e1e1e")
        self.content_area.pack(fill=tk.BOTH, expand=False)

        self.tab_frames = {}
        self.tab_buttons = {}

        # Initialize Sectors
        self.init_tab("Main", self.tab_bar_row1, self.build_main_tab)
        self.init_tab("Useful Custom Commands", self.tab_bar_row1, self.build_useful_custom_tab)
        self.init_tab("Snapshotting", self.tab_bar_row1, self.build_snapshotting_tab)
        self.init_tab("Branching and Merging", self.tab_bar_row1, self.build_branching_tab)
        self.init_tab("Sharing and Updating", self.tab_bar_row1, self.build_sharing_tab)
        self.init_tab("Inspection and Comparison", self.tab_bar_row1, self.build_inspection_tab)
        self.init_tab("Patching", self.tab_bar_row1, self.build_patching_tab)
        
        self.init_tab("Debugging", self.tab_bar_row2, self.build_debugging_tab)
        self.init_tab("Administration", self.tab_bar_row2, self.build_admin_tab)
        self.init_tab("Server Admin", self.tab_bar_row2, self.build_server_admin_tab)
        self.init_tab("Plumbing 1", self.tab_bar_row2, self.build_plumbing_1_tab)
        self.init_tab("Plumbing 2", self.tab_bar_row2, self.build_plumbing_2_tab)

        # Boot into Main Sector
        self.select_tab("Main")

        # Utility Frame (Documentation & Manual Override)
        self.utility_frame = tk.Frame(self.matrix_frame, bg="#1e1e1e")
        self.utility_frame.pack(fill=tk.X, pady=5)

        link_label = tk.Label(
            self.utility_frame, 
            text="Git Official Documentation: https://git-scm.com/doc", 
            bg="#1e1e1e", 
            fg="#5599ff", 
            font=("Arial", 10, "underline"),
            cursor="hand2"
        )
        link_label.pack(side=tk.LEFT, padx=(0, 20))
        link_label.bind("<Button-1>", lambda e: webbrowser.open_new("https://git-scm.com/doc"))

        tk.Label(
            self.utility_frame, 
            text="Manual Override:", 
            bg="#1e1e1e", 
            fg="#cccccc", 
            font=("Arial", 10, "bold")
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.cmd_entry = tk.Entry(
            self.utility_frame, 
            bg="#333333", 
            fg="white", 
            font=("Courier", 10), 
            insertbackground="white"
        )
        self.cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self.cmd_entry.bind("<Return>", self.execute_manual_override)

        # Context Menu for Copy/Paste in Manual Override
        self.context_menu = tk.Menu(self.cmd_entry, tearoff=0, bg="#333333", fg="white")
        self.context_menu.add_command(label="Copy", command=lambda: self.cmd_entry.event_generate("<<Copy>>"))
        self.context_menu.add_command(label="Paste", command=lambda: self.cmd_entry.event_generate("<<Paste>>"))
        self.cmd_entry.bind("<Button-3>", self.show_context_menu)

        tk.Button(
            self.utility_frame, 
            text="Execute", 
            command=self.execute_manual_override, 
            bg="#444444", 
            fg="white", 
            font=("Arial", 9, "bold"),
            relief=tk.RAISED, 
            bd=2
        ).pack(side=tk.LEFT)

        # Console Output - Bottom Section
        self.console = scrolledtext.ScrolledText(
            self.matrix_frame, 
            bg="black", 
            fg="#cccccc", 
            font=("Courier", 10)
        )
        self.console.pack(pady=(5, 0), fill=tk.BOTH, expand=True)
        
        # Configure ANSI Color Tags for Tkinter
        self.console.tag_config("red", foreground="#ff5555")
        self.console.tag_config("green", foreground="#55ff55")
        self.console.tag_config("yellow", foreground="#ffff55")
        self.console.tag_config("blue", foreground="#5555ff")
        self.console.tag_config("magenta", foreground="#ff55ff")
        self.console.tag_config("cyan", foreground="#55ffff")
        self.console.tag_config("bold", font=("Courier", 10, "bold"))

        # Initial Boot Sequence Log
        self.log_output(f"System initialized. Targeting coordinates: {self.current_working_dir}\n")
        self.load_local_config()
        self.log_output("Awaiting input...\n" + "="*50 + "\n")

        # Start Telemetry Polling and Auto-Save Routine
        self.poll_queue()
        self.auto_save_routine()

    # --- Asset Tracking Tree Protocols ---

    def _enforce_standard_ignores(self):
        gitignore_path = os.path.join(self.current_working_dir, ".gitignore")
        standard_ignores = [".venv/", "venv/", "env/", "__pycache__/"]
        existing_ignores = []
        
        if os.path.exists(gitignore_path):
            with open(gitignore_path, "r", encoding="utf-8") as f:
                existing_ignores = [line.strip() for line in f.readlines()]
        
        appended = False
        with open(gitignore_path, "a", encoding="utf-8") as f:
            for ig in standard_ignores:
                if ig not in existing_ignores and ig.rstrip('/') not in existing_ignores:
                    f.write(f"\n{ig}")
                    appended = True
                    
        if appended:
            self.log_output("Standard virtual environment perimeters enforced in .gitignore.\n", ("yellow",))

    def refresh_asset_tree(self):
        if getattr(self, 'is_refreshing_tree', False):
            return
        self.is_refreshing_tree = True
        
        self._enforce_standard_ignores()
        self.enforce_pending_asset_changes()
        
        self.tree.delete(*self.tree.get_children())
        self.tree.insert("", "end", text="[*] Reconnaissance in progress... Standby.", iid="loading_node")
        
        threading.Thread(target=self._async_reconnaissance, daemon=True).start()

    def _async_reconnaissance(self):
        try:
            process = subprocess.Popen(
                ["git", "ls-files", "--others", "--exclude-standard"],
                cwd=self.current_working_dir,
                stdout=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            out, _ = process.communicate()
            new_files = [f.strip() for f in out.split('\n') if f.strip()]
            
            if new_files:
                self.output_queue.put(("NEW_ASSETS_DETECTED", new_files))
                return

            self._execute_tree_build()
        except Exception as e:
            self.output_queue.put(("ERROR", f"Reconnaissance failed: {str(e)}"))
            self.is_refreshing_tree = False

    def _execute_tree_build(self):
        try:
            ignored_files = set()
            try:
                out = subprocess.check_output(
                    ["git", "ls-files", "--ignored", "--exclude-standard", "--others"], 
                    cwd=self.current_working_dir, 
                    text=True, 
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                ignored_files = set([f.strip() for f in out.splitlines() if f.strip()])
            except Exception:
                pass

            json_ignored = set(self.local_settings.get("ignored_assets", []))
            ignored_files.update(json_ignored)

            walk_results = []
            blacklisted_dirs = {'.git', '.venv', 'venv', 'env', '__pycache__'}
            
            for root, dirs, files in os.walk(self.current_working_dir):
                # Actively sever blacklisted directories from the search path
                dirs[:] = [d for d in dirs if d not in blacklisted_dirs]
                
                processed_files = []
                for f in files:
                    path = os.path.join(root, f)
                    rel_path = os.path.relpath(path, self.current_working_dir).replace('\\', '/')
                    try:
                        file_size = os.path.getsize(path)
                    except OSError:
                        file_size = 0
                    processed_files.append((f, rel_path, file_size))
                    
                walk_results.append((root, list(dirs), processed_files))

            self.output_queue.put(("TREE_DATA", (ignored_files, walk_results)))
        except Exception as e:
            self.output_queue.put(("ERROR", f"Tree build failed: {str(e)}"))
            self.is_refreshing_tree = False

    def on_tree_click(self, event):
        # Interrogate click coordinates. Abort toggle if striking the expansion chevron.
        element = self.tree.identify_element(event.x, event.y)
        if element == "Treeitem.indicator":
            return
            
        item = self.tree.identify_row(event.y)
        if not item or item == "loading_node": return
        
        values = self.tree.item(item, "values")
        if not values: return
        
        rel_path, item_type, current_state = values
        
        if current_state == "disabled":
            self.log_output(f"DENIED: Asset '{rel_path}' exceeds maximum payload weight (99MB). It cannot be staged.\n", ("red", "bold"))
            return
            
        new_state = "checked" if current_state == "unchecked" else "unchecked"
        
        # Update UI recursively and stage intent. No Git commands fired here.
        self.set_node_state(item, new_state)

    def set_node_state(self, item, state):
        values = list(self.tree.item(item, "values"))
        if values[2] == "disabled":
            return
            
        values[2] = state
        text = self.tree.item(item, "text")
        
        # Slice past the tactical block and space (2 characters)
        new_text = "■ " + text[2:] if state == "checked" else "□ " + text[2:]
        self.tree.item(item, text=new_text, values=values)
        
        rel_path = values[0]
        item_type = values[1]
        
        # Stage intent in memory for both files and directories
        self.session_asset_states[rel_path] = state
        
        if item_type == "file":
            if state == "unchecked":
                self.pending_ignores.add(rel_path)
                self.pending_adds.discard(rel_path)
            else:
                self.pending_adds.add(rel_path)
                self.pending_ignores.discard(rel_path)
        elif item_type == "dir":
            for child in self.tree.get_children(item):
                self.set_node_state(child, state)

    def enforce_pending_asset_changes(self):
        # Pre-emptive strike against oversized assets. Strictly targets pending additions.
        for rel_path in list(self.pending_adds):
            path = os.path.join(self.current_working_dir, rel_path)
            try:
                if os.path.getsize(path) >= self.MAX_FILE_SIZE:
                    self.pending_ignores.add(rel_path)
                    self.pending_adds.discard(rel_path)
                    self.session_asset_states[rel_path] = "disabled"
            except OSError:
                pass

        # Intercept protocol. Fires right before a command executes.
        if not self.pending_adds and not self.pending_ignores:
            return

        self.log_output("Enforcing pending asset perimeter...\n", ("yellow",))
        
        ignored_list = set(self.local_settings.get("ignored_assets", []))
        
        # Process Ignores
        if self.pending_ignores:
            ignored_list.update(self.pending_ignores)
            for asset in self.pending_ignores:
                subprocess.run(["git", "rm", "--cached", "-r", "--ignore-unmatch", asset], cwd=self.current_working_dir, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        
        # Process Adds
        if self.pending_adds:
            ignored_list.difference_update(self.pending_adds)
            for asset in self.pending_adds:
                subprocess.run(["git", "add", asset], cwd=self.current_working_dir, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

        # Rebuild .gitignore
        gitignore_path = os.path.join(self.current_working_dir, ".gitignore")
        existing_ignores = []
        if os.path.exists(gitignore_path):
            with open(gitignore_path, "r", encoding="utf-8") as f:
                existing_ignores = [line.strip() for line in f.readlines() if line.strip()]
        
        # Remove pending adds from gitignore (strip leading slashes for comparison)
        existing_ignores = [x for x in existing_ignores if x not in self.pending_adds and x.lstrip('/') not in self.pending_adds]
        
        # Add pending ignores to gitignore (Strictly anchored to root)
        for asset in self.pending_ignores:
            anchored_asset = f"/{asset}" if not asset.startswith('/') else asset
            if asset not in existing_ignores and anchored_asset not in existing_ignores:
                existing_ignores.append(anchored_asset)
                
        with open(gitignore_path, "w", encoding="utf-8") as f:
            for line in existing_ignores:
                f.write(f"{line}\n")

        # Burn state into local JSON ledger
        self.local_settings["ignored_assets"] = list(ignored_list)
        self.save_local_config()

        # Clear intent staging arrays
        self.pending_adds.clear()
        self.pending_ignores.clear()
        self.log_output("Perimeter enforced. Proceeding with operation.\n", ("green",))

    # --- Custom Tab Logic ---

    def init_tab(self, name, parent_row, build_function):
        btn = tk.Button(
            parent_row, 
            text=name, 
            command=lambda n=name: self.select_tab(n),
            bg="#333333", 
            fg="#cccccc", 
            font=("Arial", 10, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=5
        )
        btn.pack(side=tk.LEFT, padx=2)
        self.tab_buttons[name] = btn

        frame = tk.Frame(self.content_area, bg="#1e1e1e")
        self.tab_frames[name] = frame
        build_function(frame)

    def select_tab(self, tab_name):
        for name, frame in self.tab_frames.items():
            frame.pack_forget()
        self.tab_frames[tab_name].pack(fill=tk.BOTH, expand=True)
        
        for name, btn in self.tab_buttons.items():
            if name == tab_name:
                btn.configure(bg="#555555", fg="white", relief=tk.RAISED)
            else:
                btn.configure(bg="#333333", fg="#cccccc", relief=tk.FLAT)

    # --- Sector Builders ---

    def build_main_tab(self, frame):
        commands = [
            ("Status", self.git_status, "git status", "Shows modified files and current folder state.", "Hiển thị các tệp đã sửa đổi và trạng thái thư mục hiện tại."),
            ("Init", self.git_init, "git init", "Creates a hidden .git folder on your computer to track file history locally.", "Tạo một thư mục .git ẩn trên máy tính của bạn để theo dõi lịch sử tệp cục bộ."),
            ("Clone", self.git_clone, "git clone <url>", "Downloads a complete online repository to your computer as a new folder. Requires a URL.", "Tải xuống toàn bộ kho lưu trữ trực tuyến về máy tính của bạn dưới dạng một thư mục mới. Yêu cầu một URL."),
            ("Set Remote", self.set_remote_url, "git remote add origin <url>", "Saves the online repository URL to your local settings for pushing/pulling.", "Lưu URL kho lưu trữ trực tuyến vào cài đặt cục bộ của bạn để đẩy/kéo."),
            ("Check Remote", self.git_check_remote, "git remote -v", "Checks if this folder is connected to an online repository.", "Kiểm tra xem thư mục này có kết nối với kho lưu trữ trực tuyến không."),
            ("Add All", self.git_add, "git add .", "Stages files. Tells Git to prepare changed files for a local save. Does not save them yet.", "Đưa tệp vào vùng chờ. Báo cho Git chuẩn bị các tệp đã thay đổi để lưu cục bộ. Chưa lưu chính thức."),
            ("Commit", self.git_commit, 'git commit -m "message"', "Saves the staged files permanently to your local computer's history. Requires a message.", "Lưu vĩnh viễn các tệp trong vùng chờ vào lịch sử máy tính cục bộ của bạn. Yêu cầu một tin nhắn."),
            ("Branch", self.git_branch, "git branch", "Lists existing branches or creates a new isolated timeline for your code.", "Liệt kê các nhánh hiện có hoặc tạo một dòng thời gian riêng biệt mới cho mã của bạn."),
            ("Pull", self.git_pull, "git pull", "Downloads the latest changes from the online repository to your computer.", "Tải xuống các thay đổi mới nhất từ kho lưu trữ trực tuyến về máy tính của bạn."),
            ("Push", self.git_push, "git push", "Uploads your locally committed saves to the online server (e.g., GitHub).", "Tải lên các bản lưu cục bộ của bạn lên máy chủ trực tuyến (ví dụ: GitHub)."),
            ("Set Upstream", self.git_set_upstream, "git push --set-upstream <url> <branch>", "Links your current local branch to the remote server permanently.", "Liên kết vĩnh viễn nhánh cục bộ hiện tại của bạn với máy chủ từ xa.")
        ]
        self.render_command_grid(frame, commands, two_columns=False)

    def build_useful_custom_tab(self, frame):
        commands = [
            ("Save All", self.git_save_all, 'git add . && git commit -m "message" && git push', "Automatically initializes, stages, commits, and pushes all tracked files in one strike.", "Tự động khởi tạo, đưa vào vùng chờ, lưu và đẩy tất cả các tệp đang theo dõi trong một thao tác."),
            ("Save Differences", self.git_save_differences, 'git commit && git pull --rebase && git push', "Commits checked files, automatically integrates missing server files, and pushes.", "Lưu các tệp đã chọn, tự động tích hợp các tệp máy chủ bị thiếu và đẩy lên."),
            ("Clear Local Changes", self.git_clear_local_changes, "git reset HEAD", "Unstages all added files. Can also undo the last commit without deleting your work.", "Bỏ vùng chờ tất cả các tệp. Có thể hoàn tác bản lưu cuối cùng mà không xóa công việc của bạn."),
            ("Panic Button", self.git_panic_button, "git reset --hard HEAD && git clean -fd", "WARNING: Permanently destroys all uncommitted changes and untracked files.", "CẢNH BÁO: Xóa vĩnh viễn tất cả các thay đổi chưa lưu và các tệp không được theo dõi."),
            ("Force Push", self.git_force_push, "git push --force", "WARNING: Overwrites the remote server timeline with your local timeline.", "CẢNH BÁO: Ghi đè dòng thời gian trên máy chủ từ xa bằng dòng thời gian cục bộ của bạn."),
            ("Clean Sync", self.git_fetch, "git fetch --prune", "Downloads server history and deletes local tracking branches that no longer exist.", "Tải xuống lịch sử máy chủ và xóa các nhánh theo dõi cục bộ không còn tồn tại."),
            ("Linear Pull", self.git_linear_pull, "git pull --rebase", "Pulls server changes and neatly places your local commits on top to avoid merge clutter.", "Kéo các thay đổi từ máy chủ và đặt gọn gàng các bản lưu cục bộ của bạn lên trên để tránh lộn xộn khi kết hợp.")
        ]
        self.render_command_grid(frame, commands, two_columns=False)

    def build_snapshotting_tab(self, frame):
        commands = [
            ("Add All", self.git_add, "git add .", "Stages files. Tells Git to prepare changed files for a local save.", "Đưa tệp vào vùng chờ. Báo cho Git chuẩn bị các tệp đã thay đổi để lưu cục bộ."),
            ("Status", self.git_status, "git status", "Shows modified files and current folder state.", "Hiển thị các tệp đã sửa đổi và trạng thái thư mục hiện tại."),
            ("Diff", self.git_diff, "git diff", "Shows exact line-by-line changes in your modified files.", "Hiển thị chính xác các thay đổi từng dòng trong các tệp đã sửa đổi của bạn."),
            ("Commit", self.git_commit, 'git commit -m "message"', "Saves the staged files permanently to your local computer's history.", "Lưu vĩnh viễn các tệp trong vùng chờ vào lịch sử máy tính cục bộ của bạn."),
            ("Notes", self.git_notes, 'git notes add -m "note"', "Attaches a text note to a commit without altering the commit itself.", "Đính kèm một ghi chú văn bản vào bản lưu mà không làm thay đổi bản lưu đó."),
            ("Restore", self.git_restore, "git restore <file>", "Discards uncommitted changes or restores files to a previous state.", "Hủy bỏ các thay đổi chưa lưu hoặc khôi phục tệp về trạng thái trước đó."),
            ("Reset", self.git_reset, "git reset", "Unstages files or rolls back the repository to a previous state.", "Bỏ tệp khỏi vùng chờ hoặc quay ngược kho lưu trữ về trạng thái trước đó."),
            ("Rm (Remove)", self.git_rm, "git rm <file>", "Deletes a file from your folder and stages the deletion.", "Xóa một tệp khỏi thư mục của bạn và đưa thao tác xóa vào vùng chờ."),
            ("Mv (Move)", self.git_mv, "git mv <source> <destination>", "Moves or renames a file and stages the change.", "Di chuyển hoặc đổi tên một tệp và đưa thay đổi đó vào vùng chờ.")
        ]
        self.render_command_grid(frame, commands)

    def build_branching_tab(self, frame):
        commands = [
            ("Branch", self.git_branch, "git branch", "Lists existing branches or creates a new isolated timeline for your code.", "Liệt kê các nhánh hiện có hoặc tạo một dòng thời gian riêng biệt mới cho mã của bạn."),
            ("Checkout", self.git_checkout, "git checkout <branch>", "Switches to a different branch or restores files. Requires a branch or file name.", "Chuyển sang một nhánh khác hoặc khôi phục tệp. Yêu cầu tên nhánh hoặc tên tệp."),
            ("Switch", self.git_switch, "git switch <branch>", "Strictly changes your current working branch to another one. Requires a branch name.", "Chỉ thay đổi nhánh làm việc hiện tại của bạn sang một nhánh khác. Yêu cầu tên nhánh."),
            ("Merge", self.git_merge, "git merge <branch>", "Combines changes from another branch into your current branch.", "Kết hợp các thay đổi từ một nhánh khác vào nhánh hiện tại của bạn."),
            ("Mergetool", self.git_mergetool, "git mergetool", "Opens a visual program to help fix conflicts when a merge fails.", "Mở một chương trình trực quan để giúp giải quyết xung đột khi việc kết hợp thất bại."),
            ("Log", self.git_log, "git log --oneline --graph --decorate -20", "Displays the history of saved commits in this repository.", "Hiển thị lịch sử các bản lưu trong kho lưu trữ này."),
            ("Stash", self.git_stash, "git stash", "Temporarily hides your uncommitted changes so you can work on something else.", "Tạm thời ẩn các thay đổi chưa lưu của bạn để bạn có thể làm việc khác."),
            ("Tag", self.git_tag, "git tag", "Marks a specific commit as important, usually for version releases (like v1.0).", "Đánh dấu một bản lưu cụ thể là quan trọng, thường dùng cho các phiên bản phát hành (như v1.0)."),
            ("Worktree", self.git_worktree, "git worktree add <path> <branch>", "Allows you to check out multiple branches at once in different folders.", "Cho phép bạn mở nhiều nhánh cùng lúc trong các thư mục khác nhau.")
        ]
        self.render_command_grid(frame, commands)

    def build_sharing_tab(self, frame):
        commands = [
            ("Set Remote", self.set_remote_url, "git remote add origin <url>", "Saves the online repository URL to your local settings for pushing/pulling.", "Lưu URL kho lưu trữ trực tuyến vào cài đặt cục bộ của bạn để đẩy/kéo."),
            ("Fetch", self.git_fetch, "git fetch", "Downloads the latest history from the online server but does not alter your working files.", "Tải xuống lịch sử mới nhất từ máy chủ trực tuyến nhưng không làm thay đổi các tệp đang làm việc của bạn."),
            ("Pull", self.git_pull, "git pull", "Downloads the latest changes from the online server and immediately merges them into your files.", "Tải xuống các thay đổi mới nhất từ máy chủ trực tuyến và ngay lập tức kết hợp chúng vào các tệp của bạn."),
            ("Push", self.git_push, "git push", "Uploads your locally committed saves to the online server.", "Tải lên các bản lưu cục bộ của bạn lên máy chủ trực tuyến."),
            ("Remote", self.git_remote, "git remote -v", "Manages connections to online repositories. Leave blank to list existing connections.", "Quản lý các kết nối đến kho lưu trữ trực tuyến. Để trống để liệt kê các kết nối hiện có."),
            ("Submodule", self.git_submodule, "git submodule update --init", "Manages other Git repositories nested inside your current project folder.", "Quản lý các kho lưu trữ Git khác được lồng bên trong thư mục dự án hiện tại của bạn.")
        ]
        self.render_command_grid(frame, commands)

    def build_inspection_tab(self, frame):
        commands = [
            ("Show", self.git_show, "git show", "Displays the exact changes made in a specific commit. Leave blank for the latest.", "Hiển thị chính xác các thay đổi được thực hiện trong một bản lưu cụ thể. Để trống cho bản mới nhất."),
            ("Log", self.git_log, "git log --oneline --graph --decorate -20", "Displays the history of saved commits in this repository.", "Hiển thị lịch sử các bản lưu trong kho lưu trữ này."),
            ("Diff", self.git_diff, "git diff", "Shows exact line-by-line changes in your modified files before you stage them.", "Hiển thị chính xác các thay đổi từng dòng trong các tệp đã sửa đổi của bạn trước khi đưa vào vùng chờ."),
            ("Difftool", self.git_difftool, "git difftool", "Opens a visual program to compare line-by-line changes in your files.", "Mở một chương trình trực quan để so sánh các thay đổi từng dòng trong các tệp của bạn."),
            ("Range-Diff", self.git_range_diff, "git range-diff <range1> <range2>", "Compares two different ranges of commits to see how the history itself has changed.", "So sánh hai phạm vi bản lưu khác nhau để xem chính lịch sử đã thay đổi như thế nào."),
            ("Shortlog", self.git_shortlog, "git shortlog -s -n", "Summarizes the commit history, grouping the saves by the author who made them.", "Tóm tắt lịch sử bản lưu, nhóm các bản lưu theo tác giả đã tạo ra chúng."),
            ("Describe", self.git_describe, "git describe --tags --always", "Gives a human-readable name to the latest commit based on the closest tag.", "Đặt một tên dễ đọc cho bản lưu mới nhất dựa trên thẻ gần nhất.")
        ]
        self.render_command_grid(frame, commands)

    def build_patching_tab(self, frame):
        commands = [
            ("Apply", self.git_apply, "git apply <file>", "Applies a patch file to your code. Requires a file path.", "Áp dụng một tệp bản vá vào mã của bạn. Yêu cầu đường dẫn tệp."),
            ("Cherry-Pick", self.git_cherry_pick, "git cherry-pick <commit>", "Copies a specific commit from another branch into your current branch.", "Sao chép một bản lưu cụ thể từ một nhánh khác vào nhánh hiện tại của bạn."),
            ("Diff", self.git_diff, "git diff", "Shows exact line-by-line changes in your modified files.", "Hiển thị chính xác các thay đổi từng dòng trong các tệp đã sửa đổi của bạn."),
            ("Rebase", self.git_rebase, "git rebase <branch>", "Rewrites branch history by moving it to the tip of another branch. Use with caution.", "Viết lại lịch sử nhánh bằng cách di chuyển nó lên đầu một nhánh khác. Sử dụng cẩn thận."),
            ("Revert", self.git_revert, "git revert <commit>", "Creates a new commit that undoes the changes made by a previous commit.", "Tạo một bản lưu mới để hoàn tác các thay đổi do một bản lưu trước đó tạo ra.")
        ]
        self.render_command_grid(frame, commands)

    def build_debugging_tab(self, frame):
        commands = [
            ("Bisect", self.git_bisect, "git bisect start", "Uses binary search to find the exact commit that introduced a bug.", "Sử dụng tìm kiếm nhị phân để tìm chính xác bản lưu đã gây ra lỗi."),
            ("Blame", self.git_blame, "git blame <file>", "Shows who last modified each line of a file and in which commit.", "Hiển thị ai là người sửa đổi cuối cùng từng dòng của một tệp và trong bản lưu nào."),
            ("Grep", self.git_grep, "git grep <pattern>", "Searches for specific text or patterns across your tracked files.", "Tìm kiếm văn bản hoặc mẫu cụ thể trên các tệp đang được theo dõi của bạn.")
        ]
        self.render_command_grid(frame, commands)

    def build_admin_tab(self, frame):
        commands = [
            ("Clean", self.git_clean, "git clean -fd", "Permanently deletes untracked files from your working directory.", "Xóa vĩnh viễn các tệp không được theo dõi khỏi thư mục làm việc của bạn."),
            ("GC", self.git_gc, "git gc", "Cleans up unnecessary files and optimizes the local repository database.", "Dọn dẹp các tệp không cần thiết và tối ưu hóa cơ sở dữ liệu kho lưu trữ cục bộ."),
            ("Fsck", self.git_fsck, "git fsck", "Verifies the connectivity and validity of the objects in the database.", "Kiểm tra tính kết nối và hợp lệ của các đối tượng trong cơ sở dữ liệu."),
            ("Reflog", self.git_reflog, "git reflog", "Shows a log of all changes made to the local repository's HEAD.", "Hiển thị nhật ký tất cả các thay đổi đối với HEAD của kho lưu trữ cục bộ."),
            ("Filter-Branch", self.git_filter_branch, "git filter-branch", "Rewrites repository history. Highly destructive. Use with extreme caution.", "Viết lại lịch sử kho lưu trữ. Rất dễ phá hủy. Sử dụng cực kỳ cẩn thận."),
            ("Instaweb", self.git_instaweb, "git instaweb", "Instantly browses your working repository in a local web interface.", "Duyệt nhanh kho lưu trữ làm việc của bạn trong giao diện web cục bộ."),
            ("Archive", self.git_archive, "git archive --format=zip HEAD -o archive.zip", "Creates a zip or tar file containing the repository files.", "Tạo tệp zip hoặc tar chứa các tệp của kho lưu trữ."),
            ("Bundle", self.git_bundle, "git bundle create repo.bundle HEAD", "Packages objects and references into a single archive file for offline transfer.", "Đóng gói các đối tượng và tham chiếu thành một tệp lưu trữ duy nhất để chuyển ngoại tuyến.")
        ]
        self.render_command_grid(frame, commands)

    def build_server_admin_tab(self, frame):
        commands = [
            ("Daemon", self.git_daemon, "git daemon", "Starts a simple local server for Git repositories.", "Khởi chạy một máy chủ cục bộ đơn giản cho các kho lưu trữ Git."),
            ("Update-Server-Info", self.git_update_server_info, "git update-server-info", "Updates auxiliary info files to help basic servers serve the repository.", "Cập nhật các tệp thông tin phụ trợ để giúp các máy chủ cơ bản phục vụ kho lưu trữ.")
        ]
        self.render_command_grid(frame, commands)

    def build_plumbing_1_tab(self, frame):
        commands = [
            ("Cat-File", self.git_cat_file, "git cat-file -p HEAD", "Displays the internal content or type of a repository object.", "Hiển thị nội dung bên trong hoặc loại của một đối tượng kho lưu trữ."),
            ("Check-Ignore", self.git_check_ignore, "git check-ignore -v <file>", "Verifies if specific files are ignored by .gitignore.", "Kiểm tra xem các tệp cụ thể có bị bỏ qua bởi .gitignore hay không."),
            ("Checkout-Index", self.git_checkout_index, "git checkout-index -a", "Copies files from the staging index to the working directory.", "Sao chép các tệp từ chỉ mục vùng chờ sang thư mục làm việc."),
            ("Commit-Tree", self.git_commit_tree, "git commit-tree <tree>", "Creates a raw commit object based on a provided tree.", "Tạo một đối tượng bản lưu thô dựa trên một cây được cung cấp."),
            ("Count-Objects", self.git_count_objects, "git count-objects -v", "Calculates the number of unpacked objects and their disk space.", "Tính toán số lượng đối tượng chưa đóng gói và dung lượng đĩa của chúng."),
            ("Diff-Index", self.git_diff_index, "git diff-index HEAD", "Compares the staging index to a specific commit tree.", "So sánh chỉ mục vùng chờ với một cây bản lưu cụ thể."),
            ("For-Each-Ref", self.git_for_each_ref, "git for-each-ref", "Outputs formatted information for each reference (branches/tags).", "Xuất thông tin được định dạng cho từng tham chiếu (nhánh/thẻ)."),
            ("Hash-Object", self.git_hash_object, "git hash-object -w <file>", "Computes the internal Git ID for a file and optionally stores it.", "Tính toán ID Git nội bộ cho một tệp và tùy chọn lưu trữ nó."),
            ("Ls-Files", self.git_ls_files, "git ls-files", "Lists all files currently tracked in the staging index.", "Liệt kê tất cả các tệp hiện đang được theo dõi trong chỉ mục vùng chờ."),
            ("Ls-Tree", self.git_ls_tree, "git ls-tree HEAD", "Lists the contents of a specific tree object.", "Liệt kê nội dung của một đối tượng cây cụ thể.")
        ]
        self.render_command_grid(frame, commands)

    def build_plumbing_2_tab(self, frame):
        commands = [
            ("Merge-Base", self.git_merge_base, "git merge-base <commit1> <commit2>", "Finds the best common ancestor commit between two branches.", "Tìm bản lưu tổ tiên chung tốt nhất giữa hai nhánh."),
            ("Read-Tree", self.git_read_tree, "git read-tree <tree>", "Reads tree information trực tiếp vào chỉ mục vùng chờ.", "Đọc thông tin cây trực tiếp vào chỉ mục vùng chờ."),
            ("Rev-List", self.git_rev_list, "git rev-list HEAD", "Lists commit objects in reverse chronological order.", "Liệt kê các đối tượng bản lưu theo thứ tự thời gian đảo ngược."),
            ("Rev-Parse", self.git_rev_parse, "git rev-parse HEAD", "Translates branch names or tags into raw commit hashes.", "Dịch tên nhánh hoặc thẻ thành mã băm bản lưu thô."),
            ("Show-Ref", self.git_show_ref, "git show-ref", "Lists all local references and their corresponding commit hashes.", "Liệt kê tất cả các tham chiếu cục bộ và mã băm bản lưu tương ứng của chúng."),
            ("Symbolic-Ref", self.git_symbolic_ref, "git symbolic-ref HEAD", "Reads or modifies symbolic references (like HEAD).", "Đọc hoặc sửa đổi các tham chiếu tượng trưng (như HEAD)."),
            ("Update-Index", self.git_update_index, "git update-index --add <file>", "Directly registers file contents into the staging index.", "Trực tiếp đăng ký nội dung tệp vào chỉ mục vùng chờ."),
            ("Update-Ref", self.git_update_ref, "git update-ref <ref> <hash>", "Safely updates the commit hash stored in a specific reference.", "Cập nhật an toàn mã băm bản lưu được lưu trữ trong một tham chiếu cụ thể."),
            ("Verify-Pack", self.git_verify_pack, "git verify-pack -v <file.idx>", "Validates the integrity of packed Git archive files.", "Xác thực tính toàn vẹn của các tệp lưu trữ Git đã đóng gói."),
            ("Write-Tree", self.git_write_tree, "git write-tree", "Creates a raw tree object from the current staging index.", "Tạo một đối tượng cây thô từ chỉ mục vùng chờ hiện tại.")
        ]
        self.render_command_grid(frame, commands)

    def render_command_grid(self, parent_frame, commands, two_columns=False):
        for i, (text, cmd, base_cmd_str, eng_desc, vie_desc) in enumerate(commands):
            if two_columns:
                row = i % 6
                col_offset = 0 if i < 6 else 4
            else:
                row = i
                col_offset = 0

            # Main Execution Button
            btn = tk.Button(
                parent_frame, 
                text=text, 
                command=cmd, 
                bg="#333333", 
                fg="white", 
                font=("Arial", 10, "bold"),
                width=18,
                relief=tk.RAISED,
                bd=2
            )
            btn.grid(row=row, column=col_offset, padx=(5, 0), pady=5, sticky="w")

            # Terminal Staging Button
            term_btn = tk.Button(
                parent_frame,
                text=">_",
                command=lambda c=base_cmd_str: self.send_to_manual_override(c),
                bg="#111111",
                fg="#00ff00",
                font=("Courier", 9, "bold"),
                relief=tk.RAISED,
                bd=1,
                padx=2,
                pady=0
            )
            term_btn.grid(row=row, column=col_offset+1, padx=(2, 10), pady=5, sticky="w")

            eng_label = tk.Label(
                parent_frame, 
                text=eng_desc, 
                bg="#1e1e1e", 
                fg="#cccccc", 
                font=("Arial", 9)
            )
            eng_label.grid(row=row, column=col_offset+2, padx=10, pady=5, sticky="w")

            vie_label = tk.Label(
                parent_frame, 
                text=vie_desc, 
                bg="#1e1e1e", 
                fg="#88cc88", 
                font=("Arial", 9)
            )
            vie_label.grid(row=row, column=col_offset+3, padx=10, pady=5, sticky="w")

    # --- Compartmentalized Persistence Protocols ---

    def load_global_config(self):
        if os.path.exists(self.global_config_file):
            try:
                with open(self.global_config_file, 'r', encoding="utf-8") as f:
                    saved_dir = f.read().strip()
                    if os.path.isdir(saved_dir):
                        return saved_dir
            except Exception:
                pass
        return self.script_dir

    def save_global_config(self):
        try:
            with open(self.global_config_file, 'w', encoding="utf-8") as f:
                f.write(self.current_working_dir)
        except Exception as e:
            self.log_output(f"WARNING: Failed to write global persistence file. {str(e)}\n", ("yellow",))

    def load_local_config(self):
        local_path = os.path.join(self.current_working_dir, self.local_config_filename)
        self.local_settings = {}
        if os.path.exists(local_path):
            try:
                with open(local_path, 'r', encoding="utf-8") as f:
                    self.local_settings = json.load(f)
                self.log_output(f"Local operational settings loaded from {local_path}\n", ("cyan",))
            except Exception as e:
                self.log_output(f"WARNING: Failed to parse local settings. {str(e)}\n", ("yellow",))
        else:
            self.log_output("No local settings found. Operating with default parameters.\n", ("cyan",))
        
        # Restore session memory from JSON ledger
        self.session_asset_states = self.local_settings.get("session_asset_states", {})
        
        # Enforce JSON Ledger onto Git Ignore Matrix
        ignored_list = self.local_settings.get("ignored_assets", [])
        if ignored_list:
            gitignore_path = os.path.join(self.current_working_dir, ".gitignore")
            existing_ignores = []
            if os.path.exists(gitignore_path):
                with open(gitignore_path, "r", encoding="utf-8") as f:
                    existing_ignores = [line.strip() for line in f.readlines()]
            
            with open(gitignore_path, "a", encoding="utf-8") as f:
                for asset in ignored_list:
                    anchored_asset = f"/{asset}" if not asset.startswith('/') else asset
                    if asset not in existing_ignores and anchored_asset not in existing_ignores:
                        f.write(f"\n{anchored_asset}")
                        subprocess.run(["git", "rm", "--cached", "-r", asset], cwd=self.current_working_dir, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

        # Enforce Persistent Timeline
        saved_branch = self.local_settings.get("current_branch")
        actual_branch = self.get_current_branch()
        
        if saved_branch and saved_branch != actual_branch and saved_branch in self.get_local_branches():
            self.log_output(f"Enforcing persistent timeline: {saved_branch}\n", ("yellow",))
            self.execute_subprocess(["git", "checkout", saved_branch])
            
        # Update URL Display
        saved_url = self.local_settings.get("remote_url", "")
        self.url_var.set(saved_url if saved_url else "[UNASSIGNED]")

        self.refresh_branches()
        self.refresh_asset_tree()

    def save_local_config(self):
        local_path = os.path.join(self.current_working_dir, self.local_config_filename)
        # Burn current session memory into the ledger
        self.local_settings["session_asset_states"] = self.session_asset_states
        try:
            with open(local_path, 'w', encoding="utf-8") as f:
                json.dump(self.local_settings, f, indent=4)
        except Exception as e:
            self.log_output(f"WARNING: Failed to write local settings. {str(e)}\n", ("yellow",))

    def auto_save_routine(self):
        self.save_local_config()
        # 13000 milliseconds = 13 seconds
        self.master.after(1300, self.auto_save_routine)

    def change_directory(self):
        new_dir = filedialog.askdirectory(
            title="Select Operational Directory", 
            initialdir=self.current_working_dir
        )
        if new_dir:
            self.current_working_dir = os.path.abspath(new_dir)
            self.dir_var.set(self.current_working_dir)
            self.save_global_config()
            self.log_output(f"Target directory shifted to: {self.current_working_dir}\n")
            self.load_local_config()
            self.log_output("-" * 50 + "\n")

    def reset_directory(self):
        self.current_working_dir = self.script_dir
        self.dir_var.set(self.current_working_dir)
        self.save_global_config()
        self.log_output(f"Target directory reset to base coordinates: {self.current_working_dir}\n")
        self.load_local_config()
        self.log_output("-" * 50 + "\n")

    # --- Timeline (Branch) Protocols ---

    def get_local_branches(self):
        try:
            process = subprocess.Popen(
                ["git", "branch", "--format=%(refname:short)"],
                cwd=self.current_working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            out, _ = process.communicate()
            branches = [b.strip() for b in out.split('\n') if b.strip()]
            return branches if branches else ["main"]
        except Exception:
            return ["main"]

    def get_current_branch(self):
        try:
            process = subprocess.Popen(
                ["git", "branch", "--show-current"],
                cwd=self.current_working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            out, _ = process.communicate()
            return out.strip() or "main"
        except Exception:
            return "main"

    def refresh_branches(self):
        branches = self.get_local_branches()
        current = self.get_current_branch()
        
        self.branch_var.set(current)
        
        menu = self.branch_dropdown["menu"]
        menu.delete(0, "end")
        for branch in branches:
            menu.add_command(label=branch, command=tk._setit(self.branch_var, branch, self.on_branch_select))

    def on_branch_select(self, selected_branch):
        current = self.get_current_branch()
        if selected_branch and selected_branch != current:
            self.log_output(f"Shifting timeline to: {selected_branch}\n", ("yellow",))
            self.execute_subprocess(["git", "checkout", selected_branch])
            self.local_settings["current_branch"] = selected_branch
            self.save_local_config()

    def create_new_branch(self):
        new_branch = simpledialog.askstring("New Timeline", "Enter designation for the new branch:")
        if new_branch:
            new_branch = new_branch.strip()
            self.execute_subprocess(["git", "checkout", "-b", new_branch])
            self.local_settings["current_branch"] = new_branch
            self.save_local_config()
            self.master.after(1500, self.refresh_branches)

    # --- Identity & Credential Protocols ---

    def check_identity(self):
        self.log_output("Interrogating local Git configuration for active identity...\n", ("yellow",))
        self.execute_subprocess(["git", "config", "--global", "--list"])

    def purge_credentials(self):
        self.log_output("WARNING: Breaching Windows Credential Manager.\n", ("red", "bold"))
        self.log_output("Locate 'Windows Credentials', find the 'git:https://github.com' entry, and remove it to force a new login.\n", ("yellow",))
        try:
            subprocess.Popen(["control", "/name", "Microsoft.CredentialManager"])
        except Exception as e:
            self.log_output(f"Failed to launch Credential Manager: {str(e)}\n", ("red",))

    def get_or_set_identity(self):
        name = self.local_settings.get("author_name")
        email = self.local_settings.get("author_email")
        
        disclaimer = "\n\nDISCLAIMER: This only alters the display name and email logged on this specific machine's commits. It does not alter your actual server credentials."

        if not name or not email:
            self.log_output("Operational alias missing. Establishing local identity.\n", ("yellow",))
            name = simpledialog.askstring("Identity Required", "Enter your operational alias (Name):" + disclaimer)
            if not name: return None, None
            
            email = simpledialog.askstring("Identity Required", "Enter your operational email:" + disclaimer)
            if not email: return None, None
            
            self.local_settings["author_name"] = name.strip()
            self.local_settings["author_email"] = email.strip()
            self.save_local_config()
            self.log_output(f"Local alias locked in payload: {self.local_settings['author_name']} <{self.local_settings['author_email']}>\n", ("cyan",))
            
        return self.local_settings.get("author_name"), self.local_settings.get("author_email")

    def set_local_identity(self):
        current_name = self.local_settings.get("author_name", "None")
        current_email = self.local_settings.get("author_email", "None")
        
        disclaimer = "\n\nDISCLAIMER: This only changes the display and logging of the commands from this machine. It does not alter global server credentials."

        name = simpledialog.askstring("Update Alias", f"Current Name: {current_name}\n\nEnter new operational alias (Type 'CLEAR' to remove, or leave blank to keep current):" + disclaimer)
        if name is not None:
            if name.strip() == "CLEAR":
                self.local_settings.pop("author_name", None)
            elif name.strip() != "":
                self.local_settings["author_name"] = name.strip()
                
        email = simpledialog.askstring("Update Email", f"Current Email: {current_email}\n\nEnter new operational email (Type 'CLEAR' to remove, or leave blank to keep current):" + disclaimer)
        if email is not None:
            if email.strip() == "CLEAR":
                self.local_settings.pop("author_email", None)
            elif email.strip() != "":
                self.local_settings["author_email"] = email.strip()
                
        self.save_local_config()
        self.log_output(f"Local alias updated: {self.local_settings.get('author_name', 'None')} <{self.local_settings.get('author_email', 'None')}>\n", ("cyan",))

    # --- Core Execution & Telemetry ---

    def show_context_menu(self, event):
        self.context_menu.tk_popup(event.x_root, event.y_root)

    def send_to_manual_override(self, cmd_str):
        self.cmd_entry.delete(0, tk.END)
        self.cmd_entry.insert(0, cmd_str)
        self.cmd_entry.focus()
        self.log_output(f"Command staged for manual override: {cmd_str}\n", ("cyan",))

    def execute_manual_override(self, event=None):
        cmd_text = self.cmd_entry.get().strip()
        if not cmd_text:
            return
        self.cmd_entry.delete(0, tk.END)
        try:
            args = shlex.split(cmd_text)
            self.execute_subprocess(args)
        except ValueError as e:
            self.log_output(f"Input parsing error: {str(e)}\n", ("red",))

    def log_output(self, text, tags=None):
        if tags:
            self.console.insert(tk.END, text, tags)
        else:
            self.console.insert(tk.END, text)
        self.console.see(tk.END)

    def parse_and_log_ansi(self, text):
        parts = re.split(r'\x1b\[([0-9;]*?)m', text)
        current_tags = []
        
        for i, part in enumerate(parts):
            if i % 2 == 1:
                if part == '31': current_tags = ['red']
                elif part == '32': current_tags = ['green']
                elif part == '33': current_tags = ['yellow']
                elif part == '34': current_tags = ['blue']
                elif part == '35': current_tags = ['magenta']
                elif part == '36': current_tags = ['cyan']
                elif part == '1': current_tags.append('bold')
                elif part == '0' or part == '': current_tags = []
            else:
                if part:
                    self.log_output(part, tuple(current_tags))

    def poll_queue(self):
        try:
            while True:
                msg_type, data = self.output_queue.get_nowait()
                if msg_type == "OUTPUT":
                    self.parse_and_log_ansi(data)
                elif msg_type == "ERROR":
                    self.log_output(f"CRITICAL ERROR: {data}\n", ("red", "bold"))
                    self.active_operation = None
                    self.is_refreshing_tree = False
                    self.log_output("-" * 50 + "\n")
                elif msg_type == "CONFLICT_DETECTED":
                    self.active_operation = None
                    url = data
                    self.log_output("CRITICAL: Remote timeline contains assets you do not possess. Push rejected to prevent data loss.\n", ("red", "bold"))
                    
                    # Intercept and prompt user on the main thread
                    overwrite = messagebox.askyesno(
                        "Tactical Conflict Detected", 
                        "The remote server contains code changes that you do not have locally.\n\n"
                        "If you proceed, you will OVERWRITE and DESTROY their changes with your local save.\n\n"
                        "Do you want to FORCE PUSH and overwrite the remote server?"
                    )
                    if overwrite:
                        self.log_output("Authorization granted. Forcing overwrite of remote timeline...\n", ("red", "bold"))
                        self.execute_subprocess(["git", "push", "--force", url, "HEAD"])
                    else:
                        self.log_output("Force push aborted. Remote timeline preserved. Recommend executing a 'Pull' to integrate their changes.\n", ("yellow",))
                    self.log_output("-" * 50 + "\n")
                elif msg_type == "DONE":
                    self.active_operation = None
                    self.log_output("-" * 50 + "\n")
                    self.refresh_branches()
                    self.refresh_asset_tree()
                elif msg_type == "NEW_ASSETS_DETECTED":
                    new_files = data
                    msg = "New untracked assets detected in the operational zone:\n\n"
                    msg += "\n".join(new_files[:10])
                    if len(new_files) > 10:
                        msg += f"\n...and {len(new_files) - 10} more."
                    msg += "\n\nAre these files to be committed? (YES to track, NO to ignore)"
                    
                    track = messagebox.askyesno("New Assets Detected", msg)
                    if track:
                        for nf in new_files:
                            self.session_asset_states[nf] = "checked"
                        self.execute_subprocess(["git", "add"] + new_files)
                    else:
                        gitignore_path = os.path.join(self.current_working_dir, ".gitignore")
                        ignored_list = self.local_settings.get("ignored_assets", [])
                        with open(gitignore_path, "a", encoding="utf-8") as f:
                            for nf in new_files:
                                anchored_nf = f"/{nf}" if not nf.startswith('/') else nf
                                f.write(f"\n{anchored_nf}")
                                if nf not in ignored_list:
                                    ignored_list.append(nf)
                        self.local_settings["ignored_assets"] = ignored_list
                        self.save_local_config()
                        
                        for nf in new_files:
                            self.session_asset_states[nf] = "unchecked"
                            
                        self.log_output("New assets appended to .gitignore and JSON ledger.\n", ("yellow",))
                    
                    # Resume tree build
                    threading.Thread(target=self._execute_tree_build, daemon=True).start()
                elif msg_type == "TREE_DATA":
                    ignored_files, walk_results = data
                    self.tree.delete(*self.tree.get_children())
                    
                    nodes = {self.current_working_dir: ""}
                    
                    def insert_chunk(index):
                        chunk_size = 50
                        end_index = min(index + chunk_size, len(walk_results))
                        
                        for i in range(index, end_index):
                            root, dirs, processed_files = walk_results[i]
                            parent_id = nodes.get(root, "")
                            
                            for d in dirs:
                                path = os.path.join(root, d)
                                rel_path = os.path.relpath(path, self.current_working_dir).replace('\\', '/')
                                state = self.session_asset_states.get(rel_path, "checked")
                                box = "□" if state == "unchecked" else "■"
                                node_id = self.tree.insert(parent_id, "end", text=f"{box} {d}", open=False, values=(rel_path, "dir", state))
                                nodes[path] = node_id
                                
                            for f, rel_path, file_size in processed_files:
                                if file_size >= self.MAX_FILE_SIZE:
                                    state = "disabled"
                                    box = "☒"
                                    display_text = f"{box} [OVERSIZED] {f}"
                                    self.session_asset_states[rel_path] = "disabled"
                                else:
                                    is_ignored = rel_path in ignored_files
                                    if rel_path in self.session_asset_states:
                                        state = self.session_asset_states[rel_path]
                                        if state == "disabled":
                                            state = "unchecked" if is_ignored else "checked"
                                            self.session_asset_states[rel_path] = state
                                    else:
                                        state = "unchecked" if is_ignored else "checked"
                                        self.session_asset_states[rel_path] = state
                                        
                                    box = "□" if state == "unchecked" else "■"
                                    display_text = f"{box} {f}"
                                
                                self.tree.insert(parent_id, "end", text=display_text, values=(rel_path, "file", state))
                        
                        if end_index < len(walk_results):
                            self.master.after(10, insert_chunk, end_index)
                        else:
                            self.is_refreshing_tree = False
                            
                    insert_chunk(0)
        except queue.Empty:
            pass
        self.master.after(50, self.poll_queue)

    def _background_execution(self, command_list):
        try:
            process = subprocess.Popen(
                command_list,
                cwd=self.current_working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            for line in process.stdout:
                self.output_queue.put(("OUTPUT", line))
                
            process.wait()
            self.output_queue.put(("DONE", process.returncode))
            
        except Exception as e:
            self.output_queue.put(("ERROR", str(e)))

    def execute_subprocess(self, command_list):
        # Intercept and enforce pending asset changes before firing the command
        self.enforce_pending_asset_changes()

        if self.active_operation:
            self.log_output(f"COMMAND REJECTED: Operation '{self.active_operation}' is currently active. Await completion.\n", ("red", "bold"))
            return

        if command_list[0] == "git":
            command_list.insert(1, "-c")
            command_list.insert(2, "color.ui=always")
            
            name = self.local_settings.get("author_name")
            email = self.local_settings.get("author_email")
            if name and email:
                command_list.insert(3, "-c")
                command_list.insert(4, f"user.name={name}")
                command_list.insert(5, "-c")
                command_list.insert(6, f"user.email={email}")

        cmd_str = " ".join(command_list)
        self.active_operation = cmd_str
        self.log_output(f"> {cmd_str}\n", ("cyan", "bold"))
        
        threading.Thread(target=self._background_execution, args=(command_list,), daemon=True).start()

    def prompt_and_execute(self, title, prompt_text, base_command_list):
        target = simpledialog.askstring(title, prompt_text)
        if target:
            try:
                args = shlex.split(target)
                self.execute_subprocess(base_command_list + args)
            except ValueError as e:
                self.log_output(f"Input parsing error: {str(e)}\n", ("red",))
        elif target is not None:
            self.execute_subprocess(base_command_list)
        else:
            self.log_output(f"{title} operation aborted.\n", ("yellow",))

    def has_commits(self):
        try:
            process = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self.current_working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            return process.returncode == 0
        except Exception:
            return False

    # --- Remote Coordinate Management ---

    def get_or_set_remote_url(self):
        url = self.local_settings.get("remote_url")
        if not url:
            url = simpledialog.askstring(
                "Target Coordinates Required", 
                "No remote URL configured in local settings.\n\nEnter the destination URL (e.g., https://github.com/...):"
            )
            if url:
                clean_url = url.strip()
                self.local_settings["remote_url"] = clean_url
                self.url_var.set(clean_url)
                self.save_local_config()
                self.log_output(f"Target coordinates locked in local payload: {clean_url}\n", ("cyan",))
                
                # Sync with Git architecture
                try:
                    subprocess.run(["git", "remote", "remove", "origin"], cwd=self.current_working_dir, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                    subprocess.run(["git", "remote", "add", "origin", clean_url], cwd=self.current_working_dir, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                except Exception:
                    pass
            else:
                return None
        return self.local_settings.get("remote_url")

    def set_remote_url(self):
        current = self.local_settings.get("remote_url", "None")
        url = simpledialog.askstring(
            "Update Target Coordinates", 
            f"Current URL: {current}\n\nEnter new remote repository URL (leave blank to clear):"
        )
        if url is not None:
            try:
                subprocess.run(["git", "remote", "remove", "origin"], cwd=self.current_working_dir, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            except Exception:
                pass

            if url.strip() == "":
                self.local_settings.pop("remote_url", None)
                self.url_var.set("[UNASSIGNED]")
                self.log_output("Target coordinates cleared from local payload and Git architecture.\n", ("yellow",))
            else:
                clean_url = url.strip()
                self.local_settings["remote_url"] = clean_url
                self.url_var.set(clean_url)
                self.log_output(f"Target coordinates updated in local payload: {clean_url}\n", ("cyan",))
                try:
                    subprocess.run(["git", "remote", "add", "origin", clean_url], cwd=self.current_working_dir, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                except Exception:
                    pass
            self.save_local_config()

    # --- Git Commands (Useful Custom Commands) ---

    def _save_all_execution(self, message):
        self.active_operation = "Save All"
        try:
            # Phase 1: Foundation Check (Init)
            if not os.path.exists(os.path.join(self.current_working_dir, ".git")):
                self.output_queue.put(("OUTPUT", "> git init\n"))
                subprocess.run(["git", "init"], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

            # Phase 2: Tactical Snapshot (Add & Commit)
            self.output_queue.put(("OUTPUT", "> git add .\n"))
            subprocess.run(["git", "add", "."], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            
            cmd = ["git"]
            name = self.local_settings.get("author_name")
            email = self.local_settings.get("author_email")
            if name and email:
                cmd.extend(["-c", f"user.name={name}", "-c", f"user.email={email}"])
            cmd.extend(["commit", "-m", message])
            
            self.output_queue.put(("OUTPUT", f"> {' '.join(cmd)}\n"))
            res = subprocess.run(cmd, cwd=self.current_working_dir, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            
            if res.stdout:
                self.output_queue.put(("OUTPUT", res.stdout))
            if res.stderr:
                self.output_queue.put(("OUTPUT", res.stderr))
                
            if res.returncode != 0 and "nothing to commit" not in res.stdout.lower() and "nothing to commit" not in res.stderr.lower():
                self.output_queue.put(("ERROR", res.stderr or res.stdout))
                return

            # Phase 3: Network Deployment (Push)
            url = self.local_settings.get("remote_url")
            if url:
                self.output_queue.put(("OUTPUT", f"> git push {url} HEAD\n"))
                push_res = subprocess.run(["git", "push", url, "HEAD"], cwd=self.current_working_dir, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                
                if push_res.stdout:
                    self.output_queue.put(("OUTPUT", push_res.stdout))
                if push_res.stderr:
                    self.output_queue.put(("OUTPUT", push_res.stderr))
                    
                if push_res.returncode != 0:
                    # Phase 4: Interception and Conflict Resolution
                    err_text = push_res.stderr.lower()
                    if "rejected" in err_text or "non-fast-forward" in err_text or "fetch first" in err_text:
                        self.output_queue.put(("CONFLICT_DETECTED", url))
                        return
                    else:
                        self.output_queue.put(("ERROR", push_res.stderr))
                        return

            self.output_queue.put(("DONE", 0))
        except subprocess.CalledProcessError as e:
            self.output_queue.put(("ERROR", e.stderr or e.stdout or str(e)))

    def git_save_all(self):
        self.enforce_pending_asset_changes()
        
        if self.active_operation:
            self.log_output(f"COMMAND REJECTED: Operation '{self.active_operation}' is currently active. Await completion.\n", ("red", "bold"))
            return

        name, email = self.get_or_set_identity()
        if not name or email is None:
            self.log_output("Save All aborted. Incomplete identity matrix.\n", ("yellow",))
            return

        message = simpledialog.askstring("Save All", "Enter commit message:")
        if message:
            threading.Thread(target=self._save_all_execution, args=(message,), daemon=True).start()
        else:
            self.log_output("Save All aborted. No message provided.\n", ("yellow",))

    def _save_differences_execution(self, message):
        self.active_operation = "Save Differences"
        try:
            # Phase 1: Tactical Snapshot (Commit checked assets)
            # Note: enforce_pending_asset_changes already staged the checked files.
            cmd = ["git"]
            name = self.local_settings.get("author_name")
            email = self.local_settings.get("author_email")
            if name and email:
                cmd.extend(["-c", f"user.name={name}", "-c", f"user.email={email}"])
            cmd.extend(["commit", "-m", message])
            
            self.output_queue.put(("OUTPUT", f"> {' '.join(cmd)}\n"))
            res = subprocess.run(cmd, cwd=self.current_working_dir, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            
            if res.stdout:
                self.output_queue.put(("OUTPUT", res.stdout))
            if res.stderr:
                self.output_queue.put(("OUTPUT", res.stderr))
                
            if res.returncode != 0 and "nothing to commit" not in res.stdout.lower() and "nothing to commit" not in res.stderr.lower():
                self.output_queue.put(("ERROR", res.stderr or res.stdout))
                return

            url = self.local_settings.get("remote_url")
            if url:
                # Phase 2: Silent Integration (Pull Rebase)
                self.output_queue.put(("OUTPUT", f"> git pull --rebase {url} HEAD\n"))
                pull_res = subprocess.run(["git", "pull", "--rebase", url, "HEAD"], cwd=self.current_working_dir, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                
                if pull_res.stdout:
                    self.output_queue.put(("OUTPUT", pull_res.stdout))
                if pull_res.stderr:
                    self.output_queue.put(("OUTPUT", pull_res.stderr))
                    
                if pull_res.returncode != 0:
                    self.output_queue.put(("ERROR", "Integration failed. You have a hard conflict that requires manual resolution.\n" + pull_res.stderr))
                    return

                # Phase 3: Network Deployment (Push)
                self.output_queue.put(("OUTPUT", f"> git push {url} HEAD\n"))
                push_res = subprocess.run(["git", "push", url, "HEAD"], cwd=self.current_working_dir, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                
                if push_res.stdout:
                    self.output_queue.put(("OUTPUT", push_res.stdout))
                if push_res.stderr:
                    self.output_queue.put(("OUTPUT", push_res.stderr))
                    
                if push_res.returncode != 0:
                    self.output_queue.put(("ERROR", push_res.stderr))
                    return

            self.output_queue.put(("DONE", 0))
        except subprocess.CalledProcessError as e:
            self.output_queue.put(("ERROR", e.stderr or e.stdout or str(e)))

    def git_save_differences(self):
        self.enforce_pending_asset_changes()
        
        if self.active_operation:
            self.log_output(f"COMMAND REJECTED: Operation '{self.active_operation}' is currently active. Await completion.\n", ("red", "bold"))
            return

        name, email = self.get_or_set_identity()
        if not name or email is None:
            self.log_output("Save Differences aborted. Incomplete identity matrix.\n", ("yellow",))
            return

        message = simpledialog.askstring("Save Differences", "Enter commit message:")
        if message:
            threading.Thread(target=self._save_differences_execution, args=(message,), daemon=True).start()
        else:
            self.log_output("Save Differences aborted. No message provided.\n", ("yellow",))

    def git_clear_local_changes(self):
        if self.active_operation:
            self.log_output(f"COMMAND REJECTED: Operation '{self.active_operation}' is currently active. Await completion.\n", ("red", "bold"))
            return

        choice = messagebox.askyesnocancel(
            "Clear Local Changes", 
            "Do you want to undo local COMMITS as well?\n\n"
            "YES: Undo one or more local commits AND unstage files (Your work is NOT deleted).\n"
            "NO: Only unstage currently added files.\n"
            "CANCEL: Abort operation."
        )
        
        if choice is True:
            if not self.has_commits():
                self.log_output("No commits exist to undo.\n", ("yellow",))
                return
                
            depth = simpledialog.askinteger(
                "Dissolve Commits", 
                "How many recent commits do you want to dissolve?\n\n(Enter 1 to undo just the last commit, 2 for the last two, etc.)", 
                initialvalue=1, 
                minvalue=1
            )
            if not depth:
                self.log_output("Clear Local Changes aborted.\n", ("yellow",))
                return
            
            # Check if HEAD~depth exists
            has_parent = False
            try:
                res = subprocess.run(
                    ["git", "rev-parse", "--verify", f"HEAD~{depth}"],
                    cwd=self.current_working_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                has_parent = (res.returncode == 0)
            except Exception:
                pass
            
            if has_parent:
                self.execute_subprocess(["git", "reset", f"HEAD~{depth}"])
            else:
                self.log_output(f"Target depth {depth} exceeds or equals total timeline length. Dissolving back to root...\n", ("yellow",))
                threading.Thread(target=self._dissolve_root_commit, daemon=True).start()
                
        elif choice is False:
            if self.has_commits():
                self.execute_subprocess(["git", "reset", "HEAD"])
            else:
                self.execute_subprocess(["git", "reset"])
        else:
            self.log_output("Clear Local Changes aborted.\n", ("yellow",))

    def _dissolve_root_commit(self):
        self.active_operation = "Dissolving Root Commit"
        try:
            self.output_queue.put(("OUTPUT", "> git update-ref -d HEAD\n"))
            subprocess.run(["git", "update-ref", "-d", "HEAD"], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            
            self.output_queue.put(("OUTPUT", "> git reset\n"))
            subprocess.run(["git", "reset"], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            
            self.output_queue.put(("OUTPUT", "Root commit dissolved. Files unstaged.\n"))
            self.output_queue.put(("DONE", 0))
        except subprocess.CalledProcessError as e:
            self.output_queue.put(("ERROR", e.stderr))

    def git_panic_button(self):
        if self.active_operation:
            self.log_output(f"COMMAND REJECTED: Operation '{self.active_operation}' is currently active. Await completion.\n", ("red", "bold"))
            return

        confirm = simpledialog.askstring("PANIC BUTTON", "WARNING: This permanently destroys all uncommitted work and untracked files.\n\nType 'DESTROY' to proceed:")
        if confirm == 'DESTROY':
            self.log_output("Initiating tactical rollback...\n", ("red", "bold"))
            threading.Thread(target=self._panic_execution, daemon=True).start()
        else:
            self.log_output("Panic aborted. Assets retained.\n", ("yellow",))

    def _panic_execution(self):
        self.active_operation = "Panic Rollback"
        try:
            self.output_queue.put(("OUTPUT", "> git reset --hard HEAD\n"))
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            self.output_queue.put(("OUTPUT", "HEAD reset successful.\n"))
            
            self.output_queue.put(("OUTPUT", "> git clean -fd\n"))
            subprocess.run(["git", "clean", "-fd"], cwd=self.current_working_dir, check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            self.output_queue.put(("OUTPUT", "Untracked files purged.\n"))
            
            self.output_queue.put(("DONE", 0))
        except subprocess.CalledProcessError as e:
            self.output_queue.put(("ERROR", e.stderr))

    def git_force_push(self):
        if not self.has_commits():
            self.log_output("Force Push aborted. The timeline is empty. Execute a 'Commit' first to forge the branch.\n", ("yellow", "bold"))
            return

        confirm = simpledialog.askstring("FORCE PUSH", "WARNING: This overwrites the remote timeline with your local state.\n\nType 'OVERWRITE' to proceed:")
        if confirm == 'OVERWRITE':
            url = self.get_or_set_remote_url()
            if not url:
                self.log_output("Force Push aborted. Missing target coordinates.\n", ("yellow",))
                return
                
            current_branch = self.get_current_branch()
            if current_branch:
                self.execute_subprocess(["git", "push", "--force", url, current_branch])
            else:
                self.execute_subprocess(["git", "push", "--force", url])
        else:
            self.log_output("Force Push aborted.\n", ("yellow",))

    def git_clean_sync(self):
        url = self.get_or_set_remote_url()
        if url:
            self.execute_subprocess(["git", "fetch", "--prune", url])
        else:
            self.log_output("Clean Sync aborted. Missing target coordinates.\n", ("yellow",))

    def git_linear_pull(self):
        url = self.get_or_set_remote_url()
        if not url:
            self.log_output("Linear Pull aborted. Missing target coordinates.\n", ("yellow",))
            return
            
        current_branch = self.get_current_branch()
        if current_branch:
            self.execute_subprocess(["git", "pull", "--rebase", url, current_branch])
        else:
            self.execute_subprocess(["git", "pull", "--rebase", url])

    # --- Git Commands (Main & Snapshotting) ---

    def git_status(self): self.execute_subprocess(["git", "status"])
    def git_init(self): self.execute_subprocess(["git", "init"])
    def git_add(self): self.execute_subprocess(["git", "add", "."])
    def git_diff(self): self.execute_subprocess(["git", "diff"])
        
    def git_clone(self):
        url = simpledialog.askstring("Clone", "Enter the remote repository URL:")
        if url:
            self.execute_subprocess(["git", "clone", url.strip()])
        else:
            self.log_output("Clone aborted. No URL provided.\n", ("yellow",))
        
    def git_check_remote(self):
        self.log_output("Checking local remote configurations...\n")
        self.execute_subprocess(["git", "remote", "-v"])

    def git_commit(self):
        name, email = self.get_or_set_identity()
        if not name or not email:
            self.log_output("Commit aborted. Incomplete identity matrix.\n", ("yellow",))
            return

        message = simpledialog.askstring("Commit", "Enter commit message:")
        if message:
            self.execute_subprocess(["git", "commit", "-m", message])
        else:
            self.log_output("Commit aborted. No message provided.\n", ("yellow",))

    def git_pull(self):
        url = self.get_or_set_remote_url()
        if not url:
            self.log_output("Pull aborted. Missing target coordinates.\n", ("yellow",))
            return
            
        current_branch = self.get_current_branch()
        if current_branch:
            self.execute_subprocess(["git", "pull", url, current_branch])
        else:
            self.execute_subprocess(["git", "pull", url])

    def git_push(self):
        if not self.has_commits():
            self.log_output("Push aborted. The timeline is empty. Execute a 'Commit' first to forge the branch.\n", ("yellow", "bold"))
            return

        url = self.get_or_set_remote_url()
        if not url:
            self.log_output("Push aborted. Missing target coordinates.\n", ("yellow",))
            return
            
        current_branch = self.get_current_branch()
        if current_branch:
            self.execute_subprocess(["git", "push", url, current_branch])
        else:
            self.execute_subprocess(["git", "push", url])

    def git_set_upstream(self):
        if not self.has_commits():
            self.log_output("Set Upstream aborted. The timeline is empty. Execute a 'Commit' first to forge the branch.\n", ("yellow", "bold"))
            return

        url = self.get_or_set_remote_url()
        if not url:
            self.log_output("Set Upstream aborted. Missing target coordinates.\n", ("yellow",))
            return
        
        current_branch = self.get_current_branch()
        if not current_branch:
            self.log_output("Set Upstream aborted. No active timeline detected.\n", ("yellow",))
            return
            
        self.execute_subprocess(["git", "push", "--set-upstream", url, current_branch])

    def git_notes(self):
        msg = simpledialog.askstring("Notes", "Enter note text (leave blank to list existing notes):")
        if msg:
            self.execute_subprocess(["git", "notes", "add", "-m", msg])
        elif msg is not None:
            self.execute_subprocess(["git", "notes", "show"])
        else:
            self.log_output("Notes operation aborted.\n", ("yellow",))

    def git_restore(self):
        target = simpledialog.askstring("Restore", "Enter filename to restore (or '.' for all uncommitted changes):")
        if target:
            self.execute_subprocess(["git", "restore", target.strip()])
        else:
            self.log_output("Restore aborted.\n", ("yellow",))

    def git_reset(self):
        self.prompt_and_execute("Reset", "Enter target (e.g., HEAD~1 to undo last commit, or leave blank to unstage all):", ["git", "reset"])

    def git_rm(self):
        target = simpledialog.askstring("Remove", "Enter exact filename to remove:")
        if target:
            self.execute_subprocess(["git", "rm", target.strip()])
        else:
            self.log_output("Remove aborted.\n", ("yellow",))

    def git_mv(self):
        target = simpledialog.askstring("Move/Rename", "Enter source and destination (e.g., old.txt new.txt):")
        if target:
            try:
                args = shlex.split(target)
                self.execute_subprocess(["git", "mv"] + args)
            except ValueError as e:
                self.log_output(f"Input parsing error: {str(e)}\n", ("red",))
        else:
            self.log_output("Move aborted.\n", ("yellow",))

    # --- Git Commands (Branching & Merging) ---

    def git_branch(self): self.prompt_and_execute("Branch", "Enter new branch name to create (leave blank to list existing branches):", ["git", "branch"])
    def git_checkout(self): self.prompt_and_execute("Checkout", "Enter branch name or file to checkout:", ["git", "checkout"])
    def git_switch(self): self.prompt_and_execute("Switch", "Enter branch name to switch to:", ["git", "switch"])
    def git_merge(self): self.prompt_and_execute("Merge", "Enter the name of the branch you want to merge INTO your current branch:", ["git", "merge"])
    def git_tag(self): self.prompt_and_execute("Tag", "Enter tag name to create (leave blank to list existing tags):", ["git", "tag"])
    def git_worktree(self): self.prompt_and_execute("Worktree", "Enter path and branch to create new worktree, or leave blank to list:", ["git", "worktree", "add"])

    def git_mergetool(self):
        self.log_output("Launching mergetool. Resolve conflicts in the external application, then close it.\n", ("yellow",))
        self.execute_subprocess(["git", "mergetool"])

    def git_log(self):
        self.log_output("Retrieving the last 20 commits...\n")
        self.execute_subprocess(["git", "log", "--oneline", "--graph", "--decorate", "-20"])

    def git_stash(self):
        target = simpledialog.askstring("Stash", "Enter 'pop' to restore hidden changes, or leave blank to hide current changes:")
        if target and target.lower() == 'pop':
            self.execute_subprocess(["git", "stash", "pop"])
        elif target is not None:
            self.execute_subprocess(["git", "stash"])
        else:
            self.log_output("Stash operation aborted.\n", ("yellow",))

    # --- Git Commands (Sharing & Updating) ---

    def git_fetch(self):
        url = self.get_or_set_remote_url()
        if url:
            self.execute_subprocess(["git", "fetch", url])
        else:
            self.log_output("Fetch aborted. Missing target coordinates.\n", ("yellow",))

    def git_remote(self): self.prompt_and_execute("Remote", "Enter remote command (e.g., 'add origin <url>') or leave blank to list:", ["git", "remote"])
    def git_submodule(self): self.prompt_and_execute("Submodule", "Enter submodule command (e.g., 'update --init') or leave blank for status:", ["git", "submodule"])

    # --- Git Commands (Inspection & Comparison) ---

    def git_show(self): self.prompt_and_execute("Show", "Enter commit ID to inspect, or leave blank for the latest:", ["git", "show"])
    def git_range_diff(self): self.prompt_and_execute("Range-Diff", "Enter two commit ranges to compare (e.g., branch1...branch2):", ["git", "range-diff"])
    
    def git_difftool(self):
        self.log_output("Launching difftool. Review changes in the external application, then close it.\n", ("yellow",))
        self.execute_subprocess(["git", "difftool"])

    def git_shortlog(self):
        self.log_output("Retrieving commit summary by author...\n")
        self.execute_subprocess(["git", "shortlog", "-s", "-n"])

    def git_describe(self):
        self.execute_subprocess(["git", "describe", "--tags", "--always"])

    # --- Git Commands (Patching) ---

    def git_apply(self):
        target = simpledialog.askstring("Apply", "Enter the exact path to the patch file:")
        if target:
            self.execute_subprocess(["git", "apply", target.strip()])
        else:
            self.log_output("Apply aborted.\n", ("yellow",))

    def git_cherry_pick(self): self.prompt_and_execute("Cherry-Pick", "Enter the commit hash to copy into your current branch:", ["git", "cherry-pick"])
    def git_rebase(self): self.prompt_and_execute("Rebase", "Enter the branch name to rebase onto (e.g., main):", ["git", "rebase"])
    def git_revert(self): self.prompt_and_execute("Revert", "Enter the commit hash to undo:", ["git", "revert"])

    # --- Git Commands (Debugging) ---

    def git_bisect(self): self.prompt_and_execute("Bisect", "Enter bisect command (e.g., 'start', 'good <commit>', 'bad <commit>', or 'reset'):", ["git", "bisect"])
    
    def git_blame(self):
        target = simpledialog.askstring("Blame", "Enter the exact filename to inspect:")
        if target:
            self.execute_subprocess(["git", "blame", target.strip()])
        else:
            self.log_output("Blame aborted.\n", ("yellow",))

    def git_grep(self):
        target = simpledialog.askstring("Grep", "Enter the text or pattern to search for across tracked files:")
        if target:
            self.execute_subprocess(["git", "grep", target])
        else:
            self.log_output("Grep aborted.\n", ("yellow",))

    # --- Git Commands (Administration) ---

    def git_clean(self):
        confirm = simpledialog.askstring("Clean", "WARNING: This deletes untracked files permanently. Type 'YES' to proceed:")
        if confirm == 'YES':
            self.execute_subprocess(["git", "clean", "-fd"])
        else:
            self.log_output("Clean aborted. Confirmation failed.\n", ("yellow",))

    def git_gc(self): self.execute_subprocess(["git", "gc"])
    def git_fsck(self): self.execute_subprocess(["git", "fsck"])
    def git_reflog(self): self.execute_subprocess(["git", "reflog"])
    def git_filter_branch(self): self.prompt_and_execute("Filter-Branch", "Enter filter-branch arguments (WARNING: Destructive):", ["git", "filter-branch"])
    def git_instaweb(self): self.execute_subprocess(["git", "instaweb"])
    def git_archive(self): self.prompt_and_execute("Archive", "Enter archive arguments (e.g., '--format=zip HEAD -o archive.zip'):", ["git", "archive"])
    def git_bundle(self): self.prompt_and_execute("Bundle", "Enter bundle arguments (e.g., 'create repo.bundle HEAD'):", ["git", "bundle"])

    # --- Git Commands (Server Admin) ---

    def git_daemon(self): self.execute_subprocess(["git", "daemon"])
    def git_update_server_info(self): self.execute_subprocess(["git", "update-server-info"])

    # --- Git Commands (Plumbing) ---

    def git_cat_file(self): self.prompt_and_execute("Cat-File", "Enter arguments (e.g., '-p HEAD'):", ["git", "cat-file"])
    def git_check_ignore(self): self.prompt_and_execute("Check-Ignore", "Enter filename to check against .gitignore:", ["git", "check-ignore", "-v"])
    def git_checkout_index(self): self.prompt_and_execute("Checkout-Index", "Enter arguments (e.g., '-a' for all):", ["git", "checkout-index"])
    def git_commit_tree(self): self.prompt_and_execute("Commit-Tree", "Enter tree hash to commit:", ["git", "commit-tree"])
    def git_count_objects(self): self.execute_subprocess(["git", "count-objects", "-v"])
    def git_diff_index(self): self.prompt_and_execute("Diff-Index", "Enter tree-ish to compare against (e.g., HEAD):", ["git", "diff-index"])
    def git_for_each_ref(self): self.execute_subprocess(["git", "for-each-ref"])
    def git_hash_object(self): self.prompt_and_execute("Hash-Object", "Enter filename to hash (add '-w' to write):", ["git", "hash-object"])
    def git_ls_files(self): self.execute_subprocess(["git", "ls-files"])
    def git_ls_tree(self): self.prompt_and_execute("Ls-Tree", "Enter tree-ish to list (e.g., HEAD):", ["git", "ls-tree"])
    def git_merge_base(self): self.prompt_and_execute("Merge-Base", "Enter two commits to find their common ancestor:", ["git", "merge-base"])
    def git_read_tree(self): self.prompt_and_execute("Read-Tree", "Enter tree-ish to read into index:", ["git", "read-tree"])
    def git_rev_list(self): self.prompt_and_execute("Rev-List", "Enter commit range (e.g., HEAD):", ["git", "rev-list"])
    def git_rev_parse(self): self.prompt_and_execute("Rev-Parse", "Enter reference to parse (e.g., HEAD):", ["git", "rev-parse"])
    def git_show_ref(self): self.execute_subprocess(["git", "show-ref"])
    def git_symbolic_ref(self): self.prompt_and_execute("Symbolic-Ref", "Enter symbolic ref to read or modify (e.g., HEAD):", ["git", "symbolic-ref"])
    def git_update_index(self): self.prompt_and_execute("Update-Index", "Enter arguments (e.g., '--add <file>'):", ["git", "update-index"])
    def git_update_ref(self): self.prompt_and_execute("Update-Ref", "Enter ref and new hash to update:", ["git", "update-ref"])
    def git_verify_pack(self): self.prompt_and_execute("Verify-Pack", "Enter path to .idx file to verify:", ["git", "verify-pack", "-v"])
    def git_write_tree(self): self.execute_subprocess(["git", "write-tree"])

if __name__ == "__main__":
    root = tk.Tk()
    app = GitOperativeUI(root)
    root.mainloop()
# STANDALONE_GIT_HANDLER.py