#!/usr/bin/env bash
# Instala ou atualiza o SYSTEM para o usuário atual (sem sudo).
#
# - Programa em ~/.local/opt/SYSTEM (ou o 1º argumento).
# - Atualização segura: copia para uma pasta temporária ao lado, roda o autoteste do
#   executável novo e só então troca a pasta antiga pela nova. Se algo falhar, a
#   instalação anterior continua intacta.
# - Cria o atalho no menu de aplicativos (.desktop) com o logo do SYSTEM.
# - NUNCA toca na pasta de dados (~/.local/share/HunterSystem ou HUNTER_SYSTEM_HOME).
#
# Uso: ./install.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$HERE/SYSTEM"
INSTALL_DIR="$(realpath -m "${1:-$HOME/.local/opt/SYSTEM}")"
DATA_DIR="$(realpath -m "${HUNTER_SYSTEM_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/HunterSystem}")"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/512x512/apps"

inside() { case "$1/" in "$2"/*) return 0 ;; *) return 1 ;; esac; }

[ -x "$SOURCE/SYSTEM" ] || { echo "Pasta do programa inválida: '$SOURCE' não contém SYSTEM." >&2; exit 1; }
if inside "$INSTALL_DIR" "$DATA_DIR" || inside "$DATA_DIR" "$INSTALL_DIR"; then
    echo "Recusado: a pasta de instalação '$INSTALL_DIR' não pode ficar dentro da pasta de dados '$DATA_DIR' (nem conter ela)." >&2
    exit 1
fi
if inside "$INSTALL_DIR" "$HERE"; then
    echo "Recusado: a pasta de instalação não pode ficar dentro da pasta do pacote." >&2
    exit 1
fi
if pgrep -f "^$INSTALL_DIR/SYSTEM" >/dev/null 2>&1; then
    echo "O SYSTEM está aberto. Feche o aplicativo e rode a instalação de novo." >&2
    exit 1
fi

STAGING="$INSTALL_DIR.new"
PREVIOUS="$INSTALL_DIR.old"
mkdir -p "$(dirname "$INSTALL_DIR")"
rm -rf "$STAGING"
echo "Copiando o programa para uma pasta temporária..."
cp -a "$SOURCE" "$STAGING"

echo "Rodando o autoteste do executável novo (pasta temporária, sem tocar nos seus dados)..."
REPORT="$(mktemp --suffix=.json)"
if ! QT_QPA_PLATFORM=offscreen "$STAGING/SYSTEM" --self-test "$REPORT" || ! grep -q '"ok": *true' "$REPORT"; then
    rm -rf "$STAGING" "$REPORT"
    echo "O autoteste do executável novo falhou. Nada foi alterado." >&2
    exit 1
fi
rm -f "$REPORT"

rm -rf "$PREVIOUS"
[ -d "$INSTALL_DIR" ] && mv "$INSTALL_DIR" "$PREVIOUS"
mv "$STAGING" "$INSTALL_DIR"
rm -rf "$PREVIOUS"

mkdir -p "$APPS_DIR" "$ICON_DIR"
cp "$HERE/hunter-system.png" "$ICON_DIR/hunter-system.png"
cat > "$APPS_DIR/hunter-system.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=SYSTEM
Comment=Hunter Development Platform
Exec="$INSTALL_DIR/SYSTEM"
Icon=hunter-system
Terminal=false
Categories=Education;Development;
StartupWMClass=hunter-system
EOF
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q "${ICON_DIR%/512x512/apps}" >/dev/null 2>&1 || true

echo "SYSTEM instalado em $INSTALL_DIR"
echo "Atalho criado no menu de aplicativos. Seus dados continuam em $DATA_DIR"
