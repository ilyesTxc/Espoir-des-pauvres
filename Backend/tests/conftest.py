import pytest

from tests.fakes import FakeGateway


@pytest.fixture(autouse=True)
def _fast_password_hasher(settings):
    """Hash passwords quickly in tests (production keeps Django's default PBKDF2)."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def gateway(settings):
    """Replace the email gateway by a fake that records the emails."""
    settings.NOTIFICATION_GATEWAY = "tests.fakes.FakeGateway"
    settings.NOTIFICATION_LANGUAGE = "en"
    FakeGateway.reset()
    yield FakeGateway
    FakeGateway.reset()
