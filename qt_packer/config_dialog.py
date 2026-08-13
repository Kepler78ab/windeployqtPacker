import os
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt, Signal

from util import validate_key, validate_qt_bin_path


class ConfigDialog(QDialog):
    config_saved = Signal()

    def __init__(self, parent=None, is_edit=False, edit_key="", edit_path=""):
        super().__init__(parent)
        self.is_edit = is_edit
        self.edit_key = edit_key
        self.setWindowTitle("编辑配置" if is_edit else "新增配置")
        self.setFixedSize(480, 220)
        self.setModal(True)
        self._init_ui()
        if is_edit:
            self.key_edit.setText(edit_key)
            self.bin_edit.setText(edit_path)

    def _init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        key_layout = QHBoxLayout()
        key_label = QLabel("配置名称 (Key):")
        key_label.setFixedWidth(120)
        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("仅允许英文、数字、下划线")
        self.key_edit.textChanged.connect(self._on_key_changed)
        key_layout.addWidget(key_label)
        key_layout.addWidget(self.key_edit)
        layout.addLayout(key_layout)

        self.key_hint = QLabel("格式：仅允许英文、数字、下划线，不可重名")
        self.key_hint.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.key_hint)

        bin_layout = QHBoxLayout()
        bin_label = QLabel("Qt Bin目录:")
        bin_label.setFixedWidth(120)
        self.bin_edit = QLineEdit()
        self.bin_edit.setPlaceholderText("选择Qt安装目录的bin文件夹")
        self.bin_edit.textChanged.connect(self._on_bin_changed)
        self.bin_button = QPushButton("选择文件夹")
        self.bin_button.clicked.connect(self._select_bin_dir)
        bin_layout.addWidget(bin_label)
        bin_layout.addWidget(self.bin_edit)
        bin_layout.addWidget(self.bin_button)
        layout.addLayout(bin_layout)

        self.bin_status = QLabel("")
        self.bin_status.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.bin_status)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.save_button = QPushButton("确认保存")
        self.save_button.clicked.connect(self._on_save)
        cancel_button = QPushButton("取消")
        cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(cancel_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def _on_key_changed(self, text):
        filtered = ''.join(c for c in text if c.isalnum() or c == '_')
        if filtered != text:
            self.key_edit.setText(filtered)

    def _on_bin_changed(self, text):
        if validate_qt_bin_path(text):
            self.bin_status.setText("✓ 路径有效（包含windeployqt.exe）")
            self.bin_status.setStyleSheet("color: #27ae60; font-size: 12px;")
        elif text:
            self.bin_status.setText("✗ 路径无效或缺少windeployqt.exe")
            self.bin_status.setStyleSheet("color: #e74c3c; font-size: 12px;")
        else:
            self.bin_status.setText("")
            self.bin_status.setStyleSheet("font-size: 12px;")

    def _select_bin_dir(self):
        dir_path = QFileDialog.getExistingDirectory(
            self, "选择Qt Bin目录", "",
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if dir_path:
            self.bin_edit.setText(dir_path)

    def _validate(self, configs):
        key = self.key_edit.text().strip()
        bin_path = self.bin_edit.text().strip()

        if not key:
            QMessageBox.warning(self, "提示", "配置名称不能为空")
            return False

        if not validate_key(key):
            QMessageBox.warning(self, "提示", "配置名称格式错误，仅允许英文、数字、下划线")
            return False

        for cfg in configs:
            if cfg.get("key") == key and (not self.is_edit or cfg.get("key") != self.edit_key):
                QMessageBox.warning(self, "提示", f"配置名称 '{key}' 已存在")
                return False

        if not bin_path:
            QMessageBox.warning(self, "提示", "Qt Bin目录不能为空")
            return False

        if not validate_qt_bin_path(bin_path):
            QMessageBox.warning(self, "提示", "Qt Bin目录无效或缺少windeployqt.exe")
            return False

        return True

    def get_data(self):
        return {
            "key": self.key_edit.text().strip(),
            "binpath": self.bin_edit.text().strip()
        }

    def _on_save(self):
        from util import ConfigManager
        cm = ConfigManager()
        configs = cm.get_all_configs()

        if not self._validate(configs):
            return

        data = self.get_data()

        confirm_msg = f"确认保存配置？\n\n名称: {data['key']}\n路径: {data['binpath']}"
        reply = QMessageBox.question(
            self, "确认保存", confirm_msg,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.accept()
            self.config_saved.emit()