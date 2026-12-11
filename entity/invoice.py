"""Invoice domain entity for FleetFlow."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from entity.money import Money
from entity.rental import Rental


class Invoice:
    """Represents a billing invoice associated with a rental."""

    def __init__(
        self,
        invoice_id: int = 0,
        rental: Optional[Rental] = None,
        total_amount: Decimal | float = Decimal("0.00"),
        late_fee: Decimal | float = Decimal("0.00"),
        issued_date: Optional[datetime] = None,
    ) -> None:
        self._invoice_id: int = 0
        self._rental: Optional[Rental] = None
        self._total_amount: Decimal = Decimal("0.00")
        self._late_fee: Decimal = Decimal("0.00")
        self._issued_date: Optional[datetime] = None

        self.invoice_id = invoice_id
        self.rental = rental
        self.total_amount = total_amount
        self.late_fee = late_fee
        self.issued_date = issued_date

    @property
    def invoice_id(self) -> int:
        return self._invoice_id

    @invoice_id.setter
    def invoice_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("InvoiceID cannot be negative.")
        self._invoice_id = int(value)

    @property
    def rental(self) -> Optional[Rental]:
        return self._rental

    @rental.setter
    def rental(self, value: Optional[Rental]) -> None:
        self._rental = value

    @property
    def total_amount(self) -> Decimal:
        return self._total_amount

    @total_amount.setter
    def total_amount(self, value: Decimal | float | int) -> None:
        dec_total = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if dec_total < Decimal("0.00"):
            raise ValueError("Invoice total amount cannot be negative.")
        self._total_amount = dec_total

    @property
    def late_fee(self) -> Decimal:
        return self._late_fee

    @late_fee.setter
    def late_fee(self, value: Decimal | float | int) -> None:
        dec_fee = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if dec_fee < Decimal("0.00"):
            raise ValueError("Invoice late fee cannot be negative.")
        self._late_fee = dec_fee

    @property
    def issued_date(self) -> Optional[datetime]:
        return self._issued_date

    @issued_date.setter
    def issued_date(self, value: Optional[datetime]) -> None:
        self._issued_date = value

    @property
    def total_money(self) -> Money:
        """Return total amount wrapped as an immutable Money value object."""
        return Money(self._total_amount, "USD")

    @property
    def late_fee_money(self) -> Money:
        """Return late fee wrapped as an immutable Money value object."""
        return Money(self._late_fee, "USD")

    def __repr__(self) -> str:
        rid = self._rental.rental_id if self._rental else None
        return (
            f"Invoice(invoice_id={self._invoice_id}, rental_id={rid}, "
            f"total_amount={self._total_amount}, late_fee={self._late_fee})"
        )
