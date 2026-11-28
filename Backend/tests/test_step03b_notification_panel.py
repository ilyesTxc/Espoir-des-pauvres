"""Step 3 (panel): the member's notification panel and its service."""

import pytest
from django.core.exceptions import ImproperlyConfigured
from freezegun import freeze_time

from app import clock
from app.enums import NotificationKind
from app.exceptions import DeliveryFailed
from app.models import Notification
from app.services import NotificationService
from tests.factories import ConfirmationFactory, MemberFactory, NotificationFactory, OrderFactory

pytestmark = pytest.mark.django_db

START = "2026-03-01 09:00:00"
service = NotificationService()


def reload(n):
    return Notification.objects.get(pk=n.pk)


def confirmation_for(member, **fields):
    return ConfirmationFactory(order=OrderFactory(created_by=member), **fields)


# --- Notification -------------------------------------------------------------------------


def test_a_notification_is_saved_unread():
    n = NotificationFactory()
    saved = reload(n)
    assert saved.is_read is False
    assert saved.read_at is None
    assert str(saved)


def test_mark_read_records_the_time_once():
    n = NotificationFactory()
    with freeze_time(START):
        n.mark_read()
        first = clock.now()
    with freeze_time("2026-03-02 09:00:00"):
        n.mark_read()
    saved = reload(n)
    assert saved.is_read
    assert saved.read_at == first


def test_notifications_are_listed_newest_first():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        old = NotificationFactory(recipient=member)
    with freeze_time("2026-03-03 09:00:00"):
        new = NotificationFactory(recipient=member)
    assert list(service.for_member(member)) == [new, old]


def test_notifications_are_deleted_with_their_member_and_their_confirmation():
    member = MemberFactory()
    conf = confirmation_for(member, contact="")
    conf.send()
    assert Notification.objects.count() == 1
    conf.delete()
    assert Notification.objects.count() == 0
    NotificationFactory(recipient=MemberFactory())  # a member without orders can be deleted
    Notification.objects.get().recipient.delete()
    assert Notification.objects.count() == 0


# --- A link without email goes to the panel -----------------------------------------------


def test_a_party_without_an_email_gets_its_link_in_the_members_panel(gateway):
    member = MemberFactory()
    conf = confirmation_for(member, contact="", party_name="Ali")
    conf.send()
    assert gateway.sent == []
    (entry,) = service.for_member(member)
    assert entry.kind == NotificationKind.LINK_TO_DELIVER
    assert entry.recipient == member
    assert entry.confirmation == conf
    assert entry.link == conf.link
    assert "Ali" in entry.message
    assert conf.link in entry.message
    assert "7 days" in entry.message


def test_the_link_is_in_the_panel_in_french_too(settings):
    settings.NOTIFICATION_LANGUAGE = "fr"
    member = MemberFactory()
    confirmation_for(member, contact="", party_name="Ali").send()
    (entry,) = service.for_member(member)
    assert "7 jours" in entry.message


def test_sending_again_does_not_pile_up_duplicates():
    member = MemberFactory()
    conf = confirmation_for(member, contact="")
    conf.send()
    conf.send()
    assert service.for_member(member).count() == 1


def test_a_party_with_an_email_gets_the_email_and_nothing_in_the_panel(gateway):
    member = MemberFactory()
    confirmation_for(member, contact="ali@example.tn").send()
    assert len(gateway.sent) == 1
    assert service.for_member(member).count() == 0


def test_a_failing_email_provider_still_raises_and_does_not_fill_the_panel(gateway):
    gateway.fail = True
    member = MemberFactory()
    with pytest.raises(DeliveryFailed):
        confirmation_for(member, contact="ali@example.tn").send()
    assert service.for_member(member).count() == 0


def test_the_panel_entry_goes_to_the_member_who_created_the_order():
    mine, other = MemberFactory(), MemberFactory()
    confirmation_for(mine, contact="").send()
    assert service.for_member(mine).count() == 1
    assert service.for_member(other).count() == 0


def test_a_bad_language_setting_is_still_reported_without_a_panel_entry(settings):
    settings.NOTIFICATION_LANGUAGE = "de"
    member = MemberFactory()
    with pytest.raises(ImproperlyConfigured):
        confirmation_for(member, contact="").send()
    assert service.for_member(member).count() == 0


# --- A refusal goes to the panel -----------------------------------------------------------


def test_a_refusal_with_its_reason_goes_to_the_members_panel(gateway):
    member = MemberFactory(email="boss@example.tn")
    conf = confirmation_for(member, party_name="Ali")
    conf.refuse(conf.token, "I will be away that week")
    (entry,) = service.for_member(member)
    assert entry.kind == NotificationKind.REFUSAL
    assert entry.confirmation == conf
    assert "Ali" in entry.title
    assert "I will be away that week" in entry.message
    assert entry.link == ""
    assert len(gateway.sent) == 1  # and the email still goes out


def test_a_refusal_reaches_a_member_without_email_through_the_panel(gateway):
    member = MemberFactory(email="")
    conf = confirmation_for(member)
    conf.refuse(conf.token, "no")
    assert gateway.sent == []
    assert service.for_member(member).count() == 1


def test_the_panel_keeps_the_refusal_even_if_the_email_fails(gateway):
    gateway.fail = True
    member = MemberFactory()
    conf = confirmation_for(member)
    conf.refuse(conf.token, "no")
    assert service.for_member(member).count() == 1


def test_a_confirmation_adds_nothing_to_the_panel():
    member = MemberFactory()
    conf = confirmation_for(member)
    conf.confirm(conf.token)
    assert service.for_member(member).count() == 0


def test_a_rejected_refusal_adds_nothing_to_the_panel():
    member = MemberFactory()
    conf = confirmation_for(member)
    with pytest.raises(Exception):  # noqa: B017  (wrong token, then blank reason)
        conf.refuse("wrong", "reason")
    with pytest.raises(Exception):  # noqa: B017
        conf.refuse(conf.token, "  ")
    assert service.for_member(member).count() == 0


# --- NotificationService ------------------------------------------------------------------


def test_a_member_sees_only_their_own_notifications():
    mine, other = MemberFactory(), MemberFactory()
    n = NotificationFactory(recipient=mine)
    NotificationFactory(recipient=other)
    assert list(service.for_member(mine)) == [n]


def test_unread_only_and_the_unread_count():
    member = MemberFactory()
    read, unread = NotificationFactory(recipient=member), NotificationFactory(recipient=member)
    read.mark_read()
    assert list(service.for_member(member, unread_only=True)) == [unread]
    assert service.unread_count(member) == 1
    assert service.unread_count(MemberFactory()) == 0


def test_mark_read_changes_one_notification():
    member = MemberFactory()
    a, b = NotificationFactory(recipient=member), NotificationFactory(recipient=member)
    service.mark_read(member, a.pk)
    assert reload(a).is_read
    assert not reload(b).is_read


def test_a_member_cannot_mark_someone_elses_notification_read():
    mine, other = MemberFactory(), MemberFactory()
    theirs = NotificationFactory(recipient=other)
    with pytest.raises(Notification.DoesNotExist):
        service.mark_read(mine, theirs.pk)
    assert not reload(theirs).is_read


def test_marking_an_unknown_notification_read_fails():
    with pytest.raises(Notification.DoesNotExist):
        service.mark_read(MemberFactory(), 999999)


def test_mark_all_read_only_touches_the_members_unread_notifications():
    mine, other = MemberFactory(), MemberFactory()
    a, b = NotificationFactory(recipient=mine), NotificationFactory(recipient=mine)
    theirs = NotificationFactory(recipient=other)
    with freeze_time(START):
        b.mark_read()
        first = clock.now()
    with freeze_time("2026-03-05 09:00:00"):
        changed = service.mark_all_read(mine)
    assert changed == 1
    assert reload(a).is_read
    assert reload(b).read_at == first
    assert not reload(theirs).is_read


# --- Links still to pass on ----------------------------------------------------------------


def test_pending_links_lists_the_links_not_yet_answered():
    member = MemberFactory()
    conf = confirmation_for(member, contact="")
    conf.send()
    (entry,) = service.pending_links(member)
    assert entry.confirmation == conf


def test_a_link_leaves_pending_links_once_answered():
    member = MemberFactory()
    confirmed, refused = confirmation_for(member, contact=""), confirmation_for(member, contact="")
    confirmed.send()
    refused.send()
    confirmed.confirm(confirmed.token)
    refused.refuse(refused.token, "no")
    assert service.pending_links(member).count() == 0


def test_a_link_leaves_pending_links_after_seven_days():
    with freeze_time(START):
        member = MemberFactory()
        confirmation_for(member, contact="").send()
        assert service.pending_links(member).count() == 1
    with freeze_time("2026-03-08 09:00:00"):
        assert service.pending_links(member).count() == 0


def test_pending_links_excludes_refusals_and_other_members_links():
    mine, other = MemberFactory(), MemberFactory()
    refused = confirmation_for(mine)
    refused.refuse(refused.token, "no")
    confirmation_for(other, contact="").send()
    assert service.pending_links(mine).count() == 0
