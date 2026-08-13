import os
import sys
import subprocess
import shutil
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QComboBox, QPushButton, QTextEdit,
    QMessageBox, QFileDialog, QInputDialog
)
from PySide6.QtCore import Qt, QThread, Signal

from util import (
    ConfigManager, validate_qt_bin_path, validate_exe_path, validate_dir_path
)
from config_dialog import ConfigDialog


class PackThread(QThread):
    log_signal = Signal(str, str)
    finished_signal = Signal(bool)

    def __init__(self, windeployqt_path, exe_path, output_dir, parent=None):
        super().__init__(parent)
        self.windeployqt_path = windeployqt_path
        self.exe_path = exe_path
        self.output_dir = output_dir

    def run(self):
        try:
            cmd = [self.windeployqt_path, "--dir", self.output_dir, self.exe_path]
            process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding='utf-8', errors='replace'
            )

            for line in process.stdout:
                line = line.strip()
                if line:
                    if "warning" in line.lower():
                        self.log_signal.emit(line, "warning")
                    else:
                        self.log_signal.emit(line, "normal")

            for line in process.stderr:
                line = line.strip()
                if line:
                    self.log_signal.emit(line, "error")

            process.wait()
            if process.returncode == 0:
                self.log_signal.emit("打包完成！", "success")
                self.finished_signal.emit(True)
            else:
                self.log_signal.emit(f"打包失败，返回码: {process.returncode}", "error")
                self.finished_signal.emit(False)

        except Exception as e:
            self.log_signal.emit(f"执行错误: {str(e)}", "error")
            self.finished_signal.emit(False)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.pack_thread = None
        self._init_ui()
        self._load_config()

    def _init_ui(self):
        self.setWindowTitle("Qt Windeployqt 打包工具")
        self.setMinimumSize(750, 750)

        central_widget = QWidget()
        central_widget.setStyleSheet("""
            QWidget {
                color: #333333;
                background-color: #ffffff;
            }
            QLabel {
                color: #333333;
            }
            QPushButton {
                color: #333333;
                background-color: #f0f0f0;
                border: 1px solid #cccccc;
                padding: 4px 12px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
            QLineEdit {
                color: #333333;
                background-color: #ffffff;
                border: 1px solid #cccccc;
                padding: 4px;
            }
            QComboBox {
                color: #333333;
                background-color: #ffffff;
                border: 1px solid #cccccc;
                padding: 4px;
            }
            QTextEdit {
                color: #333333;
                background-color: #ffffff;
                border: 1px solid #cccccc;
            }
        """)
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)

        self._init_qt_config_area(layout)
        self._init_exe_select_area(layout)
        self._init_output_dir_area(layout)
        self._init_operation_area(layout)
        self._init_log_area(layout)

    def _init_qt_config_area(self, parent_layout):
        group = QWidget()
        group.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #ddd; border-radius: 5px; padding: 10px;")
        layout = QVBoxLayout(group)
        layout.setSpacing(10)

        title = QLabel("Qt 环境配置")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)

        row1 = QHBoxLayout()
        self.config_combo = QComboBox()
        self.config_combo.setMinimumWidth(200)
        self.config_combo.currentTextChanged.connect(self._on_config_changed)
        self.add_btn = QPushButton("新增配置")
        self.add_btn.clicked.connect(self._on_add_config)
        self.edit_btn = QPushButton("编辑配置")
        self.edit_btn.clicked.connect(self._on_edit_config)
        self.delete_btn = QPushButton("删除配置")
        self.delete_btn.clicked.connect(self._on_delete_config)
        row1.addWidget(self.config_combo)
        row1.addWidget(self.add_btn)
        row1.addWidget(self.edit_btn)
        row1.addWidget(self.delete_btn)
        row1.addStretch()
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        bin_label = QLabel("Bin路径:")
        bin_label.setMinimumWidth(60)
        self.bin_edit = QLineEdit()
        self.bin_edit.textChanged.connect(self._on_bin_path_changed)
        self.bin_edit.editingFinished.connect(self._on_bin_path_blur)
        self.bin_select_btn = QPushButton("选择文件夹")
        self.bin_select_btn.clicked.connect(self._select_bin_dir)
        row2.addWidget(bin_label)
        row2.addWidget(self.bin_edit)
        row2.addWidget(self.bin_select_btn)
        layout.addLayout(row2)

        self.bin_status = QLabel("")
        self.bin_status.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.bin_status)

        parent_layout.addWidget(group)

    def _init_exe_select_area(self, parent_layout):
        group = QWidget()
        group.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #ddd; border-radius: 5px; padding: 10px;")
        layout = QVBoxLayout(group)
        layout.setSpacing(8)

        title = QLabel("待打包 EXE")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)

        row = QHBoxLayout()
        exe_label = QLabel("路径:")
        exe_label.setMinimumWidth(60)
        self.exe_edit = QLineEdit()
        self.exe_edit.textChanged.connect(self._on_exe_path_changed)
        self.exe_edit.editingFinished.connect(self._on_exe_path_blur)
        self.exe_select_btn = QPushButton("选择 EXE")
        self.exe_select_btn.clicked.connect(self._select_exe)
        row.addWidget(exe_label)
        row.addWidget(self.exe_edit)
        row.addWidget(self.exe_select_btn)
        layout.addLayout(row)

        self.exe_status = QLabel("")
        self.exe_status.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.exe_status)

        parent_layout.addWidget(group)

    def _init_output_dir_area(self, parent_layout):
        group = QWidget()
        group.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #ddd; border-radius: 5px; padding: 10px;")
        layout = QVBoxLayout(group)
        layout.setSpacing(8)

        title = QLabel("输出目录")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)

        row = QHBoxLayout()
        output_label = QLabel("路径:")
        output_label.setMinimumWidth(60)
        self.output_edit = QLineEdit()
        self.output_edit.textChanged.connect(self._on_output_path_changed)
        self.output_edit.editingFinished.connect(self._on_output_path_blur)
        self.output_select_btn = QPushButton("选择目录")
        self.output_select_btn.clicked.connect(self._select_output_dir)
        row.addWidget(output_label)
        row.addWidget(self.output_edit)
        row.addWidget(self.output_select_btn)
        layout.addLayout(row)

        self.output_status = QLabel("")
        self.output_status.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.output_status)

        parent_layout.addWidget(group)

    def _init_operation_area(self, parent_layout):
        layout = QHBoxLayout()
        layout.addStretch()
        self.pack_btn = QPushButton("开始打包")
        self.pack_btn.setFixedWidth(120)
        self.pack_btn.clicked.connect(self._on_start_pack)
        self.clear_log_btn = QPushButton("清空日志")
        self.clear_log_btn.setFixedWidth(100)
        self.clear_log_btn.clicked.connect(self._on_clear_log)
        layout.addWidget(self.pack_btn)
        layout.addWidget(self.clear_log_btn)
        parent_layout.addLayout(layout)

    def _init_log_area(self, parent_layout):
        group = QWidget()
        group.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #ddd; border-radius: 5px; padding: 10px;")
        group.setMaximumHeight(250)
        layout = QVBoxLayout(group)
        layout.setSpacing(8)

        title = QLabel("执行日志")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("font-family: Consolas; font-size: 11px;")
        layout.addWidget(self.log_text)

        parent_layout.addWidget(group)

    def _load_config(self):
        configs = self.config_manager.get_all_configs()
        active_key = self.config_manager.get_active_key()

        if self.config_manager.is_corrupted:
            QMessageBox.warning(self, "配置损坏", "配置文件已损坏，已重置为默认配置")

        self.config_combo.clear()
        for cfg in configs:
            self.config_combo.addItem(cfg.get("key"))

        if active_key and self.config_combo.findText(active_key) >= 0:
            self.config_combo.setCurrentText(active_key)
            self._on_config_changed(active_key)
        else:
            self.bin_edit.clear()
            self.bin_status.setText("请选择或添加Qt配置")
            self.bin_status.setStyleSheet("color: #e74c3c; font-size: 12px;")

    def _on_config_changed(self, key):
        if not key:
            return
        cfg = self.config_manager.get_config_by_key(key)
        if cfg:
            self.bin_edit.setText(cfg.get("binpath", ""))
            self._on_bin_path_changed(cfg.get("binpath", ""))
            self.config_manager.set_active_key(key)

    def _on_add_config(self):
        dialog = ConfigDialog(self, is_edit=False)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.get_data()
            if self.config_manager.add_config(data["key"], data["binpath"]):
                self._load_config()
                self.add_log(f"已添加配置: {data['key']}", "success")
            else:
                QMessageBox.warning(self, "错误", "添加配置失败")

    def _on_edit_config(self):
        key = self.config_combo.currentText()
        if not key:
            QMessageBox.warning(self, "提示", "请先选择要编辑的配置")
            return
        cfg = self.config_manager.get_config_by_key(key)
        if cfg:
            dialog = ConfigDialog(self, is_edit=True, edit_key=key, edit_path=cfg.get("binpath", ""))
            if dialog.exec() == QDialog.Accepted:
                data = dialog.get_data()
                if self.config_manager.update_config(key, data["key"], data["binpath"]):
                    self._load_config()
                    self.add_log(f"已更新配置: {data['key']}", "success")
                else:
                    QMessageBox.warning(self, "错误", "更新配置失败")

    def _on_delete_config(self):
        key = self.config_combo.currentText()
        if not key:
            QMessageBox.warning(self, "提示", "请先选择要删除的配置")
            return

        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除配置 '{key}' 吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            if self.config_manager.delete_config(key):
                self._load_config()
                self.add_log(f"已删除配置: {key}", "warning")
            else:
                QMessageBox.warning(self, "错误", "删除配置失败")

    def _select_bin_dir(self):
        dir_path = QFileDialog.getExistingDirectory(
            self, "选择Qt Bin目录", "",
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if dir_path:
            self.bin_edit.setText(dir_path)

    def _select_exe(self):
        exe_path, _ = QFileDialog.getOpenFileName(
            self, "选择待打包的EXE文件", "",
            "可执行文件 (*.exe);;所有文件 (*)"
        )
        if exe_path:
            self.exe_edit.setText(exe_path)

    def _select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(
            self, "选择输出目录", "",
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if dir_path:
            self.output_edit.setText(dir_path)
            self._check_exe_conflict()

    def _on_bin_path_changed(self, text):
        if validate_qt_bin_path(text):
            self.bin_status.setText("✓ 路径有效")
            self.bin_status.setStyleSheet("color: #27ae60; font-size: 12px;")
            self.bin_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")
        elif text:
            self.bin_status.setText("✗ 路径无效")
            self.bin_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
            self.bin_edit.setStyleSheet("color: #333333; background-color: #ffeaea; border: 1px solid #cccccc;")
        else:
            self.bin_status.setText("")
            self.bin_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")

    def _on_bin_path_blur(self):
        self._on_bin_path_changed(self.bin_edit.text())

    def _on_exe_path_changed(self, text):
        if validate_exe_path(text):
            self.exe_status.setText("✓ 文件有效")
            self.exe_status.setStyleSheet("color: #27ae60; font-size: 12px;")
            self.exe_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")
        elif text:
            self.exe_status.setText("✗ 文件不存在或不是EXE")
            self.exe_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
            self.exe_edit.setStyleSheet("color: #333333; background-color: #ffeaea; border: 1px solid #cccccc;")
        else:
            self.exe_status.setText("")
            self.exe_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")

    def _on_exe_path_blur(self):
        self._on_exe_path_changed(self.exe_edit.text())

    def _on_output_path_changed(self, text):
        if validate_dir_path(text):
            self.output_status.setText("✓ 目录有效")
            self.output_status.setStyleSheet("color: #27ae60; font-size: 12px;")
            self.output_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")
        elif text:
            self.output_status.setText("✗ 目录不存在")
            self.output_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
            self.output_edit.setStyleSheet("color: #333333; background-color: #ffeaea; border: 1px solid #cccccc;")
        else:
            self.output_status.setText("")
            self.output_edit.setStyleSheet("color: #333333; background-color: #ffffff; border: 1px solid #cccccc;")

    def _on_output_path_blur(self):
        self._on_output_path_changed(self.output_edit.text())
        self._check_exe_conflict()

    def _check_exe_conflict(self):
        exe_path = self.exe_edit.text().strip()
        output_dir = self.output_edit.text().strip()

        if not exe_path or not output_dir:
            return

        exe_name = os.path.basename(exe_path)
        target_path = os.path.join(output_dir, exe_name)

        if os.path.exists(target_path):
            self._handle_conflict(exe_name, target_path)

    def _handle_conflict(self, exe_name, target_path):
        msg = f"目标目录已存在同名文件: {exe_name}\n\n请选择操作:"
        dialog = QMessageBox()
        dialog.setWindowTitle("文件冲突")
        dialog.setText(msg)
        dialog.setIcon(QMessageBox.Warning)

        overwrite_btn = dialog.addButton("覆盖", QMessageBox.ActionRole)
        cancel_btn = dialog.addButton("取消打包", QMessageBox.RejectRole)
        rename_btn = dialog.addButton("重命名输出", QMessageBox.ActionRole)

        dialog.exec()

        clicked_btn = dialog.clickedButton()
        if clicked_btn == overwrite_btn:
            os.remove(target_path)
            self.add_log(f"已删除旧文件: {target_path}", "warning")
        elif clicked_btn == rename_btn:
            new_name, ok = QInputDialog.getText(
                self, "重命名", f"请输入新文件名（不含扩展名）:",
                QLineEdit.Normal, os.path.splitext(exe_name)[0]
            )
            if ok and new_name:
                new_name = new_name.strip()
                invalid_chars = '<>:"/\\|?*'
                new_name = ''.join(c for c in new_name if c not in invalid_chars)
                if not new_name:
                    QMessageBox.warning(self, "提示", "文件名不能为空")
                    self._handle_conflict(exe_name, target_path)
                else:
                    new_path = os.path.join(os.path.dirname(target_path), new_name + ".exe")
                    shutil.copy(self.exe_edit.text().strip(), new_path)
                    self.exe_edit.setText(new_path)
                    self.add_log(f"已复制并重命名为: {new_path}", "success")

    def add_log(self, text, level="normal"):
        color_map = {
            "normal": "#333333",
            "warning": "#f39c12",
            "error": "#e74c3c",
            "success": "#27ae60"
        }
        color = color_map.get(level, "#333333")
        self.log_text.append(f'<span style="color: {color};">{text}</span>')
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())

    def _on_clear_log(self):
        self.log_text.clear()

    def _on_start_pack(self):
        if self.pack_thread and self.pack_thread.isRunning():
            QMessageBox.warning(self, "提示", "正在打包中，请等待完成")
            return

        qt_key = self.config_combo.currentText()
        bin_path = self.bin_edit.text().strip()
        exe_path = self.exe_edit.text().strip()
        output_dir = self.output_edit.text().strip()

        if not qt_key:
            QMessageBox.warning(self, "提示", "请选择Qt配置")
            return

        if not validate_qt_bin_path(bin_path):
            QMessageBox.warning(self, "提示", "Qt Bin路径无效")
            return

        if not validate_exe_path(exe_path):
            QMessageBox.warning(self, "提示", "待打包EXE文件无效")
            return

        if not validate_dir_path(output_dir):
            QMessageBox.warning(self, "提示", "输出目录无效")
            return

        self._lock_ui(True)
        self.add_log("开始打包...", "normal")

        windeployqt_path = os.path.join(bin_path, "windeployqt.exe")
        self.pack_thread = PackThread(windeployqt_path, exe_path, output_dir)
        self.pack_thread.log_signal.connect(self.add_log)
        self.pack_thread.finished_signal.connect(self._on_pack_finished)
        self.pack_thread.start()

    def _on_pack_finished(self, success):
        self._lock_ui(False)

    def _lock_ui(self, locked):
        self.config_combo.setEnabled(not locked)
        self.add_btn.setEnabled(not locked)
        self.edit_btn.setEnabled(not locked)
        self.delete_btn.setEnabled(not locked)
        self.bin_edit.setEnabled(not locked)
        self.bin_select_btn.setEnabled(not locked)
        self.exe_edit.setEnabled(not locked)
        self.exe_select_btn.setEnabled(not locked)
        self.output_edit.setEnabled(not locked)
        self.output_select_btn.setEnabled(not locked)
        self.pack_btn.setEnabled(not locked)
        self.clear_log_btn.setEnabled(not locked)

    def closeEvent(self, event):
        if self.pack_thread and self.pack_thread.isRunning():
            reply = QMessageBox.question(
                self, "确认关闭", "打包正在进行中，确定要关闭程序吗？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.pack_thread.terminate()
                self.pack_thread.wait()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())