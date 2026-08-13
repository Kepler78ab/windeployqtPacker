import os
import sys
import subprocess
import shutil
import threading
import ctypes
import json
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from util import (
    ConfigManager, validate_qt_bin_path, validate_exe_path, validate_dir_path
)


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def run_as_admin(max_retries=3):
    if is_admin():
        return
    
    python_exe = sys.executable
    script_path = os.path.abspath(__file__)
    
    params = f'"{script_path}"'
    if len(sys.argv) > 1:
        params += " " + " ".join(f'"{arg}"' for arg in sys.argv[1:])
    
    for attempt in range(max_retries):
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            python_exe,
            params,
            None,
            1
        )
        
        if result > 32:
            sys.exit(0)
        
        if attempt < max_retries - 1:
            import time
            time.sleep(1)


def _get_base_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


def _get_hist_dir():
    return os.path.join(_get_base_dir(), "packerHist")


def _fix_dialog_border(dialog):
    try:
        dialog.wm_attributes('-type', 'normal')
    except:
        pass


def _ask_string(parent, title, prompt, initialvalue=""):
    from tkinter import simpledialog
    result = simpledialog.askstring(title, prompt, parent=parent, initialvalue=initialvalue)
    try:
        parent.wm_attributes('-type', 'normal')
    except:
        pass
    return result


class ConfigDialog:
    def __init__(self, parent, is_edit=False, edit_key="", edit_path=""):
        self.parent = parent
        self.is_edit = is_edit
        self.edit_key = edit_key
        self.result = None
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("编辑配置" if is_edit else "新增配置")
        self.dialog.geometry("420x180")
        self.dialog.resizable(False, False)
        self.dialog.grab_set()
        _fix_dialog_border(self.dialog)
        
        self._init_ui(edit_key, edit_path)
        
    def _init_ui(self, edit_key, edit_path):
        frame = ttk.Frame(self.dialog, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)
        
        key_label = ttk.Label(frame, text="配置名称 (Key):")
        key_label.grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        
        self.key_var = tk.StringVar()
        self.key_entry = ttk.Entry(frame, textvariable=self.key_var, width=40)
        self.key_entry.grid(row=0, column=1, sticky=tk.EW)
        
        self.key_hint = ttk.Label(frame, text="格式：仅允许英文、数字、下划线，不可重名", foreground="#666", font=("Tahoma", 8))
        self.key_hint.grid(row=1, column=1, sticky=tk.W)
        
        bin_label = ttk.Label(frame, text="Qt Bin目录:")
        bin_label.grid(row=2, column=0, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        
        self.bin_var = tk.StringVar()
        self.bin_entry = ttk.Entry(frame, textvariable=self.bin_var, width=40)
        self.bin_entry.grid(row=2, column=1, sticky=tk.EW, pady=(10, 0))
        
        bin_button = ttk.Button(frame, text="选择文件夹", command=self._select_bin_dir)
        bin_button.grid(row=2, column=2, padx=(5, 0), pady=(10, 0))
        
        self.bin_status = ttk.Label(frame, text="", font=("Tahoma", 8))
        self.bin_status.grid(row=3, column=1, sticky=tk.W)
        
        button_frame = ttk.Frame(frame)
        button_frame.grid(row=4, column=1, columnspan=2, sticky=tk.E, pady=(12, 0))
        
        save_button = ttk.Button(button_frame, text="确认保存", command=self._on_save)
        save_button.pack(side=tk.RIGHT, padx=(5, 0))
        
        cancel_button = ttk.Button(button_frame, text="取消", command=self.dialog.destroy)
        cancel_button.pack(side=tk.RIGHT)
        
        frame.columnconfigure(1, weight=1)
        
        self.key_var.trace_add("write", self._on_key_changed)
        self.bin_var.trace_add("write", self._on_bin_changed)
        
        if self.is_edit:
            self.key_var.set(edit_key)
            self.bin_var.set(edit_path)
    
    def _on_key_changed(self, *args):
        text = self.key_var.get()
        filtered = ''.join(c for c in text if c.isalnum() or c == '_')
        if filtered != text:
            self.key_var.set(filtered)
    
    def _on_bin_changed(self, *args):
        text = self.bin_var.get()
        if validate_qt_bin_path(text):
            self.bin_status.config(text="✓ 路径有效（包含windeployqt.exe）", foreground="#27ae60")
        elif text:
            self.bin_status.config(text="✗ 路径无效或缺少windeployqt.exe", foreground="#e74c3c")
        else:
            self.bin_status.config(text="")
    
    def _select_bin_dir(self):
        dir_path = filedialog.askdirectory(title="选择Qt Bin目录")
        if dir_path:
            self.bin_var.set(dir_path)
    
    def _validate(self):
        key = self.key_var.get().strip()
        bin_path = self.bin_var.get().strip()
        
        if not key:
            messagebox.showwarning("提示", "配置名称不能为空")
            return False
        
        cm = ConfigManager()
        for cfg in cm.get_all_configs():
            if cfg.get("key") == key and (not self.is_edit or cfg.get("key") != self.edit_key):
                messagebox.showwarning("提示", f"配置名称 '{key}' 已存在")
                return False
        
        if not bin_path:
            messagebox.showwarning("提示", "Qt Bin目录不能为空")
            return False
        
        if not validate_qt_bin_path(bin_path):
            messagebox.showwarning("提示", "Qt Bin目录无效或缺少windeployqt.exe")
            return False
        
        return True
    
    def _on_save(self):
        if not self._validate():
            return
        
        key = self.key_var.get().strip()
        bin_path = self.bin_var.get().strip()
        
        confirm_msg = f"确认保存配置？\n\n名称: {key}\n路径: {bin_path}"
        reply = messagebox.askyesno("确认保存", confirm_msg)
        
        if reply:
            self.result = {"key": key, "binpath": bin_path}
            self.dialog.destroy()


class BatchConflictDialog:
    def __init__(self, parent, conflicts):
        """
        conflicts: [(item_path, item_type, target_path), ...]
        """
        self.parent = parent
        self.result = None  # {"replace_all": bool, "choices": {item_path: "replace"|"skip"}}
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("文件冲突")
        self.dialog.geometry("680x400")
        self.dialog.resizable(True, True)
        self.dialog.minsize(560, 340)
        self.dialog.grab_set()
        _fix_dialog_border(self.dialog)
        
        self.replace_all_var = tk.BooleanVar(value=False)
        self.choice_vars = {}  # {item_path: tk.StringVar(value="replace"/"skip")}
        self.conflicts = conflicts
        
        self._init_ui()
        
    def _init_ui(self):
        main = ttk.Frame(self.dialog, padding=10)
        main.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(main, text="目标目录包含以下同名文件/文件夹，请选择操作：",
                  font=("Tahoma", 8)).pack(anchor=tk.W, pady=(0, 5))
        
        canvas = tk.Canvas(main, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main, orient=tk.VERTICAL, command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)
        
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        _fix_dialog_border(canvas)
        
        for i, (item_path, item_type, target_path) in enumerate(self.conflicts):
            item_name = os.path.basename(item_path)
            icon = "📄" if item_type == "file" else "📁"
            
            frame = ttk.LabelFrame(scroll_frame, text=f"{icon} {item_name}", padding=5)
            frame.pack(fill=tk.X, pady=(0, 3), padx=3)
            
            ttk.Label(frame, text=f"源: {item_path}", font=("Tahoma", 7), foreground="#555").pack(anchor=tk.W)
            ttl_text = f"目标: {target_path}"
            ttk.Label(frame, text=ttl_text, font=("Tahoma", 7), foreground="#555").pack(anchor=tk.W)
            
            btn_frame = ttk.Frame(frame)
            btn_frame.pack(anchor=tk.W, pady=(5, 0))
            
            var = tk.StringVar(value="replace")
            self.choice_vars[item_path] = var
            
            ttk.Radiobutton(btn_frame, text="替换", variable=var, value="replace").pack(side=tk.LEFT, padx=(0, 10))
            ttk.Radiobutton(btn_frame, text="跳过", variable=var, value="skip").pack(side=tk.LEFT)
            
            ttk.Separator(scroll_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=5)
        
        # 底部操作区：三个选项竖着排列，避免被压缩
        bottom = ttk.Frame(main)
        bottom.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Checkbutton(bottom, text="全部替换", variable=self.replace_all_var,
                       command=self._on_replace_all).pack(anchor=tk.W, pady=(0, 5))
        
        ttk.Button(bottom, text="取消打包", command=self._on_cancel).pack(fill=tk.X, pady=(0, 3))
        ttk.Button(bottom, text="确认", command=self._on_confirm).pack(fill=tk.X)
        
    def _on_replace_all(self):
        if self.replace_all_var.get():
            for var in self.choice_vars.values():
                var.set("replace")
    
    def _on_confirm(self):
        choices = {path: var.get() for path, var in self.choice_vars.items()}
        self.result = choices
        self.dialog.destroy()
    
    def _on_cancel(self):
        self.result = None
        self.dialog.destroy()


class MainWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Qt Windeployqt 打包工具")
        
        # 全局缩小字体
        self.root.option_add("*Font", ("Tahoma", 8))
        self.root.option_add("*TCombobox*Font", ("Tahoma", 8))
        self.root.option_add("*TButton*Font", ("Tahoma", 8))
        self.root.option_add("*TLabel*Font", ("Tahoma", 8))
        self.root.option_add("*Listbox*Font", ("Consolas", 8))
        
        self.root.geometry("1000x640")
        self.root.minsize(1000, 640)
        
        self.config_manager = ConfigManager()
        self.pack_thread = None
        self.is_packing = False
        self.has_admin = is_admin()
        self.extra_items = []  # [(path, type), ...]  type: "file" or "dir"
        
        # 打包历史状态
        self.hist_dir = _get_hist_dir()
        os.makedirs(self.hist_dir, exist_ok=True)
        self.current_hist_name = ""  # 当前已保存的名称
        self.last_dir = ""  # 上次选择 EXE 的目录
        
        # windeployqt 参数状态
        self.wp_plugin_vars = {}    # {group_name: {plugin_name: BooleanVar}}
        self.wp_switch_vars = {}    # {switch_key: BooleanVar}
        self.wp_plugin_scanned = {} # {group_name: {flag, plugins, label}} 缓存扫描结果
        
        self._init_ui()
        self._load_config()
        self._refresh_hist_list()
        
        if not self.has_admin:
            self._update_admin_status(False)
        
    def _init_ui(self):
        main_frame = ttk.Frame(self.root, padding=6)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 第1行：打包配置（横跨全宽）
        self._init_pack_hist_area(main_frame)
        
        # 主体 grid：
        #   row0: 左列(Qt配置+windeployqt参数,垂直) | 中列(EXE+输出目录) | 右列(操作按钮+日志, rowspan=2)
        #   row1: 附加文件(横跨左+中两列)          | (右列继续)
        content_row = ttk.Frame(main_frame)
        content_row.pack(fill=tk.BOTH, expand=True, pady=(0, 4))
        content_row.columnconfigure(0, weight=1)
        content_row.columnconfigure(1, weight=1)
        content_row.columnconfigure(2, weight=1)
        content_row.rowconfigure(0, weight=1)
        content_row.rowconfigure(1, weight=1)
        
        # 左列：Qt环境配置 + windeployqt参数（垂直放置）
        left_col = ttk.Frame(content_row)
        left_col.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 3))
        self._init_qt_config_area(left_col)
        self._init_wp_params_area(left_col)
        
        # 中列：待打包EXE + 输出目录（垂直）
        mid_col = ttk.Frame(content_row)
        mid_col.grid(row=0, column=1, sticky=tk.NSEW, padx=3)
        self._init_exe_select_area(mid_col)
        self._init_output_dir_area(mid_col)
        
        # 右列：操作按钮 + 执行日志（单独一列，rowspan=2 贯穿两行）
        right_col = ttk.Frame(content_row)
        right_col.grid(row=0, column=2, rowspan=2, sticky=tk.NSEW, padx=(3, 0))
        self._init_operation_area(right_col)
        self._init_log_area(right_col)
        
        # 附加文件/文件夹（横跨左+中两列，位于它们下方）
        extra_row = ttk.Frame(content_row)
        extra_row.grid(row=1, column=0, columnspan=2, sticky=tk.NSEW, padx=(0, 3), pady=(4, 0))
        self._init_extra_files_area(extra_row)
        
    def _init_pack_hist_area(self, parent):
        group = ttk.LabelFrame(parent, text="打包配置", padding=6)
        group.pack(fill=tk.X, pady=(0, 4))
        
        row = ttk.Frame(group)
        row.pack(fill=tk.X)
        
        ttk.Label(row, text="历史记录:", width=10).pack(side=tk.LEFT)
        
        self.hist_var = tk.StringVar()
        self.hist_combo = ttk.Combobox(row, textvariable=self.hist_var, width=25)
        self.hist_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))
        self.hist_combo.bind('<KeyRelease>', self._on_hist_key_release)
        
        self.hist_load_btn = ttk.Button(row, text="加载", command=self._on_hist_load)
        self.hist_load_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.hist_save_btn = ttk.Button(row, text="保存", command=self._on_hist_save)
        self.hist_save_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.hist_saveas_btn = ttk.Button(row, text="另存为", command=self._on_hist_saveas)
        self.hist_saveas_btn.pack(side=tk.LEFT, padx=(5, 0))
        
        self.hist_new_btn = ttk.Button(row, text="新建", command=self._on_hist_new)
        self.hist_new_btn.pack(side=tk.LEFT, padx=(5, 0))
    
    def _refresh_hist_list(self):
        try:
            os.makedirs(self.hist_dir, exist_ok=True)
            files = sorted(
                [f for f in os.listdir(self.hist_dir) if f.endswith('.json')],
                key=lambda x: os.path.getmtime(os.path.join(self.hist_dir, x)),
                reverse=True
            )
            names = [os.path.splitext(f)[0] for f in files]
            self.hist_combo['values'] = names
        except:
            pass
    
    def _on_hist_key_release(self, event):
        typed = self.hist_var.get().lower()
        all_items = self.hist_combo['values']
        if typed:
            filtered = [item for item in all_items if typed in item.lower()]
            self.hist_combo['values'] = filtered
        else:
            self._refresh_hist_list()
    
    def _build_hist_data(self):
        # 收集windeployqt插件勾选状态
        wp_plugins = {}
        for dir_name, group_vars in self.wp_plugin_vars.items():
            selected = [p for p, v in group_vars.items() if v.get()]
            if selected:
                wp_plugins[dir_name] = selected
        
        wp_switches = {}
        for key, var in self.wp_switch_vars.items():
            wp_switches[key] = var.get()
        
        return {
            "name": self.current_hist_name if self.current_hist_name else "",
            "qt_key": self.config_var.get(),
            "exe_path": self.exe_var.get().strip(),
            "output_dir": self.output_var.get().strip(),
            "extra_items": [{"path": p, "type": t} for p, t in self.extra_items],
            "wp_plugins": wp_plugins,
            "wp_switches": wp_switches,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    
    def _apply_hist_data(self, data):
        self.current_hist_name = data.get("name", "")
        qt_key = data.get("qt_key", "")
        if qt_key and qt_key in self.config_combo['values']:
            self.config_var.set(qt_key)
            self._on_config_changed()
        elif qt_key:
            self.add_log(f"Qt配置 '{qt_key}' 不存在，请重新选择", "warning")
        
        # 恢复windeployqt参数（需在Qt配置恢复、插件复选框创建后执行）
        self._apply_wp_state(data)
        
        self.exe_var.set(data.get("exe_path", ""))
        self.output_var.set(data.get("output_dir", ""))
        
        self.extra_items = []
        for item in data.get("extra_items", []):
            p = item.get("path", "")
            t = item.get("type", "file")
            if os.path.exists(p):
                self.extra_items.append((p, t))
        self._refresh_extra_list()
        
        self.hist_var.set(data.get("name", ""))
    
    def _apply_wp_state(self, data):
        """从历史数据恢复windeployqt参数状态（控件在弹窗中，需延迟到弹窗打开时应用）"""
        self.wp_state_pending = {
            "wp_plugins": data.get("wp_plugins", {}),
            "wp_switches": data.get("wp_switches", {}),
        }
        # 若设置弹窗已打开，立即应用
        if self.wp_opt_inner is not None:
            self._apply_pending_wp_state()
        self._update_wp_preview()
    
    def _apply_pending_wp_state(self):
        """将暂存的历史参数状态应用到已创建的复选框控件"""
        if not self.wp_state_pending:
            return
        # 应用插件状态（需先重建插件区以匹配当前扫描结果）
        self._rebuild_wp_plugin_area()
        for dir_name, selected in self.wp_state_pending["wp_plugins"].items():
            group_vars = self.wp_plugin_vars.get(dir_name, {})
            for plugin_name in selected:
                if plugin_name in group_vars:
                    group_vars[plugin_name].set(True)
        # 应用开关状态
        for key, val in self.wp_state_pending["wp_switches"].items():
            if key in self.wp_switch_vars:
                self.wp_switch_vars[key].set(val)
        self.wp_state_pending = None
        self._update_wp_preview()
    
    def _save_hist_to_file(self, name):
        data = self._build_hist_data()
        data["name"] = name
        filepath = os.path.join(self.hist_dir, f"{name}.json")
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.current_hist_name = name
            self.hist_var.set(name)
            self._refresh_hist_list()
            self.add_log(f"打包配置已保存: {name}", "success")
            return True
        except Exception as e:
            self.add_log(f"保存配置失败: {str(e)}", "error")
            return False
    
    def _on_hist_load(self):
        name = self.hist_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请选择要加载的打包配置")
            return
        
        filepath = os.path.join(self.hist_dir, f"{name}.json")
        if not os.path.exists(filepath):
            messagebox.showwarning("提示", f"配置 '{name}' 不存在")
            return
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self._apply_hist_data(data)
            self.add_log(f"已加载打包配置: {name}", "success")
        except Exception as e:
            messagebox.showwarning("提示", f"加载配置失败: {str(e)}")
    
    def _on_hist_save(self):
        if self.current_hist_name:
            self._save_hist_to_file(self.current_hist_name)
        else:
            self._on_hist_saveas()
    
    def _on_hist_saveas(self):
        name = _ask_string(self.root, "另存为", "请输入打包配置名称:")
        if name:
            name = name.strip()
            if not name:
                messagebox.showwarning("提示", "名称不能为空")
                return
            invalid_chars = '<>:"/\\|?*'
            if any(c in name for c in invalid_chars):
                messagebox.showwarning("提示", "名称不能包含特殊字符: \\ / : * ? \" < > |")
                return
            self._save_hist_to_file(name)
    
    def _on_hist_new(self):
        self.current_hist_name = ""
        self.hist_var.set("")
        self.hist_combo.selection_clear()
        self.exe_var.set("")
        self.output_var.set("")
        self.extra_items = []
        self._refresh_extra_list()
        self._wp_reset_all()
        self.add_log("已新建打包配置", "success")
    
    def _auto_save_hist(self):
        try:
            os.makedirs(self.hist_dir, exist_ok=True)
            
            if self.current_hist_name:
                self._save_hist_to_file(self.current_hist_name)
            else:
                exe_name = os.path.splitext(os.path.basename(self.exe_var.get().strip()))[0]
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                auto_name = f"{exe_name}_{timestamp}"
                self._save_hist_to_file(auto_name)
        except Exception as e:
            self.add_log(f"自动保存打包配置失败: {str(e)}", "warning")
    
    def _init_qt_config_area(self, parent):
        group = ttk.LabelFrame(parent, text="Qt 环境配置", padding=6)
        group.pack(fill=tk.X, pady=(0, 4))
        
        # 第一行：操作按钮（横排）
        btn_row = ttk.Frame(group)
        btn_row.pack(fill=tk.X, pady=(0, 5))
        
        self.add_btn = ttk.Button(btn_row, text="新增配置", command=self._on_add_config)
        self.add_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.edit_btn = ttk.Button(btn_row, text="编辑配置", command=self._on_edit_config)
        self.edit_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.delete_btn = ttk.Button(btn_row, text="删除配置", command=self._on_delete_config)
        self.delete_btn.pack(side=tk.LEFT)
        
        # 第二行：配置名称
        row1 = ttk.Frame(group)
        row1.pack(fill=tk.X)
        
        config_label = ttk.Label(row1, text="配置名称:", width=10)
        config_label.pack(side=tk.LEFT)
        
        self.config_var = tk.StringVar()
        self.config_combo = ttk.Combobox(row1, textvariable=self.config_var, width=25)
        self.config_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))
        
        # Bin路径仅作为内部状态（在配置对话框中管理）
        self.bin_var = tk.StringVar()
        
        self.config_var.trace_add("write", self._on_config_changed)
    
    # ==================== windeployqt 参数区域 ====================
    
    def _init_wp_params_area(self, parent):
        group = ttk.LabelFrame(parent, text="windeployqt 参数", padding=6)
        group.pack(fill=tk.X, pady=(0, 4))
        
        row = ttk.Frame(group)
        row.pack(fill=tk.X)
        
        # 设置按钮放在参数预览前面，避免被压缩
        self.wp_settings_btn = ttk.Button(row, text="参数设置...", command=self._open_wp_settings)
        self.wp_settings_btn.pack(side=tk.LEFT)
        
        ttk.Label(row, text="参数预览:", width=10).pack(side=tk.LEFT, padx=(5, 0))
        
        self.wp_preview_var = tk.StringVar(value="（请先选择Qt环境）")
        self.wp_preview_entry = ttk.Entry(row, textvariable=self.wp_preview_var,
                                           state="readonly")
        self.wp_preview_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))
        
        # 弹窗引用（单实例）
        self.wp_settings_win = None
        # 弹窗内控件引用
        self.wp_plugin_inner = None
        self.wp_opt_inner = None
        # 待应用的历史参数状态（弹窗未打开时暂存）
        self.wp_state_pending = None
    
    def _scan_qt_plugins(self, bin_path):
        """扫描Qt插件目录，返回各组可用插件"""
        plugins_base = os.path.join(os.path.dirname(os.path.normpath(bin_path)), "plugins")
        if not os.path.isdir(plugins_base):
            return {}
        
        scan_map = {
            "sqldrivers": {"label": "SQL 驱动", "flag": "--sql", "prefix": "qsql"},
        }
        
        result = {}
        for dir_name, info in scan_map.items():
            dir_path = os.path.join(plugins_base, dir_name)
            if os.path.isdir(dir_path):
                plugins = []
                for f in sorted(os.listdir(dir_path)):
                    if f.endswith('.dll') and f.startswith(info["prefix"]):
                        full_name = os.path.splitext(f)[0]       # 完整名: qsqlmysql
                        display_name = full_name[len(info["prefix"]):]  # 显示名: mysql
                        plugins.append({"display": display_name, "value": full_name})
                if plugins:
                    result[dir_name] = {
                        "label": info["label"],
                        "flag": info["flag"],
                        "plugins": plugins
                    }
        return result
    
    def _refresh_wp_params(self):
        """根据当前Qt环境刷新插件扫描缓存；若设置弹窗已打开则同步刷新插件复选框"""
        bin_path = self.bin_var.get().strip()
        
        if not validate_qt_bin_path(bin_path):
            self.wp_plugin_scanned = {}
            if self.wp_plugin_inner is not None:
                self._rebuild_wp_plugin_area("请先选择有效的Qt环境配置以扫描可用插件")
            self._update_wp_preview("（请先选择Qt环境）")
            return
        
        self.wp_plugin_scanned = self._scan_qt_plugins(bin_path)
        
        if self.wp_plugin_inner is not None:
            if not self.wp_plugin_scanned:
                self._rebuild_wp_plugin_area("未检测到可选插件")
            else:
                self._rebuild_wp_plugin_area()
        
        self._update_wp_preview()
    
    def _rebuild_wp_plugin_area(self, placeholder_text=None):
        """重建弹窗中的插件复选框区域"""
        if self.wp_plugin_inner is None:
            return
        for widget in self.wp_plugin_inner.winfo_children():
            widget.destroy()
        self.wp_plugin_vars.clear()
        
        if placeholder_text:
            ttk.Label(self.wp_plugin_inner, text=placeholder_text,
                      font=("Tahoma", 7), foreground="#999").pack(pady=10)
            return
        
        for dir_name, info in self.wp_plugin_scanned.items():
            gf = ttk.LabelFrame(self.wp_plugin_inner,
                text=f"{info['label']} ({dir_name})", padding=3)
            gf.pack(fill=tk.X, pady=(0, 4))
            
            group_vars = {}
            for plugin in info["plugins"]:
                val = plugin["value"]  # 完整名，用于参数传递
                disp = plugin["display"]  # 短名，用于界面显示
                var = tk.BooleanVar()
                group_vars[val] = var
                cb = ttk.Checkbutton(gf, text=disp, variable=var)
                cb.pack(side=tk.LEFT, padx=(0, 8), pady=2)
                var.trace_add("write", lambda *a, g=dir_name, p=val: self._on_wp_param_changed(f"{g}.{p}"))
            
            self.wp_plugin_vars[dir_name] = group_vars
    
    def _open_wp_settings(self):
        """打开windeployqt参数设置弹窗（单实例，关闭=隐藏）"""
        if self.wp_settings_win is not None and self.wp_settings_win.winfo_exists():
            self.wp_settings_win.deiconify()
            self.wp_settings_win.lift()
            return
        
        win = tk.Toplevel(self.root)
        win.title("windeployqt 参数设置")
        win.geometry("560x420")
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", win.withdraw)
        _fix_dialog_border(win)
        self.wp_settings_win = win
        
        main = ttk.Frame(win, padding=10)
        main.pack(fill=tk.BOTH, expand=True)
        
        # 参数预览（复用主界面 var，两边实时同步）
        preview_frame = ttk.LabelFrame(main, text="参数预览", padding=5)
        preview_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Entry(preview_frame, textvariable=self.wp_preview_var,
                  state="readonly").pack(fill=tk.X)
        
        # 选项（复选框横排，自动换行）
        opt_frame = ttk.LabelFrame(main, text="选项", padding=5)
        opt_frame.pack(fill=tk.X, pady=(0, 8))
        self.wp_opt_inner = opt_frame
        
        switches = [
            ("no_translations", "--no-translations"),
            ("release", "--release"),
            ("no_opengl_sw", "--no-opengl-sw"),
            ("no_system_d3d", "--no-system-d3d-compiler"),
            ("no_compiler_runtime", "--no-compiler-runtime"),
            ("pdb", "--pdb"),
        ]
        for key, flag in switches:
            var = tk.BooleanVar()
            self.wp_switch_vars[key] = var
            cb = ttk.Checkbutton(opt_frame, text=flag, variable=var)
            cb.pack(side=tk.LEFT, padx=(0, 10), pady=2)
            var.trace_add("write", lambda *a, k=key: self._on_wp_param_changed(k))
        
        # 插件选择
        plugin_frame = ttk.LabelFrame(main, text="插件选择", padding=5)
        plugin_frame.pack(fill=tk.BOTH, expand=True)
        self.wp_plugin_inner = ttk.Frame(plugin_frame)
        self.wp_plugin_inner.pack(fill=tk.BOTH, expand=True)
        
        # 重建插件区（根据当前Qt环境）
        if not self.wp_plugin_scanned:
            self._rebuild_wp_plugin_area("请先选择有效的Qt环境配置以扫描可用插件")
        else:
            self._rebuild_wp_plugin_area()
        
        # 应用暂存的历史参数状态（若有）
        if self.wp_state_pending:
            self._apply_pending_wp_state()
        else:
            self._update_wp_preview()
        
        # 底部按钮
        btn_row = ttk.Frame(main)
        btn_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btn_row, text="重置", command=self._wp_reset_all).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_row, text="确定", command=win.withdraw).pack(side=tk.RIGHT)
    
    def _on_wp_param_changed(self, key=None):
        self._update_wp_preview()
    
    def _update_wp_preview(self, fallback=None):
        if fallback:
            self.wp_preview_var.set(fallback)
            return
        parts = []
        # 显示已选的插件
        plugin_texts = []
        for dir_name, group_vars in self.wp_plugin_vars.items():
            selected = [p for p, v in group_vars.items() if v.get()]
            if selected:
                plugin_texts.append(f"{dir_name}: {','.join(selected)}")
        if plugin_texts:
            parts.append("插件: " + "; ".join(plugin_texts))
        
        switch_flags = self._collect_wp_switches()
        if switch_flags:
            parts.append("选项: " + " ".join(switch_flags))
        
        preview = "  |  ".join(parts) if parts else "（无额外参数，将使用Qt默认部署）"
        self.wp_preview_var.set(preview)
    
    def _collect_wp_switches(self):
        """只收集开关类参数（不包含插件）"""
        args = []
        switch_map = {
            "no_translations": "--no-translations",
            "release": "--release",
            "no_opengl_sw": "--no-opengl-sw",
            "no_system_d3d": "--no-system-d3d-compiler",
            "no_compiler_runtime": "--no-compiler-runtime",
            "pdb": "--pdb",
        }
        for key, flag in switch_map.items():
            if self.wp_switch_vars.get(key, tk.BooleanVar()).get():
                args.append(flag)
        return args
    
    def _collect_wp_params(self):
        """收集所有用户勾选的windeployqt参数（含插件，不再使用--sql等flag，插件改为直接拷贝）"""
        # 后期改为直接拷贝方式，此处只返回开关参数
        return self._collect_wp_switches()
    
    def _deploy_extra_plugins(self, bin_path, output_dir):
        """将用户勾选的插件DLL直接拷贝到输出目录（绕过windeployqt的--sql限制）"""
        plugins_base = os.path.join(os.path.dirname(os.path.normpath(bin_path)), "plugins")
        deployed = 0
        errors = []
        
        for dir_name, group_vars in self.wp_plugin_vars.items():
            selected = [(p, v) for p, v in group_vars.items() if v.get()]
            if not selected:
                continue
            
            # 目标: output_dir/plugins/{dir_name}/
            target_dir = os.path.join(output_dir, "plugins", dir_name)
            
            # 源: plugins_base/{dir_name}/
            src_dir = os.path.join(plugins_base, dir_name)
            
            for plugin_value, var in selected:
                dll_name = f"{plugin_value}.dll"
                src_path = os.path.join(src_dir, dll_name)
                if not os.path.isfile(src_path):
                    errors.append(f"{dll_name} 未找到（源路径: {src_path}）")
                    continue
                
                try:
                    os.makedirs(target_dir, exist_ok=True)
                    shutil.copy2(src_path, os.path.join(target_dir, dll_name))
                    deployed += 1
                    self.root.after(0, self.add_log, f"已部署插件: {dir_name}/{dll_name}", "success")
                except Exception as e:
                    errors.append(f"{dll_name}: {str(e)}")
        
        return deployed, errors
    
    def _wp_reset_all(self):
        """重置所有windeployqt参数为未选中"""
        for group_vars in self.wp_plugin_vars.values():
            for var in group_vars.values():
                var.set(False)
        for var in self.wp_switch_vars.values():
            var.set(False)
        self.wp_state_pending = None
        self._update_wp_preview()
    
    def _init_exe_select_area(self, parent):
        group = ttk.LabelFrame(parent, text="待打包 EXE", padding=6)
        group.pack(fill=tk.X, pady=(0, 4))
        
        # 路径 label
        exe_label = ttk.Label(group, text="路径:", width=10)
        exe_label.pack(anchor=tk.W)
        
        # entry
        self.exe_var = tk.StringVar()
        self.exe_entry = ttk.Entry(group, textvariable=self.exe_var)
        self.exe_entry.pack(fill=tk.X, pady=(2, 3))
        
        # 选择按钮（独立一行）
        self.exe_select_btn = ttk.Button(group, text="选择 EXE", command=self._select_exe)
        self.exe_select_btn.pack(anchor=tk.W)
        
        self.exe_status = ttk.Label(group, text="", font=("Tahoma", 8))
        self.exe_status.pack(anchor=tk.W, pady=(2, 0))
        
        self.exe_var.trace_add("write", self._on_exe_path_changed)
    
    def _init_output_dir_area(self, parent):
        group = ttk.LabelFrame(parent, text="输出目录", padding=6)
        group.pack(fill=tk.X, pady=(0, 4))
        
        # 路径 label
        output_label = ttk.Label(group, text="路径:", width=10)
        output_label.pack(anchor=tk.W)
        
        # entry
        self.output_var = tk.StringVar()
        self.output_entry = ttk.Entry(group, textvariable=self.output_var)
        self.output_entry.pack(fill=tk.X, pady=(2, 3))
        
        # 选择按钮（独立一行）
        self.output_select_btn = ttk.Button(group, text="选择目录", command=self._select_output_dir)
        self.output_select_btn.pack(anchor=tk.W)
        
        self.output_status = ttk.Label(group, text="", font=("Tahoma", 8))
        self.output_status.pack(anchor=tk.W, pady=(2, 0))
        
        self.output_var.trace_add("write", self._on_output_path_changed)

    def _init_extra_files_area(self, parent):
        group = ttk.LabelFrame(parent, text="附加文件/文件夹（可选）", padding=6)
        group.pack(fill=tk.BOTH, expand=True, pady=(0, 4))
        
        btn_row = ttk.Frame(group)
        btn_row.pack(fill=tk.X, pady=(0, 3))
        
        self.extra_add_file_btn = ttk.Button(btn_row, text="添加文件", command=self._on_add_files)
        self.extra_add_file_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.extra_add_dir_btn = ttk.Button(btn_row, text="添加文件夹", command=self._on_add_dir)
        self.extra_add_dir_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.remove_btn = ttk.Button(btn_row, text="移除所选", command=self._on_remove_selected)
        self.remove_btn.pack(side=tk.LEFT)
        self.remove_btn.config(state=tk.DISABLED)
        
        self.extra_count_label = ttk.Label(btn_row, text="共 %d 项" % len(self.extra_items), font=("Tahoma", 7))
        self.extra_count_label.pack(side=tk.RIGHT)
        
        list_frame = ttk.Frame(group)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        # Treeview：高度不固定，跟随容器扩展（仅保留纵向滚动条）
        self.extra_tree = ttk.Treeview(list_frame, show="tree")
        self.extra_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        v_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.extra_tree.yview)
        v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.extra_tree.configure(yscrollcommand=v_scrollbar.set)
        
        self.extra_tree.bind('<<TreeviewSelect>>', self._on_extra_select)

    def _on_add_files(self):
        initial = self.last_dir or os.path.expanduser("~/Desktop")
        files = filedialog.askopenfilenames(title="选择附加文件", 
                                           filetypes=[("所有文件", "*.*")],
                                           initialdir=initial)
        for f in files:
            item_path = f.replace("/", "\\")
            if item_path not in [it[0] for it in self.extra_items]:
                self.extra_items.append((item_path, "file"))
        self._refresh_extra_list()

    def _on_add_dir(self):
        initial = self.last_dir or os.path.expanduser("~/Desktop")
        dir_path = filedialog.askdirectory(title="选择附加文件夹", initialdir=initial)
        if dir_path:
            dir_path = dir_path.replace("/", "\\")
            if dir_path not in [it[0] for it in self.extra_items]:
                self.extra_items.append((dir_path, "dir"))
        self._refresh_extra_list()

    def _on_remove_selected(self):
        sel = self.extra_tree.selection()
        if sel:
            indices = [self.extra_tree.index(i) for i in sel]
            for i in sorted(indices, reverse=True):
                self.extra_items.pop(i)
            self._refresh_extra_list()

    def _on_extra_select(self, event):
        sel = self.extra_tree.selection()
        self.remove_btn.config(state=tk.NORMAL if sel else tk.DISABLED)

    def _refresh_extra_list(self):
        for item in self.extra_tree.get_children():
            self.extra_tree.delete(item)
        for path, typ in self.extra_items:
            icon = "📄" if typ == "file" else "📁"
            self.extra_tree.insert("", tk.END, text=f"{icon} {path}")
        self.extra_count_label.config(text=f"共 {len(self.extra_items)} 项")
        self.remove_btn.config(state=tk.DISABLED)
    
    def _init_operation_area(self, parent):
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=(4, 4))
        
        self.pack_btn = ttk.Button(row, text="开始打包", command=self._on_start_pack)
        self.pack_btn.pack(side=tk.RIGHT)
        
        self.admin_btn = ttk.Button(row, text="以管理员身份重启", command=self._on_restart_as_admin)
        self.admin_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        self.clear_log_btn = ttk.Button(row, text="清空日志", command=self._on_clear_log)
        self.clear_log_btn.pack(side=tk.RIGHT, padx=(10, 0))
        
        self.admin_status_label = ttk.Label(row, text="", font=("Tahoma", 8))
        self.admin_status_label.pack(side=tk.LEFT)
    
    def _init_log_area(self, parent):
        group = ttk.LabelFrame(parent, text="执行日志", padding=4)
        # 占满右列宽度，与上方按钮行对齐
        group.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(group, orient=tk.VERTICAL)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 宽度适中（避免挤压其他列），fill+BOTH 让其在列宽内填满
        self.log_text = tk.Text(group, font=("Consolas", 9), width=40,
                                yscrollcommand=scrollbar.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        self.log_text.tag_configure("normal", foreground="#333333")
        self.log_text.tag_configure("warning", foreground="#f39c12")
        self.log_text.tag_configure("error", foreground="#e74c3c")
        self.log_text.tag_configure("success", foreground="#27ae60")
        
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, "程序启动完成，准备就绪。\n", "normal")
        self.log_text.config(state=tk.DISABLED)
    
    def _load_config(self):
        configs = self.config_manager.get_all_configs()
        active_key = self.config_manager.get_active_key()
        
        if self.config_manager.is_corrupted:
            messagebox.showwarning("配置损坏", "配置文件已损坏，已重置为默认配置")
        
        self.config_combo['values'] = [cfg.get("key") for cfg in configs]
        
        if active_key and active_key in self.config_combo['values']:
            self.config_var.set(active_key)
            self._on_config_changed()
        else:
            self.bin_var.set("")
    
    def _on_config_changed(self, *args):
        key = self.config_var.get()
        if not key:
            return
        cfg = self.config_manager.get_config_by_key(key)
        if cfg:
            self.bin_var.set(cfg.get("binpath", ""))
            self.config_manager.set_active_key(key)
            self._refresh_wp_params()
    
    def _on_add_config(self):
        dialog = ConfigDialog(self.root, is_edit=False)
        self.root.wait_window(dialog.dialog)
        if dialog.result:
            if self.config_manager.add_config(dialog.result["key"], dialog.result["binpath"]):
                self._load_config()
                self.add_log(f"已添加配置: {dialog.result['key']}", "success")
            else:
                messagebox.showwarning("错误", "添加配置失败")
    
    def _on_edit_config(self):
        key = self.config_var.get()
        if not key:
            messagebox.showwarning("提示", "请先选择要编辑的配置")
            return
        cfg = self.config_manager.get_config_by_key(key)
        if cfg:
            dialog = ConfigDialog(self.root, is_edit=True, edit_key=key, edit_path=cfg.get("binpath", ""))
            self.root.wait_window(dialog.dialog)
            if dialog.result:
                if self.config_manager.update_config(key, dialog.result["key"], dialog.result["binpath"]):
                    self._load_config()
                    self.add_log(f"已更新配置: {dialog.result['key']}", "success")
                else:
                    messagebox.showwarning("错误", "更新配置失败")
    
    def _on_delete_config(self):
        key = self.config_var.get()
        if not key:
            messagebox.showwarning("提示", "请先选择要删除的配置")
            return
        
        reply = messagebox.askyesno("确认删除", f"确定要删除配置 '{key}' 吗？")
        if reply:
            if self.config_manager.delete_config(key):
                self._load_config()
                self.add_log(f"已删除配置: {key}", "warning")
            else:
                messagebox.showwarning("错误", "删除配置失败")
    
    def _select_exe(self):
        initial = self.last_dir or os.path.expanduser("~/Desktop")
        exe_path = filedialog.askopenfilename(
            title="选择待打包的EXE文件",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")],
            initialdir=initial
        )
        if exe_path:
            self.exe_var.set(exe_path)
    
    def _select_output_dir(self):
        initial = self.last_dir or os.path.expanduser("~/Desktop")
        dir_path = filedialog.askdirectory(title="选择输出目录", initialdir=initial)
        if dir_path:
            self.output_var.set(dir_path)
            self._check_exe_conflict()
    
    def _on_exe_path_changed(self, *args):
        text = self.exe_var.get()
        if validate_exe_path(text):
            self.exe_status.config(text="✓ 文件有效", foreground="#27ae60")
            self.exe_entry.state(['!invalid'])
            self.last_dir = os.path.dirname(text)
        elif text:
            self.exe_status.config(text="✗ 文件不存在或不是EXE", foreground="#e74c3c")
            self.exe_entry.state(['invalid'])
        else:
            self.exe_status.config(text="")
            self.exe_entry.state(['!invalid'])
    
    def _on_output_path_changed(self, *args):
        text = self.output_var.get()
        if validate_dir_path(text):
            self.output_status.config(text="✓ 目录有效", foreground="#27ae60")
            self.output_entry.state(['!invalid'])
        elif text:
            self.output_status.config(text="✗ 目录不存在", foreground="#e74c3c")
            self.output_entry.state(['invalid'])
        else:
            self.output_status.config(text="")
            self.output_entry.state(['!invalid'])
    
    def _check_exe_conflict(self):
        exe_path = self.exe_var.get().strip()
        output_dir = self.output_var.get().strip()
        
        if not exe_path or not output_dir:
            return
        
        exe_name = os.path.basename(exe_path)
        target_path = os.path.join(output_dir, exe_name)
        
        if os.path.exists(target_path):
            self._handle_conflict(exe_name, target_path)
    
    def _handle_conflict(self, exe_name, target_path):
        msg = f"目标目录已存在同名文件: {exe_name}\n\n请选择操作:"
        
        dialog = tk.Toplevel(self.root)
        dialog.title("文件冲突")
        dialog.geometry("350x200")
        dialog.resizable(False, False)
        dialog.grab_set()
        _fix_dialog_border(dialog)
        
        label = ttk.Label(dialog, text=msg, wraplength=300)
        label.pack(pady=20)
        
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        result = [None]
        
        def on_overwrite():
            result[0] = "overwrite"
            dialog.destroy()
        
        def on_cancel():
            result[0] = "cancel"
            dialog.destroy()
        
        def on_rename():
            result[0] = "rename"
            dialog.destroy()
        
        overwrite_btn = ttk.Button(button_frame, text="覆盖", command=on_overwrite)
        overwrite_btn.pack(side=tk.LEFT, padx=5)
        
        cancel_btn = ttk.Button(button_frame, text="取消打包", command=on_cancel)
        cancel_btn.pack(side=tk.LEFT, padx=5)
        
        rename_btn = ttk.Button(button_frame, text="重命名输出", command=on_rename)
        rename_btn.pack(side=tk.LEFT, padx=5)
        
        self.root.wait_window(dialog)
        
        if result[0] == "overwrite":
            os.remove(target_path)
            self.add_log(f"已删除旧文件: {target_path}", "warning")
        elif result[0] == "rename":
            new_name = _ask_string(self.root, "重命名", "请输入新文件名（不含扩展名）:",
                                   initialvalue=os.path.splitext(exe_name)[0])
            if new_name:
                new_name = new_name.strip()
                invalid_chars = '<>:"/\\|?*'
                new_name = ''.join(c for c in new_name if c not in invalid_chars)
                if not new_name:
                    messagebox.showwarning("提示", "文件名不能为空")
                    self._handle_conflict(exe_name, target_path)
                else:
                    new_path = os.path.join(os.path.dirname(target_path), new_name + ".exe")
                    shutil.copy(self.exe_var.get().strip(), new_path)
                    self.exe_var.set(new_path)
                    self.add_log(f"已复制并重命名为: {new_path}", "success")
    
    def add_log(self, text, level="normal"):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, text + "\n", level)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def _on_clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def _update_admin_status(self, has_admin):
        if has_admin:
            self.admin_status_label.config(text="✓ 已获取管理员权限", foreground="#27ae60")
            self.has_admin = True
        else:
            self.admin_status_label.config(text="⚠ 无管理员权限，部分操作可能失败", foreground="#e74c3c")
            self.has_admin = False
    
    def _on_restart_as_admin(self):
        reply = messagebox.askyesno("确认重启", "将以管理员身份重新启动程序，当前窗口将关闭。\n\n确定继续？")
        if reply:
            run_as_admin(max_retries=3)
            self.root.destroy()
    
    def _on_start_pack(self):
        if self.is_packing:
            messagebox.showwarning("提示", "正在打包中，请等待完成")
            return
        
        qt_key = self.config_var.get()
        bin_path = self.bin_var.get().strip()
        exe_path = self.exe_var.get().strip()
        output_dir = self.output_var.get().strip()
        
        if not qt_key:
            messagebox.showwarning("提示", "请选择Qt配置")
            return
        
        if not validate_qt_bin_path(bin_path):
            messagebox.showwarning("提示", "Qt Bin路径无效")
            return
        
        if not validate_exe_path(exe_path):
            messagebox.showwarning("提示", "待打包EXE文件无效")
            return
        
        if not output_dir:
            messagebox.showwarning("提示", "请选择输出目录")
            return
        
        if not os.path.exists(output_dir):
            try:
                os.makedirs(output_dir)
                self.add_log(f"已创建输出目录: {output_dir}", "normal")
            except Exception as e:
                messagebox.showwarning("提示", f"无法创建输出目录: {str(e)}")
                return
        
        # --- 检测冲突 ---
        conflicts = []
        
        exe_name = os.path.basename(exe_path)
        target_exe = os.path.join(output_dir, exe_name)
        if os.path.exists(target_exe):
            conflicts.append((exe_path, "file", target_exe))
        
        for item_path, item_type in self.extra_items:
            item_name = os.path.basename(item_path)
            target_item = os.path.join(output_dir, item_name)
            if os.path.exists(target_item):
                conflicts.append((item_path, item_type, target_item))
        
        if conflicts:
            dialog = BatchConflictDialog(self.root, conflicts)
            self.root.wait_window(dialog.dialog)
            conflict_choices = dialog.result
            if conflict_choices is None:
                self.add_log("用户取消了打包", "warning")
                return
        else:
            conflict_choices = {path: "replace" for path, _, _ in conflicts}
        
        # --- 执行打包 ---
        self._lock_ui(True)
        self.is_packing = True
        self.add_log("开始打包...", "normal")
        
        windeployqt_path = os.path.join(bin_path, "windeployqt.exe")
        self.pack_thread = threading.Thread(
            target=self._run_pack,
            args=(windeployqt_path, exe_path, output_dir, self.extra_items[:], conflict_choices),
            daemon=True
        )
        self.pack_thread.start()
    
    def _run_pack(self, windeployqt_path, exe_path, output_dir, extra_items, conflict_choices):
        try:
            exe_name = os.path.basename(exe_path)
            target_exe_path = os.path.join(output_dir, exe_name)
            
            exe_choice = conflict_choices.get(exe_path, "replace")
            if exe_choice == "replace":
                self.root.after(0, self.add_log, f"复制 EXE 文件: {exe_name}", "normal")
                shutil.copy2(exe_path, target_exe_path)
                self.root.after(0, self.add_log, f"EXE 复制完成", "success")
            else:
                self.root.after(0, self.add_log, f"跳过 EXE 文件: {exe_name}", "normal")
            
            # --- 复制附加文件/文件夹 ---
            for item_path, item_type in extra_items:
                item_name = os.path.basename(item_path)
                target_item = os.path.join(output_dir, item_name)
                choice = conflict_choices.get(item_path, "replace")
                
                if choice != "replace":
                    self.root.after(0, self.add_log, f"跳过: {item_name}", "normal")
                    continue
                
                if item_type == "file":
                    self.root.after(0, self.add_log, f"复制文件: {item_name}", "normal")
                    shutil.copy2(item_path, target_item)
                    self.root.after(0, self.add_log, f"文件复制完成: {item_name}", "success")
                elif item_type == "dir":
                    self.root.after(0, self.add_log, f"复制文件夹: {item_name}", "normal")
                    if os.path.exists(target_item):
                        shutil.rmtree(target_item)
                    shutil.copytree(item_path, target_item)
                    self.root.after(0, self.add_log, f"文件夹复制完成: {item_name}", "success")
            
            extra_args = self._collect_wp_params()
            cmd = [windeployqt_path, "--dir", output_dir] + extra_args + [target_exe_path]
            self.root.after(0, self.add_log, f"执行命令: {' '.join(cmd)}", "normal")
            
            process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding='utf-8', errors='replace',
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            for line in process.stdout:
                line = line.strip()
                if line:
                    if "warning" in line.lower():
                        self.root.after(0, self.add_log, line, "warning")
                    else:
                        self.root.after(0, self.add_log, line, "normal")
            
            for line in process.stderr:
                line = line.strip()
                if line:
                    self.root.after(0, self.add_log, line, "error")
            
            process.wait()
            if process.returncode == 0:
                self.root.after(0, self.add_log, "windeployqt 部署完成", "success")
                # 部署用户勾选的额外插件（直接拷贝DLL，绕过windeployqt的参数限制）
                bin_path = self.bin_var.get().strip()
                deployed, deploy_errors = self._deploy_extra_plugins(bin_path, output_dir)
                if deploy_errors:
                    for err in deploy_errors:
                        self.root.after(0, self.add_log, f"插件部署错误: {err}", "error")
                if deployed > 0:
                    self.root.after(0, self.add_log, f"额外插件部署完成，共 {deployed} 个", "success")
                self.root.after(0, self.add_log, "打包完成！", "success")
                self.root.after(0, self._auto_save_hist)
                self.root.after(0, self._on_pack_finished)
            else:
                self.root.after(0, self.add_log, f"打包失败，返回码: {process.returncode}", "error")
                if not is_admin():
                    self.root.after(0, self.add_log, "提示：如果是权限不足问题，请点击'以管理员身份重启'按钮", "warning")
                self.root.after(0, self._on_pack_finished)
        
        except Exception as e:
            self.root.after(0, self.add_log, f"执行错误: {str(e)}", "error")
            if "Permission denied" in str(e) and not is_admin():
                self.root.after(0, self.add_log, "提示：权限不足，请点击'以管理员身份重启'按钮", "warning")
            self.root.after(0, self._on_pack_finished)
    
    def _on_pack_finished(self):
        self.is_packing = False
        self._lock_ui(False)
    
    def _lock_ui(self, locked):
        state = tk.DISABLED if locked else tk.NORMAL
        
        self.hist_combo.config(state=state)
        self.hist_load_btn.config(state=state)
        self.hist_save_btn.config(state=state)
        self.hist_saveas_btn.config(state=state)
        self.hist_new_btn.config(state=state)
        self.config_combo.config(state=state)
        self.add_btn.config(state=state)
        self.edit_btn.config(state=state)
        self.delete_btn.config(state=state)
        self.wp_preview_entry.config(state=state)
        self.exe_entry.config(state=state)
        self.exe_select_btn.config(state=state)
        self.output_entry.config(state=state)
        self.output_select_btn.config(state=state)
        self.pack_btn.config(state=state)
        self.clear_log_btn.config(state=state)
        self.extra_add_file_btn.config(state=state)
        self.extra_add_dir_btn.config(state=state)
        self.remove_btn.config(state=state)
        
        # 禁用/启用windeployqt参数区域的复选框（弹窗未打开时跳过）
        if self.wp_plugin_inner is not None:
            for widget in self.wp_plugin_inner.winfo_children():
                self._set_children_state(widget, state)
        if self.wp_opt_inner is not None:
            for widget in self.wp_opt_inner.winfo_children():
                self._set_children_state(widget, state)
    
    def _set_children_state(self, parent, state):
        """递归设置控件状态"""
        try:
            if isinstance(parent, (ttk.Checkbutton, ttk.Button, ttk.Entry, ttk.Combobox)):
                parent.config(state=state)
        except:
            pass
        for child in parent.winfo_children():
            self._set_children_state(child, state)
    
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()
    
    def _on_close(self):
        if self.is_packing:
            reply = messagebox.askyesno("确认关闭", "打包正在进行中，确定要关闭程序吗？")
            if not reply:
                return
        self.root.destroy()


if __name__ == "__main__":
    run_as_admin(max_retries=3)
    app = MainWindow()
    app.run()