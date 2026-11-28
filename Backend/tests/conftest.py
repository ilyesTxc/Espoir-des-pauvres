import pytest


@pytest.fixture(autouse=True)
def _fast_password_hasher(settings):
    """Hash passwords quickly in tests (production keeps Django's default PBKDF2)."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
