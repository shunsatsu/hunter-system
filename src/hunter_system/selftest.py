"""Autoteste do aplicativo instalado (Fase 8): `SYSTEM.exe --self-test <relatorio.json>`.

Serve para conferir um pacote (PyInstaller) ou uma instalação sem abrir a janela e **sem tocar
nos seus dados**: usa uma pasta temporária própria, criada e apagada aqui. Confere que o Qt
carrega (plataforma offscreen), que o banco é criado e migrado até a última versão, que a
verificação de integridade passa, que a janela principal é montada e que os recursos (ícones)
existem. O resultado vai para um JSON, porque o executável "windowed" não tem console.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

from hunter_system import APP_NAME, __version__


def run_self_test(report_path: Path) -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    started = time.monotonic()
    report: dict[str, Any] = {
        "app": APP_NAME, "version": __version__, "frozen": bool(getattr(sys, "frozen", False)),
        "python": platform.python_version(), "platform": platform.platform(), "steps": {}, "ok": False,
    }
    home = Path(tempfile.mkdtemp(prefix="hunter-selftest-"))
    steps: dict[str, Any] = report["steps"]
    gateway = services = None
    try:
        from PySide6 import __version__ as pyside_version
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([sys.argv[0]])
        steps["qt"] = {"pyside6": pyside_version, "platform": app.platformName()}

        from hunter_system.bootstrap.credentials import MemoryCredentialStore
        from hunter_system.bootstrap.paths import AppPaths
        from hunter_system.bootstrap.settings import SettingsStore
        from hunter_system.persistence.gateway import DatabaseGateway
        from hunter_system.persistence.migrations.runner import latest_version
        from hunter_system.services.container import build_services
        from hunter_system.ui.main_window import MainWindow
        from hunter_system.ui.theme import ASSETS_DIR

        paths = AppPaths(home)
        paths.ensure()
        store = SettingsStore(paths.settings_file)
        store.load()
        gateway = DatabaseGateway(paths.db)
        services = build_services(paths, gateway, lambda: store.current, credentials=MemoryCredentialStore())
        startup = services.system.startup().result(timeout=60)
        steps["database"] = {"schema_version": startup.schema_version, "latest": latest_version(),
                             "created": startup.created_database}
        if startup.schema_version != latest_version():
            raise RuntimeError("banco não chegou à última versão")
        integrity = services.security.check_integrity().result(timeout=60)
        steps["integrity"] = {c.code: c.status for c in integrity.checks}
        if integrity.status == "error":
            raise RuntimeError("verificação de integridade falhou")
        assets = sorted(p.name for p in ASSETS_DIR.glob("*.svg"))
        steps["assets"] = assets
        if not assets:
            raise RuntimeError(f"recursos ausentes em {ASSETS_DIR}")
        from hunter_system.ui.sound import SOUNDS, SOUNDS_DIR, read_clip  # v0.6.0: sons empacotados

        sounds = sorted(p.stem for p in SOUNDS_DIR.glob("*.wav"))
        steps["sounds"] = sounds
        expected = {n for n in SOUNDS if n not in ("click", "scroll")} | {"typing"}
        if not expected <= set(sounds):
            raise RuntimeError(f"sons ausentes em {SOUNDS_DIR}: {sorted(expected - set(sounds))}")
        for name in expected:
            read_clip((SOUNDS_DIR / f"{name}.wav").read_bytes())
        from hunter_system.lab_runner import run_code

        lab = run_code("print(int(input()) * 2)", "21\n", timeout=30)
        steps["lab_runner"] = {"stdout": lab.stdout.strip(), "error": lab.error[-200:], "timed_out": lab.timed_out}
        if lab.stdout.strip() != "42":
            raise RuntimeError("o executor de laboratórios de Python não funcionou")
        # v0.7.0: troféus — catálogo, cálculo no banco e desenho de cada apresentação.
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QImage, QPainter

        from hunter_system.content.trophies import all_trophies
        from hunter_system.ui.trophy_art import STYLES, draw_trophy

        overview = services.trophies.overview().result(timeout=60)
        drawn = 0
        img = QImage(48, 48, QImage.Format.Format_ARGB32_Premultiplied)
        for style in STYLES:
            img.fill(QColor(0, 0, 0, 0))
            painter = QPainter(img)
            draw_trophy(painter, QRectF(0, 0, 48, 48), style, "ouro", "Linux")
            painter.end()
            drawn += int(img.pixelColor(24, 24).alpha() > 0 or img.pixelColor(24, 16).alpha() > 0)
        steps["trophies"] = {"total": overview.total, "catalog": len(all_trophies()), "styles_drawn": drawn,
                             "styles": len(STYLES)}
        if overview.total != len(all_trophies()) or drawn != len(STYLES):
            raise RuntimeError("os troféus não foram calculados ou desenhados")
        window = MainWindow(services, store, paths)
        steps["window"] = {"pages": len(window.page_keys)}
        window.close()
        report["ok"] = True
    except BaseException as exc:  # noqa: BLE001 — o relatório precisa registrar qualquer falha
        report["error"] = f"{exc.__class__.__name__}: {exc}"
        report["traceback"] = traceback.format_exc(limit=8)
    finally:
        if services is not None:
            services.ai.shutdown()
        if gateway is not None:
            gateway.shutdown()
        shutil.rmtree(home, ignore_errors=True)
        report["temp_removed"] = not home.exists()
        report["seconds"] = round(time.monotonic() - started, 2)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if report["ok"] else 1
