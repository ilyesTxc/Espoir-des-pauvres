from __future__ import annotations

from typing import Any


class StatisticsService:
    """Business service: yearly statistics."""

    # TODO(question): parameters and return types are not specified in the reference;
    # (*args, **kwargs) -> Any used.

    def offers_received(self, *args: Any, **kwargs: Any) -> Any:
        """Offers received."""
        raise NotImplementedError

    def donors_count(self, *args: Any, **kwargs: Any) -> Any:
        """Donors count."""
        raise NotImplementedError

    def beneficiaries_count(self, *args: Any, **kwargs: Any) -> Any:
        """Beneficiaries count."""
        raise NotImplementedError

    def acceptance_ratio_by_category(self, *args: Any, **kwargs: Any) -> Any:
        """Acceptance ratio by category."""
        raise NotImplementedError

    def outflows_by_destination(self, *args: Any, **kwargs: Any) -> Any:
        """Outflows by destination."""
        raise NotImplementedError

    def main_categories_in_stock(self, *args: Any, **kwargs: Any) -> Any:
        """Main categories in stock."""
        raise NotImplementedError

    def stock_evolution(self, *args: Any, **kwargs: Any) -> Any:
        """Stock evolution."""
        raise NotImplementedError
