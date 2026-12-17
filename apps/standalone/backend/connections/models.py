import uuid
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import models

from .fields import EncryptedCharField


def validate_endpoint(value: str) -> None:
    """An http(s) URL with a host.

    Not Django's URLValidator: it rejects single-label hosts such as
    `http://minio:9000`, the usual endpoint inside a Docker network.
    """
    try:
        parts = urlsplit(value)
        _ = parts.port  # raises ValueError on a malformed port
    except ValueError:
        raise ValidationError("Enter a URL such as https://s3.example.com or http://minio:9000.")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValidationError("Enter a URL such as https://s3.example.com or http://minio:9000.")


class S3Connection(models.Model):
    """One S3-compatible bucket this instance can read from."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    endpoint = models.CharField(max_length=500, validators=[validate_endpoint])
    region = models.CharField(max_length=100, blank=True, default="")
    bucket = models.CharField(max_length=255)
    access_key = EncryptedCharField()
    secret_key = EncryptedCharField()
    use_ssl = models.BooleanField(default=True)
    path_style = models.BooleanField(default=True)
    is_public = models.BooleanField(
        default=False,
        help_text="Shown on the public map and catalogue when checked.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
