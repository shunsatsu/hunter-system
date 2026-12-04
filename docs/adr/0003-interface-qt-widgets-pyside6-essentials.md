# ADR-0003 — Interface com Qt Widgets + QSS (PySide6-Essentials)

- **Status:** Aceita (2026-12-03) · Itens D3, D4

## Contexto
Interface escura, "holográfica", com animações moderadas, árvore de habilidades visual e uso prolongado. Tudo deve ser testável e empacotável com PyInstaller.

## Problema
Qual tecnologia de UI do Qt usar e qual distribuição do PySide6 instalar?

## Alternativas consideradas
1. **Qt Widgets + QSS + `QPropertyAnimation` + `QGraphicsView`** (árvore). Tudo em Python, testável com pytest-qt, empacotamento previsível. Efeitos exigem desenho próprio; `QGraphicsDropShadowEffect` é caro e deve ser usado com moderação.
2. Qt Quick / QML. Animações e visual sci-fi naturais com GPU; segunda linguagem, ponte Python↔QML, testes e empacotamento mais complexos.
3. Híbrido: Widgets no app e `QQuickWidget` (QML) só em telas cênicas.

Distribuição: **PySide6-Essentials** (núcleo do Qt) × PySide6 completo (inclui add-ons como WebEngine, Charts, 3D).

## Decisão
Opção 1, com **PySide6-Essentials**. O híbrido (opção 3) fica como evolução possível para Despertar/level-up, via novo ADR.
- Tema por *tokens* (cores, espaçamentos, fontes) num único lugar; QSS gerado a partir deles.
- Configurações "reduzir efeitos" e "sem animações" desde a primeira tela animada.
- Navegação por barra lateral com 6–8 entradas e subtelas.

## Justificativa
Protótipo validado: QSS, brilho, animação e plugin `windows` funcionam no código-fonte e no executável (`onedir` de ~104 MB).

## Consequências
- Gráficos (atributos, histórico) serão desenhados com `QPainter` ou exigirão `PySide6-Addons` (QtCharts) — decisão a tomar quando chegarmos lá.
- Visual muito elaborado pode pedir QML no futuro.

## Revisão futura
Se as telas cênicas ficarem pobres ou lentas em Widgets.
