"""Step 13: Backup, BackupService (sequence diagram 6), the scheduled commands and the pages.

Every test writes its backups in a temporary folder (BACKUP_DIR), never in Backend/backups.
"""

import datetime as dt
import hashlib
import json
import re
import stat
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.urls import reverse
from freezegun import freeze_time

import app.models.backup as backup_module
from app.enums import BackupKind, ItemStatus, OfferDecision, OfferStatus, RedistributionDestination
from app.exceptions import BackupCorrupted, BackupError, BackupFailed, HistoryIsAppendOnly
from app.models import Backup, HistoryEvent, Item, Member, Offer
from app.services import BackupService, OfferService, RedistributionService
from tests.factories import (
    BeneficiaryFactory,
    MemberFactory,
    StorageLocationFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient
from tests.test_step11_pdf import received_offer

pytestmark = pytest.mark.django_db

backups = BackupService()
README = Path(__file__).resolve().parents[2] / "README.md"


@pytest.fixture(autouse=True)
def backup_dir(settings, tmp_path):
    settings.BACKUP_DIR = tmp_path / "backups"
    return settings.BACKUP_DIR


@pytest.fixture
def admin():
    return MemberFactory(username="boss", is_staff=True, email="boss@example.tn")


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def models_in(backup) -> set[str]:
    return {row["model"] for row in json.loads(backup.path.read_text())}


def failing_dump(calls):
    """A call_command whose export fails (the disk is full), counting the attempts."""

    def call(name, *args, **kwargs):
        calls.append(name)
        raise OSError("No space left on device")

    return call


# ===================================== making a backup ========================================


def test_an_administrator_makes_a_backup(admin, backup_dir):
    with freeze_time("2026-03-02 01:30:00"):
        backup = backups.create(BackupKind.MANUAL, actor=admin)
    assert backup.pk is not None
    assert backup.kind == BackupKind.MANUAL
    assert backup.file_path == "backup-manual-20260302-023000-000000.json"  # Tunis time
    assert backup.path.parent == backup_dir.resolve()
    assert backup.checksum == sha256(backup.path)
    assert re.fullmatch(r"[0-9a-f]{64}", backup.checksum)
    assert backup.size == backup.path.stat().st_size > 0
    assert stat.S_IMODE(backup.path.stat().st_mode) == 0o600  # personal data: owner only
    assert stat.S_IMODE(backup_dir.stat().st_mode) == 0o700


def test_the_file_holds_the_data_but_not_what_django_rebuilds(admin):
    received_offer(admin)
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    found = models_in(backup)
    for model in (
        "app.offer",
        "app.item",
        "app.historyevent",
        "app.member",
        "app.referencecounter",
    ):
        assert model in found, model
    for model in ("sessions.session", "contenttypes.contenttype", "auth.permission", "app.backup"):
        assert model not in found, model


@pytest.mark.parametrize("who", [None, "member"])
def test_only_an_administrator_makes_a_manual_backup(who, backup_dir):
    actor = MemberFactory() if who else None
    with pytest.raises(PermissionDenied):
        backups.create(BackupKind.MANUAL, actor=actor)
    assert Backup.objects.count() == 0
    assert not backup_dir.exists() or not any(backup_dir.iterdir())


def test_the_nightly_backup_needs_nobody():
    backup = backups.create(BackupKind.AUTO)
    assert backup.kind == BackupKind.AUTO
    assert backup.verify_integrity()


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        backups.create("WEEKLY")


# ==================================== checking a backup =======================================


def test_a_fresh_backup_is_intact(admin):
    assert backups.verify_integrity(backups.create(BackupKind.MANUAL, actor=admin))


def test_a_changed_file_is_detected(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    with backup.path.open("ab") as file:
        file.write(b" ")
    assert not backup.verify_integrity()


def test_a_missing_file_is_detected(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.unlink()
    assert not backup.verify_integrity()
    assert backup.size is None


@pytest.mark.parametrize("content", [b"not json", b'{"a": 1}', b"[1, 2"])
def test_a_file_that_is_not_a_complete_export_is_detected(admin, content):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.write_bytes(content)
    backup.checksum = sha256(backup.path)  # even with a matching checksum
    assert not backup.verify_integrity()


def test_a_record_without_checksum_is_not_intact(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.checksum = ""
    assert not backup.verify_integrity()


@pytest.mark.parametrize("name", ["../outside.json", "/etc/passwd", ""])
def test_a_file_name_outside_the_backup_folder_is_refused(name):
    backup = Backup(kind=BackupKind.AUTO, file_path=name, checksum="x")
    with pytest.raises(BackupCorrupted):
        _ = backup.path
    assert not backup.verify_integrity()
    assert backup.size is None


# ================================ when the backup fails =======================================


def test_a_failed_manual_backup_is_not_retried_and_leaves_nothing(admin, monkeypatch, gateway):
    calls = []
    monkeypatch.setattr(backup_module, "call_command", failing_dump(calls))
    with pytest.raises(BackupFailed, match="No space left on device"):
        backups.create(BackupKind.MANUAL, actor=admin)
    assert calls == ["dumpdata"]
    assert Backup.objects.count() == 0
    assert gateway.sent == []


def test_a_failed_nightly_backup_is_retried_once_then_the_members_are_emailed(monkeypatch, gateway):
    MemberFactory(email="a@example.tn")
    MemberFactory(email="b@example.tn")
    MemberFactory(email="", username="no-email")
    MemberFactory(email="gone@example.tn", is_active=False)
    calls = []
    monkeypatch.setattr(backup_module, "call_command", failing_dump(calls))
    with pytest.raises(BackupFailed):
        backups.create(BackupKind.AUTO)
    assert calls == ["dumpdata", "dumpdata"]
    assert sorted(to for to, _, _ in gateway.sent) == ["a@example.tn", "b@example.tn"]
    subject, body = gateway.sent[0][1:]
    assert subject == "Automatic backup failed"
    assert "No space left on device" in body


def test_a_nightly_backup_that_works_the_second_time_sends_no_alert(monkeypatch, gateway):
    MemberFactory(email="a@example.tn")
    real = backup_module.call_command
    calls = []

    def fails_once(name, *args, **kwargs):
        calls.append(name)
        if len(calls) == 1:
            raise OSError("busy")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(backup_module, "call_command", fails_once)
    backup = backups.create(BackupKind.AUTO)
    assert backup.verify_integrity()
    assert gateway.sent == []


def test_a_file_that_fails_its_check_is_removed(admin, monkeypatch, backup_dir):
    monkeypatch.setattr(Backup, "verify_integrity", lambda self: False)
    with pytest.raises(BackupFailed, match="could not be checked"):
        backups.create(BackupKind.MANUAL, actor=admin)
    assert list(backup_dir.iterdir()) == []
    assert Backup.objects.count() == 0


def test_an_alert_that_cannot_be_emailed_does_not_hide_the_failure(monkeypatch, gateway):
    MemberFactory(email="a@example.tn")
    gateway.fail = True
    monkeypatch.setattr(backup_module, "call_command", failing_dump([]))
    with pytest.raises(BackupFailed):
        backups.create(BackupKind.AUTO)


# ======================================== restoring ===========================================


def snapshot():
    return {
        "offers": sorted(Offer.objects.values_list("reference", "status")),
        "items": sorted(Item.objects.values_list("reference", "status", "current_location")),
        "history": HistoryEvent.objects.count(),
        "members": sorted(Member.objects.values_list("username", "is_active")),
    }


def test_a_restore_brings_back_the_data_of_the_backup(admin):
    received_offer(admin, quantity=2)
    item = Item.objects.order_by("reference").first()
    RedistributionService().record(
        admin,
        item.reference,
        RedistributionDestination.GARDE_MEUBLE,
        {"deposit_date": dt.date(2026, 3, 2), "collector": BeneficiaryFactory()},
    )
    before = snapshot()
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    # Changes made after the backup
    complete_offer()
    other = Item.objects.order_by("reference").last()
    other.move_to(StorageLocationFactory(), admin)
    MemberFactory(username="newcomer")
    Member.objects.get(username="boss")  # the administrator still exists
    assert snapshot() != before

    safety = backups.restore(admin, backup, confirmed=True)

    assert snapshot() == before
    assert safety.kind == BackupKind.MANUAL
    assert set(Backup.objects.values_list("pk", flat=True)) == {backup.pk, safety.pk}


def test_the_references_go_on_after_a_restore(admin):
    received_offer(admin, quantity=2)  # REF-0001, REF-0002
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    assert Item.generate_reference() == "REF-0003"
    backups.restore(admin, backup, confirmed=True)
    assert Item.generate_reference() == "REF-0003"  # the counter is restored with the items


def test_the_history_is_still_append_only_after_a_restore(admin):
    received_offer(admin, quantity=1)
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backups.restore(admin, backup, confirmed=True)
    with pytest.raises(HistoryIsAppendOnly):
        HistoryEvent.objects.first().delete()


def test_a_restore_ends_every_session(admin):
    client = HttpsClient()
    client.force_login(admin)
    assert Session.objects.exists()
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backups.restore(admin, backup, confirmed=True)
    assert not Session.objects.exists()


def test_a_restore_must_be_confirmed(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    complete_offer()
    before = snapshot()
    with pytest.raises(ValueError, match="must be confirmed"):
        backups.restore(admin, backup)
    assert snapshot() == before
    assert Backup.objects.count() == 1  # no safety backup either


def test_only_an_administrator_restores(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    with pytest.raises(PermissionDenied):
        backups.restore(MemberFactory(), backup, confirmed=True)


def test_a_damaged_backup_is_never_restored(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.write_text("[]")
    complete_offer()
    before = snapshot()
    with pytest.raises(BackupCorrupted):
        backups.restore(admin, backup, confirmed=True)
    assert snapshot() == before
    assert Backup.objects.count() == 1


def test_a_restore_that_fails_while_loading_changes_nothing(admin, monkeypatch):
    received_offer(admin, quantity=1)
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    complete_offer()
    before = snapshot()
    real = backup_module.call_command

    def broken_load(name, *args, **kwargs):
        if name == "loaddata":
            raise RuntimeError("the file was made by another version")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(backup_module, "call_command", broken_load)
    with pytest.raises(BackupError, match="nothing was changed"):
        backups.restore(admin, backup, confirmed=True)
    assert snapshot() == before  # the tables emptied before the failure are back


# =================================== scheduled commands =======================================


def test_expire_orders_expires_the_orders_of_the_day(admin):
    with freeze_time("2026-03-02 09:00:00"):
        offer = complete_offer()
        OfferService().decide(admin, offer.pk, OfferDecision.ACCEPT)
    out = StringIO()
    with freeze_time("2026-03-09 09:00:00"):
        call_command("expire_orders", stdout=out)
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.EXPIRED
    assert out.getvalue() == f"1 order(s) expired.\n  {offer.reference}\n"
    again = StringIO()
    with freeze_time("2026-03-10 09:00:00"):
        call_command("expire_orders", stdout=again)
    assert again.getvalue() == "0 order(s) expired.\n"


def test_expire_orders_also_frees_a_reserved_item(admin):
    received_offer(admin, quantity=1)
    item = Item.objects.get()
    with freeze_time("2026-03-02 09:00:00"):
        RedistributionService().record(
            admin,
            item.reference,
            RedistributionDestination.GARDE_MEUBLE,
            {"deposit_date": dt.date(2026, 3, 2), "collector": BeneficiaryFactory()},
        )
    with freeze_time("2026-03-09 09:00:00"):
        call_command("expire_orders", stdout=StringIO())
    assert Item.objects.get(pk=item.pk).status == ItemStatus.IN_STOCK


def test_backup_database_writes_a_nightly_backup():
    out = StringIO()
    call_command("backup_database", stdout=out)
    backup = Backup.objects.get()
    assert backup.kind == BackupKind.AUTO
    assert backup.verify_integrity()
    assert "Backup written:" in out.getvalue()
    assert backup.checksum in out.getvalue()


def test_backup_database_fails_loudly_after_the_alert(monkeypatch, gateway):
    MemberFactory(email="a@example.tn")
    monkeypatch.setattr(backup_module, "call_command", failing_dump([]))
    with pytest.raises(CommandError, match="Backup failed"):
        call_command("backup_database", stdout=StringIO())
    assert [to for to, _, _ in gateway.sent] == ["a@example.tn"]


def test_the_cron_lines_are_in_the_readme():
    readme = README.read_text()
    getting_started = readme[readme.index("## Getting started") : readme.index("## Work plan")]
    assert re.search(r"^15 0 \* \* \* .*manage\.py expire_orders", getting_started, re.M)
    assert re.search(r"^30 2 \* \* \* .*manage\.py backup_database", getting_started, re.M)


# ==================================== the pages ===============================================


@pytest.fixture
def admin_client(admin):
    browser = HttpsClient()
    browser.force_login(admin)
    return browser


def messages_of(response):
    return [str(m) for m in response.context["messages"]]


def test_the_administration_page_lists_the_backups(admin_client, admin):
    assert (
        "Aucune sauvegarde pour l" in admin_client.get(reverse("administration")).content.decode()
    )
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    page = admin_client.get(reverse("administration")).content.decode()
    assert reverse("backup_create") in page
    assert reverse("backup_download", args=[backup.pk]) in page
    assert reverse("backup_restore", args=[backup.pk]) in page
    assert "Manuelle" in page


def test_making_a_backup_from_the_page(admin_client):
    with freeze_time("2026-03-02 09:00:00"):
        response = admin_client.post(reverse("backup_create"), follow=True)
    assert Backup.objects.get().kind == BackupKind.MANUAL
    assert messages_of(response) == [
        "Sauvegarde terminée le 02/03/2026 à 10:00. Téléchargez-la ci-dessous."
    ]


def test_a_failed_backup_from_the_page_says_so(admin_client, monkeypatch):
    monkeypatch.setattr(backup_module, "call_command", failing_dump([]))
    response = admin_client.post(reverse("backup_create"), follow=True)
    assert messages_of(response) == ["Backup failed, please try again"]  # text of sequence 6


def test_making_a_backup_needs_a_post(admin_client):
    assert admin_client.get(reverse("backup_create")).status_code == 405


def test_downloading_a_backup(admin_client, admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    response = admin_client.get(reverse("backup_download", args=[backup.pk]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"
    assert response["Content-Disposition"] == f'attachment; filename="{backup.file_path}"'
    assert "no-store" in response["Cache-Control"]
    assert b"".join(response.streaming_content) == backup.path.read_bytes()


def test_a_damaged_backup_is_not_downloaded(admin_client, admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.unlink()
    response = admin_client.get(reverse("backup_download", args=[backup.pk]), follow=True)
    assert response.redirect_chain[-1][0] == reverse("administration")
    assert "absent ou abîmé" in messages_of(response)[0]


def test_the_restore_page_warns_and_asks_for_a_confirmation(admin_client, admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    page = admin_client.get(reverse("backup_restore", args=[backup.pk])).content.decode()
    assert "toutes les données actuelles" in page
    assert 'type="checkbox" name="confirm"' in page
    assert 'name="csrfmiddlewaretoken"' in page


def test_restoring_without_ticking_the_box_changes_nothing(admin_client, admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    complete_offer()
    before = snapshot()
    response = admin_client.post(reverse("backup_restore", args=[backup.pk]), {})
    assert response.status_code == 200
    assert "Cochez la case pour confirmer la restauration." in response.content.decode()
    assert snapshot() == before
    assert Backup.objects.count() == 1


def test_restoring_from_the_page(admin_client, admin):
    with freeze_time("2026-03-02 09:00:00"):
        backup = backups.create(BackupKind.MANUAL, actor=admin)
    offer = complete_offer()
    with freeze_time("2026-03-05 09:00:00"):
        response = admin_client.post(
            reverse("backup_restore", args=[backup.pk]), {"confirm": "on"}, follow=True
        )
    assert not Offer.objects.filter(pk=offer.pk).exists()
    assert response.redirect_chain[-1][0] == reverse("login")
    assert messages_of(response) == [
        "Données restaurées depuis la sauvegarde du 02/03/2026 à 10:00. Les données d'avant sont "
        "dans la sauvegarde du 05/03/2026 à 10:00. Reconnectez-vous."
    ]
    assert admin_client.get(reverse("home")).status_code == 302  # logged out


def test_restoring_a_damaged_backup_from_the_page_shows_why(admin_client, admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.unlink()
    response = admin_client.post(reverse("backup_restore", args=[backup.pk]), {"confirm": "on"})
    assert "missing or damaged" in response.content.decode()


@pytest.mark.parametrize(
    ("method", "name"),
    [("post", "backup_create"), ("get", "backup_download"), ("get", "backup_restore")],
)
def test_a_member_cannot_touch_the_backups(admin, method, name):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    browser = HttpsClient()
    browser.force_login(MemberFactory())
    args = [] if name == "backup_create" else [backup.pk]
    assert getattr(browser, method)(reverse(name, args=args)).status_code == 403


def test_an_unknown_backup_is_a_404(admin_client):
    assert admin_client.get(reverse("backup_download", args=[999])).status_code == 404
    assert admin_client.get(reverse("backup_restore", args=[999])).status_code == 404


def test_the_model_itself_never_restores_a_damaged_file(admin):
    backup = backups.create(BackupKind.MANUAL, actor=admin)
    backup.path.write_text("[]")
    with pytest.raises(BackupCorrupted):
        backup.restore()
    assert str(backup) == f"Backup {backup.pk} (MANUAL)"
