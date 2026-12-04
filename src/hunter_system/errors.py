"""Erros conhecidos do aplicativo.

Toda exceção derivada de `HunterError` carrega uma mensagem escrita para o usuário
(em português). Qualquer outra exceção é tratada como erro inesperado: registrada no
log com detalhes técnicos e apresentada de forma genérica.
"""


class HunterError(Exception):
    """Erro conhecido, com mensagem pensada para o usuário."""


class DatabaseError(HunterError):
    """Falha ao abrir ou usar o banco de dados."""


class DatabaseCorruptError(DatabaseError):
    """O arquivo do banco está danificado ou não é um banco SQLite."""


class MigrationError(DatabaseError):
    """Uma migração de esquema falhou; o banco permanece na versão anterior."""


class IncompatibleDatabaseError(MigrationError):
    """O banco é de uma versão mais nova do app ou não pertence ao SYSTEM."""


class BackupError(HunterError):
    """Falha ao criar ou restaurar um backup."""


class InvalidBackupError(BackupError):
    """O arquivo de backup está incompleto, alterado ou é incompatível."""
