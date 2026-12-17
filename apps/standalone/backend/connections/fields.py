from django.db import models

from .crypto import decrypt, encrypt


class EncryptedCharField(models.CharField):
    """A CharField encrypted at rest.

    Fernet output differs on every call, so equality filters on this field
    never match. Look rows up by another key.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_length", 500)
        super().__init__(*args, **kwargs)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value:
            return value
        return encrypt(value)

    def from_db_value(self, value, _expression, _connection):
        if not value:
            return value
        return decrypt(value)
