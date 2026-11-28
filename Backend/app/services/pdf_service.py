from __future__ import annotations

from typing import Any


class PdfService:
    """Business service: PDF documents."""

    # TODO(question): parameters and return types are not specified in the reference;
    # (*args, **kwargs) -> Any used.

    def tracking_sheet(self, *args: Any, **kwargs: Any) -> Any:
        """Tracking sheet."""
        raise NotImplementedError

    def referencing_sheet(self, *args: Any, **kwargs: Any) -> Any:
        """Referencing sheet."""
        raise NotImplementedError

    def shuttle_sheet(self, *args: Any, **kwargs: Any) -> Any:
        """Shuttle sheet."""
        raise NotImplementedError

    def item_sheet(self, *args: Any, **kwargs: Any) -> Any:
        """Item sheet."""
        raise NotImplementedError

    def stock_sheet(self, *args: Any, **kwargs: Any) -> Any:
        """Stock sheet."""
        raise NotImplementedError

    def statistics_report(self, *args: Any, **kwargs: Any) -> Any:
        """Statistics report."""
        raise NotImplementedError

    def annual_report(self, *args: Any, **kwargs: Any) -> Any:
        """Annual report."""
        raise NotImplementedError
