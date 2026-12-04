"""Segredos (chaves de API) no Gerenciador de Credenciais do Windows (Fase 6).

Usa a API nativa (advapi32: CredWriteW / CredReadW / CredDeleteW) via ctypes — sem dependência
nova. O segredo nunca vai para settings, ai.json, banco ou log. Cada provedor usa o alvo
"HunterSystem/ai/<provedor>"; você o vê em Painel de Controle → Gerenciador de Credenciais →
Credenciais do Windows.

Para testes existe `MemoryCredentialStore` (não toca no Windows).
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Protocol

TARGET_PREFIX = "HunterSystem/ai/"
MAX_SECRET_CHARS = 1024


class CredentialError(RuntimeError):
    pass


class CredentialStore(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, secret: str) -> None: ...
    def delete(self, name: str) -> bool: ...


def _check_name(name: str) -> str:
    if not name or not name.replace("_", "").replace("-", "").isalnum():
        raise CredentialError("Nome de credencial inválido.")
    return TARGET_PREFIX + name


class MemoryCredentialStore:
    def __init__(self) -> None:
        self._items: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        return self._items.get(_check_name(name))

    def set(self, name: str, secret: str) -> None:
        if not secret or len(secret) > MAX_SECRET_CHARS:
            raise CredentialError("Chave vazia ou longa demais.")
        self._items[_check_name(name)] = secret

    def delete(self, name: str) -> bool:
        return self._items.pop(_check_name(name), None) is not None


if sys.platform == "win32":
    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2
    ERROR_NOT_FOUND = 1168

    class _CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    _advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    _CredWrite = _advapi.CredWriteW
    _CredWrite.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
    _CredWrite.restype = wintypes.BOOL
    _CredRead = _advapi.CredReadW
    _CredRead.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_CREDENTIAL))]
    _CredRead.restype = wintypes.BOOL
    _CredDelete = _advapi.CredDeleteW
    _CredDelete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    _CredDelete.restype = wintypes.BOOL
    _CredFree = _advapi.CredFree
    _CredFree.argtypes = [ctypes.c_void_p]
    _CredFree.restype = None


class WindowsCredentialStore:
    """Gerenciador de Credenciais do Windows (credencial genérica, só deste usuário)."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise CredentialError("O Gerenciador de Credenciais só existe no Windows.")

    def get(self, name: str) -> str | None:
        target = _check_name(name)
        pcred = ctypes.POINTER(_CREDENTIAL)()
        if not _CredRead(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pcred)):
            error = ctypes.get_last_error()
            if error == ERROR_NOT_FOUND:
                return None
            raise CredentialError(f"Falha ao ler a credencial (código {error}).")
        try:
            cred = pcred.contents
            raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
            return raw.decode("utf-16-le")
        finally:
            _CredFree(pcred)

    def set(self, name: str, secret: str) -> None:
        target = _check_name(name)
        if not secret or len(secret) > MAX_SECRET_CHARS:
            raise CredentialError("Chave vazia ou longa demais.")
        blob = secret.encode("utf-16-le")
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        cred = _CREDENTIAL()
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = target
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = "HunterSystem"
        if not _CredWrite(ctypes.byref(cred), 0):
            raise CredentialError(f"Falha ao gravar a credencial (código {ctypes.get_last_error()}).")

    def delete(self, name: str) -> bool:
        target = _check_name(name)
        if _CredDelete(target, CRED_TYPE_GENERIC, 0):
            return True
        error = ctypes.get_last_error()
        if error == ERROR_NOT_FOUND:
            return False
        raise CredentialError(f"Falha ao remover a credencial (código {error}).")


def default_store() -> CredentialStore:
    return WindowsCredentialStore() if sys.platform == "win32" else MemoryCredentialStore()
