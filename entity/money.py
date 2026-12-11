"""Immutable Money value object for FleetFlow financial calculations."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class Money:
    """Immutable value object representing a monetary amount and ISO currency code."""

    amount: Decimal
    currency: str = "USD"

    def __post_init__(self) -> None:
        normalized_amount = Decimal(str(self.amount)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if normalized_amount < Decimal("0.00"):
            raise ValueError(f"Money amount cannot be negative: {normalized_amount}")
        normalized_currency = self.currency.strip().upper()
        if not normalized_currency or len(normalized_currency) != 3:
            raise ValueError(f"Invalid currency code: '{self.currency}'")
        object.__setattr__(self, "amount", normalized_amount)
        object.__setattr__(self, "currency", normalized_currency)

    def add(self, other: "Money") -> "Money":
        """Return a new Money instance representing the sum of two same-currency amounts."""
        if self.currency != other.currency:
            raise ValueError(
                f"Cannot add differing currencies: {self.currency} and {other.currency}"
            )
        return Money(self.amount + other.amount, self.currency)

    def multiply(self, factor: Decimal | int | float) -> "Money":
        """Return a new Money instance scaled by a non-negative factor."""
        dec_factor = Decimal(str(factor))
        if dec_factor < Decimal("0"):
            raise ValueError(f"Multiplication factor cannot be negative: {factor}")
        return Money(self.amount * dec_factor, self.currency)

    @classmethod
    def zero(cls, currency: str = "USD") -> "Money":
        """Create a zero-valued Money instance."""
        return cls(Decimal("0.00"), currency)

    def __str__(self) -> str:
        return f"{self.currency} {self.amount:.2f}"
