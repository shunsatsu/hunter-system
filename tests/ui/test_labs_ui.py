"""v0.5.0 na interface: tela de Laboratórios, diálogo de cada tipo e efeitos sonoros."""

from __future__ import annotations

import array
import math
import uuid
import wave
from io import BytesIO
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from hunter_system.bootstrap.settings import Settings, load_settings
from hunter_system.content.labs import lab_by_key
from hunter_system.services.lab_service import LabSubmission
from hunter_system.services.progression_service import AwakeningInput
from hunter_system.ui.dialogs.lab_dialog import LabDialog, result_html
from hunter_system.ui.main_window import MainWindow
from hunter_system.ui.sound import (
    SOUNDS,
    SOUNDS_DIR,
    Clip,
    SoundPlayer,
    mix_typing,
    scaled,
    sound_for_kind,
    synthesize,
    volume_gain,
    write_clip,
)

pytestmark = pytest.mark.ui


@pytest.fixture
def awakened(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    def answer(catalog, name):  # noqa: ANN001, ANN202
        python = next(d.id for d in catalog.disciplines if d.name == "Python")
        return AwakeningInput(request_id=str(uuid.uuid4()), name="Kael", goals={"short": "SQL"},
                              interest_area_codes=("data",), self_assessment={python: 2})

    monkeypatch.setattr(window, "_ask_awakening", answer)
    with qtbot.waitSignal(window.awakening_finished, timeout=10_000):
        window.start_awakening()
    qtbot.waitUntil(lambda: window._overview is not None and window._overview.awakened, timeout=5000)
    return window


def _wait_labs(window: MainWindow, qtbot) -> None:  # noqa: ANN001
    qtbot.waitUntil(lambda: window.labs_page.table.rowCount() > 0, timeout=5000)


def test_labs_page_lists_every_discipline(window: MainWindow, qtbot) -> None:
    window.show_page("labs")
    _wait_labs(window, qtbot)
    page = window.labs_page
    assert page.filter.currentData() == "__all__"  # nada vencido: mostra todos
    assert page.table.rowCount() >= 81
    assert page.select_lab("sql-join")
    assert lab_by_key("sql-join").title in page.detail.toPlainText()
    assert page.start_btn.isEnabled()
    qtbot.waitUntil(lambda: any(tut.title == "Laboratórios" for tut in window.shown_tutorials), timeout=5000)


def test_lab_flow_grades_awards_and_announces(awakened: MainWindow, qtbot, messages,
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    window = awakened
    lab = lab_by_key("sql-filtro")
    assert lab is not None
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(window, "_show_lab_result", lambda title, html: shown.append((title, html)))

    # 1ª tentativa errada: sem XP, rascunho guardado e som de erro
    monkeypatch.setattr(window, "_ask_lab", lambda lab, draft: LabSubmission(str(uuid.uuid4()), lab.key, text="SELECT 1"))
    with qtbot.waitSignal(window.lab_finished, timeout=10_000) as blocker:
        window.labs.start(lab.key)
    assert blocker.args == [True]
    assert "Ainda não" in shown[-1][1]
    assert "error" in window.played_sounds

    drafts: list[LabSubmission | None] = []

    def solve(lab, draft):  # noqa: ANN001, ANN202
        drafts.append(draft)
        return LabSubmission(str(uuid.uuid4()), lab.key, text=lab.solution_sql)

    monkeypatch.setattr(window, "_ask_lab", solve)
    with qtbot.waitSignal(window.lab_finished, timeout=10_000):
        window.labs.start(lab.key)
    assert drafts[-1] is not None and drafts[-1].text == "SELECT 1"  # o envio anterior volta para correção
    assert "aprovado" in shown[-1][1] and "XP" in shown[-1][1]
    qtbot.waitUntil(lambda: any("XP" in " ".join(lines) for _t, lines in messages.items), timeout=5000)


def test_cancel_lab_does_nothing(awakened: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(awakened, "_ask_lab", lambda lab, draft: None)
    with qtbot.waitSignal(awakened.lab_finished, timeout=5000) as blocker:
        awakened.labs.start("sql-filtro")
    assert blocker.args == [False]


def test_lab_requires_awakening(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(window, "_ask_lab", lambda lab, draft: pytest.fail("não devia abrir"))
    with qtbot.waitSignal(window.lab_finished, timeout=5000) as blocker:
        window.labs.start("sql-filtro")
    assert blocker.args == [False]


def test_nav_shows_due_count(window: MainWindow) -> None:
    window.set_labs_due(3)
    item = next(window.nav.item(i) for i in range(window.nav.count())
                if window.nav.item(i).data(Qt.ItemDataRole.UserRole) == "labs")
    assert "3" in item.text()
    window.set_labs_due(0)
    assert item.text() == "Laboratórios"


# ------------------------------------------------------------------ diálogos isolados
@pytest.mark.parametrize("key", ["sql-filtro", "python-idade", "web-fundamentos", "linux-servico"])
def test_lab_dialog_collects_each_kind(qtbot, key: str) -> None:
    lab = lab_by_key(key)
    assert lab is not None
    dialog = LabDialog(lab)
    qtbot.addWidget(dialog)
    if lab.kind in ("sql", "python"):
        assert dialog.editor is not None
        dialog.editor.setPlainText("codigo")
        assert dialog.submission().text == "codigo"
    elif lab.kind == "answer":
        assert len(dialog.answers) == len(lab.items)
        dialog.answers[0].setText("http")
        assert dialog.submission().answers[0] == "http"
    else:
        assert len(dialog.checks) == len(lab.checklist) and dialog.report is not None
        dialog.checks[0].setChecked(True)
        dialog.report.setPlainText("relatório")
        sub = dialog.submission()
        assert sub.checked[0] and sub.text == "relatório"
    assert dialog.submission().lab_key == key


def test_lab_dialog_restores_draft(qtbot) -> None:
    lab = lab_by_key("python-idade")
    assert lab is not None
    dialog = LabDialog(lab, LabSubmission(str(uuid.uuid4()), lab.key, text="print(1)"))
    qtbot.addWidget(dialog)
    assert dialog.editor is not None and dialog.editor.toPlainText() == "print(1)"


def test_result_html_escapes_user_text() -> None:
    from hunter_system.services.lab_grader import Grade

    lab = lab_by_key("sql-filtro")
    assert lab is not None
    html = result_html(lab, Grade(False, 0, 1, ("<script>x</script>",), (("a",), ("<b>",))), [])
    assert "<script>" not in html and "&lt;b&gt;" in html


# ------------------------------------------------------------------ sons
def test_every_sound_is_valid_wav_and_volume_scales(tmp_path: Path) -> None:
    player = SoundPlayer(tmp_path)
    for name in SOUNDS:
        clip = player.clip(name)
        assert clip is not None and clip.channels == 1 and len(clip.samples) > 100, name
        assert player.source(name)[0] == ("s" if name in ("click", "scroll") else "d")  # eventos: arquivos do app
    for name in ("notice", "level_up", "typing"):
        with wave.open(str(SOUNDS_DIR / f"{name}.wav")) as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 44100)
    loud = max(abs(int.from_bytes(synthesize("click", 100)[44:][i:i + 2], "little", signed=True))
               for i in range(0, 400, 2))
    quiet = max(abs(int.from_bytes(synthesize("click", 20)[44:][i:i + 2], "little", signed=True))
                for i in range(0, 400, 2))
    assert loud > quiet > 0
    assert max(synthesize("click", 0)[44:]) == 0
    clip = player.clip("level_up")
    assert max(map(abs, scaled(clip, volume_gain(30)).samples)) < max(map(abs, clip.samples))


def test_player_respects_settings_priority_and_throttle(tmp_path: Path) -> None:
    played: list[str] = []
    player = SoundPlayer(tmp_path / "sounds", backend=lambda p: played.append(p.stem.split("-")[0]))
    assert player.play("level_up")
    assert not player.play("xp")  # não corta o som de subir de nível
    player.configure(enabled=True, volume=40, interface=False)
    player._busy_until = 0
    assert not player.play("scroll")  # sons de interface desligados (padrão)
    assert player.play("error")
    player.configure(enabled=False, volume=40, interface=True)
    assert not player.play("notice")
    assert player.play("notice", force=True)  # botão "Testar som"
    assert played == ["level_up", "error", "notice"]
    assert (tmp_path / "sounds").is_dir()


def test_custom_sounds_folder_overrides_and_bad_files_fall_back(tmp_path: Path) -> None:
    custom = tmp_path / "meus sons"
    custom.mkdir()
    tone = array.array("h", [int(8000 * math.sin(i / 10)) for i in range(4410)])
    (custom / "nivel.wav").write_bytes(write_clip(Clip(1, 44100, tone)))
    (custom / "aviso.wav").write_bytes(b"isto nao e um wav")
    player = SoundPlayer(tmp_path / "cache", backend=lambda p: None)
    player.configure(enabled=True, volume=100, interface=False, custom_folder=str(custom))
    assert player.source("level_up")[0].startswith("c")
    assert len(player.clip("level_up").samples) == 4410  # usa o arquivo do usuário
    assert player.clip("notice").seconds > 1  # arquivo inválido → som padrão
    assert player.source("xp")[0] == "d"  # sem arquivo personalizado → padrão


def test_typing_ticks_are_mixed_into_the_notice(tmp_path: Path) -> None:
    from hunter_system.ui.widgets.notifications import TYPE_START, typing_ticks

    ticks = typing_ticks(["AVISO", "NÍVEL", "a b\nc"])
    assert len(ticks) == 5 + 5 + 3 and ticks[0] > TYPE_START and ticks == sorted(ticks)  # espaços em silêncio
    player = SoundPlayer(tmp_path)
    base, tick = player.clip("notice"), player.clip("typing")
    mixed = mix_typing(base, tick, ticks)
    assert mixed.seconds >= base.seconds and mixed.samples != base.samples
    assert len(mix_typing(base, tick, ticks, skip=1.0).samples) == len(mixed.samples) - 44100
    assert not player.add_typing("notice", ticks, 0.0)  # digitação desligada por padrão


def test_broken_backend_disables_sound_quietly(tmp_path: Path) -> None:
    def boom(_p: Path) -> None:
        raise RuntimeError("sem dispositivo")

    player = SoundPlayer(tmp_path, backend=boom)
    player.configure(enabled=True, volume=40, interface=True)
    assert not player.play("click")
    assert not player.play("level_up")


def test_sound_for_kind() -> None:
    assert sound_for_kind("level_up", "important") == "level_up"
    assert sound_for_kind("rank_up", "important") == "rank_up"
    assert sound_for_kind("boss_failed", "important") == "error"
    assert sound_for_kind("mission_completed", "normal") == "completed"
    assert sound_for_kind("achievement_unlocked", "normal") == "badge"
    assert sound_for_kind("mission_unlocked", "normal") == "new_mission"
    assert sound_for_kind("reevaluation_available", "important") == "notice"
    assert sound_for_kind("result", "normal") == "xp"
    assert sound_for_kind("system", "low") is None


def test_clicks_and_scroll_trigger_interface_sounds(window: MainWindow, qtbot) -> None:
    window.played_sounds.clear()
    qtbot.mouseClick(window.tutorial_btn, Qt.MouseButton.LeftButton)
    assert "click" in window.played_sounds
    press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(2, 2), QPointF(2, 2), Qt.MouseButton.RightButton,
                        Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier)
    window.played_sounds.clear()
    window._interface_sounds.eventFilter(window.tutorial_btn, press)
    assert window.played_sounds == []  # só o botão esquerdo


def test_system_messages_play_sound_by_kind(window: MainWindow, qtbot) -> None:
    window.played_sounds.clear()
    window.notify("level_up", "Nível 2")
    assert window.played_sounds[-1] == "level_up"


def test_sound_settings_roundtrip(window: MainWindow, app_paths) -> None:  # noqa: ANN001
    page = window.settings_page
    page.sounds.setChecked(True)
    page.sound_volume.setValue(70)
    page.sound_interface.setChecked(False)
    window.save_settings(page.current())
    saved, _ = load_settings(app_paths.settings_file)
    assert (saved.sounds_enabled, saved.sound_volume, saved.sound_interface) == (True, 70, False)
    assert window.sound.volume == 70 and not window.sound.interface
    with pytest.raises(ValueError):
        Settings(sound_volume=150).validated()
