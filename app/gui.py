from __future__ import annotations

import json
import os
import traceback
from pathlib import Path
from typing import Any, Callable

from app.domain import DraftGenerationResult, TailoringJobRequest, TailoringJobResult
from app.services import ResumeAppService


try:  # pragma: no cover - depends on local GUI libs
    from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
    from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QFileDialog,
        QFormLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QPlainTextEdit,
        QSplitter,
        QStatusBar,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QToolBox,
        QVBoxLayout,
        QWidget,
    )
except Exception as exc:  # pragma: no cover - depends on local GUI libs
    raise RuntimeError("PySide6 is not installed. Install requirements to run the desktop app.") from exc


class WorkerSignals(QObject):
    result = Signal(object)
    error = Signal(str)


class Worker(QRunnable):
    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception:
            self.signals.error.emit(traceback.format_exc())
            return
        self.signals.result.emit(result)


class ResumeEngineWindow(QMainWindow):
    def __init__(self, service: ResumeAppService) -> None:
        super().__init__()
        self.service = service
        self.thread_pool = QThreadPool.globalInstance()
        self.current_draft: DraftGenerationResult | None = self.service.load_existing_draft()
        self.current_result: TailoringJobResult | None = None

        self.setWindowTitle("Resume Engine Desktop")
        self.resize(1400, 900)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_documents_tab(), "Documents")
        self.tabs.addTab(self._build_review_tab(), "Draft Review")
        self.tabs.addTab(self._build_tailor_tab(), "Tailor Resume")
        self.output_tab = self._build_output_tab()
        self.tabs.addTab(self.output_tab, "Output")
        self.tabs.addTab(self._build_history_tab(), "History")
        self.tabs.addTab(self._build_settings_tab(), "Settings")
        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

        self.refresh_documents()
        self.refresh_history()
        self.refresh_from_draft()

    def _build_documents_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        instructions = QLabel(
            "First run: upload one or more DOCX or text-based PDF resumes. "
            "The app generates draft canonical JSON files for review and confirmation."
        )
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        button_row = QHBoxLayout()
        self.add_docs_button = QPushButton("Add / Replace Documents")
        self.add_docs_button.clicked.connect(self._pick_documents)
        button_row.addWidget(self.add_docs_button)

        self.regenerate_button = QPushButton("Regenerate Draft from Workspace")
        self.regenerate_button.clicked.connect(self._regenerate_draft)
        button_row.addWidget(self.regenerate_button)

        self.open_workspace_button = QPushButton("Open Workspace")
        self.open_workspace_button.clicked.connect(self._open_workspace)
        button_row.addWidget(self.open_workspace_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        self.documents_list = QListWidget()
        layout.addWidget(self.documents_list)
        return widget

    def _build_review_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        split = QSplitter(Qt.Horizontal)
        self.sources_tabs = QTabWidget()
        split.addWidget(self.sources_tabs)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        self.draft_tabs = QTabWidget()
        self.resume_draft_view = QPlainTextEdit()
        self.resume_draft_view.setReadOnly(True)
        self.taxonomy_draft_view = QPlainTextEdit()
        self.taxonomy_draft_view.setReadOnly(True)
        self.warnings_view = QPlainTextEdit()
        self.warnings_view.setReadOnly(True)
        self.draft_tabs.addTab(self.resume_draft_view, "master_resume.json")
        self.draft_tabs.addTab(self.taxonomy_draft_view, "skills_taxonomy.json")
        self.draft_tabs.addTab(self.warnings_view, "Warnings")
        right_layout.addWidget(self.draft_tabs)

        controls = QHBoxLayout()
        self.confirm_draft_button = QPushButton("Confirm Draft as Canonical")
        self.confirm_draft_button.clicked.connect(self._confirm_draft)
        controls.addWidget(self.confirm_draft_button)
        controls.addStretch(1)
        right_layout.addLayout(controls)

        split.addWidget(right_panel)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        layout.addWidget(split)
        return widget

    def _build_tailor_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        form = QFormLayout()
        self.company_input = QLineEdit()
        form.addRow("Company", self.company_input)
        self.role_input = QLineEdit()
        form.addRow("Role", self.role_input)
        self.enable_pdf_checkbox = QCheckBox("Attempt PDF export with pandoc")
        form.addRow("", self.enable_pdf_checkbox)
        layout.addLayout(form)

        jd_label = QLabel("Paste Job Description")
        layout.addWidget(jd_label)
        self.jd_text_input = QPlainTextEdit()
        self.jd_text_input.setPlaceholderText("Paste the full job description here...")
        self.jd_text_input.setMinimumHeight(220)
        layout.addWidget(self.jd_text_input)

        run_row = QHBoxLayout()
        self.run_tailor_button = QPushButton("Generate Tailored Resume")
        self.run_tailor_button.clicked.connect(self._run_tailoring)
        run_row.addWidget(self.run_tailor_button)
        run_row.addStretch(1)
        layout.addLayout(run_row)

        self.tailoring_status = QLabel("")
        self.tailoring_status.setWordWrap(True)
        layout.addWidget(self.tailoring_status)
        return widget

    def _build_output_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        intro = QLabel("Generated artifacts appear here after a tailoring run. Expand each section to inspect the file content.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.output_summary = QLabel("No outputs generated yet.")
        self.output_summary.setWordWrap(True)
        layout.addWidget(self.output_summary)

        self.output_toolbox = QToolBox()
        layout.addWidget(self.output_toolbox)
        return widget

    def _build_history_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["Run Date", "Company", "Role", "Markdown", "Diff"])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table)
        return widget

    def _build_settings_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        workspace_label = QLabel(f"Workspace: {self.service.workspace.root}")
        workspace_label.setWordWrap(True)
        layout.addWidget(workspace_label)
        notes = QLabel(
            "Core workflow is local-only. Optional API-backed enhancements stay outside the critical path "
            "and are not required for first-run setup or tailoring."
        )
        notes.setWordWrap(True)
        layout.addWidget(notes)
        layout.addStretch(1)
        return widget

    def refresh_documents(self) -> None:
        self.documents_list.clear()
        for document in self.service.current_documents():
            item = QListWidgetItem(
                f"{Path(document.stored_path).name} | {document.document_type.upper()} | {document.last_imported_at}"
            )
            item.setToolTip("\n".join(document.warnings) if document.warnings else "No extraction warnings.")
            self.documents_list.addItem(item)

    def refresh_history(self) -> None:
        rows = self.service.load_history()
        self.history_table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            self.history_table.setItem(index, 0, QTableWidgetItem(row.run_date))
            self.history_table.setItem(index, 1, QTableWidgetItem(row.company))
            self.history_table.setItem(index, 2, QTableWidgetItem(row.role))
            self.history_table.setItem(index, 3, QTableWidgetItem(row.markdown_path))
            self.history_table.setItem(index, 4, QTableWidgetItem(row.diff_path))

    def refresh_from_draft(self) -> None:
        self.sources_tabs.clear()
        if self.current_draft is None:
            self.resume_draft_view.setPlainText("")
            self.taxonomy_draft_view.setPlainText("")
            self.warnings_view.setPlainText("No draft generated yet.")
            self.confirm_draft_button.setEnabled(False)
            self.run_tailor_button.setEnabled(self.service.workspace.is_initialized())
            return

        self.resume_draft_view.setPlainText(json.dumps(self.current_draft.resume_draft.to_dict(), indent=2))
        self.taxonomy_draft_view.setPlainText(json.dumps(self.current_draft.taxonomy_draft.to_dict(), indent=2))

        warning_lines = [f"[{item.level.upper()}] {item.message}" for item in self.current_draft.warnings]
        warning_lines.extend(f"[CONFLICT] {item}" for item in self.current_draft.conflicts)
        self.warnings_view.setPlainText("\n".join(warning_lines) or "No draft warnings.")

        for name, excerpt in self.current_draft.source_excerpts.items():
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            editor.setPlainText(excerpt)
            self.sources_tabs.addTab(editor, name)

        self.confirm_draft_button.setEnabled(True)
        self.run_tailor_button.setEnabled(self.service.workspace.is_initialized())

    def _pick_documents(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Select Resume Source Documents", "", "Resume Documents (*.docx *.pdf)")
        if not files:
            return
        self.statusBar().showMessage("Importing documents and generating draft...")
        worker = Worker(self.service.import_documents_and_generate_draft, files)
        worker.signals.result.connect(self._on_draft_ready)
        worker.signals.error.connect(self._on_worker_error)
        self.thread_pool.start(worker)

    def _regenerate_draft(self) -> None:
        self.statusBar().showMessage("Regenerating draft from workspace documents...")
        worker = Worker(self.service.regenerate_draft_from_workspace)
        worker.signals.result.connect(self._on_draft_ready)
        worker.signals.error.connect(self._on_worker_error)
        self.thread_pool.start(worker)

    def _on_draft_ready(self, draft: DraftGenerationResult) -> None:
        self.current_draft = draft
        self.refresh_documents()
        self.refresh_from_draft()
        self.statusBar().showMessage("Draft generation completed.", 5000)

    def _confirm_draft(self) -> None:
        try:
            result = self.service.confirm_current_draft()
        except Exception as exc:
            self._show_error(str(exc))
            return
        self.statusBar().showMessage(f"Draft confirmed at {result.canonical_resume_path}", 5000)
        self.refresh_from_draft()

    def _run_tailoring(self) -> None:
        if not self.service.workspace.is_initialized():
            self._show_error("Confirm a draft before generating tailored resumes.")
            return

        request = TailoringJobRequest(
            company=self.company_input.text().strip(),
            role=self.role_input.text().strip(),
            jd_text=self.jd_text_input.toPlainText().strip(),
            enable_pdf=self.enable_pdf_checkbox.isChecked(),
        )
        if not request.jd_text or not request.company or not request.role:
            self._show_error("Provide a pasted job description, company, and role.")
            return

        self.statusBar().showMessage("Running tailoring workflow...")
        worker = Worker(self.service.run_tailoring, request)
        worker.signals.result.connect(self._on_tailoring_ready)
        worker.signals.error.connect(self._on_worker_error)
        self.thread_pool.start(worker)

    def _on_tailoring_ready(self, result: TailoringJobResult) -> None:
        self.current_result = result
        lines = ["Tailoring completed. Open the Output tab to inspect generated files."]
        if result.warnings:
            lines.extend(result.warnings)
        self.tailoring_status.setText("\n".join(lines))
        self._populate_output_tab(result)
        self.refresh_history()
        self.tabs.setCurrentWidget(self.output_tab)
        self.statusBar().showMessage("Tailoring workflow completed.", 5000)

    def _populate_output_tab(self, result: TailoringJobResult) -> None:
        while self.output_toolbox.count():
            widget = self.output_toolbox.widget(0)
            self.output_toolbox.removeItem(0)
            if widget is not None:
                widget.deleteLater()

        self.output_summary.setText(
            f"Generated {len(result.artifacts)} artifact(s) for the latest tailoring run."
        )
        for artifact in result.artifacts:
            editor = QPlainTextEdit()
            editor.setReadOnly(True)
            editor.setPlainText(artifact.content)
            self.output_toolbox.addItem(editor, artifact.title)

    def _open_workspace(self) -> None:
        path = str(self.service.workspace.root)
        if hasattr(os, "startfile"):
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            self.statusBar().showMessage(path, 5000)

    def _on_worker_error(self, payload: str) -> None:
        self._show_error(payload)

    def _show_error(self, message: str) -> None:
        self.statusBar().showMessage("An error occurred.", 5000)
        QMessageBox.critical(self, "Resume Engine", message)


def run_desktop_app(service: ResumeAppService | None = None) -> int:  # pragma: no cover - GUI launcher
    app = QApplication.instance() or QApplication([])
    window = ResumeEngineWindow(service or ResumeAppService())
    window.show()
    return app.exec()
