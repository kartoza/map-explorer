import pytest
from cryptography.fernet import Fernet


@pytest.fixture(autouse=True)
def encryption_key(settings):
    settings.MAP_EXPLORER_ENCRYPTION_KEY = Fernet.generate_key().decode()
    settings.ALLOWED_HOSTS = ["testserver"]
