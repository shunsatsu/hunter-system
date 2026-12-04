"""Configuração do agente de IA (Fase 6). Só coleta; o serviço valida e grava."""

from __future__ import annotations

from dataclasses import dataclass, replace

from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QLineEdit, QSpinBox, QWidget

from hunter_system.domain import ai as rules
from hunter_system.i18n import t
from hunter_system.ui.dialogs.learning_dialogs import _FormDialog


@dataclass(frozen=True)
class AIConfigResult:
    config: rules.AIConfig  # consented_hosts mantidos como estavam; consentimento vai à parte
    key: str | None  # nova chave (None = não mexer)
    remove_key: bool
    consent: bool  # vale só para endereço externo


def _spin(name: str, value: int, suffix: str = "") -> QSpinBox:
    lo, hi = rules.LIMITS[name]
    box = QSpinBox()
    box.setRange(lo, hi)
    box.setValue(value)
    if suffix:
        box.setSuffix(suffix)
    return box


class AIConfigDialog(_FormDialog):
    def __init__(self, config: rules.AIConfig, has_key: bool, parent: QWidget | None = None) -> None:
        super().__init__(t("ai.config_title"), parent, width=560)
        self._original = config
        self.provider = QComboBox()
        for p in rules.PROVIDERS:
            self.provider.addItem(t(f"ai.provider.{p}"), p)
        self.provider.setCurrentIndex(max(self.provider.findData(config.provider), 0))
        self.endpoint = QLineEdit(config.endpoint)
        self.model = QLineEdit(config.model)
        self.timeout = _spin("timeout_s", config.timeout_s, " s")
        self.max_tokens = _spin("max_tokens", config.max_tokens)
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 1.5)
        self.temperature.setSingleStep(0.1)
        self.temperature.setValue(config.temperature)
        self.daily = _spin("daily_requests", config.daily_requests)
        self.max_input = _spin("max_input_chars", config.max_input_chars)
        self.unload = _spin("unload_after_s", config.unload_after_s, " s")
        self.connection = QComboBox()
        for mode in rules.CONNECTION_MODES:
            self.connection.addItem(t(f"ai.connection.{mode}"), mode)
        self.connection.setCurrentIndex(max(self.connection.findData(config.connection), 0))
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText(t("ai.key_saved_placeholder") if has_key else t("ai.key_placeholder"))
        self.remove_key = QCheckBox(t("ai.key_remove"))
        self.remove_key.setEnabled(has_key)
        self.consent = QCheckBox(t("ai.consent"))
        self.consent.setChecked(config.enabled and not rules.needs_consent(config) and not rules.is_local(config.endpoint))

        self.form.addRow(t("ai.field.provider"), self.provider)
        self.form.addRow(t("ai.field.endpoint"), self.endpoint)
        self.form.addRow(t("ai.field.model"), self.model)
        self.form.addRow(t("ai.field.timeout"), self.timeout)
        self.form.addRow(t("ai.field.max_tokens"), self.max_tokens)
        self.form.addRow(t("ai.field.temperature"), self.temperature)
        self.form.addRow(t("ai.field.daily"), self.daily)
        self.form.addRow(t("ai.field.max_input"), self.max_input)
        self.form.addRow(t("ai.field.unload"), self.unload)
        self.form.addRow(t("ai.field.connection"), self.connection)
        self.form.addRow(t("ai.field.key"), self.key)
        self.form.addRow("", self.remove_key)
        self.form.addRow("", self.consent)
        self.finish_layout(t("ai.config_note"))

        self.provider.currentIndexChanged.connect(self._on_provider)
        self.endpoint.textChanged.connect(self._update)
        self._update()

    def _on_provider(self) -> None:
        provider = self.provider.currentData()
        endpoint, model = rules.PRESETS.get(provider, ("", ""))
        known = {e for e, _ in rules.PRESETS.values()} | {""}
        # Só troca o endereço se ainda for um padrão (não apaga o que você digitou).
        if self.endpoint.text().strip() in known:
            self.endpoint.setText(endpoint)
        if not self.model.text().strip() or self.model.text().strip() in {m for _, m in rules.PRESETS.values()}:
            self.model.setText(model)
        self._update()

    def _update(self) -> None:
        enabled = self.provider.currentData() != "off"
        for w in (self.endpoint, self.model, self.timeout, self.max_tokens, self.temperature, self.daily,
                  self.max_input, self.unload, self.connection, self.key):
            w.setEnabled(enabled)
        endpoint = self.endpoint.text().strip()
        external = enabled and rules.endpoint_problem(endpoint) is None and not rules.is_local(endpoint)
        self.consent.setVisible(external)
        if external:
            self.consent.setText(t("ai.consent_host", host=rules.host_key(endpoint)))

    def config(self) -> rules.AIConfig:
        return replace(
            self._original,
            provider=self.provider.currentData(),
            endpoint=self.endpoint.text().strip(),
            model=self.model.text().strip(),
            timeout_s=self.timeout.value(),
            max_tokens=self.max_tokens.value(),
            temperature=round(self.temperature.value(), 2),
            daily_requests=self.daily.value(),
            max_input_chars=self.max_input.value(),
            unload_after_s=self.unload.value(),
            connection=self.connection.currentData(),
        )

    def validate(self) -> str | None:
        problems = self.config().problems()
        return " ".join(problems) if problems else None

    def result_value(self) -> AIConfigResult:
        key = self.key.text().strip() or None
        return AIConfigResult(self.config(), key, self.remove_key.isChecked() and key is None,
                              not self.consent.isHidden() and self.consent.isChecked())
