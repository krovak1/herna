"""Herna – grafické rozhraní (PyQt6)."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
import traceback
from pathlib import Path

from PyQt6.QtCore import (QByteArray, QProcess, QProcessEnvironment, QSize, Qt, QThread, QTimer,
                          pyqtSignal)
from PyQt6.QtGui import (QAction, QColor, QFont, QIcon, QImage, QPainter, QPixmap,
                         QLinearGradient, QBrush, QPen)
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSplitter,
    QStackedWidget, QTabWidget, QTextBrowser, QToolButton, QVBoxLayout, QWidget)

from . import core, metadata
from .core import Config, Game, Library

MEDIA_EXT = {".iso", ".img"}
EXE_EXT = {".exe", ".msi", ".bat"}

# --------------------------------------------------------------------------- #
# Vzhled
# --------------------------------------------------------------------------- #
ACCENT = "#3d9df3"

# Jedna sada barev na režim -> z ní se staví stylesheet i paleta (dialogy, menu, tooltipy)
THEMES = {
    "dark": dict(
        label="Tmavý", win="#16181d", panel="#1e2128", base="#12141a", alt="#1b1e24",
        btn="#2a2e37", btn_hover="#333845", border="#343944", border_soft="#2c303a",
        text="#e6e6e6", muted="#9aa0aa", dis="#6b707a", sel="#253246", hover="#20252e",
        drop="#1b1e24", drop_active="#1c2633", banner="#22324a", sel_text="#ffffff",
        accent=ACCENT, accent_hover="#5aaef5", link="#6cb4ff", danger="#ff7b7b",
        scroll="#3a3f4b", shadow="#0d0e11"),
    "light": dict(
        label="Světlý", win="#f4f5f7", panel="#ffffff", base="#ffffff", alt="#f6f7f9",
        btn="#eceef2", btn_hover="#e0e4ea", border="#cfd3da", border_soft="#e1e4e9",
        text="#1d1f24", muted="#5f646d", dis="#a0a4ab", sel="#d6e8fb", hover="#eef2f7",
        drop="#fafbfc", drop_active="#e8f2fd", banner="#dcebfb", sel_text="#0f2a47",
        accent="#2b84e0", accent_hover="#1f73c9", link="#1a6fd1", danger="#d03030",
        scroll="#c3c8d0", shadow="#d5d8de"),
    "gray": dict(
        label="Světle šedý", win="#d7dade", panel="#e4e6e9", base="#eef0f2", alt="#e2e4e7",
        btn="#c8ccd2", btn_hover="#bcc1c8", border="#aab0b8", border_soft="#c3c7cd",
        text="#1f2227", muted="#4f545c", dis="#8d9299", sel="#b9cfe6", hover="#d0d4d9",
        drop="#dfe2e5", drop_active="#cfdcea", banner="#c3d6ea", sel_text="#10243a",
        accent="#3474b8", accent_hover="#2a63a0", link="#1f5fa8", danger="#b42525",
        scroll="#a3a9b1", shadow="#bfc3c8"),
}


def theme_colors(theme: str) -> dict:
    return THEMES.get(theme, THEMES["dark"])


def build_qss(c: dict) -> str:
    return f"""
* {{ font-size: 10.5pt; }}
QMainWindow, QDialog, QWidget#central {{ background: {c['win']}; color: {c['text']}; }}
QLabel {{ color: {c['text']}; background: transparent; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#title {{ font-size: 18pt; font-weight: 600; }}
QLabel#h2 {{ font-size: 13pt; font-weight: 600; }}
QFrame#panel, QWidget#panel, QLabel#panel {{ background: {c['panel']}; border-radius: 10px;
    border: 1px solid {c['border_soft']}; }}
QFrame#drop {{ border: 2px dashed {c['border']}; border-radius: 14px; background: {c['drop']}; }}
QFrame#drop[active="true"] {{ border-color: {c['accent']}; background: {c['drop_active']}; }}
QFrame#banner {{ background: {c['banner']}; border-radius: 8px; }}
QPushButton, QToolButton {{ background: {c['btn']}; color: {c['text']}; border: 1px solid {c['border']};
    border-radius: 7px; padding: 6px 14px; }}
QPushButton:hover, QToolButton:hover {{ background: {c['btn_hover']}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {c['dis']}; }}
QPushButton:default {{ border: 1px solid {c['accent']}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}
QPushButton#primary {{ background: {c['accent']}; border: none; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: {c['accent_hover']}; }}
QPushButton#primary:disabled {{ background: {c['btn']}; color: {c['dis']}; }}
QPushButton#play {{ background: #2fa84f; border: none; color: white; font-weight: 700;
    font-size: 13pt; padding: 10px 26px; }}
QPushButton#play:hover {{ background: #38c25c; }}
QPushButton#starting {{ background: #d98a1c; border: none; color: white; font-weight: 700;
    font-size: 13pt; padding: 10px 26px; }}
QPushButton#starting:hover {{ background: #e89a2c; }}
QPushButton#stop {{ background: #d13d33; border: none; color: white; font-weight: 700;
    font-size: 13pt; padding: 10px 26px; }}
QPushButton#stop:hover {{ background: #e24b40; }}
QPushButton#danger {{ color: {c['danger']}; }}
QLineEdit, QComboBox, QPlainTextEdit, QTextBrowser, QTextEdit, QSpinBox {{ background: {c['base']};
    color: {c['text']}; border: 1px solid {c['border']}; border-radius: 7px; padding: 5px 8px;
    selection-background-color: {c['accent']}; selection-color: white; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; color: {c['text']};
    border: 1px solid {c['border']}; selection-background-color: {c['accent']}; selection-color: white; }}
QAbstractItemView {{ background: {c['base']}; color: {c['text']}; alternate-background-color: {c['alt']};
    selection-background-color: {c['accent']}; selection-color: white; }}
QHeaderView::section {{ background: {c['btn']}; color: {c['text']}; border: none;
    border-right: 1px solid {c['border_soft']}; padding: 4px 6px; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border-radius: 10px; padding: 6px; color: {c['text']}; }}
QListWidget::item:selected {{ background: {c['sel']}; color: {c['sel_text']}; }}
QListWidget::item:hover:!selected {{ background: {c['hover']}; }}
QListWidget#plain {{ background: {c['base']}; border: 1px solid {c['border']}; border-radius: 7px; }}
QListWidget#plain::item {{ border-radius: 5px; padding: 4px; }}
QTabWidget::pane {{ border: 1px solid {c['border_soft']}; border-radius: 8px; background: {c['panel']}; }}
QTabBar::tab {{ background: {c['btn']}; color: {c['muted']}; padding: 7px 16px;
    border-top-left-radius: 7px; border-top-right-radius: 7px; margin-right: 2px; }}
QTabBar::tab:selected {{ background: {c['panel']}; color: {c['text']}; }}
QProgressBar {{ background: {c['base']}; border: 1px solid {c['border']}; border-radius: 6px;
    text-align: center; height: 18px; color: {c['text']}; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {c['scroll']}; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    width: 0; height: 0; background: none; }}
QCheckBox, QRadioButton {{ color: {c['text']}; spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px;
    border: 1px solid {c['border']}; background: {c['base']}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {c['accent']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']};
    image: url({c['_check']}); }}
QRadioButton::indicator:checked {{ background: {c['base']}; border: 5px solid {c['accent']};
    width: 8px; height: 8px; }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{ background: {c['btn']}; }}
QMenu {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['border']};
    border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 5px; }}
QMenu::item:selected {{ background: {c['accent']}; color: white; }}
QMenu::separator {{ height: 1px; background: {c['border_soft']}; margin: 4px 8px; }}
QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['border']};
    padding: 4px 8px; border-radius: 5px; }}
QStatusBar {{ background: {c['win']}; color: {c['muted']}; }}
QSplitter::handle {{ background: transparent; width: 8px; }}
QMessageBox QLabel {{ min-width: 260px; }}
"""


def make_palette(theme: str):
    from PyQt6.QtGui import QPalette
    c = theme_colors(theme)
    R, G = QPalette.ColorRole, QPalette.ColorGroup
    pal = QPalette()
    for role, key in ((R.Window, "win"), (R.WindowText, "text"), (R.Base, "base"),
                      (R.AlternateBase, "alt"), (R.Text, "text"), (R.Button, "btn"),
                      (R.ButtonText, "text"), (R.Highlight, "accent"), (R.ToolTipBase, "panel"),
                      (R.ToolTipText, "text"), (R.Link, "link"), (R.LinkVisited, "link"),
                      (R.PlaceholderText, "dis"), (R.Light, "btn_hover"), (R.Midlight, "btn"),
                      (R.Mid, "border"), (R.Dark, "border"), (R.Shadow, "shadow")):
        pal.setColor(role, QColor(c[key]))
    pal.setColor(R.HighlightedText, QColor("#ffffff"))
    pal.setColor(R.BrightText, QColor("#ffffff"))
    for role in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(G.Disabled, role, QColor(c["dis"]))
    return pal


def _check_icon() -> str:
    p = core.DATA_DIR / "theme" / "check.svg"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
                     '<path d="M3.5 8.5l3 3 6-7" fill="none" stroke="#fff" stroke-width="2.2" '
                     'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    return p.as_posix()


def apply_theme(app: QApplication, theme: str):
    """Paleta řídí i systémové dialogy (výběr souboru/složky v KDE, zprávy),
    stylesheet dolaďuje vlastní widgety."""
    app.setStyle("Fusion")
    app.setPalette(make_palette(theme))
    c = dict(theme_colors(theme), _check=_check_icon())
    app.setStyleSheet(build_qss(c))
    for w in app.topLevelWidgets():   # překreslit už otevřená okna
        w.setPalette(app.palette())
        w.update()


def placeholder_cover(name: str, w=300, h=450) -> QPixmap:
    pm = QPixmap(w, h)
    hue = (sum(map(ord, name)) * 37) % 360
    p = QPainter(pm)
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0, QColor.fromHsv(hue, 120, 110))
    grad.setColorAt(1, QColor.fromHsv((hue + 40) % 360, 140, 45))
    p.fillRect(0, 0, w, h, QBrush(grad))
    p.setPen(QColor(255, 255, 255, 230))
    f = QFont()
    f.setPointSize(int(w / 11))
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(16, 16, -16, -16),
               Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, name)
    p.end()
    return pm


def cover_pixmap(g: Game, w=300, h=450) -> QPixmap:
    if g.cover and Path(g.cover).exists():
        pm = QPixmap(g.cover)
        if not pm.isNull():
            if pm.width() > pm.height():      # header -> vyplnit na výšku
                pm = pm.scaledToHeight(h, Qt.TransformationMode.SmoothTransformation)
                x = max(0, (pm.width() - w) // 2)
                return pm.copy(x, 0, w, h)
            return pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                             Qt.TransformationMode.SmoothTransformation).copy(0, 0, w, h)
    return placeholder_cover(g.name, w, h)


def rounded(pm: QPixmap, r=14) -> QPixmap:
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(pm))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(pm.rect(), r, r)
    p.end()
    return out


def tier_badge(tier: str) -> str:
    if not tier:
        return ""
    name, color, _ = core.TIER_CZ.get(tier, (tier.title(), "#777", ""))
    return (f'<span style="background:{color}; color:#111; border-radius:4px; '
            f'padding:2px 8px; font-weight:700;">&nbsp;ProtonDB: {name}&nbsp;</span>')


# --------------------------------------------------------------------------- #
# Vlákna
# --------------------------------------------------------------------------- #
class Worker(QThread):
    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(int, int)

    def __init__(self, fn, *args, parent=None, **kw):
        super().__init__(parent)
        self.fn, self.args, self.kw = fn, args, kw
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            self.done.emit(self.fn(*self.args, **self.kw))
        except Exception as e:  # noqa
            traceback.print_exc()
            self.failed.emit(str(e))


_workers: set = set()


def run_bg(fn, *args, on_done=None, on_fail=None, on_progress=None, **kw) -> Worker:
    w = Worker(fn, *args, **kw)
    _workers.add(w)
    if on_done:
        w.done.connect(on_done)
    if on_fail:
        w.failed.connect(on_fail)
    if on_progress:
        w.progress.connect(on_progress)
    w.finished.connect(lambda: _workers.discard(w))
    w.start()
    return w


# --------------------------------------------------------------------------- #
# Stahování Protonu
# --------------------------------------------------------------------------- #
def rkey(kind: str, path: str) -> str:
    return f"{kind}|{path}"


def parse_rkey(key: str) -> tuple[str, str]:
    kind, _, path = (key or "").partition("|")
    return (kind or "proton"), path


def fill_runner_combo(combo: QComboBox, cfg: Config, select: str = ""):
    """Naplní combo všemi spouštěči (Protony, pak Wine). Data = 'kind|cesta'."""
    combo.clear()
    for p in core.find_runners(cfg):
        combo.addItem(p.label, rkey(p.kind, p.path))
    if select and combo.findData(select) < 0:
        kind, path = parse_rkey(select)
        if path:
            combo.addItem(f"{'Proton' if kind == 'proton' else 'Wine'}: {Path(path).name} (nenalezen!)", select)
    if select:
        combo.setCurrentIndex(max(0, combo.findData(select)))


class ProtonDownloadDialog(QDialog):
    """Stažení Protonu nebo Wine z GitHubu (GE, CachyOS, EM, Sarek, Wine-GE, Kron4ek)."""

    def __init__(self, cfg: Config, parent=None, kind: str | None = None, source_key: str = ""):
        super().__init__(parent)
        self.cfg = cfg
        self.result_path = ""
        self.result_kind = ""
        self.worker = None
        self.setWindowTitle("Stáhnout Proton / Wine")
        self.resize(640, 520)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("Zdroj:"))
        self.src = QComboBox()
        for sdef in core.RUNNER_SOURCES:
            if kind and sdef["kind"] != kind:
                continue
            self.src.addItem(f"{'🎮' if sdef['kind'] == 'proton' else '🍷'}  {sdef['label']}", sdef["key"])
        row.addWidget(self.src, 1)
        lay.addLayout(row)
        self.desc = QLabel()
        self.desc.setObjectName("muted")
        self.desc.setWordWrap(True)
        lay.addWidget(self.desc)
        lay.addWidget(QLabel("Verze:"))
        self.list = QListWidget()
        self.list.setObjectName("plain")
        self.list.currentItemChanged.connect(self._fill_assets)
        lay.addWidget(self.list, 1)
        arow = QHBoxLayout()
        arow.addWidget(QLabel("Soubor:"))
        self.asset = QComboBox()
        arow.addWidget(self.asset, 1)
        lay.addLayout(arow)
        self.status = QLabel()
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.hide()
        lay.addWidget(self.bar)
        bb = QHBoxLayout()
        bb.addStretch()
        cancel = QPushButton("Zavřít")
        cancel.clicked.connect(self.reject)
        self.btn_dl = QPushButton("Stáhnout a nainstalovat")
        self.btn_dl.setObjectName("primary")
        self.btn_dl.setEnabled(False)
        self.btn_dl.clicked.connect(self.download)
        bb.addWidget(cancel)
        bb.addWidget(self.btn_dl)
        lay.addLayout(bb)
        self.src.currentIndexChanged.connect(self.load)
        if source_key and self.src.findData(source_key) >= 0:
            self.src.setCurrentIndex(self.src.findData(source_key))
        self._req = 0
        self.load()

    def source(self) -> dict:
        key = self.src.currentData()
        return next(sd for sd in core.RUNNER_SOURCES if sd["key"] == key)

    def load(self):
        sdef = self.source()
        self.desc.setText(f"{sdef['desc']}\ngithub.com/{sdef['repo']}")
        self.list.clear()
        self.asset.clear()
        self.btn_dl.setEnabled(False)
        self.status.setText("Načítám seznam verzí…")
        self.installed = {Path(p.path).name for p in core.find_runners(self.cfg, True)}
        self._req += 1
        req = self._req
        run_bg(core.fetch_runner_releases, sdef,
               on_done=lambda rels, req=req: self._fill(rels, req),
               on_fail=lambda e: self.status.setText(f"Nelze načíst verze: {e}"))

    def _fill(self, rels, req):
        if req != self._req:
            return
        for r in rels:
            done = any(Path(a["name"]).name.split(".tar")[0] in self.installed or r["tag"] in self.installed
                       for a in r["assets"])
            pre = "  (testovací)" if r["prerelease"] else ""
            it = QListWidgetItem(f'{r["tag"]}   ({r["date"]}){pre}' + ("   ✔ nainstalováno" if done else ""))
            it.setData(Qt.ItemDataRole.UserRole, r)
            self.list.addItem(it)
        target = core.download_dir_for(self.source()["kind"], self.cfg)
        if rels:
            self.list.setCurrentRow(0)
            self.btn_dl.setEnabled(True)
            self.status.setText(f"Cíl: {target}   •   architektura: {core.host_arch()}")
        else:
            self.status.setText(f"Žádná verze pro architekturu {core.host_arch()}.")

    def _fill_assets(self, cur, _prev=None):
        self.asset.clear()
        r = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        for a in (r or {}).get("assets", []):
            self.asset.addItem(f'{a["name"]}   ({a["size"] / 1e6:.0f} MB)', a)

    def download(self):
        a = self.asset.currentData()
        if not a:
            return
        kind = self.source()["kind"]
        self.btn_dl.setEnabled(False)
        self.list.setEnabled(False)
        self.src.setEnabled(False)
        self.bar.show()
        self.status.setText(f"Stahuji {a['name']}…")
        w = Worker(core.download_proton, a["url"], core.download_dir_for(kind, self.cfg))
        w.kw = {"progress": lambda d, t: w.progress.emit(d, t), "cancelled": lambda: w._cancel}
        w.progress.connect(self._prog)
        w.done.connect(lambda path, kind=kind: self._ok(path, kind))
        w.failed.connect(self._err)
        _workers.add(w)
        self.worker = w
        w.start()

    def _prog(self, d, t):
        if t:
            self.bar.setMaximum(t)
            self.bar.setValue(d)
            if d >= t:
                self.status.setText("Rozbaluji…")

    def _ok(self, path, kind):
        self.result_path, self.result_kind = str(path), kind
        self.accept()

    def _err(self, e):
        self.status.setText(f"Chyba: {e}")
        self.btn_dl.setEnabled(True)
        self.list.setEnabled(True)
        self.src.setEnabled(True)
        self.bar.hide()

    def reject(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        super().reject()


def ensure_umu(parent, cfg: Config, ask_first=True) -> bool:
    """Zajistí umu-launcher (stáhne ho, pokud chybí). Vrací True, když je k dispozici."""
    if core.umu_available():
        return True
    if ask_first and ask(parent, core.APP_NAME,
                         "Pro spolehlivé spouštění her přes Proton je potřeba umu-launcher "
                         "(stejné prostředí jako ve Steamu – bez něj novější Proton-GE často hned spadne).\n\n"
                         "Stáhnout ho teď? (malý soubor, jen pro tvého uživatele)") != QMessageBox.StandardButton.Yes:
        return False
    dlg = QDialog(parent)
    dlg.setWindowTitle("Stahuji umu-launcher")
    lay = QVBoxLayout(dlg)
    lbl = QLabel("Stahuji umu-launcher z GitHubu…")
    bar = QProgressBar()
    lay.addWidget(lbl)
    lay.addWidget(bar)
    result = {"ok": False}
    w = Worker(core.download_umu)
    w.kw = {"progress": lambda d, t: w.progress.emit(d, t)}
    w.progress.connect(lambda d, t: (bar.setMaximum(t or 1), bar.setValue(d)))
    w.done.connect(lambda _p: (result.update(ok=True), dlg.accept()))
    w.failed.connect(lambda e: (QMessageBox.warning(dlg, core.APP_NAME,
                                                    f"umu-launcher se nepodařilo stáhnout:\n{e}\n\n"
                                                    "Případně: sudo dnf install umu-launcher"), dlg.reject()))
    _workers.add(w)
    w.start()
    dlg.exec()
    if result["ok"]:
        cfg["use_umu"] = True
        cfg.save()
    return result["ok"]


# --------------------------------------------------------------------------- #
# Hledání informací o hře (Steam, GOG, Wikipedie, IGDB)
# --------------------------------------------------------------------------- #
SOURCE_COLORS = {"steam": "#1b6fb3", "gog": "#8a3fc7", "wiki": "#5f6b78", "igdb": "#9147ff"}


class MetaSearchWidget(QWidget):
    """Název + výsledky ze všech databází + náhled. self.details = vybraný detail."""
    changed = pyqtSignal()

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.details: dict = {}
        self._req = 0
        self.timer = QTimer(self, singleShot=True, interval=600)
        self.timer.timeout.connect(self.search)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        left.addWidget(QLabel("Název hry:"))
        row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.textEdited.connect(lambda: self.timer.start())
        self.name_edit.returnPressed.connect(self.search)
        bs = QPushButton("🔍 Hledat")
        bs.clicked.connect(self.search)
        row.addWidget(self.name_edit, 1)
        row.addWidget(bs)
        left.addLayout(row)
        srcs = ", ".join(metadata.SOURCE_LABEL[s] for s in metadata.enabled_sources(cfg))
        self.src_label = QLabel(f"Hledám v databázích: {srcs}")
        self.src_label.setObjectName("muted")
        left.addWidget(self.src_label)
        self.results = QListWidget()
        self.results.setObjectName("plain")
        self.results.setIconSize(QSize(46, 62))
        self.results.currentItemChanged.connect(self.pick)
        left.addWidget(self.results, 1)
        self.no_match = QCheckBox("Nenašlo se – pokračovat bez informací (jen název)")
        self.no_match.toggled.connect(self._no_match)
        left.addWidget(self.no_match)
        lay.addLayout(left, 3)

        right = QVBoxLayout()
        self.cover = QLabel()
        self.cover.setFixedSize(160, 240)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setObjectName("panel")
        top = QHBoxLayout()
        top.addWidget(self.cover)
        top.addStretch()
        right.addLayout(top)
        self.info = QTextBrowser()
        self.info.setOpenExternalLinks(True)
        right.addWidget(self.info, 1)
        lay.addLayout(right, 2)

    def set_name(self, name: str):
        self.name_edit.setText(name)

    def name(self) -> str:
        return self.name_edit.text().strip()

    def _no_match(self, on):
        self.results.setEnabled(not on)
        if on:
            self.details = {}
            self.info.setHtml("<i>Hra se přidá jen s názvem. Informace můžeš doplnit později "
                              "tlačítkem „Info o hře“.</i>")
            self.cover.setPixmap(rounded(placeholder_cover(self.name() or "?", 160, 240), 8))
        self.changed.emit()

    def search(self):
        term = self.name()
        if len(term) < 2:
            return
        self._req += 1
        req = self._req
        self.results.clear()
        self.results.addItem("Hledám…")
        run_bg(metadata.search_all, term, self.cfg,
               on_done=lambda res, req=req: self._show(res, req),
               on_fail=lambda e: (self.results.clear(), self.results.addItem(f"Nelze hledat: {e}")))

    def _show(self, res, req):
        if req != self._req:
            return
        items, errors = res
        self.results.clear()
        for it in items:
            src = metadata.SOURCE_LABEL.get(it["source"], it["source"])
            year = f"  ({it['year']})" if it.get("year") else ""
            li = QListWidgetItem(f"{it['name']}{year}\n{src}")
            li.setData(Qt.ItemDataRole.UserRole, it)
            li.setForeground(QColor(self.palette().text().color()))
            li.setIcon(QIcon(self._badge({"wiki": "Wiki"}.get(it["source"], src), it["source"])))
            self.results.addItem(li)
            if it.get("thumb"):
                run_bg(core.http_get, it["thumb"], on_done=lambda d, li=li: self._thumb(li, d))
        if not items:
            msg = "Nic nenalezeno – zkus jiný (třeba anglický) název, nebo pokračuj bez informací."
            if errors:
                msg += "\nNedostupné: " + ", ".join(metadata.SOURCE_LABEL.get(k, k) for k in errors)
            self.results.addItem(msg)
            return
        if errors:
            self.src_label.setText("Některé databáze neodpověděly: "
                                   + ", ".join(metadata.SOURCE_LABEL.get(k, k) for k in errors))
        self.results.setCurrentRow(0)

    def _badge(self, text, source) -> QPixmap:
        pm = QPixmap(46, 62)
        pm.fill(QColor(SOURCE_COLORS.get(source, "#666")))
        p = QPainter(pm)
        p.setPen(QColor("white"))
        f = QFont()
        f.setPointSize(7)
        f.setBold(True)
        p.setFont(f)
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
        p.end()
        return rounded(pm, 5)

    def _thumb(self, li, data):
        pm = QPixmap()
        if pm.loadFromData(QByteArray(data)):
            try:
                pm = pm.scaled(46, 62, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation).copy(0, 0, 46, 62)
                li.setIcon(QIcon(rounded(pm, 5)))
            except RuntimeError:
                pass

    def pick(self, cur, _prev=None):
        hit = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not hit:
            return
        self.details = {}
        self.changed.emit()
        self.info.setHtml("<i>Načítám informace…</i>")
        key = (hit["source"], str(hit["id"]))
        run_bg(metadata.details, hit, self.cfg, on_done=lambda d, key=key: self._detail(d, key),
               on_fail=lambda e: self.info.setPlainText(f"Chyba: {e}"))

    def _detail(self, d, key):
        cur = self.results.currentItem()
        hit = cur.data(Qt.ItemDataRole.UserRole) if cur else None
        if not hit or (hit["source"], str(hit["id"])) != key:
            return
        self.details = d
        summ = d.get("protondb") or {}
        tier = (summ.get("trendingTier") or summ.get("tier") or "").lower()
        src = metadata.SOURCE_LABEL.get(d["source"], d["source"])
        html = f"<h3>{d.get('name', '')}</h3>"
        if tier:
            html += f"{tier_badge(tier)}<br><small>{core.TIER_CZ.get(tier, ('', '', ''))[2]}</small>"
        elif not d.get("steam_appid"):
            html += "<small>Hra není na Steamu → bez hodnocení ProtonDB (použije se Proton-GE).</small>"
        if d.get("description"):
            html += f"<p>{d['description']}</p>"
        meta = [("Žánr", ", ".join(d.get("genres", []))), ("Vývojář", ", ".join(d.get("developers", []))),
                ("Vydáno", d.get("release", ""))]
        html += "<p>" + "<br>".join(f"<b>{k}:</b> {v}" for k, v in meta if v) + "</p>"
        links = []
        if d.get("url"):
            links.append(f'<a href="{d["url"]}">{src}</a>')
        if d.get("steam_appid"):
            links.append(f'<a href="https://www.protondb.com/app/{d["steam_appid"]}">ProtonDB</a>')
        if links:
            html += "<p>" + " · ".join(links) + "</p>"
        self.info.setHtml(html)
        self.cover.setPixmap(rounded(placeholder_cover(d.get("name", "?"), 160, 240), 8))
        urls = [d.get("cover_url"), d.get("cover_fallback"), d.get("header_url")]
        run_bg(self._first_image, urls, on_done=self._set_cover)
        self.changed.emit()

    @staticmethod
    def _first_image(urls):
        for u in [u for u in urls if u]:
            try:
                data = core.http_get(u, 15)
                if len(data) > 2000:
                    return data
            except Exception:
                pass
        return b""

    def _set_cover(self, data):
        pm = QPixmap()
        if data and pm.loadFromData(QByteArray(data)):
            pm = pm.scaled(160, 240, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
            x = max(0, (pm.width() - 160) // 2)
            self.cover.setPixmap(rounded(pm.copy(x, 0, 160, 240), 8))


class MetaSearchDialog(QDialog):
    """Najít / změnit informace u hry, která už je v knihovně."""

    def __init__(self, g: Game, cfg: Config, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Info o hře – {g.name}")
        self.resize(860, 560)
        lay = QVBoxLayout(self)
        self.w = MetaSearchWidget(cfg, self)
        self.w.no_match.setText("Ponechat bez informací")
        lay.addWidget(self.w, 1)
        self.keep_name = QCheckBox(f"Ponechat můj název „{g.name}“")
        lay.addWidget(self.keep_name)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        czech_buttons(bb)
        bb.button(QDialogButtonBox.StandardButton.Save).setText("Použít")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.w.set_name(g.name)
        QTimer.singleShot(50, self.w.search)


# --------------------------------------------------------------------------- #
# Průvodce přidáním hry
# --------------------------------------------------------------------------- #
class AddGameWizard(QDialog):
    """Zdroj -> Hra (Steam/ProtonDB) -> Proton + prefix -> Instalace -> Výběr exe."""

    def __init__(self, cfg: Config, lib: Library, source: str = "", parent=None):
        super().__init__(parent)
        self.cfg, self.lib = cfg, lib
        self.setWindowTitle("Přidat hru")
        self.resize(820, 620)
        self.game = Game(id=core.new_game_id(), name="", prefix="")
        self.loop_dev = ""
        self.media_mount = ""
        self.installer = ""
        self.before: set | None = None
        self.before_lnk: set = set()
        self.proc: QProcess | None = None

        root = QVBoxLayout(self)
        self.header = QLabel()
        self.header.setObjectName("title")
        root.addWidget(self.header)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        nav = QHBoxLayout()
        self.btn_back = QPushButton("← Zpět")
        self.btn_back.clicked.connect(self.back)
        self.btn_next = QPushButton("Další →")
        self.btn_next.setObjectName("primary")
        self.btn_next.clicked.connect(self.next)
        self.btn_cancel = QPushButton("Zrušit")
        self.btn_cancel.clicked.connect(self.reject)
        nav.addWidget(self.btn_cancel)
        nav.addStretch()
        nav.addWidget(self.btn_back)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)

        self._page_source()
        self._page_game()
        self._page_proton()
        self._page_install()
        self._page_exe()
        if source:
            self.set_source(source)
        self.goto(0)

    # ---------- stránka 1: zdroj ----------
    def _page_source(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel("Odkud budeš instalovat?"))
        row = QHBoxLayout()
        self.src_edit = QLineEdit()
        self.src_edit.setPlaceholderText("Instalátor (.exe/.msi), obraz disku (.iso) nebo složka s hrou")
        self.src_edit.textChanged.connect(self._src_changed)
        b1 = QPushButton("Soubor…")
        b1.clicked.connect(self.pick_file)
        b2 = QPushButton("Složka…")
        b2.clicked.connect(self.pick_dir)
        row.addWidget(self.src_edit, 1)
        row.addWidget(b1)
        row.addWidget(b2)
        lay.addLayout(row)

        drives_box = QHBoxLayout()
        self.drive_combo = QComboBox()
        b3 = QPushButton("Použít mechaniku")
        b3.clicked.connect(self.use_drive)
        b4 = QToolButton(text="⟳")
        b4.clicked.connect(self.refresh_drives)
        drives_box.addWidget(QLabel("Fyzická mechanika:"))
        drives_box.addWidget(self.drive_combo, 1)
        drives_box.addWidget(b4)
        drives_box.addWidget(b3)
        lay.addLayout(drives_box)
        self.refresh_drives()

        lay.addSpacing(16)
        self.mode_install = QRadioButton("Je to instalátor – spustit instalaci do nového prefixu")
        self.mode_existing = QRadioButton("Hra už je nainstalovaná / přenosná – jen ji spouštět (vybrat .exe)")
        self.mode_install.setChecked(True)
        g = QButtonGroup(w)
        g.addButton(self.mode_install)
        g.addButton(self.mode_existing)
        lay.addWidget(self.mode_install)
        lay.addWidget(self.mode_existing)
        self.src_info = QLabel()
        self.src_info.setObjectName("muted")
        self.src_info.setWordWrap(True)
        lay.addWidget(self.src_info)
        lay.addStretch()
        self.stack.addWidget(w)

    def refresh_drives(self):
        self.drive_combo.clear()
        for d in core.optical_drives():
            txt = f'{d["dev"]}  {d["label"] or "(prázdná / nepřipojená)"}'
            self.drive_combo.addItem(txt, d["dev"])
        if not self.drive_combo.count():
            self.drive_combo.addItem("Žádná mechanika nenalezena", "")

    def pick_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Vyber instalátor nebo ISO", str(core.HOME),
                                           "Instalátory a obrazy (*.exe *.msi *.iso *.img *.bat);;Vše (*)")
        if f:
            self.set_source(f)

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Vyber složku (rozbalené CD nebo nainstalovaná hra)")
        if d:
            self.set_source(d)

    def use_drive(self):
        dev = self.drive_combo.currentData()
        if dev:
            self.set_source(dev)

    def set_source(self, src: str):
        self.src_edit.setText(src)

    def _src_changed(self, src: str):
        p = Path(src)
        ext = p.suffix.lower()
        info = ""
        guess = ""
        if src.startswith("/dev/"):
            info = "Fyzický disk – připojí se a vyhledá se setup.exe / autorun."
            guess = core.media_label(src)
            self.mode_install.setChecked(True)
        elif ext in MEDIA_EXT:
            info = "Obraz disku – připojí se přes udisks (bez hesla) a jako mechanika D: v prefixu."
            guess = p.name
            self.mode_install.setChecked(True)
        elif ext in EXE_EXT:
            low = p.stem.lower()
            if any(k in low for k in ("setup", "install", "gog")) or ext == ".msi":
                self.mode_install.setChecked(True)
                info = "Vypadá to na instalátor."
            else:
                info = "Pokud je to rovnou hra (ne instalátor), přepni na druhou volbu."
            guess = p.name
        elif p.is_dir():
            exe, label = core.find_installer(src)
            if exe:
                info = f"Ve složce je instalátor: {Path(exe).name}"
                self.mode_install.setChecked(True)
            else:
                info = "Složka bez instalátoru – nejspíš už nainstalovaná hra."
                self.mode_existing.setChecked(True)
            guess = label or p.name
        self.src_info.setText(info)
        if guess and not self.name_edit.text():
            self.name_edit.setText(core.clean_title(guess))

    # ---------- stránka 2: hra ----------
    def _page_game(self):
        self.meta = MetaSearchWidget(self.cfg, self)
        self.name_edit = self.meta.name_edit
        self.results = self.meta.results
        self.no_match = self.meta.no_match
        self.stack.addWidget(self.meta)

    def do_search(self):
        self.meta.search()

    # ---------- stránka 3: proton + prefix ----------
    def _page_proton(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.rec_label = QLabel()
        self.rec_label.setWordWrap(True)
        self.rec_label.setObjectName("panel")
        self.rec_label.setMargin(12)
        lay.addWidget(self.rec_label)
        form = QFormLayout()
        prow = QHBoxLayout()
        self.proton_combo = QComboBox()
        bdl = QPushButton("Stáhnout Proton / Wine…")
        bdl.clicked.connect(self.download_proton)
        prow.addWidget(self.proton_combo, 1)
        prow.addWidget(bdl)
        form.addRow("Spouštěč:", prow)
        xrow = QHBoxLayout()
        self.prefix_edit = QLineEdit()
        bx = QPushButton("…")
        bx.clicked.connect(self.pick_prefix)
        xrow.addWidget(self.prefix_edit, 1)
        xrow.addWidget(bx)
        form.addRow("Umístění prefixu:", xrow)
        self.chk_menu = QCheckBox("Vytvořit ikonu v nabídce Start")
        self.chk_menu.setChecked(True)
        self.chk_desk = QCheckBox("Vytvořit ikonu i na ploše")
        self.chk_desk.setChecked(bool(self.cfg.get("desktop_shortcut")))
        form.addRow("", self.chk_menu)
        form.addRow("", self.chk_desk)
        lay.addLayout(form)
        umu = core.umu_available()
        note = QLabel(("Spouštění přes <b>umu-launcher</b> (doporučeno, stejné prostředí jako Steam)."
                       if umu and self.cfg.get("use_umu") else
                       "Spouštění přímo přes skript <b>proton</b>. Tip: nainstaluj <i>umu-launcher</i> "
                       "pro lepší kompatibilitu (protonfixes)."))
        note.setObjectName("muted")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch()
        self.stack.addWidget(w)

    def fill_protons(self, select_path: str = "", select_kind: str = "proton"):
        protons = core.find_protons(self.cfg)
        rec, text = core.recommend_proton(self.meta.details.get("protondb") or {}, protons, self.cfg)
        self.rec_label.setText(("🎮 " if rec else "⚠️ ") + text +
                               "\nStarší hry, které pod Protonem nejdou, můžeš zkusit přes Wine (Wine-GE, Kron4ek, WineHQ).")
        target = rkey(select_kind, select_path) if select_path else (rkey("proton", rec.path) if rec else "")
        fill_runner_combo(self.proton_combo, self.cfg, target)

    def download_proton(self):
        d = ProtonDownloadDialog(self.cfg, self)
        if d.exec():
            self.fill_protons(d.result_path, d.result_kind)

    def pick_prefix(self):
        d = QFileDialog.getExistingDirectory(self, "Kam uložit prefix", self.cfg["prefix_dir"])
        if d:
            self.prefix_edit.setText(str(Path(d) / core.slugify(self.name_edit.text())))

    # ---------- stránka 4: instalace ----------
    def _page_install(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.inst_status = QLabel("Připravuji…")
        self.inst_status.setObjectName("h2")
        lay.addWidget(self.inst_status)
        self.inst_bar = QProgressBar()
        self.inst_bar.setRange(0, 0)
        lay.addWidget(self.inst_bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(3000)
        f = QFont("monospace")
        f.setStyleHint(QFont.StyleHint.Monospace)
        f.setPointSize(9)
        self.log.setFont(f)
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.btn_swap = QPushButton("Vyměnit disk (další ISO)…")
        self.btn_swap.clicked.connect(self.swap_disc)
        self.btn_swap.setEnabled(False)
        self.btn_force = QPushButton("Instalace už skončila – pokračovat")
        self.btn_force.clicked.connect(self.installer_finished)
        self.btn_force.setEnabled(False)
        row.addWidget(self.btn_swap)
        row.addStretch()
        row.addWidget(self.btn_force)
        lay.addLayout(row)
        tip = QLabel("Během instalace nech v instalátoru výchozí cestu (C:\\…). "
                     "Spouštět hru na konci instalátoru nemusíš.")
        tip.setObjectName("muted")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        self.stack.addWidget(w)

    def logln(self, text: str):
        self.log.appendPlainText(text.rstrip())

    def start_install(self):
        g = self.game
        g.name = self.name_edit.text().strip() or "Hra"
        g.runner, g.proton = parse_rkey(self.proton_combo.currentData() or "")
        g.prefix = self.prefix_edit.text().strip()
        d = {} if self.no_match.isChecked() else self.meta.details
        metadata.apply_details(g, d)
        self.btn_next.setEnabled(False)
        self.btn_back.setEnabled(False)
        self.logln(f"Hra: {g.name}\n{'Wine' if g.runner == 'wine' else 'Proton'}: {g.proton}\nPrefix: {g.prefix}\n")
        try:
            core.prepare_prefix(Path(g.prefix))
        except Exception as e:
            return self.fail(f"Nelze vytvořit prefix: {e}")
        if d:
            run_bg(metadata.fetch_cover, d, core.COVERS_DIR / g.id,
                   on_done=lambda p: setattr(g, "cover", p or g.cover))
        src = self.src_edit.text().strip()
        if src.startswith("/dev/") or Path(src).suffix.lower() in MEDIA_EXT:
            self.inst_status.setText("Připojuji disk…")
            fn = (lambda: ("", core.mount_device(src))) if src.startswith("/dev/") else \
                (lambda: core.mount_iso(src))
            run_bg(fn, on_done=self._mounted, on_fail=self.fail)
        else:
            self._mounted(("", ""))

    def _mounted(self, res):
        self.loop_dev, self.media_mount = res
        src = self.src_edit.text().strip()
        is_media = src.startswith("/dev/") or Path(src).suffix.lower() in MEDIA_EXT
        if is_media and not (self.media_mount and Path(self.media_mount).is_dir()):
            return self.fail("Disk / ISO se nepodařilo připojit – není z čeho instalovat.")
        if self.media_mount:
            how = "rozbaleno do" if self.loop_dev.startswith("extract:") else "připojeno do"
            self.logln(f"Disk {how}: {self.media_mount}")
            try:
                self.logln("Obsah: " + ", ".join(sorted(p.name for p in Path(self.media_mount).iterdir())[:25]))
            except OSError as e:
                self.logln(f"Obsah nelze přečíst: {e}")
            self.installer = core.find_installer(self.media_mount)[0]
        elif Path(src).is_dir():
            self.installer = core.find_installer(src)[0]
        else:
            self.installer = src
        if self.installer and Path(self.installer).suffix.lower() not in (".exe", ".msi", ".bat"):
            self.logln(f"„{Path(self.installer).name}“ není spustitelný instalátor.")
            self.installer = ""
        if self.installer:
            self.logln(f"Instalátor: {self.installer}")
        # Prefix si Proton vytvoří sám při prvním spuštění – žádný wineboot předem
        self._prefix_ready(None)

    def run_proton(self, exe, args, on_finish, verb="waitforexitandrun"):
        g = self.game
        cmd = core.build_command(g, self.cfg, exe, args, verb=verb, wrappers=False)
        env = core.build_env(g, self.cfg)
        penv = QProcessEnvironment()
        for k, v in env.items():
            penv.insert(k, v)
        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(penv)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        if Path(exe).exists():
            self.proc.setWorkingDirectory(str(Path(exe).parent))
        self.proc.readyReadStandardOutput.connect(
            lambda: self.logln(bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")))
        self.proc.finished.connect(lambda code, _s: on_finish(code))
        self.proc.errorOccurred.connect(lambda e: self.logln(f"Chyba procesu: {e}"))
        self.logln("$ " + " ".join(shlex.quote(c) for c in cmd))
        self.proc_started = time.time()
        self.proc.start(cmd[0], cmd[1:])

    def _prefix_ready(self, code):
        g = self.game
        if code is not None:
            self.logln(f"Proces skončil (kód {code}).")
        if self.media_mount:
            self.watch_drive_d()
        if self.before is None:
            self.before = core.snapshot_exes(g.drive_c)
            self.before_lnk = core.snapshot_lnks(g.drive_c)
        if self.mode_existing.isChecked():
            self.goto_exe_page(existing=True)
            return
        if not self.installer:
            f, _ = QFileDialog.getOpenFileName(self, "Instalátor nenalezen – vyber ho ručně",
                                               self.media_mount or str(core.HOME),
                                               "Programy (*.exe *.msi);;Vše (*)")
            if not f:
                return self.fail("Nebyl vybrán instalátor.")
            self.installer = f
            self.logln(f"Instalátor (vybrán ručně): {f}")
        first = not (Path(g.prefix) / "dosdevices").exists()
        if g.runner == "proton" and core.umu_available() and self.cfg.get("use_umu", True) and \
                not (core.HOME / ".local/share/umu/steamrt3").exists():
            self.logln("umu poprvé stahuje Steam Linux Runtime (stovky MB) – první spuštění potrvá déle.")
        self.inst_status.setText(f"Probíhá instalace: {Path(self.installer).name}"
                                 + ("  (první spuštění vytváří prefix – může to chvíli trvat)" if first else ""))
        self.btn_force.setEnabled(True)
        self.btn_swap.setEnabled(True)
        # visící procesy z dřívějšího pokusu (např. wineboot) by Proton zablokovaly
        if (Path(g.prefix) / "dosdevices").exists() and core.kill_prefix(g):
            self.logln("Ukončeny staré Wine procesy v prefixu.")
        if self.installer.lower().endswith(".msi"):
            self.run_proton(core.WIN_MSIEXEC, ["/i", self.installer], self._installer_exited)
        else:
            self.run_proton(self.installer, [], self._installer_exited)

    def watch_drive_d(self):
        """Až Proton vytvoří prefix (dosdevices), namapuje disk jako D:."""
        dosdev = Path(self.game.prefix) / "dosdevices"
        if dosdev.is_dir():
            self.set_drive_d(self.media_mount, self.loop_dev or self.src_edit.text())
            return
        if not hasattr(self, "_drive_timer"):
            self._drive_timer = QTimer(self, interval=250)
            self._drive_tries = 0

            def tick():
                self._drive_tries += 1
                if (Path(self.game.prefix) / "dosdevices").is_dir():
                    self._drive_timer.stop()
                    self.set_drive_d(self.media_mount, self.loop_dev or self.src_edit.text())
                elif self._drive_tries > 2400:          # ~10 min
                    self._drive_timer.stop()
            self._drive_timer.timeout.connect(tick)
        self._drive_tries = 0
        self._drive_timer.start()

    def set_drive_d(self, mount: str, dev: str = ""):
        dosdev = Path(self.game.prefix) / "dosdevices"
        if not dosdev.is_dir():
            return
        dev = dev if dev.startswith("/dev/") else ""
        for name, target in (("d:", mount), ("d::", dev)):
            link = dosdev / name
            if link.is_symlink() or link.exists():
                link.unlink()
            if target:
                link.symlink_to(target)
        self.logln(f"Mechanika D: -> {mount}")

    def swap_disc(self):
        f, _ = QFileDialog.getOpenFileName(self, "Další disk (ISO)", str(Path(self.src_edit.text()).parent),
                                           "Obrazy (*.iso *.img)")
        if not f:
            return
        try:
            if self.loop_dev:
                core.unmount_iso(self.loop_dev)
            self.loop_dev, self.media_mount = core.mount_iso(f)
            self.set_drive_d(self.media_mount, self.loop_dev)
        except Exception as e:
            QMessageBox.warning(self, "Výměna disku", str(e))

    def _installer_exited(self, code):
        """Instalátor skončil – počkat, až doběhnou i jeho podprocesy (wineserver -w)."""
        took = time.time() - getattr(self, "proc_started", time.time())
        self.logln(f"Instalátor skončil (kód {code}) po {took:.0f} s.")
        new = core.snapshot_exes(self.game.drive_c) - (self.before or set())
        if took < 8 and code != 0 and not new:
            self.save_log()
            return self.fail(f"Instalátor se ukončil hned po spuštění (kód {code}).\n\n"
                             "Podívej se do logu níže – obvykle chybí Proton, soubor nejde spustit, "
                             f"nebo je poškozený.\nLog: {Path(self.game.prefix) / 'herna-install.log'}")
        self.logln("Čekám na dokončení podprocesů instalátoru…")
        ws = core.wineserver_binary(self.game)
        if not ws:
            return self.installer_finished()
        self.inst_status.setText("Dokončuji instalaci…")
        penv = QProcessEnvironment()
        for k, v in core.wineserver_env(self.game).items():
            penv.insert(k, v)
        self.proc = QProcess(self)
        self.proc.setProcessEnvironment(penv)
        self.proc.finished.connect(lambda *_: self.installer_finished())
        self.proc.errorOccurred.connect(lambda *_: self.installer_finished())
        self.proc.start(ws, ["-w"])

    def installer_finished(self):
        if self.stack.currentIndex() == 4:
            return
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            try:
                self.proc.finished.disconnect()
                self.proc.errorOccurred.disconnect()
            except TypeError:
                pass
        self.btn_force.setEnabled(False)
        self.btn_swap.setEnabled(False)
        self.goto_exe_page()

    # ---------- stránka 5: výběr exe ----------
    def _page_exe(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.exe_head = QLabel("Který soubor spouští hru?")
        self.exe_head.setObjectName("h2")
        lay.addWidget(self.exe_head)
        self.exe_dir = QLabel()
        self.exe_dir.setObjectName("muted")
        self.exe_dir.setWordWrap(True)
        self.exe_dir.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.exe_dir)
        self.exe_list = QListWidget()
        self.exe_list.setObjectName("plain")
        self.exe_list.itemDoubleClicked.connect(lambda _: self.finish())
        lay.addWidget(self.exe_list, 1)
        row = QHBoxLayout()
        b = QPushButton("Vybrat jiný soubor…")
        b.clicked.connect(self.pick_exe)
        row.addWidget(b)
        b2 = QPushButton("Spustit instalátor znovu / další (patch, DLC)…")
        b2.clicked.connect(self.run_another)
        row.addWidget(b2)
        row.addStretch()
        lay.addLayout(row)
        self.stack.addWidget(w)

    def _win_path(self, p: str) -> str:
        dc = str(self.game.drive_c)
        return ("C:" + p[len(dc):]).replace("/", "\\") if p.startswith(dc) else p

    def goto_exe_page(self, existing=False):
        g = self.game
        self.save_log()
        self.exe_list.clear()
        src = self.src_edit.text().strip()
        if existing:
            root = str(Path(src).parent) if Path(src).suffix.lower() in EXE_EXT else (self.media_mount or src)
            cands, inst = core.detect_game_exes(g.drive_c, set(), set(), g.name, search_root=root)
            if Path(src).suffix.lower() in EXE_EXT:
                cands = [{"path": src, "args": "", "reason": "přetažený soubor", "score": 9999}] + \
                    [c for c in cands if c["path"] != src]
        else:
            cands, inst = core.detect_game_exes(g.drive_c, self.before or set(), self.before_lnk, g.name)
        self.install_dir = inst
        self.exe_dir.setText(f"📂 Instalační složka: {self._win_path(inst)}" if inst
                             else "Instalační složku se nepodařilo jednoznačně určit – vyber soubor ze seznamu.")
        for i, c in enumerate(cands[:40]):
            star = "★ " if i == 0 else "    "
            it = QListWidgetItem(f"{star}{Path(c['path']).name}   —   {c['reason']}\n      {self._win_path(c['path'])}")
            it.setData(Qt.ItemDataRole.UserRole, c["path"])
            it.setData(Qt.ItemDataRole.UserRole + 1, c.get("args", ""))
            it.setToolTip(c["path"])
            self.exe_list.addItem(it)
        if cands:
            self.exe_list.setCurrentRow(0)
            self.exe_head.setText(f"Rozpoznáno automaticky: {Path(cands[0]['path']).name}")
        else:
            self.exe_head.setText("Spouštěcí soubor nenalezen – vyber ho ručně")
        self.inst_bar.setRange(0, 1)
        self.inst_bar.setValue(1)
        self.goto(4)

    def pick_exe(self):
        f, _ = QFileDialog.getOpenFileName(self, "Spouštěcí soubor hry", str(self.game.drive_c),
                                           "Programy (*.exe *.bat *.lnk);;Vše (*)")
        if f:
            it = QListWidgetItem(f)
            it.setData(Qt.ItemDataRole.UserRole, f)
            self.exe_list.insertItem(0, it)
            self.exe_list.setCurrentRow(0)

    def run_another(self):
        f, _ = QFileDialog.getOpenFileName(self, "Spustit v prefixu", self.media_mount or str(core.HOME),
                                           "Programy (*.exe *.msi)")
        if f:
            self.installer = f
            self.goto(3)
            self.btn_next.setEnabled(False)
            self.inst_bar.setRange(0, 0)
            self._prefix_ready(0)

    def finish(self):
        it = self.exe_list.currentItem()
        if not it:
            QMessageBox.warning(self, "Herna", "Vyber spouštěcí soubor hry.")
            return
        g = self.game
        g.exe = it.data(Qt.ItemDataRole.UserRole)
        g.workdir = str(Path(g.exe).parent)
        if not g.args and it.data(Qt.ItemDataRole.UserRole + 1):
            g.args = it.data(Qt.ItemDataRole.UserRole + 1).replace("\x00", "").strip()
        icon_path = core.ICONS_DIR / f"{g.id}.png"
        g.icon = core.extract_exe_icon(g.exe, icon_path)
        img = QImage(g.cover) if (not g.icon and g.cover and Path(g.cover).exists()) else QImage()
        if not img.isNull():
            side = min(img.width(), img.height())
            img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
            core.ICONS_DIR.mkdir(parents=True, exist_ok=True)
            img.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation).save(str(icon_path))
            g.icon = str(icon_path)
        self.lib.add(g)
        if self.chk_menu.isChecked() or self.chk_desk.isChecked():
            old = self.cfg.get("desktop_shortcut")
            self.cfg["desktop_shortcut"] = self.chk_desk.isChecked()
            if self.chk_menu.isChecked():
                core.write_desktop_entry(g, self.cfg)
            elif self.chk_desk.isChecked():   # jen plocha
                core.write_desktop_entry(g, self.cfg)
                g.desktop_file.unlink(missing_ok=True)
            self.cfg["desktop_shortcut"] = old
        self.cleanup()
        self.accept()

    # ---------- navigace ----------
    TITLES = ["1/4  Zdroj instalace", "2/4  Která hra to je?", "3/4  Proton a prefix",
              "4/4  Instalace", "Hotovo – vyber spouštěcí soubor"]

    def goto(self, i):
        self.stack.setCurrentIndex(i)
        self.header.setText(self.TITLES[i])
        self.btn_back.setEnabled(i in (1, 2))
        self.btn_next.setEnabled(i != 3)
        self.btn_next.setText({2: "Instalovat", 4: "Dokončit"}.get(i, "Další →"))
        if i == 2 and self.mode_existing.isChecked():
            self.btn_next.setText("Vytvořit")

    def back(self):
        self.goto(max(0, self.stack.currentIndex() - 1))

    def next(self):
        i = self.stack.currentIndex()
        if i == 0:
            src = self.src_edit.text().strip()
            if not src or not (src.startswith("/dev/") or Path(src).exists()):
                QMessageBox.warning(self, "Herna", "Vyber existující soubor, složku nebo mechaniku.")
                return
            self.goto(1)
            if self.results.count() == 0:
                self.do_search()
        elif i == 1:
            if not self.name_edit.text().strip():
                QMessageBox.warning(self, "Herna", "Zadej název hry.")
                return
            if not self.no_match.isChecked() and not self.meta.details and self.results.currentItem() \
                    and self.results.currentItem().data(Qt.ItemDataRole.UserRole):
                QMessageBox.information(self, "Herna", "Chvilku – ještě se načítají informace o hře.")
                return
            self.prefix_edit.setText(str(Path(self.cfg["prefix_dir"]) /
                                         core.slugify(self.name_edit.text())))
            self.fill_protons()
            self.goto(2)
        elif i == 2:
            if not self.proton_combo.currentData():
                QMessageBox.warning(self, "Herna", "Nejdřív stáhni nebo vyber Proton / Wine.")
                return
            kind, path = parse_rkey(self.proton_combo.currentData())
            probe = Game(id="x", name="x", prefix="", runner=kind, proton=path)
            if core.wine_problem(probe):
                QMessageBox.warning(self, "Herna", core.wine_problem(probe))
                return
            pfx = Path(self.prefix_edit.text().strip())
            if pfx.exists() and any(pfx.iterdir()):
                if ask(self, "Herna", f"Složka {pfx} už existuje a není prázdná.\n"
                                        "Použít ji jako prefix (např. pro existující prefix)?") \
                        != QMessageBox.StandardButton.Yes:
                    return
            if parse_rkey(self.proton_combo.currentData())[0] == "proton" and \
                    self.cfg.get("use_umu", True) and not core.umu_available():
                ensure_umu(self, self.cfg)
            self.goto(3)
            self.start_install()
        elif i == 4:
            self.finish()

    def save_log(self):
        try:
            p = Path(self.game.prefix) / "herna-install.log"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(self.log.toPlainText())
        except OSError:
            pass

    def fail(self, msg):
        self.inst_status.setText("Chyba")
        self.inst_bar.setRange(0, 1)
        self.logln(f"\n!!! {msg}")
        self.save_log()
        self.btn_back.setEnabled(True)
        QMessageBox.critical(self, "Herna", msg)

    def cleanup(self):
        if self.loop_dev:
            core.unmount_iso(self.loop_dev)
            self.loop_dev = ""

    def reject(self):
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            if ask(self, "Herna", "Instalace běží. Opravdu zrušit?") \
                    != QMessageBox.StandardButton.Yes:
                return
            self.proc.kill()
            core.kill_prefix(self.game)
        self.cleanup()
        super().reject()


# --------------------------------------------------------------------------- #
# Nastavení hry
# --------------------------------------------------------------------------- #
class GameSettingsDialog(QDialog):
    def __init__(self, g: Game, cfg: Config, parent=None):
        super().__init__(parent)
        self.g, self.cfg = g, cfg
        self.setWindowTitle(f"Nastavení – {g.name}")
        self.resize(620, 520)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(g.name)
        form.addRow("Název:", self.name)
        er = QHBoxLayout()
        self.exe = QLineEdit(g.exe)
        b = QPushButton("…")
        b.clicked.connect(self.pick_exe)
        ba = QPushButton("🔍 Najít automaticky")
        ba.clicked.connect(self.auto_exe)
        er.addWidget(self.exe, 1)
        er.addWidget(b)
        er.addWidget(ba)
        form.addRow("Spouštěcí soubor:", er)
        self.args = QLineEdit(g.args)
        self.args.setPlaceholderText("např. -windowed -nointro")
        form.addRow("Parametry:", self.args)
        pr = QHBoxLayout()
        self.proton = QComboBox()
        fill_runner_combo(self.proton, cfg, rkey(g.runner, g.proton))
        bd = QPushButton("Stáhnout…")
        bd.clicked.connect(self.dl)
        pr.addWidget(self.proton, 1)
        pr.addWidget(bd)
        form.addRow("Spouštěč:", pr)
        cr = QHBoxLayout()
        self.cover_path = g.cover
        self.cover_lbl = QLabel(Path(g.cover).name if g.cover else "výchozí")
        self.cover_lbl.setObjectName("muted")
        bc = QPushButton("Vybrat obrázek…")
        bc.clicked.connect(self.pick_cover)
        bcr = QPushButton("Zrušit")
        bcr.clicked.connect(lambda: (setattr(self, "cover_path", ""), self.cover_lbl.setText("výchozí")))
        cr.addWidget(self.cover_lbl, 1)
        cr.addWidget(bc)
        cr.addWidget(bcr)
        form.addRow("Obal:", cr)
        self.appid = QLineEdit(str(g.steam_appid or ""))
        self.appid.setPlaceholderText("Steam AppID (pro ProtonDB a protonfixes)")
        form.addRow("Steam AppID:", self.appid)
        lay.addLayout(form)

        opts = QGridLayout()
        self.c_dxvk = QCheckBox("DXVK / VKD3D (jen Proton; vypnout = WineD3D)")
        self.c_esync = QCheckBox("Esync")
        self.c_fsync = QCheckBox("Fsync")
        self.c_nvapi = QCheckBox("NVAPI (DLSS, NVIDIA)")
        self.c_mango = QCheckBox("MangoHud" + ("" if shutil.which("mangohud") else " (nenainstalován)"))
        self.c_gm = QCheckBox("GameMode" + ("" if shutil.which("gamemoderun") else " (nenainstalován)"))
        for i, (c, v) in enumerate(((self.c_dxvk, g.dxvk), (self.c_esync, g.esync), (self.c_fsync, g.fsync),
                                    (self.c_nvapi, g.nvapi), (self.c_mango, g.mangohud),
                                    (self.c_gm, g.gamemode))):
            c.setChecked(v)
            opts.addWidget(c, i // 2, i % 2)
        lay.addLayout(opts)
        lay.addWidget(QLabel("Vlastní proměnné prostředí (KLÍČ=hodnota, na řádek):"))
        self.env = QPlainTextEdit("\n".join(f"{k}={v}" for k, v in (g.env or {}).items()))
        self.env.setPlaceholderText("DXVK_HUD=fps\nPROTON_ENABLE_WAYLAND=1")
        lay.addWidget(self.env, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        czech_buttons(bb)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def pick_exe(self):
        f, _ = QFileDialog.getOpenFileName(self, "Spouštěcí soubor", str(self.g.drive_c),
                                           "Programy (*.exe *.bat);;Vše (*)")
        if f:
            self.exe.setText(f)

    def pick_cover(self):
        f, _ = QFileDialog.getOpenFileName(self, "Obrázek obalu (nejlépe na výšku 2:3)", str(core.HOME),
                                           "Obrázky (*.jpg *.jpeg *.png *.webp)")
        if f:
            core.COVERS_DIR.mkdir(parents=True, exist_ok=True)
            for old in core.COVERS_DIR.glob(self.g.id + ".*"):
                old.unlink(missing_ok=True)
            dest = core.COVERS_DIR / (self.g.id + Path(f).suffix.lower())
            shutil.copy(f, dest)
            self.cover_path = str(dest)
            self.cover_lbl.setText(Path(f).name)

    def auto_exe(self):
        g = self.g
        cands, _ = core.detect_game_exes(g.drive_c, set(), set(), self.name.text())
        lnk_cands, _ = core.detect_game_exes(g.drive_c, core.snapshot_exes(g.drive_c), set(), self.name.text())
        seen, items = set(), []
        for c in lnk_cands + cands:          # zástupci první, pak heuristika
            if c["path"] not in seen:
                seen.add(c["path"])
                items.append(c)
        if not items:
            QMessageBox.information(self, "Herna", "V prefixu jsem nenašel žádný vhodný .exe.")
            return
        m = QMenu(self)
        for c in items[:15]:
            act = m.addAction(f"{Path(c['path']).name}  —  {c['reason']}")
            act.setToolTip(c["path"])
            act.triggered.connect(lambda _=False, c=c: (self.exe.setText(c["path"]),
                                                        c["args"] and not self.args.text()
                                                        and self.args.setText(c["args"])))
        m.exec(self.sender().mapToGlobal(self.sender().rect().bottomLeft()))

    def dl(self):
        d = ProtonDownloadDialog(self.cfg, self)
        if d.exec():
            fill_runner_combo(self.proton, self.cfg, rkey(d.result_kind, d.result_path))

    def save(self):
        g = self.g
        g.name = self.name.text().strip() or g.name
        if self.exe.text() != g.exe:
            g.exe = self.exe.text()
            g.workdir = str(Path(g.exe).parent)
        g.args = self.args.text().replace("\x00", "").strip()
        g.cover = self.cover_path
        if self.proton.currentData():
            new_runner, new_path = parse_rkey(self.proton.currentData())
            if new_runner == "wine" and g.runner != "wine" and core.proton_made_prefix(g):
                QMessageBox.information(self, "Herna",
                                        "Prefix této hry vytvořil Proton. Obyčejné Wine s ním nemusí fungovat "
                                        "(hlavně starší verze jako Wine-GE 8).\nPokud hra, winecfg nebo winetricks "
                                        "nepůjdou, nainstaluj hru znovu do nového prefixu a rovnou zvol Wine.")
            g.runner, g.proton = new_runner, new_path
        try:
            g.steam_appid = int(self.appid.text() or 0)
        except ValueError:
            pass
        g.dxvk, g.esync, g.fsync = self.c_dxvk.isChecked(), self.c_esync.isChecked(), self.c_fsync.isChecked()
        g.nvapi, g.mangohud, g.gamemode = self.c_nvapi.isChecked(), self.c_mango.isChecked(), self.c_gm.isChecked()
        env = {}
        for line in self.env.toPlainText().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
        g.env = env
        self.accept()


# --------------------------------------------------------------------------- #
# Nastavení aplikace
# --------------------------------------------------------------------------- #
def ask(parent, title: str, text: str):
    """Ano/Ne dialog s českými tlačítky (nezávisle na překladech Qt)."""
    box = QMessageBox(QMessageBox.Icon.Question, title, text,
                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, parent)
    box.button(QMessageBox.StandardButton.Yes).setText("Ano")
    box.button(QMessageBox.StandardButton.No).setText("Ne")
    return QMessageBox.StandardButton(box.exec())


def czech_buttons(bb: QDialogButtonBox):
    SB = QDialogButtonBox.StandardButton
    for sb, text in ((SB.Save, "Uložit"), (SB.Cancel, "Zrušit"), (SB.Ok, "OK"), (SB.Close, "Zavřít")):
        b = bb.button(sb)
        if b:
            b.setText(text)


class SettingsDialog(QDialog):
    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Nastavení")
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)

        gen = QWidget()
        form = QFormLayout(gen)
        self.prefix = self._dir_row(cfg["prefix_dir"])
        form.addRow("Výchozí složka prefixů:", self.prefix[0])
        self.dl = self._dir_row(cfg["proton_download_dir"])
        form.addRow("Kam stahovat Proton:", self.dl[0])
        hint = QLabel("Tip: ~/.local/share/Steam/compatibilitytools.d → Proton uvidí i Steam.")
        hint.setObjectName("muted")
        form.addRow("", hint)
        self.umu = QCheckBox("Spouštět přes umu-launcher (doporučeno)")
        self.umu.setChecked(cfg.get("use_umu", True))
        umu_row = QHBoxLayout()
        umu_row.addWidget(self.umu, 1)
        self.umu_state = QLabel("✔ " + core.umu_available() if core.umu_available() else "není nainstalován")
        self.umu_state.setObjectName("muted")
        bu = QPushButton("Stáhnout / aktualizovat umu")
        bu.clicked.connect(self.get_umu)
        umu_row.addWidget(bu)
        form.addRow("", umu_row)
        form.addRow("", self.umu_state)
        self.desk = QCheckBox("Vytvářet ikony i na ploše")
        self.desk.setChecked(cfg.get("desktop_shortcut", False))
        form.addRow("", self.desk)
        self.theme = QComboBox()
        for key, t in THEMES.items():
            self.theme.addItem(t["label"], key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(cfg.get("theme", "dark"))))
        form.addRow("Vzhled:", self.theme)
        tabs.addTab(gen, "Obecné")

        pw = QWidget()
        pl = QVBoxLayout(pw)
        pl.addWidget(QLabel("Nalezené verze Protonu a Wine:"))
        self.plist = QListWidget()
        self.plist.setObjectName("plain")
        pl.addWidget(self.plist, 1)
        row = QHBoxLayout()
        b1 = QPushButton("Stáhnout Proton / Wine…")
        b1.clicked.connect(self.download)
        b2 = QPushButton("Nastavit jako výchozí")
        b2.clicked.connect(self.set_default)
        b3 = QPushButton("Smazat")
        b3.setObjectName("danger")
        b3.clicked.connect(self.delete)
        b4 = QPushButton("Přidat složku…")
        b4.clicked.connect(self.add_dir)
        for b in (b1, b2, b4):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(b3)
        pl.addLayout(row)
        self.default_proton = cfg.get("default_proton", "")
        tabs.addTab(pw, "Proton a Wine")

        dbw = QWidget()
        dl = QVBoxLayout(dbw)
        dl.addWidget(QLabel("Kde hledat informace o hrách (obal, popis, žánr):"))
        self.src_checks = {}
        on = cfg.get("meta_sources", metadata.DEFAULT_SOURCES)
        for key, text in (("steam", "Steam – hry ze Steamu, hodnocení ProtonDB"),
                          ("gog", "GOG – hlavně starší a DRM-free hry"),
                          ("wiki", "Wikipedie / Wikidata – i hry mimo obchody, popis česky, pokud existuje"),
                          ("igdb", "IGDB – největší herní databáze (vyžaduje klíč níže)")):
            c = QCheckBox(text)
            c.setChecked(key in on)
            self.src_checks[key] = c
            dl.addWidget(c)
        f2 = QFormLayout()
        self.igdb_id = QLineEdit(cfg.get("igdb_client_id", ""))
        self.igdb_secret = QLineEdit(cfg.get("igdb_client_secret", ""))
        self.igdb_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self.sgdb = QLineEdit(cfg.get("steamgriddb_key", ""))
        self.sgdb.setEchoMode(QLineEdit.EchoMode.Password)
        f2.addRow("IGDB Client ID:", self.igdb_id)
        f2.addRow("IGDB Client Secret:", self.igdb_secret)
        f2.addRow("SteamGridDB API klíč:", self.sgdb)
        dl.addLayout(f2)
        help_ = QLabel('IGDB: zdarma na <a href="https://dev.twitch.tv/console/apps">dev.twitch.tv</a> '
                       '(Register Application → Client ID + New Secret).<br>'
                       'SteamGridDB: zdarma na <a href="https://www.steamgriddb.com/profile/preferences/api">'
                       'steamgriddb.com</a> – hezké obaly skoro ke všem hrám.<br>'
                       'Klíče se ukládají jen do ~/.config/herna/config.json.')
        help_.setOpenExternalLinks(True)
        help_.setWordWrap(True)
        help_.setObjectName("muted")
        dl.addWidget(help_)
        dl.addStretch()
        tabs.addTab(dbw, "Databáze her")
        self.refresh()

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        czech_buttons(bb)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def get_umu(self):
        if core.umu_available() and not core.shutil.which("umu-run"):
            (core.UMU_DIR / "umu-run").unlink(missing_ok=True)
        if ensure_umu(self, self.cfg, ask_first=False):
            self.umu_state.setText("✔ " + core.umu_available())
            self.umu.setChecked(True)

    def _dir_row(self, value):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        e = QLineEdit(value)
        b = QPushButton("…")
        b.clicked.connect(lambda: (d := QFileDialog.getExistingDirectory(self, "Složka", e.text()))
                          and e.setText(d))
        h.addWidget(e, 1)
        h.addWidget(b)
        return w, e

    def refresh(self):
        self.plist.clear()
        for p in core.find_runners(self.cfg, include_incompatible=True):
            star = "★ " if p.path == self.default_proton else ""
            warn = "" if p.compatible else f"   ⚠ pro {p.arch.upper()} – na tomto PC nejde spustit, smaž ho"
            it = QListWidgetItem(f"{star}{p.label}{warn}   {p.path}")
            if not p.compatible:
                it.setForeground(QColor("#e05555"))
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.plist.addItem(it)

    def download(self):
        self.cfg["proton_download_dir"] = self.dl[1].text()
        if ProtonDownloadDialog(self.cfg, self).exec():
            self.refresh()

    def set_default(self):
        it = self.plist.currentItem()
        if it:
            p = it.data(Qt.ItemDataRole.UserRole)
            if not p.compatible:
                QMessageBox.warning(self, "Herna", f"{p.name} je pro {p.arch} – na tomto počítači nepoběží.")
                return
            if p.kind != "proton":
                QMessageBox.information(self, "Herna", "Výchozí může být jen Proton – Wine se volí u konkrétní hry.")
                return
            self.default_proton = p.path
            self.refresh()

    def add_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Složka s verzemi Protonu / Wine")
        if d:
            self.cfg.setdefault("extra_proton_dirs", []).append(d)
            self.cfg.setdefault("extra_wine_dirs", []).append(d)
            self.refresh()

    def delete(self):
        it = self.plist.currentItem()
        if not it:
            return
        p = it.data(Qt.ItemDataRole.UserRole)
        if p.source == "Steam (oficiální)":
            QMessageBox.information(self, "Herna", "Oficiální Proton odinstaluj ve Steamu.")
            return
        if p.source == "systém":
            QMessageBox.information(self, "Herna", "Systémové Wine odinstaluj správcem balíčků (dnf).")
            return
        if ask(self, "Herna", f"Smazat {p.name}?\n{p.path}") == QMessageBox.StandardButton.Yes:
            shutil.rmtree(p.path, ignore_errors=True)
            self.refresh()

    def save(self):
        self.cfg.update({
            "prefix_dir": self.prefix[1].text(),
            "proton_download_dir": self.dl[1].text(),
            "use_umu": self.umu.isChecked(),
            "desktop_shortcut": self.desk.isChecked(),
            "theme": self.theme.currentData(),
            "default_proton": self.default_proton,
            "meta_sources": [k for k, c in self.src_checks.items() if c.isChecked()],
            "igdb_client_id": self.igdb_id.text().strip(),
            "igdb_client_secret": self.igdb_secret.text().strip(),
            "steamgriddb_key": self.sgdb.text().strip(),
        })
        self.cfg.save()
        self.accept()


# --------------------------------------------------------------------------- #
# Hlavní okno
# --------------------------------------------------------------------------- #
class DropFrame(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop")
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        big = QLabel("🎮")
        big.setStyleSheet("font-size: 54pt;")
        big.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t = QLabel("Přetáhni sem instalátor, ISO nebo složku s hrou")
        t.setObjectName("h2")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s = QLabel("…nebo vlož disk do mechaniky a klikni na „Přidat hru“")
        s.setObjectName("muted")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(big)
        lay.addWidget(t)
        lay.addWidget(s)

    def set_active(self, on: bool):
        self.setProperty("active", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class DetailPanel(QWidget):
    def __init__(self, main: "MainWindow"):
        super().__init__()
        self.main = main
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumWidth(340)
        self.setMaximumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 18)
        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.cover)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.title.setWordWrap(True)
        lay.addWidget(self.title)
        self.meta = QLabel()
        self.meta.setWordWrap(True)
        self.meta.setTextFormat(Qt.TextFormat.RichText)
        self.meta.setOpenExternalLinks(True)
        lay.addWidget(self.meta)
        self.play = QPushButton("▶  Hrát")
        self.play.setObjectName("play")
        self.play.clicked.connect(lambda: self.main.play_toggle(self.g))
        lay.addWidget(self.play)
        grid = QGridLayout()
        btns = [("⚙ Nastavení", lambda: self.main.edit_game(self.g)),
                ("📁 Složka prefixu", lambda: self.main.open_prefix(self.g)),
                ("🍷 Winecfg", lambda: self.main.winecfg(self.g)),
                ("🧪 Winetricks", lambda: self.main.winetricks(self.g)),
                ("▶ Spustit .exe v prefixu…", lambda: self.main.run_in_prefix(self.g)),
                ("🔎 Info o hře…", lambda: self.main.refresh_info(self.g)),
                ("📄 Log", lambda: self.main.show_log(self.g)),
                ("🗑 Odebrat", lambda: self.main.remove_game(self.g))]
        for i, (t, fn) in enumerate(btns):
            b = QPushButton(t)
            b.clicked.connect(fn)
            if "Odebrat" in t:
                b.setObjectName("danger")
            grid.addWidget(b, i // 2, i % 2)
        lay.addLayout(grid)
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        self.desc.setObjectName("muted")
        self.desc.setAlignment(Qt.AlignmentFlag.AlignTop)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        sc.setWidget(self.desc)
        lay.addWidget(sc, 1)
        self.g = None

    def set_play_state(self, state: str, extra: str = ""):
        text, name, tip = {
            "idle": ("▶  Hrát", "play", "Spustit hru"),
            "starting": ("⏳  Spouštím…", "starting", "Hra se spouští – kliknutím spuštění zrušíš"),
            "running": ("⏹  Zastavit", "stop", "Hra běží – kliknutím ji ukončíš"),
        }[state]
        if extra:
            text += f"  {extra}"
        if self.play.objectName() != name or self.play.text() != text:
            self.play.setObjectName(name)
            self.play.setText(text)
            self.play.setToolTip(tip)
            self.play.style().unpolish(self.play)
            self.play.style().polish(self.play)

    def show_game(self, g: Game | None):
        self.g = g
        self.setVisible(g is not None)
        if not g:
            return
        self.main.update_play_states()
        self.cover.setPixmap(rounded(cover_pixmap(g, 220, 330)))
        self.title.setText(g.name)
        last = time.strftime("%d.%m.%Y %H:%M", time.localtime(g.last_played)) if g.last_played else "nikdy"
        proton = Path(g.proton).name if g.proton else "?"
        warn = "" if core.runner_ok(g) else " ⚠️ nenalezen"
        self.meta.setText(
            (f"{tier_badge(g.protondb_tier)}<br><br>" if g.protondb_tier else "") +
            f"<b>{'Wine' if g.runner == 'wine' else 'Proton'}:</b> {proton}{warn}<br>"
            f"<b>Odehráno:</b> {core.human_time(g.playtime)}<br>"
            f"<b>Naposledy:</b> {last}<br>"
            + (f"<b>Žánr:</b> {', '.join(g.genres)}<br>" if g.genres else "")
            + (f"<b>Vývojář:</b> {', '.join(g.developers)}<br>" if g.developers else "")
            + (f"<b>Vydáno:</b> {g.release}<br>" if g.release else "")
            + (f'<a href="{g.meta_url}">{metadata.SOURCE_LABEL.get(g.meta_source, "Web")}</a>'
               if g.meta_url else ""))
        self.desc.setText(g.description or "")


class MainWindow(QMainWindow):
    def __init__(self, cfg: Config, lib: Library):
        super().__init__()
        self.cfg, self.lib = cfg, lib
        self.lib_mtime = self._mtime()
        self.known_media: set = set()
        self.setWindowTitle(f"{core.APP_NAME} – herní knihovna pro Proton")
        self.setWindowIcon(QIcon.fromTheme("applications-games"))
        self.resize(1200, 760)
        self.setAcceptDrops(True)

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 12, 16, 12)

        top = QHBoxLayout()
        logo = QLabel(f"🎮  {core.APP_NAME}")
        logo.setObjectName("title")
        top.addWidget(logo)
        top.addSpacing(20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Hledat v knihovně…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.search.setMaximumWidth(360)
        top.addWidget(self.search)
        top.addStretch()
        add = QPushButton("＋  Přidat hru")
        add.setObjectName("primary")
        add.clicked.connect(lambda: self.add_game())
        top.addWidget(add)
        th = QToolButton(text="◐")
        th.setToolTip("Vzhled")
        th.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        thm = QMenu(th)
        for key, t in THEMES.items():
            act = thm.addAction(t["label"])
            act.triggered.connect(lambda _=False, k=key: self.set_theme(k))
        th.setMenu(thm)
        top.addWidget(th)
        st = QPushButton("⚙")
        st.setToolTip("Nastavení")
        st.clicked.connect(self.settings)
        top.addWidget(st)
        root.addLayout(top)

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        self.banner_text = QLabel()
        bl.addWidget(self.banner_text, 1)
        self.banner_btn = QPushButton("Instalovat z disku")
        self.banner_btn.setObjectName("primary")
        bl.addWidget(self.banner_btn)
        bx = QToolButton(text="✕")
        bx.clicked.connect(self.banner.hide)
        bl.addWidget(bx)
        self.banner.hide()
        root.addWidget(self.banner)

        split = QSplitter()
        self.stack = QStackedWidget()
        self.drop = DropFrame()
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setIconSize(QSize(160, 240))
        self.grid.setGridSize(QSize(190, 300))
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setWordWrap(True)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.context_menu)
        self.grid.currentItemChanged.connect(self.select)
        self.grid.itemDoubleClicked.connect(
            lambda it: self.play(self.lib.games.get(it.data(Qt.ItemDataRole.UserRole))))
        self.stack.addWidget(self.drop)
        self.stack.addWidget(self.grid)
        split.addWidget(self.stack)
        self.detail = DetailPanel(self)
        split.addWidget(self.detail)
        split.setStretchFactor(0, 1)
        root.addWidget(split, 1)
        self.statusBar().showMessage(self._status_text())

        self.sessions: dict = {}
        self._last_running: set = set()
        self.refresh()
        self.play_timer = QTimer(self, interval=1500)
        self.play_timer.timeout.connect(self.update_play_states)
        self.play_timer.start()
        self.disc_timer = QTimer(self, interval=4000)
        self.disc_timer.timeout.connect(self.check_discs)
        self.disc_timer.start()
        self.check_discs(initial=True)
        if not core.IS_LINUX:
            QTimer.singleShot(300, lambda: QMessageBox.information(
                self, core.APP_NAME, "Herna spouští hry přes Proton, který funguje jen na Linuxu.\n"
                                     "Na Windows lze pouze procházet knihovnu."))
        elif not core.find_protons(cfg):
            QTimer.singleShot(400, self.first_run)
        elif any(not p.compatible for p in core.find_protons(cfg, include_incompatible=True)):
            QTimer.singleShot(500, self.warn_bad_protons)
        elif cfg.get("use_umu", True) and not core.umu_available():
            QTimer.singleShot(600, lambda: (ensure_umu(self, self.cfg), self.statusBar().showMessage(self._status_text())))

    # ---------- obecné ----------
    def _mtime(self):
        try:
            return core.LIBRARY_FILE.stat().st_mtime
        except OSError:
            return 0

    def _status_text(self):
        umu = "umu-launcher" if (core.umu_available() and self.cfg.get("use_umu")) else "proton skript"
        run = [self.lib.games[i].name for i in getattr(self, "_last_running", set()) if i in self.lib.games]
        playing = f"  •  ▶ {', '.join(run)}" if run else ""
        return (f"{len(self.lib.games)} her{playing}  •  {len(core.find_protons(self.cfg))} Protonů, "
                f"{len(core.find_wines(self.cfg))} Wine  •  Proton přes: {umu}")

    def changeEvent(self, e):
        if e.type() == e.Type.ActivationChange and self.isActiveWindow():
            m = self._mtime()
            if m != self.lib_mtime:
                self.lib.load()
                self.refresh()
        super().changeEvent(e)

    def refresh(self):
        self.lib_mtime = self._mtime()
        sel = self.detail.g.id if self.detail.g else None
        flt = self.search.text().lower()
        self.grid.blockSignals(True)
        self.grid.clear()
        for g in self.lib.sorted():
            if flt and flt not in g.name.lower():
                continue
            it = QListWidgetItem(QIcon(rounded(cover_pixmap(g, 160, 240), 10)), g.name)
            it.setData(Qt.ItemDataRole.UserRole, g.id)
            it.setSizeHint(QSize(180, 290))
            it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.grid.addItem(it)
            if g.id == sel:
                self.grid.setCurrentItem(it)
        self.grid.blockSignals(False)
        self.stack.setCurrentIndex(1 if self.lib.games else 0)
        g = self.lib.games.get(sel) if sel else None
        self.detail.show_game(g)
        self.statusBar().showMessage(self._status_text())

    def select(self, cur, _prev=None):
        self.detail.show_game(self.lib.games.get(cur.data(Qt.ItemDataRole.UserRole)) if cur else None)

    def warn_bad_protons(self):
        bad = [p for p in core.find_protons(self.cfg, include_incompatible=True) if not p.compatible]
        names = "\n".join(f"• {p.name} ({p.arch}) – {p.path}" for p in bad)
        if ask(self, core.APP_NAME, f"Tyto verze Protonu jsou pro jinou architekturu a na tomto počítači "
                                    f"nepoběží (proto instalace hned končila):\n\n{names}\n\n"
                                    "Smazat je a stáhnout správnou verzi?") == QMessageBox.StandardButton.Yes:
            for p in bad:
                if p.source != "Steam (oficiální)":
                    shutil.rmtree(p.path, ignore_errors=True)
            for g in self.lib.games.values():          # hry s neplatným Protonem
                if any(g.proton == p.path for p in bad):
                    g.proton = ""
            self.lib.save()
            ProtonDownloadDialog(self.cfg, self).exec()
            good = core.latest_ge(core.find_protons(self.cfg))
            if good:
                for g in self.lib.games.values():
                    if not g.proton:
                        g.proton = good.path
                self.lib.save()
            self.refresh()

    def first_run(self):
        if ask(self, core.APP_NAME, "Nenašel jsem žádný Proton.\n"
                                "Stáhnout teď nejnovější Proton-GE?") == QMessageBox.StandardButton.Yes:
            ProtonDownloadDialog(self.cfg, self).exec()
        ensure_umu(self, self.cfg)
        self.statusBar().showMessage(self._status_text())

    # ---------- drag & drop ----------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.drop.set_active(True)
            self.stack.setCurrentIndex(0)

    def dragLeaveEvent(self, e):
        self.drop.set_active(False)
        self.stack.setCurrentIndex(1 if self.lib.games else 0)

    def dropEvent(self, e):
        self.drop.set_active(False)
        self.stack.setCurrentIndex(1 if self.lib.games else 0)
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            QTimer.singleShot(0, lambda: self.add_game(urls[0]))

    # ---------- disky ----------
    def check_discs(self, initial=False):
        if not core.IS_LINUX or not shutil.which("lsblk"):
            return
        media = {d["dev"]: d for d in core.optical_drives() if d["label"] or d["mount"]}
        new = set(media) - self.known_media
        self.known_media = set(media)
        if new and not initial:
            dev = next(iter(new))
            self.banner_text.setText(f"💿 Vložen disk <b>{media[dev]['label'] or dev}</b> v {dev}")
            try:
                self.banner_btn.clicked.disconnect()
            except TypeError:
                pass
            self.banner_btn.clicked.connect(lambda: (self.banner.hide(), self.add_game(dev)))
            self.banner.show()
        elif not media:
            self.banner.hide()

    # ---------- akce ----------
    def add_game(self, source: str = ""):
        if not core.IS_LINUX:
            QMessageBox.information(self, core.APP_NAME, "Instalace her funguje jen na Linuxu.")
            return
        w = AddGameWizard(self.cfg, self.lib, source, self)
        if w.exec():
            self.refresh()
            for i in range(self.grid.count()):
                if self.grid.item(i).data(Qt.ItemDataRole.UserRole) == w.game.id:
                    self.grid.setCurrentRow(i)
            self.statusBar().showMessage(f"„{w.game.name}“ přidána – najdeš ji i v nabídce Start.", 8000)

    # ---------- spouštění her: Hrát / Spouštím / Zastavit ----------
    def game_state(self, g: Game, procs=None) -> str:
        procs = procs if procs is not None else core.snapshot_procs()
        if core.game_pids(g, procs):
            return "running"
        if g.id in self.sessions or core.launcher_pids(g, procs):
            return "starting"
        return "idle"

    def update_play_states(self):
        """Volá se každé 1,5 s: stav tlačítka, značka v knihovně, detekce startu."""
        procs = core.snapshot_procs()
        for gid, sess in list(self.sessions.items()):
            g = self.lib.games.get(gid)
            if g and core.game_pids(g, procs):
                if not sess.get("seen"):
                    sess["seen"] = True
                    self.statusBar().showMessage(f"{g.name} běží.", 5000)
        running = set()
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            g = self.lib.games.get(it.data(Qt.ItemDataRole.UserRole))
            if not g:
                continue
            st = self.game_state(g, procs)
            if st != "idle":
                running.add(g.id)
            want = g.name + ("\n▶ hraje" if st == "running" else "\n⏳ spouští se" if st == "starting" else "")
            if it.text() != want:
                it.setText(want)
        g = self.detail.g
        if g:
            st = self.game_state(g, procs)
            extra = ""
            sess = self.sessions.get(g.id)
            if st == "starting" and sess:
                secs = int(time.time() - sess["t"])
                extra = f"{secs} s" if secs >= 5 else ""
                if secs == 45:
                    self.statusBar().showMessage("Pořád se spouští… při prvním spuštění umu stahuje runtime "
                                                 "a protonfixes. Log: 📄 Log", 10000)
            self.detail.set_play_state(st, extra)
        if running != self._last_running:
            self._last_running = running
            self.statusBar().showMessage(self._status_text())

    def play_toggle(self, g: Game | None):
        if not g:
            return
        st = self.game_state(g)
        if st == "idle":
            self.play(g)
        elif st == "starting":
            self.stop(g, confirm=False)
        else:
            self.stop(g, confirm=True)

    def play(self, g: Game | None):
        if not g:
            return
        if not g.exe or not Path(g.exe).exists():
            QMessageBox.warning(self, core.APP_NAME, f"Spouštěcí soubor neexistuje:\n{g.exe}\n\nOprav ho v Nastavení hry.")
            return
        if not core.runner_ok(g):
            QMessageBox.warning(self, core.APP_NAME, "Zvolený Proton / Wine nebyl nalezen. Vyber jiný v Nastavení hry.")
            return
        if core.wine_problem(g):
            QMessageBox.warning(self, core.APP_NAME, core.wine_problem(g))
            return
        if self.game_state(g) != "idle":
            return
        cmd = core.launcher_command() + ["--run", g.id]
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.sessions[g.id] = {"proc": proc, "t": time.time(), "seen": False, "out": b""}

        def read():
            self.sessions.get(g.id, {}).setdefault("out", b"")
            if g.id in self.sessions:
                self.sessions[g.id]["out"] += bytes(proc.readAllStandardOutput())

        proc.readyReadStandardOutput.connect(read)
        proc.finished.connect(lambda code, _s, gid=g.id: self._game_finished(gid, code))
        proc.errorOccurred.connect(lambda e, gid=g.id: e == QProcess.ProcessError.FailedToStart
                                   and self._game_finished(gid, -1))
        proc.start(cmd[0], cmd[1:])
        self.statusBar().showMessage(f"Spouštím {g.name}…", 6000)
        self.update_play_states()

    def _game_finished(self, gid: str, code: int):
        sess = self.sessions.pop(gid, None)
        g = self.lib.games.get(gid)
        self.lib.load()
        self.refresh()
        if not sess or not g or sess.get("stopped"):
            return
        took = time.time() - sess["t"]
        if sess.get("seen") or took > 20:
            self.statusBar().showMessage(f"{g.name} ukončena.", 5000)
            return
        # hra nenaběhla
        log = Path(g.prefix) / "herna-last-run.log"
        try:
            tail = "\n".join(log.read_text(errors="replace").splitlines()[-40:])
        except OSError:
            tail = ""
        out = sess.get("out", b"").decode("utf-8", "replace").strip()
        box = QMessageBox(QMessageBox.Icon.Warning, core.APP_NAME,
                          f"{g.name} se nespustila (skončilo po {took:.0f} s, kód {code}).\n\n"
                          "Zkus jiný Proton/Wine v Nastavení hry, nebo se podívej do logu.\n"
                          f"Log: {log}", parent=self)
        box.setDetailedText((out + "\n\n" if out else "") + tail)
        box.exec()

    def stop(self, g: Game, confirm: bool = True):
        if confirm and ask(self, core.APP_NAME, f"Ukončit {g.name}?\nNeuložený postup ve hře se ztratí.") \
                != QMessageBox.StandardButton.Yes:
            return
        sess = self.sessions.get(g.id)
        if sess:
            sess["stopped"] = True
        self.statusBar().showMessage(f"Ukončuji {g.name}…", 5000)
        self.detail.set_play_state("starting", "– ukončuji")

        def done(_=None):
            if sess and sess["proc"].state() != QProcess.ProcessState.NotRunning:
                sess["proc"].kill()
            self.sessions.pop(g.id, None)
            self.statusBar().showMessage(f"{g.name} ukončena.", 5000)
            self.update_play_states()

        run_bg(core.stop_game, g, on_done=done, on_fail=lambda e: done())

    def edit_game(self, g: Game):
        if g and GameSettingsDialog(g, self.cfg, self).exec():
            self.lib.save()
            if g.desktop_file.exists():
                core.write_desktop_entry(g, self.cfg)
            self.refresh()

    def open_prefix(self, g: Game):
        if g:
            subprocess.Popen(["xdg-open", g.prefix])

    # ---------- nástroje v prefixu (winecfg, exe, msi) ----------
    def _wine_env(self, g: Game) -> dict:
        env = core.build_env(g, self.cfg)
        env["WINEPREFIX"] = str(Path(g.prefix) / "pfx")
        for k in ("STEAM_COMPAT_DATA_PATH", "PROTONPATH", "GAMEID", "STORE"):
            env.pop(k, None)
        env.setdefault("WINEDEBUG", "-all")
        return env

    def _attempts(self, g: Game, exe: str, args: list, prefer_wine: bool) -> list:
        """Seznam pokusů (popis, příkaz, prostředí) v pořadí, v jakém se zkusí."""
        if g.runner == "wine":
            return [("Wine", core.build_command(g, self.cfg, exe, args, wrappers=False), core.build_env(g, self.cfg))]
        proton = ("umu" if core.umu_available() and self.cfg.get("use_umu", True) else "Proton",
                  core.build_command(g, self.cfg, exe, args, verb="run", wrappers=False),
                  core.build_env(g, self.cfg))
        wine_bin = core.wine_binary(g)
        wine = ("Wine z Protonu", [wine_bin, exe, *args], self._wine_env(g)) \
            if wine_bin != "wine" or shutil.which("wine") else None
        order = [wine, proton] if prefer_wine else [proton, wine]
        return [a for a in order if a]

    def _proton_tool(self, g: Game, exe: str, args=None, label: str = "", cwd: str = "",
                     prefer_wine: bool = False):
        if not g:
            return
        if not core.runner_ok(g):
            QMessageBox.warning(self, core.APP_NAME, "Hra nemá platný Proton / Wine – vyber ho v Nastavení hry.")
            return
        if not (Path(g.prefix) / "pfx" / "drive_c").is_dir():
            QMessageBox.warning(self, core.APP_NAME, "Prefix ještě neexistuje (hra nebyla nainstalována).")
            return
        problem = core.wine_problem(g)
        if problem:
            QMessageBox.warning(self, core.APP_NAME, problem)
            return
        label = label or Path(exe.replace("\\", "/")).name
        if g.runner == "wine" and not exe.lower().endswith((".exe", ".com")) and Path(exe).is_file():
            exe, args = "start", ["/wait", "/unix", exe, *(args or [])]   # .bat, .lnk…
        log = Path(g.prefix) / "herna-tool.log"
        attempts = self._attempts(g, exe, list(args or []), prefer_wine)
        cwd = cwd or (str(Path(exe).parent) if Path(exe).is_file() else str(g.drive_c))
        self.statusBar().showMessage(f"Spouštím {label}…", 8000)
        self._run_attempt(g, attempts, 0, label, cwd, log)

    def _run_attempt(self, g, attempts, i, label, cwd, log, retried=False):
        name, cmd, env = attempts[i]
        try:
            with open(log, "w" if (i == 0 and not retried) else "a") as f:
                f.write(f"\n=== {label} – pokus {i + 1}: {name} ===\n$ "
                        + " ".join(shlex.quote(c) for c in cmd) + f"\n(cwd: {cwd})\n\n")
            start_pos = log.stat().st_size
        except OSError:
            start_pos = 0
        proc = QProcess(self)
        penv = QProcessEnvironment()
        for k, v in env.items():
            penv.insert(k, str(v))
        proc.setProcessEnvironment(penv)
        proc.setWorkingDirectory(cwd if Path(cwd).is_dir() else str(core.HOME))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.setStandardOutputFile(str(log), QProcess.OpenModeFlag.Append)
        started = time.time()
        self._tools = getattr(self, "_tools", set())
        self._tools.add(proc)

        def output() -> str:
            try:
                with open(log, errors="replace") as f:
                    f.seek(start_pos)
                    return f.read().lower()
            except OSError:
                return ""

        def finished(code, _status=None):
            self._tools.discard(proc)
            took = time.time() - started
            out = output()
            errored = any(p in out for p in core.WINE_ERROR_PATTERNS)
            if took > 6 and not errored:
                return                                   # běželo normálně
            if code == 0 and not errored:
                return
            if "version mismatch" in out and not retried:  # visí wineserver jiné verze (např. Protonu)
                self.statusBar().showMessage("V prefixu běžel jiný wineserver – ukončuji a zkouším znovu…", 6000)
                core.kill_prefix(g)
                subprocess.run(["pkill", "-f", f"wineserver.*{Path(g.prefix).name}"], capture_output=True)
                QTimer.singleShot(1500, lambda: self._run_attempt(g, attempts, i, label, cwd, log, True))
                return
            if i + 1 < len(attempts):
                self.statusBar().showMessage(f"{label}: {name} selhal, zkouším {attempts[i + 1][0]}…", 8000)
                self._run_attempt(g, attempts, i + 1, label, cwd, log)
            else:
                self._tool_failed(label, log, code, g)

        def error(err):
            if err == QProcess.ProcessError.FailedToStart:
                try:
                    with open(log, "a") as f:
                        f.write(f"Nelze spustit: {cmd[0]} ({proc.errorString()})\n")
                except OSError:
                    pass
                finished(-1)

        proc.finished.connect(finished)
        proc.errorOccurred.connect(error)
        proc.start(cmd[0], cmd[1:])

    def _tool_failed(self, label, log: Path, code, g: Game | None = None):
        try:
            tail = "\n".join(log.read_text(errors="replace").splitlines()[-40:])
        except OSError:
            tail = ""
        hint = ""
        low = tail.lower()
        if g is not None and g.runner == "wine" and core.proton_made_prefix(g):
            hint = ("\n\nTento prefix vytvořil Proton – obyčejné Wine (zvlášť starší verze) s ním nemusí fungovat. "
                    "Vrať hru na Proton, nebo ji nainstaluj znovu do nového prefixu s Wine.")
        elif "cannot open shared object" in low or "no such file or directory" in low:
            hint = "\n\nChybí knihovny pro toto Wine – zkus jiné Wine (Kron4ek wow64) nebo Proton."
        box = QMessageBox(QMessageBox.Icon.Warning, core.APP_NAME,
                          f"{label} se nepodařilo spustit (kód {code}).{hint}\n\nLog: {log}", parent=self)
        box.setDetailedText(tail)
        box.exec()

    def winecfg(self, g: Game):
        if g:
            self._proton_tool(g, core.WIN_WINECFG, label="winecfg", prefer_wine=True)

    def winetricks(self, g: Game):
        if not g:
            return
        if not shutil.which("winetricks"):
            QMessageBox.information(self, core.APP_NAME, "Winetricks není nainstalovaný (sudo dnf install winetricks).")
            return
        problem = core.wine_problem(g)
        if problem:
            QMessageBox.warning(self, core.APP_NAME, problem)
            return
        env = core.build_env(g, self.cfg)
        wine = core.wine_binary(g)
        ws = core.wineserver_binary(g) or str(Path(wine).with_name("wineserver"))
        env.update({"WINEPREFIX": str(Path(g.prefix) / "pfx"), "WINE": wine, "WINESERVER": ws})
        for k in ("STEAM_COMPAT_DATA_PATH", "PROTONPATH", "GAMEID", "STORE"):
            env.pop(k, None)
        if wine != "wine" and Path(wine).exists():
            env["PATH"] = str(Path(wine).parent) + ":" + env.get("PATH", "")
        self.statusBar().showMessage("Spouštím winetricks…", 6000)
        self._run_attempt(g, [("winetricks", ["winetricks", "--gui"], env)], 0, "winetricks",
                          str(g.drive_c), Path(g.prefix) / "herna-tool.log")

    def run_in_prefix(self, g: Game):
        if not g:
            return
        start = getattr(self, "_last_run_dir", "") or (str(Path(g.exe).parent) if g.exe else str(g.drive_c))
        f, _ = QFileDialog.getOpenFileName(self, "Spustit v prefixu (patch, trenér, mod…)", start,
                                           "Programy (*.exe *.msi *.bat);;Vše (*)")
        if not f:
            return
        self._last_run_dir = str(Path(f).parent)
        if f.lower().endswith(".msi"):
            self._proton_tool(g, core.WIN_MSIEXEC, ["/i", f], label=Path(f).name, cwd=str(Path(f).parent))
        else:
            self._proton_tool(g, f, cwd=str(Path(f).parent))

    def refresh_info(self, g: Game):
        if not g:
            return
        d = MetaSearchDialog(g, self.cfg, self)
        if not d.exec():
            return
        det = {} if d.w.no_match.isChecked() else d.w.details
        if not det:
            return
        if not d.keep_name.isChecked() and det.get("name"):
            g.name = det["name"]
        metadata.apply_details(g, det)
        self.lib.save()
        self.refresh()
        self.statusBar().showMessage("Stahuji obal…")

        def done(path):
            if path:
                g.cover = path
                self.lib.save()
            if g.desktop_file.exists():
                core.write_desktop_entry(g, self.cfg)
            self.refresh()
            self.statusBar().showMessage("Informace o hře aktualizovány.", 4000)

        run_bg(metadata.fetch_cover, det, core.COVERS_DIR / g.id, on_done=done,
               on_fail=lambda e: self.statusBar().showMessage(f"Obal se nepodařilo stáhnout: {e}", 6000))

    def show_log(self, g: Game):
        if not g:
            return
        logs = [Path(g.prefix) / n for n in ("herna-last-run.log", "herna-tool.log", "herna-install.log")]
        logs = [l for l in logs if l.exists()]
        p = max(logs, key=lambda l: l.stat().st_mtime) if logs else Path(g.prefix) / "herna-last-run.log"
        d = QDialog(self)
        d.setWindowTitle(f"Log – {g.name} ({p.name})")
        d.resize(800, 500)
        l = QVBoxLayout(d)
        t = QPlainTextEdit(p.read_text(errors="replace")[-200000:] if p.exists() else "Zatím žádný log.")
        t.setReadOnly(True)
        l.addWidget(t)
        d.exec()

    def remove_game(self, g: Game):
        if not g:
            return
        box = QMessageBox(self)
        box.setWindowTitle("Odebrat hru")
        box.setText(f"Odebrat „{g.name}“ z knihovny a nabídky Start?")
        chk = QCheckBox(f"Smazat i prefix se hrou ({g.prefix})")
        box.setCheckBox(chk)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText("Odebrat")
        box.button(QMessageBox.StandardButton.No).setText("Ne")
        if box.exec() == QMessageBox.StandardButton.Yes:
            self.lib.remove(g.id, chk.isChecked())
            self.detail.g = None
            self.refresh()

    def context_menu(self, pos):
        it = self.grid.itemAt(pos)
        if not it:
            return
        g = self.lib.games.get(it.data(Qt.ItemDataRole.UserRole))
        m = QMenu(self)
        st = self.game_state(g)
        first = ("▶ Hrát", self.play) if st == "idle" else ("⏹ Zastavit", lambda g: self.stop(g))
        for text, fn in (first, ("⚙ Nastavení", self.edit_game),
                         ("📁 Složka prefixu", self.open_prefix), ("🍷 Winecfg", self.winecfg), ("🔎 Info o hře…", self.refresh_info),
                         ("⏹ Ukončit procesy v prefixu", lambda g: (core.kill_prefix(g),
                          self.statusBar().showMessage("Procesy v prefixu ukončeny.", 4000))),
                         ("🔗 Znovu vytvořit ikonu v menu", lambda g: core.write_desktop_entry(g, self.cfg)),
                         ("🗑 Odebrat", self.remove_game)):
            a = m.addAction(text)
            a.triggered.connect(lambda _=False, fn=fn: fn(g))
        m.exec(self.grid.mapToGlobal(pos))

    def set_theme(self, key: str):
        self.cfg["theme"] = key
        self.cfg.save()
        apply_theme(QApplication.instance(), key)
        self.refresh()

    def settings(self):
        if SettingsDialog(self.cfg, self).exec():
            apply_theme(QApplication.instance(), self.cfg.get("theme", "dark"))
            self.refresh()


def install_czech(app: QApplication):
    """České popisky standardních tlačítek a dialogů Qt (Uložit, Zrušit, Ano…)."""
    from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator
    app._translators = []
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in ("qtbase_cs", "qt_cs"):
        tr = QTranslator(app)
        if tr.load(name, path) or tr.load(QLocale("cs_CZ"), name.split("_")[0], "_", path):
            app.installTranslator(tr)
            app._translators.append(tr)
            break


def install_excepthook():
    """Neošetřená chyba = hláška + log, ne tiché ukončení aplikace."""
    import sys as _sys
    log = core.DATA_DIR / "herna-error.log"

    def hook(etype, value, tb):
        text = "".join(traceback.format_exception(etype, value, tb))
        _sys.__stderr__.write(text)
        try:
            core.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(log, "a") as f:
                f.write(time.strftime("\n--- %Y-%m-%d %H:%M:%S ---\n") + text)
        except OSError:
            pass
        if QApplication.instance():
            box = QMessageBox(QMessageBox.Icon.Critical, core.APP_NAME,
                              f"Nastala chyba:\n{value}\n\nPodrobnosti jsou v {log}")
            box.setDetailedText(text)
            box.exec()

    _sys.excepthook = hook


def main(argv) -> int:
    install_excepthook()
    app = QApplication(argv)
    app.setApplicationName(core.APP_NAME)
    install_czech(app)
    app.setDesktopFileName(core.APP_ID)
    cfg, lib = Config(), Library()
    apply_theme(app, cfg.get("theme", "dark"))
    w = MainWindow(cfg, lib)
    w.show()
    src = next((a for a in argv[1:] if not a.startswith("-")), "")
    if src:
        QTimer.singleShot(200, lambda: w.add_game(src))
    return app.exec()
