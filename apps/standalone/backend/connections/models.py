import uuid

from django.db import models

from .fields import EncryptedCharField


class S3Connection(models.Model):
    """One S3-compatible bucket this instance can read from."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    endpoint = models.URLField(max_length=500)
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
