"""Monta o HTML do material de estudo (nota de revisão + fontes oficiais) e do detalhe do catálogo.

Funções puras (sem Qt): todo texto passa por html.escape, e só links http(s) do catálogo
verificado viram âncoras.
"""

from __future__ import annotations

from html import escape

from hunter_system.content.study_notes import Note
from hunter_system.content.study_sources import VERIFIED_ON, CatalogEntry, Source
from hunter_system.i18n import t


def _link(url: str, text: str) -> str:
    if not url.lower().startswith(("https://", "http://")):
        return escape(text)
    return f'<a href="{escape(url, quote=True)}">{escape(text)}</a>'


def study_html(name: str, description: str, note: Note | None, sources: tuple[Source, ...],
               catalog: tuple[CatalogEntry, ...] = ()) -> str:
    parts = [f"<h2>{escape(name)}</h2>"]
    if description:
        parts.append(f"<p><i>{escape(description)}</i></p>")
    if note is None:
        parts.append(f"<p>{escape(t('study.no_note'))}</p>")
    else:
        parts.append(f"<h3>{escape(t('study.summary'))}</h3><p>{escape(note.summary)}</p>")
        parts.append(f"<h3>{escape(t('study.points'))}</h3><ul>")
        parts.extend(f"<li>{escape(p)}</li>" for p in note.points)
        parts.append("</ul>")
        parts.append(f"<h3>{escape(t('study.example'))}</h3><pre>{escape(note.example)}</pre>")
        parts.append(f"<h3>{escape(t('study.pitfalls'))}</h3><ul>")
        parts.extend(f"<li>{escape(p)}</li>" for p in note.pitfalls)
        parts.append("</ul>")
        question, _, answer = note.check.partition("→")
        parts.append(f"<h3>{escape(t('study.check'))}</h3><p>{escape(question.strip())}</p>")
        if answer:
            parts.append(f"<p><small>{escape(t('study.answer'))} {escape(answer.strip())}</small></p>")
    if sources:
        parts.append(f"<h3>{escape(t('study.sources'))}</h3><ul>")
        for s in sources:
            lang = t("study.lang_pt") if s.language == "pt-BR" else t("study.lang_en")
            parts.append(f"<li>{_link(s.url, s.title)} — {escape(s.provider)} ({escape(lang)})</li>")
        parts.append("</ul>")
    if catalog:
        parts.append(f"<h3>{escape(t('study.courses'))}</h3><ul>")
        for e in catalog:
            parts.append(f"<li>{_link(e.url, e.title)} — {escape(e.provider)}: {escape(e.cost)}; "
                         f"{escape(e.recognition)}</li>")
        parts.append("</ul>")
    parts.append(f"<p><small>{escape(t('study.footer', date=VERIFIED_ON))}</small></p>")
    return "".join(parts)


def catalog_html(e: CatalogEntry) -> str:
    rows = [
        (t("catalog.f.provider"), escape(e.provider)),
        (t("catalog.f.area"), escape(e.area)),
        (t("catalog.f.kind"), escape(t(f"course.kind.{e.kind}"))),
        (t("catalog.f.cost"), escape(e.cost)),
        (t("catalog.f.recognition"), escape(e.recognition)),
        (t("catalog.f.language"), escape(e.language)),
    ]
    if e.hours:
        rows.append((t("catalog.f.hours"), escape(t("catalog.hours", hours=e.hours))))
    rows.append((t("catalog.f.link"), _link(e.url, e.url)))
    table = "".join(f"<tr><td><b>{escape(k)}</b>&nbsp;&nbsp;</td><td>{v}</td></tr>" for k, v in rows)
    return (f"<h3>{escape(e.title)}</h3><table>{table}</table><p>{escape(e.notes)}</p>"
            f"<p><small>{escape(t('catalog.verified', date=VERIFIED_ON))}</small></p>")
