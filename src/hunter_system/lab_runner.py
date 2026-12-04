"""Executa o código Python de um laboratório num PROCESSO SEPARADO, com tempo limite.

Lado do pai (`run_code`): grava o código e a entrada num diretório temporário próprio, chama o
próprio app com `--run-lab-code` e lê a saída dos arquivos. Funciona igual no desenvolvimento
(`python -m hunter_system`) e no executável empacotado (SYSTEM.exe), que não tem console.

Lado do filho (`run_from_argv`): redireciona entrada/saída para os arquivos e executa o código.
Não importa Qt nem abre o banco. O código é seu e roda no seu computador, como qualquer script que
você executaria — o processo separado serve para o tempo limite e para não travar o app.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import traceback
from dataclasses import dataclass
from pathlib import Path

LAB_FLAG = "--run-lab-code"
TIMEOUT_SECONDS = 5.0
MAX_OUTPUT = 64_000


@dataclass(frozen=True)
class RunOutput:
    stdout: str
    error: str  # última parte do traceback, ou "" se rodou sem erro
    timed_out: bool


def _command(code: Path, inp: Path, out: Path, err: Path) -> list[str]:
    args = [LAB_FLAG, str(code), str(inp), str(out), str(err)]
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    return [sys.executable, "-m", "hunter_system", *args]


def run_code(code: str, stdin: str = "", timeout: float = TIMEOUT_SECONDS) -> RunOutput:
    with tempfile.TemporaryDirectory(prefix="system-lab-") as tmp:
        d = Path(tmp)
        files = {name: d / f"{name}.txt" for name in ("in", "out", "err")}
        code_file = d / "lab.py"
        code_file.write_text(code, encoding="utf-8")
        files["in"].write_text(stdin, encoding="utf-8")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.run(
                _command(code_file, files["in"], files["out"], files["err"]),
                cwd=d, timeout=timeout, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=flags, check=False,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
            )
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True

        def read(p: Path) -> str:
            try:
                return p.read_text(encoding="utf-8", errors="replace")[:MAX_OUTPUT]
            except OSError:
                return ""

        return RunOutput(stdout=read(files["out"]), error=read(files["err"]).strip(), timed_out=timed_out)


def run_from_argv(argv: list[str]) -> int:
    """Lado do filho: argv = [programa, LAB_FLAG, código, entrada, saída, erro]."""
    code_path, in_path, out_path, err_path = (Path(a) for a in argv[2:6])
    source = code_path.read_text(encoding="utf-8")
    with open(in_path, encoding="utf-8") as fin, open(out_path, "w", encoding="utf-8") as fout:
        # O executável sem console não tem sys.stderr (None), e input() exige um: "lost sys.stderr".
        sys.stdin, sys.stdout, sys.stderr = fin, fout, io.StringIO()
        try:
            exec(compile(source, "<laboratório>", "exec"), {"__name__": "__main__"})  # noqa: S102 — código do próprio usuário
        except SystemExit as exc:
            return int(exc.code) if isinstance(exc.code, int) else 0
        except BaseException as exc:  # noqa: BLE001 — o erro vira feedback do laboratório
            # só as linhas do código do usuário (não as internas do SYSTEM)
            frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == "<laboratório>"]
            text = "".join(traceback.format_list(frames[-3:])) + "".join(traceback.format_exception_only(exc))
            Path(err_path).write_text(text.strip(), encoding="utf-8")
            return 1
        finally:
            sys.stdout.flush()
    return 0
