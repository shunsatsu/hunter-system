"""Agrupa os serviços do aplicativo (todos compartilham o mesmo DatabaseGateway)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from hunter_system.bootstrap.credentials import CredentialStore, default_store
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.ai_service import AI_CONFIG_FILE, AIConfigStore, AIService
from hunter_system.services.lab_service import LabService
from hunter_system.services.learning_service import LearningService
from hunter_system.services.notification_service import NotificationService
from hunter_system.services.practice_service import PracticeService
from hunter_system.services.progression_service import ProgressionService
from hunter_system.services.reevaluation_service import ReevaluationService
from hunter_system.services.security_service import SecurityService
from hunter_system.services.system_service import SystemService
from hunter_system.services.trophy_service import TrophyService


@dataclass(frozen=True)
class Services:
    system: SystemService
    progression: ProgressionService
    learning: LearningService
    reevaluation: ReevaluationService
    practice: PracticeService
    notifications: NotificationService
    ai: AIService
    security: SecurityService
    labs: LabService
    trophies: TrophyService


def build_services(
    paths: AppPaths,
    gateway: DatabaseGateway,
    settings: Callable[[], Settings],
    credentials: CredentialStore | None = None,
) -> Services:
    ai_config = AIConfigStore(paths.settings_dir / AI_CONFIG_FILE)
    ai_config.load()
    ai = AIService(gateway, ai_config, credentials if credentials is not None else default_store())
    return Services(
        system=SystemService(paths, gateway, settings),
        progression=ProgressionService(gateway),
        learning=LearningService(gateway),
        reevaluation=ReevaluationService(gateway),
        practice=PracticeService(gateway, paths),
        notifications=NotificationService(gateway),
        ai=ai,
        security=SecurityService(paths, gateway, ai),
        labs=LabService(gateway),
        trophies=TrophyService(gateway),
    )
