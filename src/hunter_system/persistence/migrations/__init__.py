"""Migrações de esquema, em ordem. Para adicionar uma, crie mNNNN_nome.py e inclua aqui."""

from hunter_system.persistence.migrations import m0001_initial
from hunter_system.persistence.migrations.base import Migration

MIGRATIONS: tuple[Migration, ...] = (m0001_initial.MIGRATION,)

__all__ = ["MIGRATIONS", "Migration"]
