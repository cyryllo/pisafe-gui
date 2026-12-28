#!/usr/bin/env python3
"""
PiSafe GUI – graficzny interfejs dla narzędzia pisafe
Wymagania: pip install PyQt5
Wymagane narzędzie: pisafe (w PATH, np. /usr/bin/pisafe z pakietu .deb)
"""

import sys
import os
import pty
import re
import shutil
import sqlite3
import subprocess
import json
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QFileDialog, QTextEdit,
    QTabWidget, QLineEdit, QMessageBox, QProgressBar, QFrame,
    QGroupBox, QSizePolicy, QInputDialog, QDialog, QDialogButtonBox,
    QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QCheckBox, QScrollArea, QToolButton,
    QSpinBox, QGridLayout, QRadioButton, QStackedWidget,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QPointF, QRectF
from PyQt5.QtGui import (
    QFont, QColor, QPalette, QIcon, QTextCursor, QPainter, QPen, QPixmap,
)

import db
import netboard
from translations import (
    LANGUAGES, DEFAULT_LANGUAGE, tr, set_language, get_language,
    get_saved_language, save_language, get_setting, save_setting,
)

set_language(get_saved_language() or DEFAULT_LANGUAGE)


def _read_version():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"


def _slugify(text):
    text = re.sub(r"\s+", "_", text.strip())
    text = re.sub(r"[^A-Za-z0-9_-]", "", text)
    return text or "x"


def _format_size(num_bytes):
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def _draw_arrow_left(p, s):
    p.drawPolyline(QPointF(s * 0.62, s * 0.2), QPointF(s * 0.3, s * 0.5), QPointF(s * 0.62, s * 0.8))


def _draw_arrow_right(p, s):
    p.drawPolyline(QPointF(s * 0.38, s * 0.2), QPointF(s * 0.7, s * 0.5), QPointF(s * 0.38, s * 0.8))


def _draw_arrow_up(p, s):
    p.drawPolyline(QPointF(s * 0.2, s * 0.62), QPointF(s * 0.5, s * 0.3), QPointF(s * 0.8, s * 0.62))


def _draw_new_folder(p, s):
    p.drawRoundedRect(QRectF(s * 0.15, s * 0.32, s * 0.7, s * 0.5), 2, 2)
    p.drawLine(QPointF(s * 0.5, s * 0.45), QPointF(s * 0.5, s * 0.72))
    p.drawLine(QPointF(s * 0.37, s * 0.585), QPointF(s * 0.63, s * 0.585))


def _draw_list_view(p, s):
    for frac in (0.28, 0.5, 0.72):
        p.drawLine(QPointF(s * 0.18, s * frac), QPointF(s * 0.82, s * frac))


def _draw_detail_view(p, s):
    for frac in (0.28, 0.5, 0.72):
        p.drawEllipse(QPointF(s * 0.22, s * frac), s * 0.04, s * 0.04)
        p.drawLine(QPointF(s * 0.36, s * frac), QPointF(s * 0.82, s * frac))


_DIALOG_ICON_DRAWERS = {
    "backButton": _draw_arrow_left,
    "forwardButton": _draw_arrow_right,
    "toParentButton": _draw_arrow_up,
    "newFolderButton": _draw_new_folder,
    "listModeButton": _draw_list_view,
    "detailModeButton": _draw_detail_view,
}


def _make_dialog_icon(draw_fn, size=18, color="#cdd6f4"):
    # Some desktop icon themes render the QFileDialog toolbar icons
    # (back/forward/up/new folder/view mode) in a dark color that's
    # invisible against our dark theme, so we draw our own instead.
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    draw_fn(p, size)
    p.end()
    return QIcon(pm)


APP_VERSION = _read_version()
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
PISAFE_BIN = shutil.which("pisafe") or "/usr/local/bin/pisafe"

VERIFY_SCRIPT = (
    'set -e\n'
    'SRC_HASH=$(pv "$1" | sha256sum | cut -d\' \' -f1)\n'
    'echo "SRC_HASH=$SRC_HASH"\n'
    'DST_HASH=$(head -c "$3" "$2" | pv -s "$3" | sha256sum | cut -d\' \' -f1)\n'
    'echo "DST_HASH=$DST_HASH"\n'
    'if [ "$SRC_HASH" = "$DST_HASH" ]; then echo "VERIFY_RESULT=MATCH"; '
    'else echo "VERIFY_RESULT=MISMATCH"; fi\n'
)

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', 'Ubuntu', sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #313244;
    background: #1e1e2e;
    border-radius: 6px;
}
QTabBar::tab {
    background: #181825;
    color: #a6adc8;
    padding: 10px 26px;
    min-width: 190px;
    border-radius: 4px;
    margin: 2px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background: #313244;
    color: #cba6f7;
}
QGroupBox {
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 12px;
    padding: 10px;
    color: #cba6f7;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
}
QPushButton:hover { background-color: #45475a; }
QPushButton:pressed { background-color: #585b70; }
QPushButton#btn_flash {
    background-color: #a6e3a1;
    color: #1e1e2e;
    font-weight: bold;
    font-size: 14px;
    padding: 10px 24px;
}
QPushButton#btn_flash:hover { background-color: #94e2a0; }
QPushButton#btn_flash:disabled { background-color: #313244; color: #6c7086; }
QPushButton#btn_backup {
    background-color: #89b4fa;
    color: #1e1e2e;
    font-weight: bold;
    font-size: 14px;
    padding: 10px 24px;
}
QPushButton#btn_backup:hover { background-color: #74c7ec; }
QPushButton#btn_backup:disabled { background-color: #313244; color: #6c7086; }
QPushButton#btn_erase {
    background-color: #f38ba8;
    color: #1e1e2e;
    font-weight: bold;
}
QPushButton#btn_erase:hover { background-color: #eba0ac; }
QPushButton#btn_erase:disabled { background-color: #313244; color: #6c7086; }
QPushButton#btn_stop {
    background-color: #f38ba8;
    color: #1e1e2e;
    font-weight: bold;
}
QPushButton#btn_stop:hover { background-color: #eba0ac; }
QPushButton#btn_stop:disabled { background-color: #313244; color: #6c7086; }
QPushButton#btn_result_ok, QPushButton#btn_result_ok:disabled {
    background-color: #a6e3a1;
    color: #1e1e2e;
    font-weight: bold;
}
QPushButton#btn_result_fail, QPushButton#btn_result_fail:disabled {
    background-color: #f38ba8;
    color: #1e1e2e;
    font-weight: bold;
}
QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
}
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    selection-background-color: #45475a;
}
QLineEdit {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
}
QRadioButton::indicator {
    width: 12px;
    height: 12px;
    border: 2px solid #6c7086;
    border-radius: 8px;
    background-color: #313244;
}
QRadioButton::indicator:checked {
    border-color: #cba6f7;
    background-color: #cba6f7;
}
QTextEdit {
    background-color: #11111b;
    color: #a6e3a1;
    border: 1px solid #313244;
    border-radius: 6px;
    font-family: 'Courier New', monospace;
    font-size: 12px;
}
QProgressBar {
    background-color: #313244;
    color: #cdd6f4;
    border: none;
    border-radius: 6px;
    height: 18px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #cba6f7;
    border-radius: 6px;
}
QLabel#lbl_title {
    color: #cba6f7;
    font-size: 18px;
    font-weight: bold;
}
QLabel#lbl_subtitle {
    color: #6c7086;
    font-size: 11px;
}
QLabel#lbl_version {
    color: #45475a;
    font-size: 10px;
}
"""

class WorkerThread(QThread):
    output = pyqtSignal(str)
    progress = pyqtSignal(int)
    finished = pyqtSignal(bool, str)

    def __init__(self, cmd, parent=None):
        super().__init__(parent)
        self.cmd = cmd
        self.proc = None
        self.popen_options = {}

    def _handle_chunk(self, text):
        if not text:
            return
        self.output.emit(text + "\n")
        if "%" in text:
            for tok in text.split():
                tok = tok.strip("%")
                if tok.isdigit():
                    self.progress.emit(int(tok))
                    break

    def run(self):
        # Tools like `pv` only print progress if their stderr looks like a
        # real terminal, so the child runs attached to a pty instead of a
        # plain pipe.
        self.output.emit(f"$ {' '.join(self.cmd)}\n")
        master_fd, slave_fd = -1, -1
        try:
            master_fd, slave_fd = pty.openpty()
            self.proc = subprocess.Popen(
                self.cmd, stdout=slave_fd, stderr=slave_fd, close_fds=True,
                stdin=subprocess.DEVNULL if self.popen_options else None,
                **self.popen_options
            )
            os.close(slave_fd)
            slave_fd = -1

            buf = ""
            while True:
                try:
                    chunk = os.read(master_fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk.decode("utf-8", errors="replace")
                while True:
                    idx_candidates = [i for i in (buf.find("\n"), buf.find("\r")) if i != -1]
                    if not idx_candidates:
                        break
                    idx = min(idx_candidates)
                    piece, buf = buf[:idx], buf[idx + 1:]
                    self._handle_chunk(piece)
            self._handle_chunk(buf)

            self.proc.wait()
            ok = self.proc.returncode == 0
            self.finished.emit(ok, tr("worker_success") if ok else tr("worker_error", code=self.proc.returncode))
        except Exception as e:
            self.finished.emit(False, str(e))
        finally:
            for fd in (master_fd, slave_fd):
                if fd != -1:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    def stop(self):
        if self.proc:
            self.proc.terminate()


class BoardWorker(WorkerThread):
    """Runs netflash: its "@netflash" lines become events, the rest is logged."""
    event = pyqtSignal(dict)

    def __init__(self, cmd, password, parent=None):
        super().__init__(cmd, parent)
        self.env = netboard.environment(password)
        # Own session, so that Stop reaches ssh and python too.
        self.popen_options = {"env": self.env, "start_new_session": True}

    def _handle_chunk(self, text):
        data = netboard.parse_line(text)
        if data is not None:
            self.event.emit(data)
        elif text.strip():
            self.output.emit(text + "\n")

    def stop(self):
        if self.proc:
            netboard.stop_group(self.proc)


class VersionNameDialog(QDialog):
    def __init__(self, project_name, suggested_label, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("version_dialog_title"))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("version_dialog_project_label", name=project_name)))

        lay.addWidget(QLabel(tr("version_dialog_label_field")))
        self.label_edit = QLineEdit(suggested_label)
        lay.addWidget(self.label_edit)

        lay.addWidget(QLabel(tr("version_dialog_notes_field")))
        self.notes_edit = QLineEdit()
        lay.addWidget(self.notes_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def values(self):
        return self.label_edit.text().strip(), self.notes_edit.text().strip()


class PruneDialog(QDialog):
    """Pick a cleanup rule for a project's old versions, with a live preview."""

    def __init__(self, project_id, project_name, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.setWindowTitle(tr("prune_dialog_title"))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("prune_dialog_project_label", name=project_name)))

        grid = QGridLayout()
        self.keep_check = QCheckBox(tr("prune_keep_newest"))
        self.keep_check.setChecked(True)
        self.keep_spin = QSpinBox()
        self.keep_spin.setRange(1, 999)
        self.keep_spin.setValue(3)
        self.age_check = QCheckBox(tr("prune_older_than"))
        self.age_spin = QSpinBox()
        self.age_spin.setRange(1, 9999)
        self.age_spin.setValue(90)
        grid.addWidget(self.keep_check, 0, 0)
        grid.addWidget(self.keep_spin, 0, 1)
        grid.addWidget(self.age_check, 1, 0)
        grid.addWidget(self.age_spin, 1, 1)
        lay.addLayout(grid)

        self.files_check = QCheckBox(tr("prune_delete_files"))
        lay.addWidget(self.files_check)

        self.preview = QLabel()
        self.preview.setStyleSheet("color: #f9e2af; font-weight: bold;")
        lay.addWidget(self.preview)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)

        for w in (self.keep_check, self.age_check):
            w.toggled.connect(self._update_preview)
        for w in (self.keep_spin, self.age_spin):
            w.valueChanged.connect(self._update_preview)
        self._update_preview()

    def selected_images(self):
        if not self.keep_check.isChecked() and not self.age_check.isChecked():
            return []
        return db.images_to_prune(
            self.project_id,
            keep_newest=self.keep_spin.value() if self.keep_check.isChecked() else None,
            older_than_days=self.age_spin.value() if self.age_check.isChecked() else None,
        )

    def _update_preview(self, *_):
        self.keep_spin.setEnabled(self.keep_check.isChecked())
        self.age_spin.setEnabled(self.age_check.isChecked())
        n = len(self.selected_images())
        self.preview.setText(tr("prune_preview", n=n))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(n > 0)

    def delete_files(self):
        return self.files_check.isChecked()


class PiSafeGUI(QMainWindow):
    MAX_FLASH_TARGETS = 8

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("window_title"))
        self.setMinimumSize(1020, 980)
        self.worker = None
        self._finalizing = False
        self._active_project = None
        self._pending_db_entry = None
        self._pending_verify = None
        self._verifying = False
        self._checking_image = False
        self._expected_image_hash = None
        self._hashing_image_id = None
        self._last_output_lines = []
        self.target_rows = []
        self.multi_jobs = []
        self._board_scan = None
        self._board_info = {}
        self._board_task = None       # None, "info" or "flash"
        self._board_flash_after_info = False
        self._board_can_stop = True
        self._board_write_started = False
        self._build_ui()
        self.refresh_disks()
        self.refresh_projects()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        ico = QLabel("🫐")
        ico.setFont(QFont("Segoe UI Emoji", 26))
        title_col = QVBoxLayout()
        lbl_t = QLabel(tr("window_title"))
        lbl_t.setObjectName("lbl_title")
        lbl_s = QLabel(tr("subtitle"))
        lbl_s.setObjectName("lbl_subtitle")
        title_col.addWidget(lbl_t)
        title_col.addWidget(lbl_s)
        hdr.addWidget(ico)
        hdr.addSpacing(8)
        hdr.addLayout(title_col)
        hdr.addStretch()
        hdr.addWidget(QLabel(tr("language_label")))
        self.lang_combo = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_combo.addItem(name, code)
        idx = self.lang_combo.findData(get_language())
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)
        self.lang_combo.currentIndexChanged.connect(self.change_language)
        hdr.addWidget(self.lang_combo)
        root.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #313244;")
        root.addWidget(sep)

        self.tabs = QTabWidget()
        self.tab_flash = self._tab_flash()
        self.tabs.addTab(self.tab_flash, tr("tab_flash"))
        self.tabs.addTab(self._tab_backup(), tr("tab_backup"))
        self.tabs.addTab(self._tab_versions(), tr("tab_versions"))
        self.tabs.addTab(self._tab_list(), tr("tab_list"))
        root.addWidget(self.tabs, 1)

        grp_log = QGroupBox(tr("grp_logs"))
        log_lay = QVBoxLayout(grp_log)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(140)
        log_lay.addWidget(self.log)

        bar_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.btn_stop = QPushButton(tr("btn_stop"))
        self.btn_stop.setObjectName("btn_stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_task)
        bar_row.addWidget(self.progress, 1)
        bar_row.addWidget(self.btn_stop)
        log_lay.addLayout(bar_row)

        btn_clear = QPushButton(tr("btn_clear_logs"))
        btn_clear.clicked.connect(self.log.clear)
        log_lay.addWidget(btn_clear)
        root.addWidget(grp_log)

        lbl_version = QLabel(f"v{APP_VERSION}")
        lbl_version.setObjectName("lbl_version")
        root.addWidget(lbl_version, 0, Qt.AlignRight)

    def _tab_flash(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        grp = QGroupBox(tr("grp_flash_image"))
        gl = QVBoxLayout(grp)
        row = QHBoxLayout()
        self.flash_img_path = QLineEdit()
        self.flash_img_path.setPlaceholderText(tr("flash_img_placeholder"))
        btn_browse = QPushButton(tr("btn_browse"))
        btn_browse.clicked.connect(self.browse_image)
        self.btn_check_image = QPushButton(tr("btn_check_image"))
        self.btn_check_image.clicked.connect(self.check_image)
        row.addWidget(self.flash_img_path, 1)
        row.addWidget(btn_browse)
        row.addWidget(self.btn_check_image)
        gl.addLayout(row)
        lay.addWidget(grp)

        target_row = QHBoxLayout()
        self.radio_disk = QRadioButton(tr("target_is_disk"))
        self.radio_board = QRadioButton(tr("target_is_board"))
        self.radio_disk.setChecked(True)
        self.radio_board.toggled.connect(self._on_target_kind_changed)
        target_row.addWidget(QLabel(tr("label_target_kind")))
        target_row.addWidget(self.radio_disk)
        target_row.addWidget(self.radio_board)
        target_row.addStretch()
        lay.addLayout(target_row)

        grp2 = QGroupBox(tr("grp_flash_target"))
        gl2 = QVBoxLayout(grp2)

        self.targets_container = QWidget()
        self.targets_layout = QVBoxLayout(self.targets_container)
        self.targets_layout.setContentsMargins(0, 0, 0, 0)
        self.targets_layout.setSpacing(4)
        targets_scroll = QScrollArea()
        targets_scroll.setWidgetResizable(True)
        targets_scroll.setWidget(self.targets_container)
        targets_scroll.setMaximumHeight(130)
        targets_scroll.setFrameShape(QFrame.NoFrame)
        gl2.addWidget(targets_scroll)

        targets_btn_row = QHBoxLayout()
        self.btn_add_target = QPushButton(tr("btn_add_target"))
        self.btn_add_target.clicked.connect(self._add_target_row)
        btn_refresh1 = QPushButton(tr("btn_refresh_disks"))
        btn_refresh1.clicked.connect(self.refresh_disks)
        targets_btn_row.addWidget(self.btn_add_target)
        targets_btn_row.addWidget(btn_refresh1)
        targets_btn_row.addStretch()
        gl2.addLayout(targets_btn_row)

        lbl_warn = QLabel(tr("flash_warning"))
        lbl_warn.setStyleSheet("color: #f38ba8; font-weight: bold;")
        gl2.addWidget(lbl_warn)
        self.verify_checkbox = QCheckBox(tr("verify_checkbox_label"))
        gl2.addWidget(self.verify_checkbox)
        self.target_stack = QStackedWidget()
        self.target_stack.addWidget(grp2)
        self.target_stack.addWidget(self._board_group())
        lay.addWidget(self.target_stack)

        self._add_target_row()

        self.grp_multi_progress = QGroupBox(tr("grp_multi_progress"))
        self.grp_multi_progress.setVisible(False)
        gl3 = QVBoxLayout(self.grp_multi_progress)
        self.multi_progress_container = QWidget()
        self.multi_progress_layout = QVBoxLayout(self.multi_progress_container)
        self.multi_progress_layout.setContentsMargins(0, 0, 0, 0)
        self.multi_progress_layout.setSpacing(4)
        multi_scroll = QScrollArea()
        multi_scroll.setWidgetResizable(True)
        multi_scroll.setWidget(self.multi_progress_container)
        multi_scroll.setMaximumHeight(130)
        multi_scroll.setFrameShape(QFrame.NoFrame)
        gl3.addWidget(multi_scroll)
        self.btn_stop_multi = QPushButton(tr("btn_stop_multi"))
        self.btn_stop_multi.setEnabled(False)
        self.btn_stop_multi.clicked.connect(self.stop_multi_flash)
        gl3.addWidget(self.btn_stop_multi, 0, Qt.AlignRight)
        lay.addWidget(self.grp_multi_progress)

        lay.addStretch()
        self.btn_flash = QPushButton(tr("btn_flash"))
        self.btn_flash.setObjectName("btn_flash")
        self.btn_flash.clicked.connect(self.do_flash)
        lay.addWidget(self.btn_flash, 0, Qt.AlignRight)
        return w

    def _board_group(self):
        grp = QGroupBox(tr("grp_board"))
        gl = QGridLayout(grp)
        self.board_address = QComboBox()
        self.board_address.setEditable(True)
        self.board_address.setInsertPolicy(QComboBox.NoInsert)
        self.board_address.lineEdit().setPlaceholderText(tr("board_address_placeholder"))
        self.board_address.setEditText(get_setting("board_address", ""))
        self.btn_find_boards = QPushButton(tr("btn_find_boards"))
        self.btn_find_boards.clicked.connect(self.find_boards)
        self.board_user = QLineEdit(get_setting("board_user", "root"))
        self.board_password = QLineEdit()
        self.board_password.setEchoMode(QLineEdit.Password)
        self.board_password.setPlaceholderText(tr("board_password_placeholder"))
        self.board_key = QLineEdit(get_setting("board_key", ""))
        self.board_key.setPlaceholderText(tr("board_key_placeholder"))
        btn_key = QPushButton(tr("btn_browse"))
        btn_key.clicked.connect(self.browse_board_key)
        self.btn_check_board = QPushButton(tr("btn_check_board"))
        self.btn_check_board.clicked.connect(self.check_board)

        gl.addWidget(QLabel(tr("label_board_address")), 0, 0)
        gl.addWidget(self.board_address, 0, 1, 1, 3)
        gl.addWidget(self.btn_find_boards, 0, 4)
        gl.addWidget(QLabel(tr("label_board_user")), 1, 0)
        gl.addWidget(self.board_user, 1, 1)
        gl.addWidget(QLabel(tr("label_board_password")), 1, 2)
        gl.addWidget(self.board_password, 1, 3)
        gl.addWidget(self.btn_check_board, 1, 4)
        gl.addWidget(QLabel(tr("label_board_key")), 2, 0)
        gl.addWidget(self.board_key, 2, 1, 1, 3)
        gl.addWidget(btn_key, 2, 4)
        self.lbl_board = QLabel(tr("board_hint"))
        self.lbl_board.setWordWrap(True)
        # Room for the longest text (board, system, card, Wi-Fi note), so the
        # layout doesn't cut it off when the hint is replaced.
        self.lbl_board.setMinimumHeight(self.lbl_board.fontMetrics().lineSpacing() * 5)
        self.lbl_board.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        gl.addWidget(self.lbl_board, 3, 0, 1, 5)
        warn = QLabel(tr("board_warning"))
        warn.setWordWrap(True)
        warn.setStyleSheet("color: #f38ba8; font-weight: bold;")
        gl.addWidget(warn, 4, 0, 1, 5)
        gl.setColumnStretch(1, 1)
        gl.setColumnStretch(3, 1)
        for w in (self.board_user, self.board_key, self.board_password):
            w.textChanged.connect(self._forget_board)
        self.board_address.editTextChanged.connect(self._forget_board)
        return grp

    def _tab_backup(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        grp = QGroupBox(tr("grp_backup_source"))
        gl = QVBoxLayout(grp)
        row = QHBoxLayout()
        self.backup_disk_combo = QComboBox()
        self.backup_disk_combo.setMinimumWidth(300)
        row.addWidget(QLabel(tr("label_disk")))
        row.addWidget(self.backup_disk_combo, 1)
        btn_refresh2 = QPushButton(tr("btn_refresh_disks"))
        btn_refresh2.clicked.connect(self.refresh_disks)
        row.addWidget(btn_refresh2)
        gl.addLayout(row)
        lay.addWidget(grp)

        grp_proj = QGroupBox(tr("grp_backup_project"))
        gl_proj = QHBoxLayout(grp_proj)
        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(260)
        self.project_combo.currentIndexChanged.connect(self.on_project_combo_changed)
        gl_proj.addWidget(self.project_combo, 1)
        btn_new_project = QPushButton(tr("btn_new_project"))
        btn_new_project.clicked.connect(self.add_project)
        gl_proj.addWidget(btn_new_project)
        lay.addWidget(grp_proj)

        grp2 = QGroupBox(tr("grp_backup_output"))
        gl2 = QVBoxLayout(grp2)
        row_dir = QHBoxLayout()
        self.backup_dir = QLineEdit(os.path.expanduser("~"))
        btn_dir = QPushButton(tr("btn_dir"))
        btn_dir.clicked.connect(self.browse_out_dir)
        row_dir.addWidget(QLabel(tr("label_dir")))
        row_dir.addWidget(self.backup_dir, 1)
        row_dir.addWidget(btn_dir)
        gl2.addLayout(row_dir)

        row_name = QHBoxLayout()
        self.backup_name = QLineEdit(f"backup_{datetime.now().strftime('%Y%m%d_%H%M')}")
        row_name.addWidget(QLabel(tr("label_filename")))
        row_name.addWidget(self.backup_name, 1)
        gl2.addLayout(row_name)

        row_fmt = QHBoxLayout()
        self.backup_fmt = QComboBox()
        self.backup_fmt.addItems([".img", ".iso", ".zip", ".gz", ".xz", ".zst"])
        row_fmt.addWidget(QLabel(tr("label_compression")))
        row_fmt.addWidget(self.backup_fmt)
        row_fmt.addStretch()
        gl2.addLayout(row_fmt)
        self.backup_hash_checkbox = QCheckBox(tr("backup_hash_checkbox"))
        self.backup_hash_checkbox.setChecked(True)
        gl2.addWidget(self.backup_hash_checkbox)
        lay.addWidget(grp2)

        lay.addStretch()
        self.btn_backup = QPushButton(tr("btn_backup"))
        self.btn_backup.setObjectName("btn_backup")
        self.btn_backup.clicked.connect(self.do_backup)
        lay.addWidget(self.btn_backup, 0, Qt.AlignRight)
        return w

    def _tab_list(self):
        w = QWidget()
        lay = QVBoxLayout(w)

        grp_tools = QGroupBox(tr("grp_disk_tools"))
        gl_tools = QVBoxLayout(grp_tools)
        row_disk = QHBoxLayout()
        self.tools_disk_combo = QComboBox()
        self.tools_disk_combo.setMinimumWidth(300)
        row_disk.addWidget(QLabel(tr("label_disk")))
        row_disk.addWidget(self.tools_disk_combo, 1)
        btn_refresh3 = QPushButton(tr("btn_refresh_disks"))
        btn_refresh3.clicked.connect(self.refresh_disks)
        row_disk.addWidget(btn_refresh3)
        gl_tools.addLayout(row_disk)

        lbl_erase_warn = QLabel(tr("erase_warning"))
        lbl_erase_warn.setStyleSheet("color: #f38ba8; font-weight: bold;")
        gl_tools.addWidget(lbl_erase_warn)

        row_erase = QHBoxLayout()
        self.erase_fmt_combo = QComboBox()
        self.erase_fmt_combo.addItems(["fat32", "exfat", "ntfs", "ext4"])
        row_erase.addWidget(QLabel(tr("label_format")))
        row_erase.addWidget(self.erase_fmt_combo)
        self.btn_erase = QPushButton(tr("btn_erase"))
        self.btn_erase.setObjectName("btn_erase")
        self.btn_erase.clicked.connect(self.do_erase)
        row_erase.addWidget(self.btn_erase)
        row_erase.addStretch()
        gl_tools.addLayout(row_erase)
        lay.addWidget(grp_tools)

        self.list_output = QTextEdit()
        self.list_output.setReadOnly(True)
        lay.addWidget(self.list_output)
        btn = QPushButton(tr("btn_refresh_list"))
        btn.clicked.connect(self.show_disk_list)
        lay.addWidget(btn)
        QTimer.singleShot(500, self.show_disk_list)
        return w

    def _tab_versions(self):
        w = QWidget()
        lay = QHBoxLayout(w)

        grp_proj = QGroupBox(tr("grp_projects"))
        gl_proj = QVBoxLayout(grp_proj)
        self.projects_list = QListWidget()
        self.projects_list.currentItemChanged.connect(lambda *_: self.refresh_images_table())
        gl_proj.addWidget(self.projects_list, 1)
        proj_btn_row = QHBoxLayout()
        btn_new = QPushButton(tr("btn_new_project"))
        btn_new.clicked.connect(self.add_project)
        btn_del_proj = QPushButton(tr("btn_delete_project"))
        btn_del_proj.clicked.connect(self.delete_selected_project)
        proj_btn_row.addWidget(btn_new)
        proj_btn_row.addWidget(btn_del_proj)
        gl_proj.addLayout(proj_btn_row)
        lay.addWidget(grp_proj, 1)

        grp_img = QGroupBox(tr("grp_images"))
        gl_img = QVBoxLayout(grp_img)
        self.images_table = QTableWidget(0, 7)
        self.images_table.setHorizontalHeaderLabels([
            tr("col_version"), tr("col_file"), tr("col_date"),
            tr("col_size"), tr("col_source_disk"), tr("col_sha256"), tr("col_notes"),
        ])
        self.images_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.images_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.images_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        gl_img.addWidget(self.images_table, 1)
        self.lbl_project_usage = QLabel()
        self.lbl_project_usage.setStyleSheet("color: #a6adc8; font-weight: normal;")
        gl_img.addWidget(self.lbl_project_usage)
        img_btn_row = QHBoxLayout()
        btn_flash_version = QPushButton(tr("btn_flash_version"))
        btn_flash_version.clicked.connect(self.flash_selected_image)
        btn_open_folder = QPushButton(tr("btn_open_folder"))
        btn_open_folder.clicked.connect(self.open_project_folder)
        btn_refresh_img = QPushButton(tr("btn_refresh_images"))
        btn_refresh_img.clicked.connect(self.refresh_images_table)
        img_btn_row.addWidget(btn_flash_version)
        img_btn_row.addWidget(btn_open_folder)
        img_btn_row.addWidget(btn_refresh_img)
        img_btn_row.addStretch()
        gl_img.addLayout(img_btn_row)

        img_btn_row2 = QHBoxLayout()
        btn_prune = QPushButton(tr("btn_prune"))
        btn_prune.clicked.connect(self.prune_project_images)
        btn_del_img = QPushButton(tr("btn_delete_entry"))
        btn_del_img.clicked.connect(self.delete_selected_image)
        img_btn_row2.addWidget(btn_prune)
        img_btn_row2.addWidget(btn_del_img)
        img_btn_row2.addStretch()
        gl_img.addLayout(img_btn_row2)
        lay.addWidget(grp_img, 3)

        return w

    def _add_target_row(self):
        if len(self.target_rows) >= self.MAX_FLASH_TARGETS:
            return
        row_widget = QWidget()
        row_lay = QHBoxLayout(row_widget)
        row_lay.setContentsMargins(0, 0, 0, 0)
        combo = QComboBox()
        combo.setMinimumWidth(260)
        combo.addItems(getattr(self, "_disk_cache", []))
        btn_remove = QPushButton("-")
        btn_remove.setFixedWidth(30)
        btn_remove.clicked.connect(lambda: self._remove_target_row(row_widget))
        row_lay.addWidget(QLabel(tr("label_disk")))
        row_lay.addWidget(combo, 1)
        row_lay.addWidget(btn_remove)
        self.targets_layout.addWidget(row_widget)
        self.target_rows.append({"widget": row_widget, "combo": combo, "remove_btn": btn_remove})
        self._update_target_row_buttons()

    def _remove_target_row(self, row_widget):
        entry = next((e for e in self.target_rows if e["widget"] is row_widget), None)
        if not entry or len(self.target_rows) <= 1:
            return
        self.target_rows.remove(entry)
        row_widget.setParent(None)
        row_widget.deleteLater()
        self._update_target_row_buttons()

    def _update_target_row_buttons(self):
        self.btn_add_target.setEnabled(len(self.target_rows) < self.MAX_FLASH_TARGETS)
        only_one = len(self.target_rows) <= 1
        for entry in self.target_rows:
            entry["remove_btn"].setEnabled(not only_one)

    def change_language(self, index):
        code = self.lang_combo.itemData(index)
        if code and code != get_language():
            save_language(code)
            QMessageBox.information(self, tr("restart_required_title"), tr("restart_required_text"))
            os.execv(sys.executable, [sys.executable] + sys.argv)

    def _sized_dialog(self, dlg):
        # The native file dialog can come back oddly sized/clipped on some
        # desktop environments, so we use Qt's own dialog, size it ourselves
        # with a margin from the screen edges, and center it.
        dlg.setOption(QFileDialog.DontUseNativeDialog, True)
        screen = QApplication.primaryScreen().availableGeometry()
        margin = 40
        w = min(900, screen.width() - 2 * margin)
        h = min(600, screen.height() - 2 * margin)
        dlg.resize(w, h)
        dlg.move(screen.center().x() - w // 2, screen.center().y() - h // 2)
        if dlg.layout():
            dlg.layout().setContentsMargins(14, 14, 14, 14)
            dlg.layout().setSpacing(8)
        for name, draw_fn in _DIALOG_ICON_DRAWERS.items():
            btn = dlg.findChild(QToolButton, name)
            if btn:
                btn.setIcon(_make_dialog_icon(draw_fn))
        return dlg

    def _pick_open_file(self, title, directory, filter_):
        dlg = self._sized_dialog(QFileDialog(self, title, directory, filter_))
        dlg.setFileMode(QFileDialog.ExistingFile)
        if dlg.exec_() == QDialog.Accepted and dlg.selectedFiles():
            return dlg.selectedFiles()[0]
        return ""

    def _pick_directory(self, title, directory):
        dlg = self._sized_dialog(QFileDialog(self, title, directory))
        dlg.setFileMode(QFileDialog.Directory)
        dlg.setOption(QFileDialog.ShowDirsOnly, True)
        if dlg.exec_() == QDialog.Accepted and dlg.selectedFiles():
            return dlg.selectedFiles()[0]
        return ""

    def browse_image(self):
        path = self._pick_open_file(
            tr("dlg_choose_image_title"), os.path.expanduser("~"), tr("dlg_choose_image_filter")
        )
        if path:
            self.flash_img_path.setText(path)

    def browse_out_dir(self):
        d = self._pick_directory(tr("dlg_choose_dir_title"), self.backup_dir.text())
        if d:
            self.backup_dir.setText(d)

    def refresh_projects(self):
        projects = db.list_projects()
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        self.project_combo.addItem(tr("project_combo_none"), None)
        for p in projects:
            self.project_combo.addItem(p["name"], p["id"])
        self.project_combo.blockSignals(False)

        current_proj_id = None
        current_item = self.projects_list.currentItem()
        if current_item:
            current_proj_id = current_item.data(Qt.UserRole)
        self.projects_list.clear()
        for p in projects:
            item = QListWidgetItem(self._project_list_label(p["name"], db.project_usage(p["id"])))
            item.setData(Qt.UserRole, p["id"])
            self.projects_list.addItem(item)
            if p["id"] == current_proj_id:
                self.projects_list.setCurrentItem(item)

    def on_project_combo_changed(self, index):
        project_id = self.project_combo.itemData(index)
        if project_id is None:
            self._active_project = None
            return
        project = db.get_project(project_id)
        suggested = db.next_version_label(project_id)
        dlg = VersionNameDialog(project["name"], suggested, self)
        if dlg.exec_() != QDialog.Accepted:
            self.project_combo.blockSignals(True)
            self.project_combo.setCurrentIndex(0)
            self.project_combo.blockSignals(False)
            self._active_project = None
            return
        label, notes = dlg.values()
        if not label:
            label = suggested
        self.backup_dir.setText(project["folder"])
        self.backup_name.setText(f"{_slugify(project['name'])}_{_slugify(label)}")
        self._active_project = {
            "id": project_id, "version_label": label, "notes": notes or None,
        }

    def add_project(self):
        name, ok = QInputDialog.getText(self, tr("new_project_title"), tr("new_project_name_label"))
        if not ok or not name.strip():
            return
        folder = self._pick_directory(tr("new_project_folder_title"), os.path.expanduser("~"))
        if not folder:
            return
        try:
            db.create_project(name.strip(), folder)
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, tr("error_title"), tr("project_name_exists"))
            return
        self.refresh_projects()

    def _selected_project_id(self):
        item = self.projects_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def delete_selected_project(self):
        project_id = self._selected_project_id()
        if project_id is None:
            QMessageBox.warning(self, tr("error_title"), tr("no_project_selected"))
            return
        project = db.get_project(project_id)
        ret = QMessageBox.question(
            self, tr("confirm_delete_project_title"),
            tr("confirm_delete_project_text", name=project["name"]),
            QMessageBox.Yes | QMessageBox.No
        )
        if ret != QMessageBox.Yes:
            return
        db.delete_project(project_id)
        self.refresh_projects()
        self.images_table.setRowCount(0)
        self._update_project_usage(None)

    def _project_list_label(self, name, usage):
        if not usage["count"]:
            return name
        return f"{name}  ({_format_size(usage['total_bytes'])})"

    def _update_project_usage(self, project_id):
        if project_id is None:
            self.lbl_project_usage.setText("")
            return
        project = db.get_project(project_id)
        usage = db.project_usage(project_id)
        parts = [tr("project_usage", size=_format_size(usage["total_bytes"]), n=usage["count"])]
        if usage["missing"]:
            parts.append(tr("project_usage_missing", n=usage["missing"]))
        try:
            free = shutil.disk_usage(project["folder"]).free
            parts.append(tr("project_usage_free", size=_format_size(free)))
        except OSError:
            pass
        self.lbl_project_usage.setText("  ·  ".join(parts))
        item = self.projects_list.currentItem()
        if item and item.data(Qt.UserRole) == project_id:
            item.setText(self._project_list_label(project["name"], usage))

    def refresh_images_table(self):
        project_id = self._selected_project_id()
        self.images_table.setRowCount(0)
        self._update_project_usage(project_id)
        if project_id is None:
            return
        for row, img in enumerate(db.list_images(project_id)):
            self.images_table.insertRow(row)
            size = img["size_bytes"]
            size_str = f"{size / (1024 * 1024):.1f} MB" if size else ""
            sha = img["sha256"] or ""
            values = [
                img["version_label"], img["file_path"], img["created_at"],
                size_str, img["source_disk"] or "", sha[:12] + ("…" if sha else ""),
                img["notes"] or "",
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col == 0:
                    item.setData(Qt.UserRole, img["id"])
                elif col == 5 and sha:
                    item.setToolTip(sha)
                self.images_table.setItem(row, col, item)

    def open_project_folder(self):
        project_id = self._selected_project_id()
        if project_id is None:
            QMessageBox.warning(self, tr("error_title"), tr("no_project_selected"))
            return
        project = db.get_project(project_id)
        if not os.path.isdir(project["folder"]):
            QMessageBox.warning(self, tr("error_title"), tr("project_folder_missing", folder=project["folder"]))
            return
        subprocess.Popen(["xdg-open", project["folder"]])

    def flash_selected_image(self):
        row = self.images_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, tr("error_title"), tr("no_image_selected"))
            return
        path = self.images_table.item(row, 1).text()
        if not os.path.isfile(path):
            QMessageBox.warning(self, tr("error_title"), tr("image_file_missing", path=path))
            return
        self.flash_img_path.setText(path)
        self.tabs.setCurrentWidget(self.tab_flash)
        self.log_line(tr("flash_version_selected", path=path), "#89b4fa")

    def prune_project_images(self):
        project_id = self._selected_project_id()
        if project_id is None:
            QMessageBox.warning(self, tr("error_title"), tr("no_project_selected"))
            return
        project = db.get_project(project_id)
        dlg = PruneDialog(project_id, project["name"], self)
        if dlg.exec_() != QDialog.Accepted:
            return
        images = dlg.selected_images()
        if not images:
            return
        delete_files = dlg.delete_files()
        labels = "\n".join(
            f"• {img['version_label']}  ({img['created_at']})" for img in images[:15]
        )
        if len(images) > 15:
            labels += f"\n… (+{len(images) - 15})"
        key = "prune_confirm_text_files" if delete_files else "prune_confirm_text"
        ret = QMessageBox.warning(
            self, tr("prune_confirm_title"), tr(key, n=len(images), labels=labels),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ret != QMessageBox.Yes:
            return
        failed = []
        for img in images:
            if not db.delete_image(img["id"], delete_file=delete_files):
                failed.append(img["file_path"])
        self.log_line(tr("prune_done", n=len(images)), "#a6e3a1")
        if failed:
            self.log_line(
                tr("prune_file_errors", n=len(failed), files=", ".join(failed)), "#f9e2af"
            )
        self.refresh_images_table()

    def delete_selected_image(self):
        row = self.images_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, tr("error_title"), tr("no_image_selected"))
            return
        image_id = self.images_table.item(row, 0).data(Qt.UserRole)

        box = QMessageBox(self)
        box.setWindowTitle(tr("confirm_delete_image_title"))
        box.setText(tr("confirm_delete_image_text"))
        btn_only = box.addButton(tr("btn_delete_entry_only"), QMessageBox.AcceptRole)
        btn_with_file = box.addButton(tr("btn_delete_entry_and_file"), QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.exec_()
        clicked = box.clickedButton()
        if clicked == btn_only:
            db.delete_image(image_id, delete_file=False)
        elif clicked == btn_with_file:
            db.delete_image(image_id, delete_file=True)
        else:
            return
        self.refresh_images_table()

    def _get_system_disks(self):
        system_devs = set()
        try:
            out = subprocess.check_output(
                ["lsblk", "-o", "NAME,MOUNTPOINT", "--json"], text=True
            )
            data = json.loads(out)

            def check_device(dev, parent_name=None):
                name = dev.get("name", "")
                mnt = dev.get("mountpoint") or ""
                children = dev.get("children") or []
                if mnt in ("/", "/boot", "/boot/firmware", "/usr", "/var", "/home"):
                    if parent_name:
                        system_devs.add(parent_name)
                    else:
                        system_devs.add(name)
                for child in children:
                    check_device(child, parent_name=name)

            for dev in data.get("blockdevices", []):
                check_device(dev)
        except Exception as e:
            self.log_line(tr("warn_system_disks", error=e) + "\n", "#f9e2af")
        return system_devs

    REMOVABLE_TRANSPORTS = {"usb", "mmc"}

    def _get_disks(self):
        try:
            system_disks = self._get_system_disks()
            out = subprocess.check_output(
                ["lsblk", "-d", "-o", "NAME,SIZE,MODEL,TRAN", "--json"], text=True
            )
            data = json.loads(out)
            result = []
            skipped = []
            skipped_other = []
            for dev in data.get("blockdevices", []):
                name = dev.get("name", "")
                size = dev.get("size", "")
                model = dev.get("model") or ""
                tran = dev.get("tran") or ""
                if name in system_disks:
                    skipped.append(f"/dev/{name}")
                    continue
                if tran.lower() not in self.REMOVABLE_TRANSPORTS:
                    skipped_other.append(f"/dev/{name}")
                    continue
                label = f"/dev/{name}  [{size}]  {model.strip()}  {tran.upper()}"
                result.append(label)
            if skipped:
                self.log_line(tr("hidden_system_disks", disks=", ".join(skipped)) + "\n", "#f9e2af")
            if skipped_other:
                self.log_line(tr("hidden_non_removable_disks", disks=", ".join(skipped_other)) + "\n", "#f9e2af")
            return result if result else [tr("no_disks_available")]
        except Exception as e:
            return [tr("lsblk_error", error=e)]

    def refresh_disks(self):
        disks = self._get_disks()
        self._disk_cache = disks
        for entry in self.target_rows:
            entry["combo"].clear()
            entry["combo"].addItems(disks)
        self.backup_disk_combo.clear()
        self.backup_disk_combo.addItems(disks)
        self.tools_disk_combo.clear()
        self.tools_disk_combo.addItems(disks)
        self.log_line(tr("disks_refreshed"))

    def _dev_from_combo(self, combo):
        txt = combo.currentText().strip()
        if txt.startswith("/dev/"):
            return txt.split()[0]
        return None

    def show_disk_list(self):
        self.list_output.clear()
        try:
            out = subprocess.check_output(
                ["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINT,MODEL"], text=True
            )
            self.list_output.setPlainText(out)
        except Exception as e:
            self.list_output.setPlainText(tr("list_error", error=e))

    def _find_checksum_file(self, img):
        basename = os.path.basename(img)
        for path in (img + ".sha256", img + ".sha256sum", img + ".md5"):
            if not os.path.isfile(path):
                continue
            try:
                content = open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            lines = [l for l in content.splitlines() if basename in l] or content.splitlines()
            for line in lines:
                m = re.search(r"\b([0-9a-fA-F]{64}|[0-9a-fA-F]{32})\b", line)
                if m:
                    token = m.group(1)
                    algo = "sha256" if len(token) == 64 else "md5"
                    return token.lower(), algo
        return None, None

    def check_image(self):
        img = self.flash_img_path.text().strip()
        if not img or not os.path.isfile(img):
            QMessageBox.warning(self, tr("error_title"), tr("error_invalid_image_path"))
            return
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        expected = db.find_sha256_for_file(img)
        if expected:
            algo = "sha256"
            self.log_line(tr("checksum_from_db"), "#89b4fa")
        else:
            expected, algo = self._find_checksum_file(img)
        if not expected:
            text, ok = QInputDialog.getText(self, tr("checksum_paste_title"), tr("checksum_paste_label"))
            if not ok or not text.strip():
                return
            expected = text.strip().lower()
            algo = "sha256" if len(expected) == 64 else "md5" if len(expected) == 32 else None
            if not algo:
                QMessageBox.warning(self, tr("error_title"), tr("error_invalid_checksum"))
                return
        self._expected_image_hash = expected.lower()
        self._checking_image = True
        self.log_line(tr("checksum_running", algo=algo.upper()), "#89b4fa")
        self._run(["bash", "-c", f'pv "$1" | {algo}sum', "bash", img])

    def _is_busy(self):
        if self.worker and self.worker.isRunning():
            return True
        return any(not job["done"] for job in self.multi_jobs)

    def do_flash(self):
        img = self.flash_img_path.text().strip()
        if not img or not os.path.isfile(img):
            QMessageBox.warning(self, tr("error_title"), tr("error_invalid_image_path"))
            return
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        if self.radio_board.isChecked():
            self.flash_board(img)
            return

        devices, seen, dupes = [], set(), False
        for entry in self.target_rows:
            dev = self._dev_from_combo(entry["combo"])
            if not dev:
                continue
            if dev in seen:
                dupes = True
                continue
            devices.append(dev)
            seen.add(dev)
        if dupes:
            QMessageBox.warning(self, tr("error_title"), tr("error_duplicate_targets"))
            return
        if not devices:
            QMessageBox.warning(self, tr("error_title"), tr("error_select_target_disk"))
            return

        if len(devices) == 1:
            confirm_text = tr("confirm_flash_text", dev=devices[0], img=img)
        else:
            confirm_text = tr("confirm_flash_text_multi", devices=", ".join(devices), img=img)
        ret = QMessageBox.warning(
            self, tr("confirm_flash_title"), confirm_text,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ret != QMessageBox.Yes:
            return

        if len(devices) == 1:
            dev = devices[0]
            if self.verify_checkbox.isChecked():
                if os.path.splitext(img)[1].lower() in (".img", ".iso"):
                    self._pending_verify = {"img": img, "dev": dev, "size": os.path.getsize(img)}
                else:
                    self.log_line(tr("verify_unsupported_format"), "#f9e2af")
            self._run(["pkexec", PISAFE_BIN, "restore", img, dev, "-y"])
            return

        if self.verify_checkbox.isChecked():
            self.log_line(tr("verify_unsupported_multi"), "#f9e2af")
        self._start_multi_flash(img, devices)

    # --- a running board in the network ------------------------------------

    def _on_target_kind_changed(self, board):
        self.target_stack.setCurrentIndex(1 if board else 0)
        self.btn_flash.setText(tr("btn_flash_board") if board else tr("btn_flash"))

    def _forget_board(self, *_):
        # Any change of the address or login makes the last check worthless.
        if self._board_info and self._board_task is None:
            self._board_info = {}
            self.lbl_board.setText(tr("board_hint"))

    def _board_host(self):
        # Entries found by the scan look like "192.168.0.5  (name)".
        words = self.board_address.currentText().split()
        return words[0] if words else ""

    def browse_board_key(self):
        path = self._pick_open_file(tr("label_board_key"), os.path.expanduser("~/.ssh"), "")
        if path:
            self.board_key.setText(path)

    def find_boards(self):
        if self._board_scan and self._board_scan.isRunning():
            return
        self.btn_find_boards.setEnabled(False)
        self.log_line(tr("board_scan_running") + "\n", "#89b4fa")
        self._board_scan = netboard.ScanThread(self)
        self._board_scan.done.connect(self._on_boards_found)
        self._board_scan.start()

    def _on_boards_found(self, found):
        self.btn_find_boards.setEnabled(True)
        self.log_line(tr("board_scan_done", n=len(found)) + "\n", "#89b4fa")
        if self._board_task is not None or not found:
            return
        current = self.board_address.currentText()
        self.board_address.clear()
        for ip, name, _banner in found:
            self.board_address.addItem(f"{ip}  ({name})" if name else ip)
        if current.strip():
            self.board_address.setEditText(current)
        self.board_address.showPopup()

    def _run_board(self, task, image=None):
        host = self._board_host()
        user = self.board_user.text().strip()
        # "-" first would be read as an option by ssh.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:_-]*", host) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9._-]*", user):
            QMessageBox.warning(self, tr("error_title"), tr("error_board_address"))
            return
        missing = netboard.missing_tools()
        if missing:
            QMessageBox.warning(self, tr("error_title"), tr("error_missing_tools", tools=", ".join(missing)))
            return
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        for name, value in (("board_address", host), ("board_user", user), ("board_key", self.board_key.text().strip())):
            save_setting(name, value)
        self._board_task = task
        self._board_can_stop = True
        self._board_write_started = False
        if task == "info":
            self._board_info = {}
        worker = BoardWorker(
            netboard.command(host, user, os.path.expanduser(self.board_key.text().strip()), image),
            self.board_password.text(),
        )
        worker.event.connect(self._on_board_event)
        self._run_worker(worker)

    def check_board(self):
        self._board_flash_after_info = False
        self._run_board("info")

    def flash_board(self, img):
        if not img.lower().endswith(netboard.IMAGE_EXTENSIONS):
            QMessageBox.warning(self, tr("error_title"), tr("error_board_image"))
            return
        if not self._board_info.get("model"):
            # First show which board it is, the question comes after that.
            self._board_flash_after_info = True
            self._run_board("info")
            return
        if self._board_info.get("network") == "wifi":
            QMessageBox.warning(self, tr("error_title"), tr("board_wifi"))
            return
        text = tr("confirm_board_text", img=os.path.basename(img), board=self._describe_board())
        name = self._board_info.get("board", "").lower()
        if name and f"_{name}_" not in os.path.basename(img).lower():
            text = tr("board_other") + "\n\n" + text
        ret = QMessageBox.warning(
            self, tr("confirm_flash_title"), text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ret == QMessageBox.Yes:
            self._run_board("flash", img)

    def _describe_board(self):
        i = self._board_info
        size = _format_size(int(i["size"])) if i.get("size", "").isdigit() else "?"
        return tr(
            "board_description", host=self._board_host(), model=i.get("model") or "?",
            system=i.get("system") or "?", device=i.get("device", "?"), size=size,
        )

    def _on_board_event(self, data):
        if "stage" not in data:
            if data.get("warning") == "other-board":
                self.log_line(tr("board_other") + "\n", "#f9e2af")
            elif "warning" not in data and self._board_task == "info":
                self._board_info.update(data)
            return
        stage = data["stage"]
        # From the first byte written, stopping would leave a broken card.
        self._board_can_stop = data.get("stop") != "no"
        self._board_write_started |= not self._board_can_stop
        self.btn_stop.setEnabled(self._board_can_stop and stage != "done")
        if stage == "send" and data.get("percent", "").isdigit():
            self.progress.setRange(0, 100)
            self.progress.setValue(int(data["percent"]))
            if "sent" in data:
                return
        else:
            self.progress.setRange(0, 0)
        if stage != "done":
            self.log_line("➡️ " + tr("board_stage_" + stage) + "\n", "#89b4fa")

    def _on_board_finished(self, ok, msg):
        task, self._board_task = self._board_task, None
        self._board_can_stop = True
        if task == "flash":
            self._board_info = {}
            self.lbl_board.setText(tr("board_hint"))
            if ok:
                text = tr("board_flash_ok")
            else:
                text = tr("board_flash_failed") if self._board_write_started else tr("board_not_written")
            self._finish_ui(ok, text)
            return
        if not ok or not self._board_info.get("model"):
            self._board_info = {}
            self._board_flash_after_info = False
            self._finish_ui(False, tr("board_check_failed"))
            return
        text = self._describe_board()
        if self._board_info.get("network") == "wifi":
            text += "\n" + tr("board_wifi")
        self.lbl_board.setText(text)
        self._finish_ui(True, tr("board_check_ok"))
        if self._board_flash_after_info:
            self._board_flash_after_info = False
            # Same as in _chain_run: let the previous worker really end.
            self.worker.wait(3000)
            self.do_flash()

    def closeEvent(self, event):
        if self._is_busy() and self._board_task == "flash" and not self._board_can_stop:
            QMessageBox.warning(self, tr("busy_title"), tr("board_no_close"))
            event.ignore()
            return
        if self._board_scan:
            self._board_scan.wait(5000)
        event.accept()

    def _clear_multi_progress_rows(self):
        while self.multi_progress_layout.count():
            item = self.multi_progress_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()

    def _start_multi_flash(self, img, devices):
        self.btn_flash.setEnabled(False)
        self.btn_check_image.setEnabled(False)
        self.btn_erase.setEnabled(False)
        self._clear_multi_progress_rows()
        self.grp_multi_progress.setVisible(True)
        self.multi_jobs = []
        for dev in devices:
            row_widget = QWidget()
            row_lay = QHBoxLayout(row_widget)
            row_lay.setContentsMargins(0, 0, 0, 0)
            lbl_dev = QLabel(dev)
            lbl_dev.setMinimumWidth(110)
            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(0)
            lbl_status = QLabel("⏳")
            row_lay.addWidget(lbl_dev)
            row_lay.addWidget(pbar, 1)
            row_lay.addWidget(lbl_status)
            self.multi_progress_layout.addWidget(row_widget)

            worker = WorkerThread(["pkexec", PISAFE_BIN, "restore", img, dev, "-y"])
            job = {
                "dev": dev, "worker": worker, "progress": pbar, "status": lbl_status,
                "finalizing": False, "done": False, "ok": None,
            }
            worker.output.connect(lambda text, d=dev: self.log_line(f"[{d}] {text}"))
            worker.progress.connect(lambda v, j=job: self._on_multi_progress(j, v))
            worker.finished.connect(lambda ok, msg, j=job: self._on_multi_finished(j, ok, msg))
            self.multi_jobs.append(job)

        self.btn_stop_multi.setEnabled(True)
        self.log_line(
            tr("multi_flash_started", n=len(devices), devices=", ".join(devices)) + "\n", "#89b4fa"
        )
        for job in self.multi_jobs:
            job["worker"].start()

    def _on_multi_progress(self, job, value):
        if value >= 100:
            if not job["finalizing"]:
                job["finalizing"] = True
                job["progress"].setRange(0, 0)
        else:
            job["progress"].setRange(0, 100)
            job["progress"].setValue(value)

    def _on_multi_finished(self, job, ok, msg):
        job["done"] = True
        job["ok"] = ok
        job["progress"].setRange(0, 100)
        job["progress"].setValue(100 if ok else 0)
        job["status"].setText("✅" if ok else "❌")
        self.log_line(f"[{job['dev']}] {'✅' if ok else '❌'} {msg}\n", "#a6e3a1" if ok else "#f38ba8")
        if all(j["done"] for j in self.multi_jobs):
            self._finish_multi_flash()

    def _finish_multi_flash(self):
        ok_count = sum(1 for j in self.multi_jobs if j["ok"])
        fail_count = len(self.multi_jobs) - ok_count
        self.log_line(
            tr("multi_flash_summary", ok=ok_count, fail=fail_count) + "\n",
            "#a6e3a1" if fail_count == 0 else "#f38ba8",
        )
        self.btn_flash.setEnabled(True)
        self.btn_check_image.setEnabled(True)
        self.btn_erase.setEnabled(True)
        self.btn_stop_multi.setEnabled(False)

    def stop_multi_flash(self):
        for job in self.multi_jobs:
            if not job["done"]:
                job["worker"].stop()
        self.log_line(tr("task_stopped"))

    def do_backup(self):
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        dev = self._dev_from_combo(self.backup_disk_combo)
        out_dir = self.backup_dir.text().strip()
        name = self.backup_name.text().strip()
        fmt = self.backup_fmt.currentText()
        if not dev:
            QMessageBox.warning(self, tr("error_title"), tr("error_select_source_disk"))
            return
        if not name:
            QMessageBox.warning(self, tr("error_title"), tr("error_filename_required"))
            return
        out_path = os.path.join(out_dir, name + fmt)
        ret = QMessageBox.question(
            self, tr("confirm_backup_title"),
            tr("confirm_backup_text", dev=dev, out_path=out_path),
            QMessageBox.Yes | QMessageBox.No
        )
        if ret != QMessageBox.Yes:
            return
        if self._active_project:
            self._pending_db_entry = {
                "project_id": self._active_project["id"],
                "version_label": self._active_project["version_label"],
                "file_path": out_path,
                "source_disk": dev,
                "notes": self._active_project["notes"],
            }
            self._active_project = None
            self.project_combo.blockSignals(True)
            self.project_combo.setCurrentIndex(0)
            self.project_combo.blockSignals(False)
        self._run(["pkexec", PISAFE_BIN, "backup", dev, out_path, "-y"])

    def do_erase(self):
        dev = self._dev_from_combo(self.tools_disk_combo)
        fmt = self.erase_fmt_combo.currentText()
        if not dev:
            QMessageBox.warning(self, tr("error_title"), tr("error_select_target_disk"))
            return
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        ret = QMessageBox.warning(
            self, tr("confirm_erase_title"), tr("confirm_erase_text", dev=dev, fmt=fmt),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ret != QMessageBox.Yes:
            return
        self._run(["pkexec", PISAFE_BIN, "erase", dev, fmt, "-y"])

    def _restyle(self, widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _run(self, cmd):
        if self._is_busy():
            QMessageBox.warning(self, tr("busy_title"), tr("busy_text"))
            return
        self._run_worker(WorkerThread(cmd))

    def _run_worker(self, worker):
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self._finalizing = False
        self.btn_stop.setObjectName("btn_stop")
        self.btn_stop.setText(tr("btn_stop"))
        self._restyle(self.btn_stop)
        self.btn_stop.setEnabled(True)
        self.btn_flash.setEnabled(False)
        self.btn_backup.setEnabled(False)
        self.btn_check_image.setEnabled(False)
        self.btn_erase.setEnabled(False)
        self._last_output_lines = []
        self.btn_check_board.setEnabled(False)
        self.worker = worker
        self.worker.output.connect(self.log_line)
        self.worker.output.connect(self._last_output_lines.append)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def _chain_run(self, cmd):
        # Starts the next step of a multi-step task from on_finished. The
        # previous worker emits its result just before run() returns, so
        # give it a moment to actually exit before the busy check in _run.
        if self.worker:
            self.worker.wait(3000)
        self._run(cmd)

    def stop_task(self):
        if self._board_task and not self._board_can_stop:
            return
        if self.worker:
            self.worker.stop()
            self.log_line(tr("task_stopped"))

    def on_progress(self, value):
        if value >= 100:
            # pv only measures how fast it can feed dd, not how fast dd
            # actually flushes to a (often much slower) USB/SD device, so
            # 100% here doesn't mean the write is actually done yet.
            if not self._finalizing:
                self._finalizing = True
                self.progress.setRange(0, 0)
                if self._checking_image or self._verifying or self._hashing_image_id is not None:
                    self.log_line(tr("finalizing_checksum") + "\n", "#f9e2af")
                else:
                    self.log_line(tr("finalizing_write") + "\n", "#f9e2af")
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(value)

    def on_finished(self, ok, msg):
        if self._board_task is not None:
            self._on_board_finished(ok, msg)
            return

        if self._hashing_image_id is not None:
            image_id = self._hashing_image_id
            self._hashing_image_id = None
            m = re.search(r"\b([0-9a-fA-F]{64})\b", "".join(self._last_output_lines))
            if ok and m:
                sha = m.group(1).lower()
                db.set_image_sha256(image_id, sha)
                self.refresh_images_table()
                self._finish_ui(True, tr("backup_hash_saved", sha=sha))
            else:
                self.log_line(tr("backup_hash_failed"), "#f9e2af")
                self._finish_ui(True, tr("worker_success"))
            return

        if self._checking_image:
            self._checking_image = False
            combined = "".join(self._last_output_lines)
            m = re.search(r"\b([0-9a-fA-F]{64}|[0-9a-fA-F]{32})\b", combined)
            expected = self._expected_image_hash
            self._expected_image_hash = None
            if not ok or not m:
                self._finish_ui(False, tr("checksum_error_full"))
            elif m.group(1).lower() == expected:
                self._finish_ui(True, tr("checksum_match_full"))
            else:
                self._finish_ui(False, tr("checksum_mismatch_full"))
            return

        if self._verifying:
            self._verifying = False
            combined = "".join(self._last_output_lines)
            verify_match = re.search(r"VERIFY_RESULT=(MATCH|MISMATCH)", combined)
            if not ok or not verify_match:
                self._finish_ui(False, tr("verify_error_full"))
            elif verify_match.group(1) == "MATCH":
                self._finish_ui(True, tr("verify_match_full"))
            else:
                self._finish_ui(False, tr("verify_mismatch_full"))
            return

        if ok and self._pending_verify:
            info = self._pending_verify
            self._pending_verify = None
            self._verifying = True
            self.log_line(tr("verify_running"), "#89b4fa")
            cmd = ["pkexec", "/bin/bash", "-c", VERIFY_SCRIPT, "bash",
                   info["img"], info["dev"], str(info["size"])]
            self._chain_run(cmd)
            return

        self._pending_verify = None
        entry = self._pending_db_entry
        self._pending_db_entry = None

        if ok and entry:
            try:
                entry["size_bytes"] = os.path.getsize(entry["file_path"])
            except OSError:
                entry["size_bytes"] = None
            image_id = db.add_image(**entry)
            self.refresh_images_table()
            if self.backup_hash_checkbox.isChecked() and os.path.isfile(entry["file_path"]):
                self._hashing_image_id = image_id
                self.log_line(tr("backup_hash_running"), "#89b4fa")
                self._chain_run(["bash", "-c", 'pv "$1" | sha256sum', "bash", entry["file_path"]])
                return

        self._finish_ui(ok, msg)

    def _finish_ui(self, ok, msg):
        self.btn_check_board.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.btn_flash.setEnabled(True)
        self.btn_backup.setEnabled(True)
        self.btn_check_image.setEnabled(True)
        self.btn_erase.setEnabled(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(100 if ok else 0)
        self.btn_stop.setObjectName("btn_result_ok" if ok else "btn_result_fail")
        self.btn_stop.setText(tr("btn_result_ok") if ok else tr("btn_result_fail"))
        self._restyle(self.btn_stop)
        self.log_line(f"\n{'✅' if ok else '❌'} {msg}\n", "#a6e3a1" if ok else "#f38ba8")

    def log_line(self, text, color="#a6e3a1"):
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = cursor.charFormat()
        fmt.setForeground(QColor(color))
        cursor.setCharFormat(fmt)
        cursor.insertText(text)
        self.log.setTextCursor(cursor)
        self.log.ensureCursorVisible()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)
    if os.path.isfile(ICON_PATH):
        app.setWindowIcon(QIcon(ICON_PATH))
    if not shutil.which("pisafe"):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Warning)
        msg.setWindowTitle(tr("pisafe_missing_title"))
        msg.setText(tr("pisafe_missing_text"))
        msg.exec_()
    if not shutil.which("pkexec"):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Warning)
        msg.setWindowTitle(tr("pkexec_missing_title"))
        msg.setText(tr("pkexec_missing_text"))
        msg.exec_()
    win = PiSafeGUI()
    win.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
