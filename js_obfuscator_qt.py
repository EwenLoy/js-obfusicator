#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JavaScript Code Obfuscator with PySide6 GUI
Обфускатор JavaScript кода с использованием javascript-obfuscator (через Node.js)
"""

import os
import sys
import json
import subprocess
import shutil
from pathlib import Path

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QHBoxLayout, QPushButton, QLabel, QTreeWidget, 
                               QTreeWidgetItem, QTextEdit, QComboBox, QFileDialog,
                               QMessageBox, QSplitter, QFrame, QProgressBar)
from PySide6.QtCore import Qt, QSize, QThread, Signal
from PySide6.QtGui import QFont, QIcon


class ObfuscationWorker(QThread):
    """Рабочий поток для обфускации файлов"""
    progress = Signal(int, str, str)  # (текущий, имя_файла, статус)
    finished = Signal(int)           # (общее кол-во успехов)
    error = Signal(str)

    def __init__(self, obfuscator, files, current_dir, preset):
        super().__init__()
        self.obfuscator = obfuscator
        self.files = files
        self.current_dir = current_dir
        self.preset = preset
        self.is_running = True

    def run(self):
        # Применяем пресет перед началом
        self.obfuscator.apply_preset(self.preset)
        
        output_dir = os.path.join(self.current_dir, "obfuscated")
        os.makedirs(output_dir, exist_ok=True)
        
        success_count = 0
        total = len(self.files)

        for i, file_path in enumerate(self.files):
            if not self.is_running:
                break
            
            try:
                filename = os.path.basename(file_path)
                self.progress.emit(i, filename, "process")
                
                rel_path = os.path.relpath(file_path, self.current_dir)
                output_path = os.path.join(output_dir, rel_path)
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                
                orig_size = os.path.getsize(file_path)
                if self.obfuscator.obfuscate(file_path, output_path):
                    new_size = os.path.getsize(output_path)
                    ratio = (new_size / orig_size) * 100 if orig_size > 0 else 0
                    stats = f"{orig_size} -> {new_size} bytes ({ratio:.1f}%)"
                    self.progress.emit(i + 1, filename, f"success|{stats}")
                    success_count += 1
            except Exception as e:
                self.progress.emit(i + 1, os.path.basename(file_path), f"error|{str(e)}")

        self.finished.emit(success_count)

    def stop(self):
        self.is_running = False


class JavaScriptObfuscatorNode:
    """Класс для обфускации JavaScript кода через внешнюю CLI утилиту"""
    
    def __init__(self):
        self.reserved_names = [
            "cr", "self", "app", "runtime", "cordova",
            "C3", "Construct", "animate", "Animate",
            "globalThis", "window", "document", "navigator", "location", "localStorage",
            "indexedDB", "fetch", "XMLHttpRequest", "WebSocket",
            "Worker", "Blob", "File", "FileReader", "ArrayBuffer",
            "Uint8Array", "Uint16Array", "Uint32Array", "Float32Array",
            "Promise", "JSON", "Math", "Date", "RegExp", "Error",
            "console", "setTimeout", "setInterval", "clearTimeout", "clearInterval",
            "requestAnimationFrame", "cancelAnimationFrame"
        ]
        self.reserved_strings = [
            "construct.net", "editor.construct.net", "account.construct.net",
            "animate.construct.net"
        ]
        self.config = {}
        self.apply_preset("Fast") # По умолчанию самый быстрый

    def apply_preset(self, preset_name):
        """Настройка конфига под выбранный пресет"""
        if preset_name == "Fast":
            self.config = {
                "compact": True,
                "controlFlowFlattening": False,
                "deadCodeInjection": False,
                "debugProtection": False,
                "disableConsoleOutput": False,
                "identifierNamesGenerator": "mangled",
                "rotateStringArray": False,
                "selfDefending": False,
                "stringArray": False, 
                "stringArrayThreshold": 0,
                "transformObjectKeys": False,
                "unicodeEscapeSequence": False,
                "simplify": True,
            }
        elif preset_name == "Balanced":
            self.config = {
                "compact": True,
                "controlFlowFlattening": False,
                "deadCodeInjection": False,
                "debugProtection": False,
                "disableConsoleOutput": False,
                "identifierNamesGenerator": "mangled",
                "rotateStringArray": True,
                "selfDefending": False,
                "stringArray": True,
                "stringArrayEncoding": ["base64"],
                "stringArrayThreshold": 0.75,
                "transformObjectKeys": False,
                "unicodeEscapeSequence": False
            }
        else: # High Protection
            self.config = {
                "compact": True,
                "controlFlowFlattening": True,
                "controlFlowFlatteningThreshold": 0.5,
                "deadCodeInjection": True,
                "deadCodeInjectionThreshold": 0.2,
                "debugProtection": True,
                "disableConsoleOutput": True,
                "identifierNamesGenerator": "mangled",
                "rotateStringArray": True,
                "selfDefending": True,
                "stringArray": True,
                "stringArrayEncoding": ["base64", "rc4"],
                "stringArrayThreshold": 1.0,
                "transformObjectKeys": True,
                "unicodeEscapeSequence": True
            }
        
        self.config["reservedNames"] = self.reserved_names
        self.config["reservedStrings"] = self.reserved_strings

    def check_cli(self):
        """Проверка доступности CLI"""
        try:
            subprocess.run(["javascript-obfuscator", "--version"], 
                           capture_output=True, shell=True, check=True)
            return True
        except:
            return False

    def obfuscate(self, input_path, output_path):
        """Вызов javascript-obfuscator через subprocess"""
        # Создаем временный файл конфига
        config_path = "obf_config_temp.json"
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f)
        
        try:
            # Вызов CLI
            # javascript-obfuscator input.js --output output.js --config config.json
            cmd = [
                "javascript-obfuscator",
                input_path,
                "--output", output_path,
                "--config", config_path
            ]
            
            # На Windows используем shell=True если команда не найдена напрямую
            result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
            
            if result.returncode != 0:
                raise Exception(result.stderr or result.stdout)
            
            return True
        finally:
            if os.path.exists(config_path):
                os.remove(config_path)


class ObfuscatorMainWindow(QMainWindow):
    """Главное окно приложения"""
    
    def __init__(self):
        super().__init__()
        
        self.obfuscator = JavaScriptObfuscatorNode()
        self.current_directory = None
        self.file_paths = {}
        
        self.init_ui()
        self.apply_dark_theme()
    
    def init_ui(self):
        """Инициализация интерфейса"""
        self.setWindowTitle("JavaScript Obfuscator")
        self.setGeometry(100, 100, 1200, 800)
        self.setMinimumSize(900, 600)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        header = self.create_header()
        main_layout.addWidget(header)
        
        toolbar = self.create_toolbar()
        main_layout.addWidget(toolbar)
        
        content = self.create_content()
        main_layout.addWidget(content, 1)
        
        statusbar = self.create_statusbar()
        main_layout.addWidget(statusbar)
    
    def create_header(self):
        """Создание заголовка"""
        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(80)
        
        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 0, 20, 0)
        
        title = QLabel("🔒 JavaScript Obfuscator")
        title.setObjectName("title")
        title.setFont(QFont("Segoe UI", 18, QFont.Bold))
        layout.addWidget(title)
        
        subtitle = QLabel("Защитите свой JavaScript код")
        subtitle.setObjectName("subtitle")
        subtitle.setFont(QFont("Segoe UI", 9))
        layout.addWidget(subtitle)
        
        layout.addStretch()
        
        return header
    
    def create_toolbar(self):
        """Создание панели инструментов"""
        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        toolbar.setFixedHeight(70)
        
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(20, 10, 20, 10)
        
        self.open_btn = QPushButton("📁 Открыть папку")
        self.open_btn.setObjectName("openBtn")
        self.open_btn.setMinimumSize(150, 45)
        self.open_btn.clicked.connect(self.open_directory)
        layout.addWidget(self.open_btn)
        
        layout.addSpacing(20)
        
        mode_label = QLabel("Режим:")
        mode_label.setStyleSheet("font-weight: bold; color: #888888;")
        layout.addWidget(mode_label)
        
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(["Fast", "Balanced", "High Protection"])
        self.preset_combo.setFixedWidth(150)
        self.preset_combo.setStyleSheet("""
            QComboBox { 
                background-color: #3e3e42; color: white; border-radius: 4px; padding: 5px; 
            }
            QComboBox QAbstractItemView { background-color: #252526; selection-background-color: #007acc; }
        """)
        layout.addWidget(self.preset_combo)
        
        layout.addSpacing(20)
        
        self.obfuscate_btn = QPushButton("🔒 Обфусцировать")
        self.obfuscate_btn.setObjectName("obfuscateBtn")
        self.obfuscate_btn.setMinimumSize(150, 45)
        self.obfuscate_btn.clicked.connect(self.obfuscate_files)
        layout.addWidget(self.obfuscate_btn)

        self.stop_btn = QPushButton("🛑 Стоп")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.setMinimumSize(100, 45)
        self.stop_btn.setStyleSheet("background-color: #d73a49;")
        self.stop_btn.setVisible(False) 
        layout.addWidget(self.stop_btn)
        
        self.clear_btn = QPushButton("🗑️ Очистить")
        self.clear_btn.setObjectName("clearBtn")
        self.clear_btn.setMinimumSize(120, 45)
        self.clear_btn.clicked.connect(self.clear_log)
        layout.addWidget(self.clear_btn)
        
        layout.addStretch()
        
        return toolbar
    
    def create_content(self):
        """Создание основной области"""
        splitter = QSplitter(Qt.Horizontal)
        
        left_panel = QFrame()
        left_panel.setObjectName("panel")
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 10, 10, 10)
        
        left_title = QLabel("📂 Файлы проекта")
        left_title.setObjectName("panelTitle")
        left_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        left_layout.addWidget(left_title)
        
        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderHidden(True)
        self.file_tree.itemChanged.connect(self.on_item_changed)
        left_layout.addWidget(self.file_tree)
        
        splitter.addWidget(left_panel)
        
        right_panel = QFrame()
        right_panel.setObjectName("panel")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 10, 10, 10)
        
        right_title = QLabel("📋 Логи обфускации")
        right_title.setObjectName("panelTitle")
        right_title.setFont(QFont("Segoe UI", 11, QFont.Bold))
        right_layout.addWidget(right_title)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 9))
        right_layout.addWidget(self.log_text)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar { border: 1px solid #3e3e42; border-radius: 5px; text-align: center; color: white; height: 20px; }
            QProgressBar::chunk { background-color: #007acc; }
        """)
        right_layout.addWidget(self.progress_bar)
        
        splitter.addWidget(right_panel)
        
        splitter.setSizes([400, 800])
        
        self.log("🚀 JavaScript Obfuscator запущен!", "accent")
        self.log("━" * 60)
        self.log("📂 Откройте папку с JavaScript файлами", "info")
        self.log("☑️  Выберите файлы галочками", "info")
        self.log("🔒 Нажмите 'Обфусцировать' для защиты кода", "info")
        self.log("━" * 60)
        
        return splitter
    
    def create_statusbar(self):
        """Создание статус бара"""
        statusbar = QFrame()
        statusbar.setObjectName("statusbar")
        statusbar.setFixedHeight(35)
        
        layout = QHBoxLayout(statusbar)
        layout.setContentsMargins(20, 0, 20, 0)
        
        self.status_label = QLabel("⚡ Готов к работе")
        self.status_label.setFont(QFont("Segoe UI", 9))
        layout.addWidget(self.status_label)
        
        return statusbar
    
    def apply_dark_theme(self):
        """Применение темной темы через QSS"""
        qss = """
        QMainWindow { background-color: #1e1e1e; }
        #header { background-color: #252526; border-bottom: 1px solid #3e3e42; }
        #title { color: #007acc; }
        #subtitle { color: #888888; }
        #toolbar { background-color: #1e1e1e; }
        QPushButton {
            background-color: #3e3e42;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 10px 20px;
            font-size: 10pt;
            font-weight: bold;
        }
        QPushButton:hover { background-color: #505050; }
        QPushButton:pressed { background-color: #2a2a2a; }
        #openBtn { background-color: #007acc; }
        #openBtn:hover { background-color: #005a9e; }
        #obfuscateBtn { background-color: #4ec9b0; }
        #obfuscateBtn:hover { background-color: #3da88a; }
        QLabel { color: #ffffff; }
        #panel { background-color: #252526; border: 1px solid #3e3e42; border-radius: 4px; }
        #panelTitle { color: #007acc; padding: 5px; }
        QTreeWidget { background-color: #252526; color: #ffffff; border: none; outline: none; }
        QTreeWidget::item { padding: 5px; }
        QTreeWidget::item:hover { background-color: #2a2a2a; }
        QTreeWidget::item:selected { background-color: #007acc; }
        QTreeWidget::branch { background-color: #252526; }
        QScrollBar:vertical { background-color: #252526; width: 14px; border: none; }
        QScrollBar::handle:vertical { background-color: #3e3e42; min-height: 20px; border-radius: 7px; margin: 2px; }
        QScrollBar::handle:vertical:hover { background-color: #505050; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
        QScrollBar:horizontal { background-color: #252526; height: 14px; border: none; }
        QScrollBar::handle:horizontal { background-color: #3e3e42; min-width: 20px; border-radius: 7px; margin: 2px; }
        QScrollBar::handle:horizontal:hover { background-color: #505050; }
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: none; }
        QTextEdit { background-color: #1e1e1e; color: #d4d4d4; border: none; selection-background-color: #264f78; }
        #statusbar { background-color: #252526; border-top: 1px solid #3e3e42; }
        #statusbar QLabel { color: #888888; }
        QSplitter::handle { background-color: #3e3e42; width: 2px; }
        """
        self.setStyleSheet(qss)
    
    def log(self, message, tag=None):
        """Добавление сообщения в лог"""
        color_map = {
            'success': '#4ec9b0',
            'error': '#f48771',
            'warning': '#ce9178',
            'info': '#569cd6',
            'accent': '#007acc'
        }
        color = color_map.get(tag, '#d4d4d4')
        if tag == 'accent':
            self.log_text.append(f'<span style="color: {color}; font-weight: bold;">{message}</span>')
        else:
            self.log_text.append(f'<span style="color: {color};">{message}</span>')
    
    def clear_log(self):
        """Очистка лога"""
        self.log_text.clear()
        self.log("🗑️ Лог очищен", 'info')
    
    def open_directory(self):
        """Открытие директории"""
        directory = QFileDialog.getExistingDirectory(self, "Выберите папку")
        if directory:
            self.current_directory = directory
            self.log(f"\n{'━' * 60}")
            self.log(f"📁 Открыта папка: {directory}", 'accent')
            self.load_directory(directory)
            self.status_label.setText(f"📂 Загружена: {os.path.basename(directory)}")
            self.log("✅ Дерево файлов загружено. Выберите файлы галочками.", 'success')
            self.log(f"{'━' * 60}")
    
    def load_directory(self, path):
        """Загрузка директории в дерево"""
        self.file_tree.clear()
        self.file_paths.clear()
        root_name = os.path.basename(path) or path
        root_item = QTreeWidgetItem(self.file_tree, [f"📁 {root_name}"])
        root_item.setCheckState(0, Qt.Unchecked)
        root_item.setExpanded(True)
        self.file_paths[id(root_item)] = path
        self.load_directory_recursive(path, root_item)
    
    def load_directory_recursive(self, path, parent_item):
        """Рекурсивная загрузка директории"""
        try:
            items = sorted(os.listdir(path))
        except PermissionError: return
        
        for item in items:
            item_path = os.path.join(path, item)
            if os.path.isdir(item_path):
                if not item.startswith('.') and item not in ['node_modules', 'obfuscated']:
                    tree_item = QTreeWidgetItem(parent_item, [f"📁 {item}"])
                    tree_item.setCheckState(0, Qt.Unchecked)
                    self.file_paths[id(tree_item)] = item_path
                    self.load_directory_recursive(item_path, tree_item)
            elif item.endswith('.js'):
                tree_item = QTreeWidgetItem(parent_item, [f"📄 {item}"])
                tree_item.setCheckState(0, Qt.Unchecked)
                self.file_paths[id(tree_item)] = item_path
    
    def on_item_changed(self, item, column):
        """Обработка изменения состояния элемента"""
        state = item.checkState(0)
        self.check_children(item, state)
    
    def check_children(self, item, state):
        """Рекурсивная установка состояния дочерних элементов"""
        for i in range(item.childCount()):
            child = item.child(i)
            child.setCheckState(0, state)
            self.check_children(child, state)
    
    def get_checked_files(self):
        """Получение списка отмеченных файлов"""
        checked_files = []
        def collect_files(item):
            item_path = self.file_paths.get(id(item))
            if item.checkState(0) == Qt.Checked and item_path and os.path.isfile(item_path):
                checked_files.append(item_path)
            for i in range(item.childCount()): collect_files(item.child(i))
        for i in range(self.file_tree.topLevelItemCount()): collect_files(self.file_tree.topLevelItem(i))
        return checked_files
    
    def check_dependencies(self):
        """Проверка зависимостей при старте"""
        if not self.obfuscator.check_cli():
            self.log("⚠️ ВНИМАНИЕ: 'javascript-obfuscator' не найден в системе!", "error")
            self.log("Установите его командой: npm install -g javascript-obfuscator", "info")
            QMessageBox.critical(self, "Ошибка зависимостей", 
                               "Библиотека 'javascript-obfuscator' не найдена.\n\n"
                               "Установите её через npm:\nnpm install -g javascript-obfuscator")

    def obfuscate_files(self):
        """Обфускация выбранных файлов в фоновом потоке"""
        if not self.current_directory: return
        checked_files = self.get_checked_files()
        if not checked_files: 
            QMessageBox.warning(self, "Внимание", "Выберите хотя бы один файл для обфускации")
            return
        
        if not self.obfuscator.check_cli():
            self.check_dependencies()
            return

        # UI State
        self.set_ui_enabled(False)
        self.progress_bar.setMaximum(len(checked_files))
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        
        self.log(f"\n{'━'*60}")
        self.log(f"🔒 НАЧАЛО ОБФУСКАЦИИ (Режим: {self.preset_combo.currentText()})", 'accent')
        self.log(f"{'━'*60}")
        
        # Thread
        self.worker = ObfuscationWorker(
            self.obfuscator, 
            checked_files, 
            self.current_directory,
            self.preset_combo.currentText()
        )
        self.worker.progress.connect(self.update_obf_progress)
        self.worker.finished.connect(self.on_obf_finished)
        self.worker.start()

    def update_obf_progress(self, current, filename, status):
        """Обновление прогресса из потока"""
        self.progress_bar.setValue(current)
        if status == "process":
            self.log(f"📄 {filename}...", 'info')
        elif status.startswith("success"):
            stats = status.split("|")[1]
            self.log(f"   ✅ {stats}", 'success')
        elif status.startswith("error"):
            err = status.split("|")[1]
            self.log(f"   ❌ ОШИБКА [{filename}]: {err}", 'error')

    def on_obf_finished(self, success_count):
        """Завершение процесса"""
        self.set_ui_enabled(True)
        self.progress_bar.setVisible(False)
        self.log(f"\n✅ ГОТОВО: {success_count} файлов обработано", 'accent')
        QMessageBox.information(self, "Готово!", f"Обфускация завершена.\nУспешно: {success_count}")

    def stop_obfuscation(self):
        """Прерывание процесса"""
        if hasattr(self, 'worker') and self.worker.isRunning():
            self.worker.stop()
            self.log("\n🛑 Остановка процесса...", "warning")
            self.stop_btn.setEnabled(False)

    def set_ui_enabled(self, enabled):
        """Блокировка/разблокировка UI"""
        self.open_btn.setEnabled(enabled)
        self.obfuscate_btn.setEnabled(enabled)
        self.preset_combo.setEnabled(enabled)
        self.file_tree.setEnabled(enabled)
        self.clear_btn.setEnabled(enabled) 
        self.stop_btn.setEnabled(not enabled)
        
        if enabled: 
            self.stop_btn.setVisible(False)
            self.obfuscate_btn.setVisible(True)
        else: 
            self.stop_btn.setVisible(True)
            self.obfuscate_btn.setVisible(False)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ObfuscatorMainWindow()
    window.show()
    # Проверяем зависимости после показа окна
    window.check_dependencies()
    sys.exit(app.exec())
