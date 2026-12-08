#!/usr/bin/env bash
# Remove o programa SYSTEM e o atalho do menu. NUNCA apaga a pasta de dados
# (~/.local/share/HunterSystem): banco, backups, anexos, configurações e logs ficam.
#
# Uso: ./uninstall.sh   (ou ./uninstall.sh /outra/pasta/de/instalacao)
set -euo pipefail

INSTALL_DIR="$(realpath -m "${1:-$HOME/.local/opt/SYSTEM}")"
DATA_DIR="$(realpath -m "${HUNTER_SYSTEM_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/HunterSystem}")"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/512x512/apps/hunter-system.png"

case "$DATA_DIR/" in "$INSTALL_DIR"/*)
    echo "Recusado: '$INSTALL_DIR' contém a pasta de dados." >&2; exit 1 ;;
esac
if [ -d "$INSTALL_DIR" ] && [ ! -x "$INSTALL_DIR/SYSTEM" ]; then
    echo "Recusado: '$INSTALL_DIR' não parece ser uma instalação do SYSTEM." >&2
    exit 1
fi
if pgrep -f "^$INSTALL_DIR/SYSTEM" >/dev/null 2>&1; then
    echo "O SYSTEM está aberto. Feche o aplicativo e rode de novo." >&2
    exit 1
fi

rm -rf "$INSTALL_DIR"
rm -f "$APPS_DIR/hunter-system.desktop" "$ICON"
echo "SYSTEM removido. Seus dados continuam em $DATA_DIR"
