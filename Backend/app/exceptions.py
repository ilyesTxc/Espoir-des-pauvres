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
