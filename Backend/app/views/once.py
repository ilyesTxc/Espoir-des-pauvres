"""Process a web form only once (Step 17): a double click or a "resend" of the same form is
recognised by its hidden `submission` key (one per page shown, see app/context_processors.py)."""

from contextlib import contextmanager

from django.db import IntegrityError, transaction

from app.models import FormSubmission

SUBMISSION_FIELD = "submission"
SUBMISSION_HEADER = "X-Submission-Key"


class AlreadySent(Exception):
    """This form was already processed."""


@contextmanager
def once(request):
    """Run the block in one transaction, once per form key. The key is kept only if the block
    succeeds (a form refused by a service can be corrected and sent again). Two requests with the
    same key at the same moment: the database's unique key lets one through. Raises AlreadySent.
    A form sent without a key is processed as before."""
    # The pages send the key as a form field; the JSON API sends it as a header.
    key = (request.POST.get(SUBMISSION_FIELD) or request.headers.get(SUBMISSION_HEADER, ""))[:64]
    with transaction.atomic():
        if key:
            try:
                with transaction.atomic():
                    FormSubmission.objects.create(key=key)
            except IntegrityError:
                raise AlreadySent from None
        yield
