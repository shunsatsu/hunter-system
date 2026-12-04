"""Ponto de entrada do executável empacotado (PyInstaller)."""

import sys

from hunter_system.lab_runner import LAB_FLAG, run_from_argv

if len(sys.argv) >= 6 and sys.argv[1] == LAB_FLAG:
    # Laboratório de Python: roda o código do usuário num processo separado, sem abrir a interface.
    raise SystemExit(run_from_argv(sys.argv))

from hunter_system.app import main  # noqa: E402

raise SystemExit(main())
