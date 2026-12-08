"""v0.6.0: moldura A3 (janela sem borda, fundo animado, contornos), diálogos no mesmo estilo e as
novas opções de aparência e sons."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

from hunter_system.bootstrap.settings import BACKGROUNDS, BORDER_STYLES, load_settings
from hunter_system.ui.chrome import cursor_for, edges_at, paint_border
from hunter_system.ui.effects import make_effect
from hunter_system.ui.main_window import MainWindow
from hunter_system.ui.theme import current_tokens


def test_window_is_frameless_with_own_title_bar_and_frame(window: MainWindow) -> None:
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.title_bar.close_btn.isVisible() and window.title_bar.max_btn is not None
    window.show_page("history")
    assert window.frame.title.text() == "HISTÓRICO"
    window.title_bar.toggle_maximized()
    assert window.isMaximized() and window.contentsMargins().left() == 0
    window.title_bar.toggle_maximized()
    assert not window.isMaximized() and window.contentsMargins().left() > 0


def test_resize_edges_and_cursors(window: MainWindow) -> None:
    w, h = window.width(), window.height()
    assert edges_at(window, QPoint(1, 1)) == Qt.Edge.LeftEdge | Qt.Edge.TopEdge
    assert edges_at(window, QPoint(w - 1, h // 2)) == Qt.Edge.RightEdge
    assert edges_at(window, QPoint(w // 2, h // 2)) == Qt.Edge(0)
    assert cursor_for(Qt.Edge.LeftEdge | Qt.Edge.TopEdge) == Qt.CursorShape.SizeFDiagCursor
    assert cursor_for(Qt.Edge.BottomEdge) == Qt.CursorShape.SizeVerCursor
    assert cursor_for(Qt.Edge(0)) is None


def test_dialogs_get_the_system_frame(window: MainWindow, qtbot) -> None:
    dialog = QDialog(window)
    dialog.setWindowTitle("Teste")
    QVBoxLayout(dialog).addWidget(QLabel("conteúdo"))
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.property("systemFrame") is True
    assert dialog.windowFlags() & Qt.WindowType.FramelessWindowHint
    bar = dialog._system_title_bar  # noqa: SLF001
    assert bar.text.text() == "TESTE" and bar.max_btn is None
    dialog.setWindowTitle("Outro")
    assert bar.text.text() == "OUTRO"
    dialog.grab()  # pinta painel e contorno sem erro
    bar.close_btn.click()
    assert not dialog.isVisible()


def test_backgrounds_and_borders_paint(qapp) -> None:  # noqa: ANN001
    tk = current_tokens()
    image = QImage(400, 260, QImage.Format.Format_ARGB32_Premultiplied)
    for kind in BACKGROUNDS:
        fx = make_effect(kind, tk.accent)
        fx.build(400, 260)
        for frame in range(8):
            image.fill(QColor(tk.bg))
            p = QPainter(image)
            fx.frame(p, frame / 10, 0.1)
            p.end()
    for style in (*BORDER_STYLES, "static"):
        image.fill(QColor(0, 0, 0))
        p = QPainter(image)
        paint_border(p, QRectF(10, 10, 300, 200), style, 1.3, tk)
        p.end()
        assert any(image.pixelColor(x, 10).value() > 0 for x in range(30, 290)), style  # algo foi desenhado na borda


def test_appearance_and_sound_settings_roundtrip(window: MainWindow, app_paths, monkeypatch, tmp_path) -> None:  # noqa: ANN001
    page = window.settings_page
    next(b for b in page.background.buttons() if b.property("key") == "descargas").click()
    next(b for b in page.border.buttons() if b.property("key") == "holo").click()
    page._accent_buttons["custom"].click()  # noqa: SLF001
    assert page.rgb_box.isVisibleTo(page)
    for slider, value in zip(page.rgb, (255, 138, 0), strict=True):
        slider.setValue(value)
    page.sound_typing.setChecked(True)
    monkeypatch.setattr(window, "_pick_folder", lambda title: tmp_path)
    page.sounds_folder_btn.click()
    window.save_settings(page.current())
    saved, _ = load_settings(app_paths.settings_file)
    assert (saved.background, saved.border_style, saved.accent_color, saved.custom_color) == (
        "descargas", "holo", "custom", "#ff8a00")
    assert saved.sound_typing and saved.sounds_folder == str(tmp_path)
    assert current_tokens().accent == "#ff8a00"
    assert window.sound.typing and window.sound.custom_folder == tmp_path
    page.sounds_folder_clear_btn.click()
    page._accent_buttons["roxo"].click()  # noqa: SLF001
    window.save_settings(page.current())
    saved, _ = load_settings(app_paths.settings_file)
    assert saved.sounds_folder == "" and saved.accent_color == "roxo"
    assert not page.rgb_box.isVisibleTo(page)


def test_titles_have_no_brackets() -> None:
    """v0.7.0: nenhum título do Sistema usa colchetes; avisos antigos aparecem sem eles no histórico."""
    from hunter_system.i18n.pt_BR import MESSAGES
    from hunter_system.ui.pages.notifications_page import plain_title

    assert not [k for k, v in MESSAGES.items() if v.startswith("[ ") and v.endswith(" ]")]
    assert plain_title("[ NÍVEL AUMENTADO ]") == "NÍVEL AUMENTADO"
    assert plain_title("TROFÉU OBTIDO") == "TROFÉU OBTIDO"
