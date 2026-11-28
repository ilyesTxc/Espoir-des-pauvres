from __future__ import annotations

from typing import Any


class BackupService:
    """Business service: database backup and restore."""

    # TODO(question): parameters and return types are not specified in the reference;
    # (*args, **kwargs) -> Any used.

    def create(self, *args: Any, **kwargs: Any) -> Any:
        """Create."""
        raise NotImplementedError

    def verify_integrity(self, *args: Any, **kwargs: Any) -> Any:
        """Verify integrity."""
        raise NotImplementedError

    def restore(self, *args: Any, **kwargs: Any) -> Any:
        """Restore."""
        raise NotImplementedError
