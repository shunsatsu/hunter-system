"""Permite rodar com `python -m hunter_system`."""

import sys

from hunter_system.lab_runner import LAB_FLAG, run_from_argv

if len(sys.argv) >= 6 and sys.argv[1] == LAB_FLAG:
    raise SystemExit(run_from_argv(sys.argv))

from hunter_system.app import main  # noqa: E402 — só depois de descartar o modo laboratório (sem Qt)

raise SystemExit(main())
