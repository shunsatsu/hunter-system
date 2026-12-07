"""v0.7.0 — guia Troféus: página, miniaturas de todos os troféus, campo Tópico e aviso do Sistema."""

import uuid

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from hunter_system.content import trophies as content
from hunter_system.services.progression_service import ActivityInput, AwakeningInput, Catalog, CharacterOverview
from hunter_system.ui.dialogs.activity_dialog import ActivityDialog
from hunter_system.ui.main_window import NAV_GROUPS, MainWindow
from hunter_system.ui.sound import sound_for_kind
from hunter_system.ui.trophy_art import STYLES, draw_trophy

pytestmark = pytest.mark.ui


def _awaken(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    def ask(catalog: Catalog, name: str) -> AwakeningInput:
        py = next(d.id for d in catalog.disciplines if d.name == "Python")
        return AwakeningInput(request_id=str(uuid.uuid4()), name="Kael", goals={"short": "Linux"},
                              interest_area_codes=("infra",), self_assessment={py: 2})

    monkeypatch.setattr(window, "_ask_awakening", ask)
    with qtbot.waitSignal(window.awakening_finished, timeout=10_000):
        window.start_awakening()
    qtbot.waitUntil(lambda: window._overview is not None and window._overview.awakened, timeout=5000)


def test_every_trophy_thumbnail_draws_something(qtbot) -> None:
    """Desenha as 1.000+ miniaturas (obtidas e bloqueadas): nenhuma pode falhar ou sair vazia."""
    img = QImage(64, 64, QImage.Format.Format_ARGB32_Premultiplied)
    seen_styles = set()
    for tr in content.all_trophies():
        assert tr.style in STYLES
        seen_styles.add(tr.style)
        for locked in (False, True):
            img.fill(QColor(0, 0, 0, 0))
            p = QPainter(img)
            draw_trophy(p, QRectF(0, 0, 64, 64), tr.style, tr.tier, tr.discipline_name, locked)
            p.end()
            assert QColor(img.pixelColor(32, 32)).alpha() > 0 or QColor(img.pixelColor(32, 20)).alpha() > 0, tr.code
    assert seen_styles == set(STYLES)


def test_trophies_page_is_in_the_menu_and_lists_disciplines(window: MainWindow, qtbot, monkeypatch) -> None:
    assert "trophies" in dict(NAV_GROUPS)["character"]
    _awaken(window, qtbot, monkeypatch)
    page = window.trophies_page
    qtbot.waitUntil(lambda: page.disciplines.count() == 81, timeout=8000)
    window.show_page("trophies")
    assert window.stack.currentWidget() is page
    assert f"0/{len(content.all_trophies())}" in page.summary.text()
    page.area.setCurrentIndex(page.area.findData("infra"))
    assert page.disciplines.count() == 12
    row = next(i for i in range(page.disciplines.count())
               if page.disciplines.item(i).data(0x0100) == "linux")
    page.disciplines.setCurrentRow(row)
    assert page.visible_codes() == [t.code for t in content.for_discipline("linux")]
    page.grid.setCurrentRow(0)
    assert "60 min" in page.detail_goal.text() and "0/60 min" in page.detail_status.text()
    page.only_unlocked.setChecked(True)
    assert page.visible_codes() == []


def test_activity_with_topic_unlocks_trophy_and_announces_it(window: MainWindow, qtbot, monkeypatch, messages) -> None:
    _awaken(window, qtbot, monkeypatch)
    key, _name = content.topics_for("linux")[1]

    def ask(rules, catalog: Catalog, overview: CharacterOverview) -> ActivityInput:
        linux = next(d.id for d in catalog.disciplines if d.code == "linux")
        return ActivityInput(request_id=str(uuid.uuid4()), rule_code="study_module", title="Arquivos",
                             occurred_on=overview.today, discipline_id=linux, duration_min=60, topic=key)

    monkeypatch.setattr(window, "_ask_activity", ask)
    with qtbot.waitSignal(window.activity_finished, timeout=10_000):
        window.register_activity()
    qtbot.waitUntil(lambda: "trophy_unlocked" in messages.kinds, timeout=8000)
    title, lines = messages.find("TROFÉU OBTIDO")
    assert lines[0].startswith("Domínio: ")
    qtbot.waitUntil(lambda: window.trophies_page.summary.text().startswith("1/"), timeout=5000)
    assert sound_for_kind("trophy_unlocked", "normal") == "badge"


def test_activity_dialog_offers_topics_of_the_chosen_discipline(qtbot, window: MainWindow) -> None:
    catalog = window.services.progression.catalog().result()
    rules = window.services.progression.activity_rules().result()
    overview = window.services.progression.overview().result()
    dlg = ActivityDialog(rules, catalog, overview)
    qtbot.addWidget(dlg)
    assert not dlg.topic.isEnabled()  # sem disciplina: sem tópico
    linux = next(d.id for d in catalog.disciplines if d.code == "linux")
    dlg.select_discipline(linux)
    names = [dlg.topic.itemText(i) for i in range(1, dlg.topic.count())]
    assert names == [n for _k, n in content.topics_for("linux")]
    dlg.topic.setCurrentIndex(2)
    dlg.title.setText("Leitura")
    dlg.duration.setValue(30)
    dlg.save_btn.click()
    assert dlg.result_input().topic == content.topics_for("linux")[1][0]
