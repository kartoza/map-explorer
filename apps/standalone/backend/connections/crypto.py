"""Fernet encryption for credentials stored at rest."""

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet() -> Fernet:
    key = settings.MAP_EXPLORER_ENCRYPTION_KEY
    if not key:
        raise ImproperlyConfigured(
            "MAP_EXPLORER_ENCRYPTION_KEY is not set. It is required to save or read "
            "S3 credentials. Generate one with: python -c "
            '"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    return Fernet(key)


def encrypt(value: str) -> str:
    if not value:
        return value
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    if not value:
        return value
    return _fernet().decrypt(value.encode()).decode()
