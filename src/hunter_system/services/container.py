"""Agrupa os serviços do aplicativo (todos compartilham o mesmo DatabaseGateway)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.learning_service import LearningService
from hunter_system.services.notification_service import NotificationService
from hunter_system.services.practice_service import PracticeService
from hunter_system.services.progression_service import ProgressionService
from hunter_system.services.reevaluation_service import ReevaluationService
from hunter_system.services.system_service import SystemService


@dataclass(frozen=True)
class Services:
    system: SystemService
    progression: ProgressionService
    learning: LearningService
    reevaluation: ReevaluationService
    practice: PracticeService
    notifications: NotificationService


def build_services(paths: AppPaths, gateway: DatabaseGateway, settings: Callable[[], Settings]) -> Services:
    return Services(
        system=SystemService(paths, gateway, settings),
        progression=ProgressionService(gateway),
        learning=LearningService(gateway),
        reevaluation=ReevaluationService(gateway),
        practice=PracticeService(gateway, paths),
        notifications=NotificationService(gateway),
    )
