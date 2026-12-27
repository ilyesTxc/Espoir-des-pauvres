"""Fixtures of the API tests: a JSON client, logged in as a member or an administrator."""

import json

import pytest
from django.test import Client

from tests.factories import MemberFactory


class Api(Client):
    """The test client speaking JSON: `api.post(url, {...})` returns the response."""

    def post(self, path, data=None, **extra):
        return super().post(path, json.dumps(data or {}), "application/json", **extra)

    def put(self, path, data=None, **extra):
        return super().put(path, json.dumps(data or {}), "application/json", **extra)

    def delete(self, path, data=None, **extra):
        return super().delete(path, json.dumps(data or {}), "application/json", **extra)


@pytest.fixture(autouse=True)
def _plain_http(settings):
    settings.SECURE_SSL_REDIRECT = False  # the test client speaks plain HTTP


@pytest.fixture
def anonymous():
    return Api()


@pytest.fixture
def member():
    return MemberFactory(email="member@example.tn")


@pytest.fixture
def admin():
    return MemberFactory(username="boss", is_staff=True, email="boss@example.tn")


@pytest.fixture
def api(member):
    client = Api()
    client.force_login(member)
    return client


@pytest.fixture
def admin_api(admin):
    client = Api()
    client.force_login(admin)
    return client
