"""Migrações de esquema, em ordem. Para adicionar uma, crie mNNNN_nome.py e inclua aqui."""

from hunter_system.persistence.migrations import (
    m0001_initial,
    m0002_progression,
    m0003_learning,
    m0004_practice,
    m0005_notifications,
    m0006_ai,
    m0007_labs,
    m0008_trophies,
)
from hunter_system.persistence.migrations.base import Migration

MIGRATIONS: tuple[Migration, ...] = (
    m0001_initial.MIGRATION,
    m0002_progression.MIGRATION,
    m0003_learning.MIGRATION,
    m0004_practice.MIGRATION,
    m0005_notifications.MIGRATION,
    m0006_ai.MIGRATION,
    m0007_labs.MIGRATION,
    m0008_trophies.MIGRATION,
)

__all__ = ["MIGRATIONS", "Migration"]
