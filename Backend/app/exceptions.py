"""Business exceptions raised by models and services."""


class InvalidCredentials(Exception):
    """Wrong username or password, or the account is deactivated.

    The message is deliberately the same in every case so that it does not reveal
    which usernames exist.
    """


class TooManyAttempts(InvalidCredentials):
    """Too many failed logins from this IP address: the address is blocked for a while.

    The block depends on the address only, never on an account, so its message can say
    clearly what is happening without revealing anything about the accounts.
    """


class ConfirmationError(Exception):
    """Base class of the errors raised when a party answers (or is sent) a confirmation link."""


class InvalidToken(ConfirmationError):
    """The token is wrong or unknown. Same error in both cases, so a guess reveals nothing."""


class AlreadyAnswered(ConfirmationError):
    """The party already confirmed or refused. The first answer is final."""


class LinkExpired(ConfirmationError):
    """The link is older than 7 days."""


class InvalidReason(ConfirmationError):
    """The refusal reason is missing, blank, not text, or too long (more than 1000 characters)."""


class DeliveryFailed(ConfirmationError):
    """The email could not be sent (the provider refused it or could not be reached)."""


class OrderError(Exception):
    """Base class of the errors raised by orders (offers and redistributions)."""


class StaleRecord(OrderError):
    """The record was corrected by someone else since it was read (optimistic locking)."""

    def __init__(self, message="This record was changed by someone else. Reload it."):
        super().__init__(message)


class InvalidOrderState(OrderError):
    """The action is not allowed in the current state of the order."""


class IncompleteOffer(OrderError):
    """The offer lacks required information. `missing` lists the fields to fill in."""

    def __init__(self, missing):
        self.missing = list(missing)
        super().__init__("Missing: " + ", ".join(self.missing))


class LinkCancelled(ConfirmationError):
    """The link was cancelled because the order was refused by another party."""


class StockError(Exception):
    """Base class of the errors raised by items and the stock."""


class InvalidItemState(StockError):
    """The action is not allowed in the current state of the item."""


class LocationRequired(StockError):
    """The place cannot be guessed: say which one."""


class HistoryIsAppendOnly(ValueError):
    """A history entry can only be added: never changed or deleted."""


class InvalidSearchCriteria(ValueError):
    """The search criteria are wrong: unknown criterion or category, unknown operator, a
    property condition that is not (name, operator, value), or a comparison without a number."""


class BackupError(Exception):
    """Base class of the errors raised by the backups."""


class BackupFailed(BackupError):
    """The backup file could not be written or checked (no backup was recorded)."""


class BackupCorrupted(BackupError):
    """The backup file is missing or damaged (its checksum or content is wrong)."""


class ReferenceInUse(Exception):
    """A reference data element (category, place, carrier...) still used cannot be deleted.
    `usage` lists what uses it, e.g. ["3 items", "1 offer line"]."""

    def __init__(self, name: str, usage: list[str]):
        self.usage = usage
        super().__init__(f'"{name}" cannot be deleted: it is used by {", ".join(usage)}.')
