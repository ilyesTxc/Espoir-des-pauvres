"""Step 7b: security settings (config/settings.py), read from the environment or the .env.

Each test loads a fresh copy of settings.py placed in an empty folder, so the developer's real
Backend/.env is never read; the environment is put back as it was after each test.
"""

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings as active
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

BACKEND = Path(__file__).resolve().parent.parent
SETTINGS = BACKEND / "config" / "settings.py"
VARIABLES = ("DEBUG", "SECRET_KEY", "ALLOWED_HOSTS", "SECURE_HSTS_SECONDS")
KEY = get_random_secret_key()
ONE_YEAR = 365 * 24 * 60 * 60
HTTPS_SETTINGS = (
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "SECURE_SSL_REDIRECT",
    "SECURE_HSTS_SECONDS",
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    "SECURE_HSTS_PRELOAD",
)


@pytest.fixture
def load(tmp_path):
    """load(dotenv="", **variables): the settings computed from these variables and .env lines."""
    (tmp_path / "config").mkdir()
    shutil.copy(SETTINGS, tmp_path / "config" / "settings.py")
    saved = dict(os.environ)

    def _load(dotenv="", **variables):
        for name in VARIABLES:
            os.environ.pop(name, None)
        os.environ.update(variables)
        (tmp_path / ".env").write_text(dotenv)
        return runpy.run_path(str(tmp_path / "config" / "settings.py"))

    yield _load
    os.environ.clear()
    os.environ.update(saved)


# ============================== secret key and DEBUG =======================================


def test_without_secret_key_and_without_debug_the_application_refuses_to_start(load):
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY is not set"):
        load()


def test_a_blank_secret_key_counts_as_missing(load):
    with pytest.raises(ImproperlyConfigured, match="SECRET_KEY is not set"):
        load(SECRET_KEY="   ")


def test_debug_is_false_by_default(load):
    loaded = load(SECRET_KEY=KEY)
    assert loaded["DEBUG"] is False
    assert loaded["SECRET_KEY"] == KEY


@pytest.mark.parametrize("value", ["1", "true", "True", "YES", "on", " 1 "])
def test_debug_values_that_mean_true(load, value):
    assert load(DEBUG=value)["DEBUG"] is True


@pytest.mark.parametrize("value", ["0", "false", "no", "off", "", "maybe"])
def test_any_other_debug_value_means_false(load, value):
    assert load(DEBUG=value, SECRET_KEY=KEY)["DEBUG"] is False


def test_with_debug_it_starts_without_a_secret_key_using_a_development_key(load):
    loaded = load(DEBUG="1")
    # The "django-insecure-" prefix makes check --deploy warn if it ever reaches a server.
    assert loaded["SECRET_KEY"].startswith("django-insecure-")


def test_with_debug_a_given_secret_key_is_used(load):
    assert load(DEBUG="1", SECRET_KEY=KEY)["SECRET_KEY"] == KEY


# ==================================== hosts ===============================================


def test_allowed_hosts_is_a_comma_separated_list(load):
    loaded = load(SECRET_KEY=KEY, ALLOWED_HOSTS=" espoir.example.tn , www.espoir.example.tn ,,")
    assert loaded["ALLOWED_HOSTS"] == ["espoir.example.tn", "www.espoir.example.tn"]


def test_allowed_hosts_is_empty_by_default(load):
    assert load(SECRET_KEY=KEY)["ALLOWED_HOSTS"] == []


# ===================================== HTTPS ==============================================


def test_in_production_cookies_redirect_and_hsts_are_on(load):
    loaded = load(SECRET_KEY=KEY)
    assert loaded["SESSION_COOKIE_SECURE"] is True
    assert loaded["CSRF_COOKIE_SECURE"] is True
    assert loaded["SECURE_SSL_REDIRECT"] is True
    assert loaded["SECURE_HSTS_SECONDS"] == ONE_YEAR
    assert loaded["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is True
    assert loaded["SECURE_HSTS_PRELOAD"] is True
    assert loaded["SESSION_COOKIE_HTTPONLY"] is True


def test_with_debug_the_https_settings_are_left_to_django_defaults(load):
    loaded = load(DEBUG="1")
    for name in HTTPS_SETTINGS:
        assert name not in loaded, name  # Django's defaults: off (the dev server has no HTTPS)


def test_the_hsts_duration_can_be_changed(load):
    assert load(SECRET_KEY=KEY, SECURE_HSTS_SECONDS="3600")["SECURE_HSTS_SECONDS"] == 3600


def test_a_wrong_hsts_duration_is_refused(load):
    with pytest.raises(ImproperlyConfigured, match="SECURE_HSTS_SECONDS"):
        load(SECRET_KEY=KEY, SECURE_HSTS_SECONDS="one year")


# ================================== .env file =============================================


def test_the_values_are_read_from_the_dotenv_file(load):
    loaded = load(dotenv=f"DEBUG=0\nSECRET_KEY='{KEY}'\nALLOWED_HOSTS=espoir.example.tn\n")
    assert loaded["DEBUG"] is False
    assert loaded["SECRET_KEY"] == KEY
    assert loaded["ALLOWED_HOSTS"] == ["espoir.example.tn"]


def test_a_real_environment_variable_wins_over_the_dotenv_file(load):
    loaded = load(dotenv="SECRET_KEY=from-the-dotenv-file\n", SECRET_KEY=KEY)
    assert loaded["SECRET_KEY"] == KEY


# ================================== middlewares ===========================================


def test_the_standard_middlewares_in_django_order(load):
    assert load(SECRET_KEY=KEY)["MIDDLEWARE"] == [
        "django.middleware.security.SecurityMiddleware",
        "app.middleware.BackgroundAwareSessionMiddleware",  # Django's, see its docstring (Step 20)
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
    ]


def test_the_messages_app_is_installed_for_its_middleware(load):
    assert "django.contrib.messages" in load(SECRET_KEY=KEY)["INSTALLED_APPS"]


# ============================== the running settings ======================================


def test_the_tests_run_with_the_production_settings_and_a_throwaway_key():
    assert active.SECURE_SSL_REDIRECT is True
    assert active.SESSION_COOKIE_SECURE is True
    assert active.CSRF_COOKIE_SECURE is True
    assert not active.SECRET_KEY.startswith("django-insecure-")
    assert len(active.SECRET_KEY) >= 50


def test_check_deploy_gives_no_warning_with_production_variables():
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "DEBUG": "0",
        "SECRET_KEY": get_random_secret_key(),
        "ALLOWED_HOSTS": "espoir.example.tn",
        "SECURE_HSTS_SECONDS": "",  # the default; set so that a local .env cannot change it
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "System check identified no issues" in result.stdout
