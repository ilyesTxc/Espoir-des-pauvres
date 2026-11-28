"""Step 3: Confirmation with its 7-day link (emails only), alone and with the order and gateway."""

import datetime as dt

import pytest
from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from freezegun import freeze_time

from app import clock
from app.enums import ConfirmationStatus
from app.exceptions import (
    AlreadyAnswered,
    ConfirmationError,
    DeliveryFailed,
    InvalidReason,
    InvalidToken,
    LinkCancelled,
    LinkExpired,
)
from app.models import Confirmation
from tests.factories import ConfirmationFactory, MemberFactory, OrderFactory

pytestmark = pytest.mark.django_db

START = "2026-03-01 09:00:00"


def reload(conf):
    return Confirmation.objects.get(pk=conf.pk)


# --- A new confirmation -------------------------------------------------------------------


def test_a_new_confirmation_is_pending_and_unanswered():
    conf = ConfirmationFactory()
    assert conf.status == ConfirmationStatus.PENDING
    assert conf.sent_at is None
    assert conf.answered_at is None
    assert conf.refusal_reason == ""


def test_each_confirmation_gets_its_own_long_random_token():
    tokens = {ConfirmationFactory().token for _ in range(20)}
    assert len(tokens) == 20
    assert all(len(t) >= 40 for t in tokens)


def test_the_link_expires_seven_days_after_creation():
    with freeze_time(START):
        conf = ConfirmationFactory()
        assert conf.expires_at == clock.now() + dt.timedelta(days=7)


def test_the_personal_link_contains_the_token():
    conf = ConfirmationFactory()
    assert conf.link.endswith(conf.token)
    assert conf.link.startswith("http")


# --- confirm ------------------------------------------------------------------------------


def test_a_valid_token_confirms():
    with freeze_time(START):
        conf = ConfirmationFactory()
        conf.confirm(conf.token)
        answered = clock.now()
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.CONFIRMED
    assert saved.answered_at == answered


def test_a_wrong_token_is_rejected_and_nothing_changes():
    conf = ConfirmationFactory()
    with pytest.raises(InvalidToken):
        conf.confirm("not-the-token")
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.PENDING
    assert saved.answered_at is None


@pytest.mark.parametrize("bad", ["", " ", None, 12345])
def test_empty_or_odd_tokens_are_rejected(bad):
    conf = ConfirmationFactory()
    with pytest.raises(InvalidToken):
        conf.confirm(bad)


def test_the_token_of_another_confirmation_is_rejected():
    mine, other = ConfirmationFactory(), ConfirmationFactory()
    with pytest.raises(InvalidToken):
        mine.confirm(other.token)
    assert reload(mine).status == ConfirmationStatus.PENDING


def test_a_token_works_once_the_second_use_is_refused():
    with freeze_time(START):
        conf = ConfirmationFactory()
        conf.confirm(conf.token)
        first_answer = reload(conf).answered_at
    with freeze_time("2026-03-02 09:00:00"), pytest.raises(AlreadyAnswered):
        conf.confirm(conf.token)
    assert reload(conf).answered_at == first_answer


def test_the_answer_is_final_a_confirmed_party_cannot_refuse():
    conf = ConfirmationFactory()
    conf.confirm(conf.token)
    with pytest.raises(AlreadyAnswered):
        conf.refuse(conf.token, "changed my mind")
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.CONFIRMED
    assert saved.refusal_reason == ""


def test_the_answer_is_final_a_refusing_party_cannot_confirm():
    conf = ConfirmationFactory()
    conf.refuse(conf.token, "too far")
    with pytest.raises(AlreadyAnswered):
        conf.confirm(conf.token)
    assert reload(conf).status == ConfirmationStatus.REFUSED


def test_a_wrong_token_on_an_answered_confirmation_still_says_invalid_token():
    conf = ConfirmationFactory()
    conf.confirm(conf.token)
    with pytest.raises(InvalidToken):  # not AlreadyAnswered: nothing leaks without the token
        conf.confirm("guess")


def test_a_confirmation_sends_nothing_to_the_member(gateway):
    conf = ConfirmationFactory()
    conf.confirm(conf.token)
    assert gateway.sent == []


# --- refuse -------------------------------------------------------------------------------


def test_a_refusal_stores_the_reason():
    with freeze_time(START):
        conf = ConfirmationFactory()
        conf.refuse(conf.token, "I am travelling that week")
        answered = clock.now()
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.REFUSED
    assert saved.refusal_reason == "I am travelling that week"
    assert saved.answered_at == answered


def test_the_reason_is_stored_without_surrounding_spaces():
    conf = ConfirmationFactory()
    conf.refuse(conf.token, "   too far   ")
    assert reload(conf).refusal_reason == "too far"


def test_refusing_with_a_wrong_token_is_rejected_and_stores_nothing():
    conf = ConfirmationFactory()
    with pytest.raises(InvalidToken):
        conf.refuse("wrong", "reason")
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.PENDING
    assert saved.refusal_reason == ""


def test_a_second_refusal_does_not_overwrite_the_first_reason():
    conf = ConfirmationFactory()
    conf.refuse(conf.token, "first reason")
    with pytest.raises(AlreadyAnswered):
        conf.refuse(conf.token, "second reason")
    assert reload(conf).refusal_reason == "first reason"


@pytest.mark.parametrize("bad", ["", "   ", "\n\t", None, 42, ["reason"]])
def test_a_refusal_needs_a_text_reason(bad, gateway):
    conf = ConfirmationFactory()
    with pytest.raises(InvalidReason):
        conf.refuse(conf.token, bad)
    assert reload(conf).status == ConfirmationStatus.PENDING
    assert gateway.sent == []


def test_a_reason_of_one_thousand_characters_is_accepted_more_is_not():
    ok, too_long = ConfirmationFactory(), ConfirmationFactory()
    ok.refuse(ok.token, "x" * 1000)
    with pytest.raises(InvalidReason):
        too_long.refuse(too_long.token, "x" * 1001)
    assert reload(too_long).status == ConfirmationStatus.PENDING


def test_a_blank_reason_on_an_answered_confirmation_says_already_answered():
    conf = ConfirmationFactory()
    conf.confirm(conf.token)
    with pytest.raises(AlreadyAnswered):
        conf.refuse(conf.token, "")


# --- the 7 days ---------------------------------------------------------------------------


def test_is_expired_is_false_before_seven_days_and_true_from_then_on():
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-08 08:59:59"):
        assert conf.is_expired() is False
    with freeze_time("2026-03-08 09:00:00"):
        assert conf.is_expired() is True
    with freeze_time("2026-04-01 09:00:00"):
        assert conf.is_expired() is True


def test_confirming_on_the_last_valid_day_works():
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-08 08:59:00"):
        conf.confirm(conf.token)
    assert reload(conf).status == ConfirmationStatus.CONFIRMED


def test_confirming_after_seven_days_is_refused_and_the_status_becomes_expired():
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-08 09:00:01"), pytest.raises(LinkExpired):
        conf.confirm(conf.token)
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.EXPIRED
    assert saved.answered_at is None


def test_refusing_after_seven_days_is_refused_and_stores_no_reason(gateway):
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-09 09:00:00"), pytest.raises(LinkExpired):
        conf.refuse(conf.token, "late reason")
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.EXPIRED
    assert saved.refusal_reason == ""
    assert gateway.sent == []


def test_an_expired_confirmation_stays_expired_for_every_later_attempt():
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-09 09:00:00"):
        for _ in range(2):
            with pytest.raises(LinkExpired):
                conf.confirm(conf.token)
    assert reload(conf).status == ConfirmationStatus.EXPIRED


def test_a_wrong_token_after_expiry_still_says_invalid_token_and_changes_nothing():
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-09 09:00:00"), pytest.raises(InvalidToken):
        conf.confirm("guess")
    assert reload(conf).status == ConfirmationStatus.PENDING


def test_all_answer_errors_share_one_base_class():
    for error in (
        InvalidToken,
        AlreadyAnswered,
        LinkExpired,
        InvalidReason,
        DeliveryFailed,
        LinkCancelled,
    ):
        assert issubclass(error, ConfirmationError)


# --- send: the personal link by email (gateway replaced by a fake) ------------------------


def test_send_emails_the_personal_link(gateway):
    conf = ConfirmationFactory(contact="ali@example.tn", party_name="Ali")
    with freeze_time(START):
        conf.send()
        sent_at = clock.now()
    assert len(gateway.sent) == 1
    to, subject, body = gateway.sent[0]
    assert to == "ali@example.tn"
    assert subject
    assert conf.link in body
    assert "Ali" in body
    assert "7 days" in body
    assert reload(conf).sent_at == sent_at


def test_send_without_an_email_address_sends_no_email_and_does_not_fail(gateway):
    conf = ConfirmationFactory(contact="")
    conf.send()
    assert gateway.sent == []
    assert reload(conf).sent_at is None  # the party has not received it yet


def test_a_failing_email_provider_raises_delivery_failed_and_sent_at_stays_empty(gateway):
    gateway.fail = True
    conf = ConfirmationFactory()
    with pytest.raises(DeliveryFailed):
        conf.send()
    assert reload(conf).sent_at is None


def test_the_link_can_be_sent_again_while_the_confirmation_is_pending(gateway):
    conf = ConfirmationFactory()
    with freeze_time(START):
        conf.send()
    with freeze_time("2026-03-02 09:00:00"):
        conf.send()
        second = clock.now()
    assert len(gateway.sent) == 2
    assert reload(conf).sent_at == second


def test_no_link_is_sent_for_an_answered_confirmation(gateway):
    conf = ConfirmationFactory()
    conf.confirm(conf.token)
    with pytest.raises(AlreadyAnswered):
        conf.send()
    assert gateway.sent == []


def test_no_link_is_sent_after_expiry(gateway):
    with freeze_time(START):
        conf = ConfirmationFactory()
    with freeze_time("2026-03-09 09:00:00"), pytest.raises(LinkExpired):
        conf.send()
    assert gateway.sent == []


# --- The refusal is emailed to the association member -------------------------------------


def make_order_with_member(**member_fields):
    member = MemberFactory(**member_fields)
    return OrderFactory(created_by=member), member


def test_a_refusal_is_emailed_to_the_member_with_the_reason(gateway):
    order, _ = make_order_with_member(email="boss@example.tn")
    conf = ConfirmationFactory(order=order, party_name="Ali")
    conf.refuse(conf.token, "I will be away that week")
    assert len(gateway.sent) == 1
    to, subject, body = gateway.sent[0]
    assert to == "boss@example.tn"
    assert "Ali" in subject
    assert "Ali" in body
    assert "I will be away that week" in body


def test_if_the_member_cannot_be_emailed_the_refusal_still_stands(gateway):
    gateway.fail = True
    conf = ConfirmationFactory()
    conf.refuse(conf.token, "no")
    saved = reload(conf)
    assert saved.status == ConfirmationStatus.REFUSED
    assert saved.refusal_reason == "no"


def test_a_member_without_an_email_does_not_break_the_refusal(gateway):
    order, _ = make_order_with_member(email="")
    conf = ConfirmationFactory(order=order)
    conf.refuse(conf.token, "no")
    assert reload(conf).status == ConfirmationStatus.REFUSED
    assert gateway.sent == []


def test_nothing_is_sent_when_the_refusal_is_rejected(gateway):
    conf = ConfirmationFactory()
    with pytest.raises(InvalidToken):
        conf.refuse("wrong", "reason")
    conf.confirm(conf.token)
    with pytest.raises(AlreadyAnswered):
        conf.refuse(conf.token, "reason")
    assert gateway.sent == []


# --- French and English -------------------------------------------------------------------


def test_the_link_email_is_in_french_when_configured(gateway, settings):
    settings.NOTIFICATION_LANGUAGE = "fr"
    conf = ConfirmationFactory(party_name="Ali")
    conf.send()
    _, subject, body = gateway.sent[0]
    assert "Bonjour Ali" in body
    assert "7 jours" in body
    assert conf.link in body
    assert "confirmer" in subject.lower()


def test_the_link_email_is_in_english_when_configured(gateway, settings):
    settings.NOTIFICATION_LANGUAGE = "en"
    conf = ConfirmationFactory(party_name="Ali")
    conf.send()
    _, subject, body = gateway.sent[0]
    assert "Hello Ali" in body
    assert "7 days" in body
    assert "confirm" in subject.lower()


@pytest.mark.parametrize(("language", "word"), [("fr", "refusé"), ("en", "refused")])
def test_the_refusal_email_follows_the_language(language, word, gateway, settings):
    settings.NOTIFICATION_LANGUAGE = language
    conf = ConfirmationFactory(party_name="Ali")
    conf.refuse(conf.token, "no time")
    _, _, body = gateway.sent[0]
    assert word in body
    assert "no time" in body


def test_an_unknown_language_is_a_configuration_error(settings):
    settings.NOTIFICATION_LANGUAGE = "de"
    with pytest.raises(ImproperlyConfigured):
        ConfirmationFactory().send()


# --- The real gateway (Django's email backend) --------------------------------------------


def test_the_default_gateway_sends_through_djangos_email_backend(settings):
    settings.NOTIFICATION_GATEWAY = "app.gateways.DjangoEmailGateway"
    conf = ConfirmationFactory(contact="ali@example.tn")
    conf.send()
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ali@example.tn"]
    assert conf.link in mail.outbox[0].body


def test_the_refusal_goes_through_the_real_gateway_too(settings):
    settings.NOTIFICATION_GATEWAY = "app.gateways.DjangoEmailGateway"
    order, _ = make_order_with_member(email="boss@example.tn")
    conf = ConfirmationFactory(order=order)
    conf.refuse(conf.token, "not available")
    assert mail.outbox[0].to == ["boss@example.tn"]
    assert "not available" in mail.outbox[0].body


def test_the_real_gateway_is_the_default_gateway():
    from config import settings as project_settings  # the file's value, not the test override

    assert project_settings.NOTIFICATION_GATEWAY == "app.gateways.DjangoEmailGateway"


# --- With the order -----------------------------------------------------------------------


def test_the_confirmations_of_an_order_answer_independently():
    order = OrderFactory()
    donor = ConfirmationFactory(order=order)
    carrier = ConfirmationFactory(order=order, party_type="CARRIER")
    donor.confirm(donor.token)
    assert order.confirmations.count() == 2
    assert reload(carrier).status == ConfirmationStatus.PENDING


def test_confirmations_are_deleted_with_their_order():
    conf = ConfirmationFactory()
    conf.order.delete()
    assert not Confirmation.objects.filter(pk=conf.pk).exists()


# --- A stale copy cannot answer -------------------------------------------------------------


def test_a_stale_copy_cannot_answer_after_the_link_was_cancelled():
    conf = ConfirmationFactory()
    stale = reload(conf)
    Confirmation.objects.filter(pk=conf.pk).update(status=ConfirmationStatus.EXPIRED)
    with pytest.raises(LinkExpired):
        stale.confirm(stale.token)
    assert reload(conf).status == ConfirmationStatus.EXPIRED


def test_a_stale_copy_cannot_answer_twice():
    conf = ConfirmationFactory()
    stale = reload(conf)
    conf.confirm(conf.token)
    with pytest.raises(AlreadyAnswered):
        stale.refuse(stale.token, "too late")
    assert reload(conf).status == ConfirmationStatus.CONFIRMED


# --- A cancelled link ---------------------------------------------------------------------


def cancelled():
    conf = ConfirmationFactory()
    Confirmation.objects.filter(pk=conf.pk).update(status=ConfirmationStatus.CANCELLED)
    return conf


def test_a_cancelled_link_cannot_confirm_or_refuse(gateway):
    conf = cancelled()
    with pytest.raises(LinkCancelled):
        conf.confirm(conf.token)
    with pytest.raises(LinkCancelled):
        conf.refuse(conf.token, "reason")
    assert reload(conf).status == ConfirmationStatus.CANCELLED
    assert reload(conf).refusal_reason == ""
    assert gateway.sent == []


def test_no_link_is_sent_for_a_cancelled_confirmation(gateway):
    conf = cancelled()
    with pytest.raises(LinkCancelled):
        conf.send()
    assert gateway.sent == []


def test_a_wrong_token_on_a_cancelled_link_still_says_invalid_token():
    conf = cancelled()
    with pytest.raises(InvalidToken):
        conf.confirm("guess")


def test_a_cancelled_link_is_not_the_same_as_an_expired_one():
    conf = cancelled()
    with pytest.raises(LinkCancelled):
        conf.confirm(conf.token)
    assert not issubclass(LinkCancelled, LinkExpired)
