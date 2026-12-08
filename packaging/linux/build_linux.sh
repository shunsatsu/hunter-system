#!/usr/bin/env bash
# Gera o pacote Linux do SYSTEM (desde a v0.7.0).
#
# Uso (no Linux ou no Ubuntu do WSL, na pasta do projeto, com o .venv criado):
#   bash packaging/linux/build_linux.sh            # roda os testes antes
#   bash packaging/linux/build_linux.sh --skip-tests
#
# Passos (iguais ao build.ps1 do Windows):
#   1. (opcional) testes;
#   2. PyInstaller (onedir, mesmo SYSTEM.spec) -> dist/SYSTEM/SYSTEM;
#   3. autoteste do executável gerado (pasta temporária; não toca nos dados reais);
#   4. dist/release/SYSTEM-<versão>-linux-x86_64.tar.gz com o programa, install.sh,
#      uninstall.sh, LEIA-ME e o ícone, e o SHA-256 ao lado.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "Ambiente virtual não encontrado em $PY." >&2; exit 1; }

VERSION="$("$PY" -c 'import sys; sys.path.insert(0, "src"); import hunter_system; print(hunter_system.__version__)')"
echo "SYSTEM $VERSION (Linux)"

if [ "${1:-}" != "--skip-tests" ]; then
    echo "Rodando os testes..."
    QT_QPA_PLATFORM=offscreen "$PY" -m pytest -q
fi

echo "Gerando o pacote com o PyInstaller..."
"$PY" -m PyInstaller "$ROOT/packaging/SYSTEM.spec" --noconfirm \
    --distpath "$ROOT/dist" --workpath "$ROOT/build/pyinstaller-linux"
APP="$ROOT/dist/SYSTEM"

echo "Autoteste do executável gerado..."
REPORT="$(mktemp --suffix=.json)"
QT_QPA_PLATFORM=offscreen "$APP/SYSTEM" --self-test "$REPORT"
"$PY" - "$REPORT" <<'PYEOF'
import json, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
if not r.get("ok"):
    raise SystemExit(f"Autoteste falhou: {r.get('error')}")
print(f"Autoteste OK (frozen={r.get('frozen')}, {r.get('seconds')} s).")
PYEOF
rm -f "$REPORT"

RELEASE="$ROOT/dist/release"
NAME="SYSTEM-$VERSION-linux-x86_64"
STAGE="$RELEASE/$NAME"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -a "$APP" "$STAGE/SYSTEM"
cp "$ROOT/packaging/linux/install.sh" "$ROOT/packaging/linux/uninstall.sh" "$ROOT/packaging/linux/LEIA-ME.txt" "$STAGE/"
cp "$ROOT/packaging/system.png" "$STAGE/hunter-system.png"
chmod +x "$STAGE/install.sh" "$STAGE/uninstall.sh" "$STAGE/SYSTEM/SYSTEM"
tar -C "$RELEASE" -czf "$RELEASE/$NAME.tar.gz" "$NAME"
rm -rf "$STAGE"
(cd "$RELEASE" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
echo "Pacote: $RELEASE/$NAME.tar.gz"
cat "$RELEASE/$NAME.tar.gz.sha256"
