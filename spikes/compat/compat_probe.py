"""Protótipo de compatibilidade da stack (Fase 0).

NÃO é código do produto. Serve só para provar, no seu computador, que:
  1. PySide6 abre uma janela com tema escuro (QSS), efeito de brilho e animação;
  2. o sqlite3 do Python 3.14 aceita as configurações que escolhemos
     (WAL, foreign_keys, busy_timeout, transação explícita, UNIQUE para idempotência,
     API de backup + integrity_check);
  3. o banco roda numa thread de trabalho sem congelar a interface;
  4. tudo isso continua funcionando depois de empacotado com PyInstaller.

Uso:
    python compat_probe.py                       # abre a janela e fica aberta
    python compat_probe.py --auto-quit --report r.json   # roda, grava relatório e fecha

O banco de teste é criado numa pasta temporária e apagado ao final:
nenhum dado real é tocado.
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPropertyAnimation,
    QTimer,
    Signal,
    qVersion,
)
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QLabel,
    QMainWindow,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

QSS = """
QMainWindow { background: #05070d; }
QFrame#panel {
    background: rgba(10, 30, 48, 0.85);
    border: 1px solid #22d3ee;
    border-radius: 10px;
}
QLabel { color: #e2f3ff; font-family: 'Segoe UI'; font-size: 14px; }
QLabel#title { font-size: 22px; font-weight: 600; color: #67e8f9; letter-spacing: 2px; }
QProgressBar {
    background: #0b1626; border: 1px solid #1e3a5f; border-radius: 4px;
    height: 12px; text-align: center; color: #e2f3ff;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #22d3ee, stop:1 #a78bfa);
    border-radius: 4px;
}
"""


# --------------------------------------------------------------------------
# Verificações do SQLite (função pura: testável sem Qt)
# --------------------------------------------------------------------------
def run_db_checks(work_dir: Path) -> dict:
    """Executa as verificações do banco em `work_dir` e devolve um dicionário de resultados."""
    results: dict[str, object] = {}
    db_path = work_dir / "probe.db"

    # autocommit=True: o módulo não abre transações escondidas; nós controlamos com BEGIN/COMMIT.
    conn = sqlite3.connect(db_path, autocommit=True)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        journal = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        conn.execute("PRAGMA synchronous = NORMAL")

        results["sqlite_version"] = sqlite3.sqlite_version
        results["journal_mode_wal"] = journal.lower() == "wal"
        results["foreign_keys_on"] = conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1

        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE character (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.execute(
            "CREATE TABLE xp_ledger ("
            " id INTEGER PRIMARY KEY,"
            " op_id TEXT NOT NULL UNIQUE,"
            " character_id INTEGER NOT NULL REFERENCES character(id),"
            " amount INTEGER NOT NULL CHECK (amount <> 0))"
        )
        # Trigger append-only: proíbe UPDATE no ledger (modelo previsto no ADR de auditoria).
        conn.execute(
            "CREATE TRIGGER xp_ledger_no_update BEFORE UPDATE ON xp_ledger "
            "BEGIN SELECT RAISE(ABORT, 'xp_ledger is append-only'); END"
        )
        conn.execute("INSERT INTO character (id, name) VALUES (1, 'Probe')")
        conn.execute(
            "INSERT INTO xp_ledger (op_id, character_id, amount) VALUES ('mission:1:complete', 1, 100)"
        )
        conn.execute("PRAGMA user_version = 1")
        conn.execute("COMMIT")

        # Idempotência: repetir a mesma operação deve falhar pela restrição UNIQUE.
        try:
            conn.execute(
                "INSERT INTO xp_ledger (op_id, character_id, amount) VALUES ('mission:1:complete', 1, 100)"
            )
            results["unique_blocks_duplicate"] = False
        except sqlite3.IntegrityError:
            results["unique_blocks_duplicate"] = True

        # Integridade referencial: personagem inexistente deve ser recusado.
        try:
            conn.execute("INSERT INTO xp_ledger (op_id, character_id, amount) VALUES ('x', 999, 10)")
            results["foreign_key_enforced"] = False
        except sqlite3.IntegrityError:
            results["foreign_key_enforced"] = True

        # Append-only: UPDATE deve ser bloqueado pelo trigger.
        try:
            conn.execute("UPDATE xp_ledger SET amount = 9999")
            results["append_only_trigger"] = False
        except sqlite3.IntegrityError:
            results["append_only_trigger"] = True

        # Rollback: uma transação interrompida não pode deixar rastros.
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("INSERT INTO xp_ledger (op_id, character_id, amount) VALUES ('tmp', 1, 5)")
        conn.execute("ROLLBACK")
        total = conn.execute("SELECT SUM(amount) FROM xp_ledger").fetchone()[0]
        results["rollback_ok"] = total == 100

        # Backup consistente com o banco aberto (API oficial do SQLite).
        backup_path = work_dir / "probe-backup.db"
        dest = sqlite3.connect(backup_path)
        try:
            conn.backup(dest)
            integrity = dest.execute("PRAGMA integrity_check").fetchone()[0]
            results["backup_integrity_ok"] = integrity == "ok"
            results["backup_user_version"] = dest.execute("PRAGMA user_version").fetchone()[0]
            results["backup_has_data"] = (
                dest.execute("SELECT SUM(amount) FROM xp_ledger").fetchone()[0] == 100
            )
        finally:
            dest.close()
    finally:
        conn.close()

    return results


def db_checks_passed(results: dict) -> bool:
    keys = [
        "journal_mode_wal",
        "foreign_keys_on",
        "unique_blocks_duplicate",
        "foreign_key_enforced",
        "append_only_trigger",
        "rollback_ok",
        "backup_integrity_ok",
        "backup_has_data",
    ]
    return all(results.get(k) is True for k in keys) and results.get("backup_user_version") == 1


# --------------------------------------------------------------------------
# Interface
# --------------------------------------------------------------------------
class DbWorker(QObject):
    """Roda o banco fora da thread da interface e avisa o resultado por sinal."""

    finished = Signal(dict)

    def __init__(self) -> None:
        super().__init__()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="db")

    def start(self) -> None:
        future = self._executor.submit(self._job)
        # O callback roda na thread "db"; emitir um sinal é seguro: o Qt entrega
        # na thread da interface (conexão enfileirada).
        future.add_done_callback(lambda f: self.finished.emit(f.result()))

    @staticmethod
    def _job() -> dict:
        work_dir = Path(tempfile.mkdtemp(prefix="hunter-probe-"))
        try:
            res = run_db_checks(work_dir)
        except Exception as exc:  # noqa: BLE001 - protótipo: queremos registrar qualquer falha
            res = {"error": f"{type(exc).__name__}: {exc}"}
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
        res["ran_off_ui_thread"] = True
        return res

    def shutdown(self) -> None:
        self._executor.shutdown(wait=True)


class ProbeWindow(QMainWindow):
    all_done = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SYSTEM — teste de compatibilidade")
        self.resize(520, 260)

        panel = QFrame(objectName="panel")
        glow = QGraphicsDropShadowEffect(panel)
        glow.setColor(QColor("#22d3ee"))
        glow.setBlurRadius(24)
        glow.setOffset(0, 0)
        panel.setGraphicsEffect(glow)

        self.title = QLabel("[ SISTEMA ]", objectName="title")
        self.status = QLabel("Verificando banco de dados…")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)

        lay = QVBoxLayout(panel)
        lay.addWidget(self.title)
        lay.addWidget(self.status)
        lay.addWidget(self.bar)

        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addWidget(panel)
        self.setCentralWidget(root)

        self.anim = QPropertyAnimation(self.bar, b"value", self)
        self.anim.setStartValue(0)
        self.anim.setEndValue(100)
        self.anim.setDuration(800)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.anim_finished = False
        self.db_results: dict | None = None
        self.anim.finished.connect(self._on_anim_finished)

        self.worker = DbWorker()
        self.worker.finished.connect(self._on_db_finished)

    def start(self) -> None:
        self.anim.start()
        self.worker.start()

    def _on_anim_finished(self) -> None:
        self.anim_finished = True
        self._maybe_done()

    def _on_db_finished(self, results: dict) -> None:
        self.db_results = results
        ok = db_checks_passed(results)
        self.status.setText("Banco: OK" if ok else f"Banco: FALHOU {results}")
        self._maybe_done()

    def _maybe_done(self) -> None:
        if self.anim_finished and self.db_results is not None:
            self.all_done.emit()


def build_report(app: QApplication, win: ProbeWindow) -> dict:
    db = win.db_results or {}
    return {
        "python": sys.version.split()[0],
        "python_build": platform.python_build(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "pyside6": PYSIDE_VERSION,
        "qt_runtime": qVersion(),
        "qt_platform": QGuiApplication.platformName(),
        "styles_ok": bool(app.styleSheet()),
        "animation_finished": win.anim_finished,
        "bar_value": win.bar.value(),
        "db": db,
        "passed": win.anim_finished and win.bar.value() == 100 and db_checks_passed(db),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--auto-quit", action="store_true", help="fecha sozinho ao terminar")
    parser.add_argument("--report", type=Path, help="caminho do relatório JSON")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)
    win = ProbeWindow()
    win.show()

    exit_code = {"value": 1}

    def on_done() -> None:
        report = build_report(app, win)
        exit_code["value"] = 0 if report["passed"] else 1
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        if args.auto_quit:
            QTimer.singleShot(300, app.quit)

    win.all_done.connect(on_done)
    QTimer.singleShot(0, win.start)
    app.exec()
    win.worker.shutdown()
    return exit_code["value"]


if __name__ == "__main__":
    sys.exit(main())
