"""Material de estudo: toda habilidade do seed tem resumo e fontes; links e catálogo são seguros."""

from __future__ import annotations

from urllib.parse import urlparse

from hunter_system.content.skills_seed import SEED
from hunter_system.content.study_notes import NOTES, note_for
from hunter_system.content.study_sources import CATALOG, SKILL_SOURCES, catalog_for, sources_for
from hunter_system.domain.missions import COURSE_KINDS
from hunter_system.ui.study_view import catalog_html, study_html

SEED_CODES = {f"{disc}.{s.key}" for disc, skills in SEED.items() for s in skills}


def _all_urls() -> list[str]:
    urls = [s.url for sources in SKILL_SOURCES.values() for s in sources]
    return urls + [e.url for e in CATALOG]


def test_every_seed_skill_has_note_and_sources() -> None:
    assert SEED_CODES == set(NOTES) == set(SKILL_SOURCES)
    for code in SEED_CODES:
        note = note_for(code)
        assert note is not None and note.summary and note.points and note.pitfalls and note.example
        assert "→" in note.check, code
        assert sources_for(code), code


def test_links_are_https_without_tracking() -> None:
    for url in _all_urls():
        parsed = urlparse(url)
        assert parsed.scheme == "https", url
        assert parsed.netloc, url
        assert "utm_" not in url and "chatgpt" not in url, url


def test_catalog_is_consistent() -> None:
    keys = [e.key for e in CATALOG]
    assert len(keys) == len(set(keys))
    for e in CATALOG:
        assert e.kind in COURSE_KINDS, e.key
        assert e.discipline_code is None or e.discipline_code in SEED, e.key
        assert e.title and e.provider and e.cost and e.recognition and e.language
    # cada disciplina do seed tem ao menos um curso gratuito relacionado
    for disc in SEED:
        assert any(e.kind != "official_certification" for e in catalog_for(disc)), disc


def test_unknown_skill_has_no_material() -> None:
    assert note_for("custom.x") is None
    assert sources_for("custom.x") == ()


def test_study_html_escapes_text() -> None:
    html = study_html("<b>x</b>", "a & b", None, ())
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert "a &amp; b" in html


def test_study_html_has_sources_and_answer() -> None:
    code = "python.basics"
    html = study_html("Nome", "", note_for(code), sources_for(code), catalog_for("python"))
    assert 'href="https://' in html
    assert "Resposta:" in html
    for e in CATALOG:
        assert 'href="https://' in catalog_html(e)


# ---------------------------------------------------------------- guias por disciplina (v0.4.0)
def test_every_catalog_discipline_has_a_guide() -> None:
    from hunter_system.content.catalog import AREAS, slugify
    from hunter_system.content.discipline_guides import GUIDES

    codes = {slugify(name) for _, _, names in AREAS for name in names}
    assert codes == set(GUIDES)
    keys = {e.key for e in CATALOG}
    for code, g in GUIDES.items():
        assert len(g.summary) > 60 and len(g.topics) >= 5 and len(g.first_step) > 30, code
        assert g.sources, code
        assert all(k in keys for k in g.courses), code
        for s in g.sources:
            assert urlparse(s.url).scheme == "https" and "utm_" not in s.url, (code, s.url)
            assert s.language in ("pt-BR", "en"), (code, s.url)


def test_discipline_html() -> None:
    from hunter_system.ui.study_view import discipline_html

    html = discipline_html("Azure <x>", "microsoft-azure", ("Hab 1",))
    assert "Azure &lt;x&gt;" in html and "<ol>" in html and 'href="https://' in html
    assert "AZ-900" in html  # curso relacionado do catálogo
    assert "Hab 1" in html
    custom = discipline_html("Minha", "minha-disciplina")
    assert "ainda não tem guia" in custom
