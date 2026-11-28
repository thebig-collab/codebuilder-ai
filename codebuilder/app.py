from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, Signal
from PySide6.QtGui import QAction, QFont
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QMainWindow, QMessageBox, QPushButton, QSplitter, QTabWidget, QTextBrowser,
    QTextEdit, QVBoxLayout, QWidget
)

from codebuilder.core import (
    PROVIDER_DEFAULTS, chat_completion, list_project_files, safe_project_path
)


class AIWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, settings, messages):
        super().__init__()
        self.settings, self.messages = settings, messages

    def run(self):
        try:
            result = chat_completion(
                self.settings.value("api/base_url", PROVIDER_DEFAULTS["OpenAI"]["base_url"]),
                self.settings.value("api/key", ""),
                self.settings.value("api/model", PROVIDER_DEFAULTS["OpenAI"]["model"]),
                self.messages,
                provider=self.settings.value("api/provider", "OpenAI"),
            )
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("AI Settings")
        self.setMinimumWidth(520)

        form = QFormLayout(self)
        self.provider = QComboBox()
        self.provider.addItems(list(PROVIDER_DEFAULTS.keys()))
        self.provider.setCurrentText(settings.value("api/provider", "OpenAI"))

        selected = self.provider.currentText()
        defaults = PROVIDER_DEFAULTS.get(selected, PROVIDER_DEFAULTS["OpenAI"])
        self.url = QLineEdit(settings.value("api/base_url", defaults["base_url"]))
        self.model = QLineEdit(settings.value("api/model", defaults["model"]))
        self.key = QLineEdit(settings.value("api/key", ""))
        self.key.setEchoMode(QLineEdit.Password)

        form.addRow("AI provider", self.provider)
        form.addRow("API base URL", self.url)
        form.addRow("Model name", self.model)
        form.addRow("API key", self.key)

        self.help_label = QLabel()
        self.help_label.setWordWrap(True)
        self.help_label.setStyleSheet("color:#9ca3af;")
        form.addRow(self.help_label)

        self.provider.currentTextChanged.connect(lambda value: self.provider_changed(value, reset=True))
        self.provider_changed(self.provider.currentText(), reset=False)

        actions = QHBoxLayout()
        self.test_button = QPushButton("Test connection")
        self.test_button.clicked.connect(self.test_connection)
        actions.addWidget(self.test_button)
        actions.addStretch()
        form.addRow(actions)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def provider_changed(self, provider, reset=True):
        defaults = PROVIDER_DEFAULTS[provider]
        if reset:
            self.url.setText(defaults["base_url"])
            self.model.setText(defaults["model"])
        if provider == "OpenAI":
            self.help_label.setText(
                "Requires an OpenAI API key and available API credits. "
                "ChatGPT subscriptions do not include API credits."
            )
            self.key.setEnabled(True)
        elif provider == "Google Gemini":
            self.help_label.setText(
                "Requires a Google AI Studio API key. Create one at "
                "https://aistudio.google.com/apikey."
            )
            self.key.setEnabled(True)
        else:
            self.help_label.setText(
                "Runs locally through Ollama. Install Ollama, download a model "
                "(for example: ollama run llama3.2), and keep Ollama running. "
                "No API key is needed."
            )
            self.key.clear()
            self.key.setEnabled(False)

    def current_config(self):
        return (
            self.url.text().strip(),
            self.key.text().strip(),
            self.model.text().strip(),
            self.provider.currentText(),
        )

    def test_connection(self):
        self.test_button.setEnabled(False)
        self.test_button.setText("Testing…")
        QApplication.processEvents()
        try:
            url, key, model, provider = self.current_config()
            answer = chat_completion(
                url, key, model,
                [{"role": "user", "content": "Reply with exactly: Connection OK"}],
                timeout=25,
                provider=provider,
            )
            QMessageBox.information(
                self, "Connection successful",
                f"{provider} responded successfully.\n\nResponse: {answer[:300]}"
            )
        except Exception as exc:
            QMessageBox.warning(self, "Connection failed", str(exc))
        finally:
            self.test_button.setEnabled(True)
            self.test_button.setText("Test connection")

    def accept(self):
        url, key, model, provider = self.current_config()
        if not url or not model:
            QMessageBox.warning(self, "Missing settings", "Enter an API base URL and model name.")
            return
        if provider != "Ollama (Local)" and not key:
            QMessageBox.warning(self, "API key required", f"{provider} requires an API key.")
            return
        self.settings.setValue("api/provider", provider)
        self.settings.setValue("api/base_url", url)
        self.settings.setValue("api/model", model)
        self.settings.setValue("api/key", key)
        super().accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("UltimateSuite", "CodeBuilderAI")
        self.project: Path | None = None
        self.current_file: str | None = None
        self.worker = None
        self.messages = [{
            "role": "system",
            "content": (
                "You are CodeBuilder AI, a helpful software development assistant. "
                "Give practical code suggestions. Never claim to have modified local "
                "files; provide complete file contents when asked."
            )
        }]
        self.setWindowTitle("CodeBuilder AI")
        self.resize(1180, 780)
        self.setStyleSheet("""
            QMainWindow,QWidget { background:#111827; color:#e5e7eb; }
            QLineEdit,QTextEdit,QListWidget,QTextBrowser,QComboBox {
                background:#0b1220; border:1px solid #334155;
                border-radius:6px; padding:7px; color:#e5e7eb;
            }
            QPushButton { background:#2563eb; border:0; border-radius:6px;
                padding:8px 14px; color:white; }
            QPushButton:hover { background:#1d4ed8; }
            QTabWidget::pane { border:1px solid #334155; }
        """)
        self._make_menu()
        root = QWidget()
        layout = QVBoxLayout(root)
        header = QHBoxLayout()
        title = QLabel("CODEBUILDER AI")
        title.setFont(QFont("Segoe UI", 18, QFont.Bold))
        self.project_label = QLabel("No project open")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.project_label)
        layout.addLayout(header)

        split = QSplitter()
        self.files = QListWidget()
        self.files.itemClicked.connect(self.open_file)
        self.tabs = QTabWidget()

        editor_page = QWidget()
        editor_layout = QVBoxLayout(editor_page)
        self.editor = QTextEdit()
        self.editor.setFont(QFont("Consolas", 11))
        editor_layout.addWidget(self.editor)
        actions = QHBoxLayout()
        save = QPushButton("Save file")
        save.clicked.connect(self.save_file)
        preview = QPushButton("Refresh HTML preview")
        preview.clicked.connect(self.refresh_preview)
        actions.addWidget(save)
        actions.addWidget(preview)
        editor_layout.addLayout(actions)
        self.tabs.addTab(editor_page, "Editor")
        self.preview = QTextBrowser()
        self.tabs.addTab(self.preview, "HTML Preview")
        split.addWidget(self.files)
        split.addWidget(self.tabs)
        split.setSizes([230, 900])
        layout.addWidget(split, 1)

        prompt_row = QHBoxLayout()
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("Describe a website, ask for code, or explain a bug…")
        self.prompt.returnPressed.connect(self.send_prompt)
        self.send_button = QPushButton("Ask AI")
        self.send_button.clicked.connect(self.send_prompt)
        prompt_row.addWidget(self.prompt, 1)
        prompt_row.addWidget(self.send_button)
        layout.addLayout(prompt_row)

        self.chat_log = QTextBrowser()
        self.chat_log.setMaximumHeight(155)
        layout.addWidget(self.chat_log)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Ready — create or open a project")

    def _make_menu(self):
        file_menu = self.menuBar().addMenu("File")
        actions = [
            ("New project…", self.new_project),
            ("Open project…", self.open_project),
            ("Create file…", self.create_file),
            ("Save file", self.save_file),
        ]
        for label, callback in actions:
            action = QAction(label, self)
            action.triggered.connect(callback)
            file_menu.addAction(action)
        settings_action = QAction("AI Settings…", self)
        settings_action.triggered.connect(self.open_settings)
        self.menuBar().addMenu("Settings").addAction(settings_action)

    def new_project(self):
        parent = QFileDialog.getExistingDirectory(self, "Choose project location")
        if not parent:
            return
        name, ok = QInputDialog.getText(self, "New project", "Project folder name:")
        if not ok or not name.strip():
            return
        path = Path(parent) / name.strip()
        try:
            path.mkdir(parents=True, exist_ok=False)
            (path / "index.html").write_text(
                "<!doctype html>\n<html><head><meta charset='utf-8'><title>My site</title></head>\n"
                "<body><h1>Hello, world!</h1></body></html>\n", encoding="utf-8")
            self.set_project(path)
        except Exception as exc:
            QMessageBox.critical(self, "Project error", str(exc))

    def open_project(self):
        folder = QFileDialog.getExistingDirectory(self, "Open project folder")
        if folder:
            self.set_project(Path(folder))

    def set_project(self, path):
        self.project = path.resolve()
        self.project_label.setText(str(self.project))
        self.refresh_files()
        self.statusBar().showMessage("Project opened")

    def refresh_files(self):
        self.files.clear()
        if self.project:
            self.files.addItems(list_project_files(self.project))

    def open_file(self, item):
        if not self.project:
            return
        try:
            relative = item.text()
            self.editor.setPlainText(
                safe_project_path(self.project, relative).read_text(encoding="utf-8"))
            self.current_file = relative
            self.statusBar().showMessage("Editing " + relative)
        except Exception as exc:
            QMessageBox.critical(self, "Open file error", str(exc))

    def create_file(self):
        if not self.project:
            QMessageBox.information(self, "No project", "Create or open a project first.")
            return
        name, ok = QInputDialog.getText(
            self, "Create file", "Relative path (e.g. styles.css):")
        if not ok or not name.strip():
            return
        try:
            path = safe_project_path(self.project, name.strip())
            if path.exists():
                raise FileExistsError("That file already exists")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")
            self.current_file = name.strip()
            self.editor.clear()
            self.refresh_files()
        except Exception as exc:
            QMessageBox.critical(self, "Create file error", str(exc))

    def save_file(self):
        if not self.project or not self.current_file:
            QMessageBox.information(self, "No file", "Select or create a file first.")
            return
        try:
            path = safe_project_path(self.project, self.current_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.editor.toPlainText(), encoding="utf-8")
            self.refresh_files()
            self.statusBar().showMessage("File saved")
        except Exception as exc:
            QMessageBox.critical(self, "Save error", str(exc))

    def refresh_preview(self):
        self.preview.setHtml(self.editor.toPlainText())
        self.tabs.setCurrentWidget(self.preview)

    def open_settings(self):
        SettingsDialog(self.settings, self).exec()

    def send_prompt(self):
        prompt = self.prompt.text().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        self.prompt.clear()
        self.chat_log.append("<b>You:</b> " + prompt)
        context = prompt
        if self.project and self.current_file:
            context += "\n\nCurrent file: " + self.current_file + "\n\n" + self.editor.toPlainText()[:10000]
        self.messages.append({"role": "user", "content": context})
        self.send_button.setEnabled(False)
        self.statusBar().showMessage("Waiting for AI…")
        self.worker = AIWorker(self.settings, self.messages.copy())
        self.worker.completed.connect(self.ai_done)
        self.worker.failed.connect(self.ai_failed)
        self.worker.start()

    def ai_done(self, answer):
        safe = (answer.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace("\n", "<br>"))
        self.chat_log.append("<b>CodeBuilder AI:</b><br>" + safe)
        self.messages.append({"role": "assistant", "content": answer})
        self.send_button.setEnabled(True)
        self.statusBar().showMessage("AI response received")

    def ai_failed(self, error):
        self.chat_log.append("<b>AI error:</b> " + error)
        self.send_button.setEnabled(True)
        self.statusBar().showMessage("AI request failed")


def main():
    app = QApplication(sys.argv)
    app.setOrganizationName("UltimateSuite")
    app.setApplicationName("CodeBuilderAI")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
