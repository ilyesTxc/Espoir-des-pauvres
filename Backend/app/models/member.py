from __future__ import annotations

import datetime as dt
from dataclasses import dataclass



@dataclass(kw_only=True)
class Member:
    """Association member."""

    id: int
    username: str
    password_hash: str
    full_name: str
    phone: str
    is_active: bool
    last_login: dt.datetime = None

    def log_in(self, password: str) -> bool:
        """Check the password and open a session."""
        raise NotImplementedError

    def log_out(self) -> None:
        """Close the session."""
        raise NotImplementedError

    def change_password(self, old: str, new: str) -> None:
        """Replace the password after checking the old one."""
        raise NotImplementedError

    def deactivate(self) -> None:
        """Deactivate the account."""
        raise NotImplementedError
