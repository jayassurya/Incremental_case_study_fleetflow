"""Rental domain entity for FleetFlow."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Optional

from entity.customer import Customer
from entity.vehicle import Vehicle
from exception.fleet_exceptions import InvalidRentalPeriodError


class Rental:
    """Represents a vehicle rental agreement linking a Vehicle and a Customer."""

    _DEFAULT_LATE_MULTIPLIER = Decimal("1.50")

    def __init__(
        self,
        rental_id: int = 0,
        vehicle: Optional[Vehicle] = None,
        customer: Optional[Customer] = None,
        start_date: Optional[datetime] = None,
        expected_return_date: Optional[datetime] = None,
        actual_return_date: Optional[datetime] = None,
        daily_rate: Decimal | float = Decimal("0.00"),
    ) -> None:
        self._rental_id: int = 0
        self._vehicle: Optional[Vehicle] = None
        self._customer: Optional[Customer] = None
        self._start_date: Optional[datetime] = None
        self._expected_return_date: Optional[datetime] = None
        self._actual_return_date: Optional[datetime] = None
        self._daily_rate: Decimal = Decimal("0.00")

        self.rental_id = rental_id
        self.vehicle = vehicle
        self.customer = customer
        self._start_date = start_date
        self._expected_return_date = expected_return_date
        self._validate_rental_period()
        self.actual_return_date = actual_return_date
        self.daily_rate = daily_rate

    @property
    def rental_id(self) -> int:
        return self._rental_id

    @rental_id.setter
    def rental_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("RentalID cannot be negative.")
        self._rental_id = int(value)

    @property
    def vehicle(self) -> Optional[Vehicle]:
        return self._vehicle

    @vehicle.setter
    def vehicle(self, value: Optional[Vehicle]) -> None:
        self._vehicle = value

    @property
    def customer(self) -> Optional[Customer]:
        return self._customer

    @customer.setter
    def customer(self, value: Optional[Customer]) -> None:
        self._customer = value

    @property
    def start_date(self) -> Optional[datetime]:
        return self._start_date

    @start_date.setter
    def start_date(self, value: Optional[datetime]) -> None:
        self._start_date = value
        self._validate_rental_period()

    @property
    def expected_return_date(self) -> Optional[datetime]:
        return self._expected_return_date

    @expected_return_date.setter
    def expected_return_date(self, value: Optional[datetime]) -> None:
        self._expected_return_date = value
        self._validate_rental_period()

    @property
    def actual_return_date(self) -> Optional[datetime]:
        return self._actual_return_date

    @actual_return_date.setter
    def actual_return_date(self, value: Optional[datetime]) -> None:
        self._actual_return_date = value

    @property
    def daily_rate(self) -> Decimal:
        return self._daily_rate

    @daily_rate.setter
    def daily_rate(self, value: Decimal | float | int) -> None:
        dec_value = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if dec_value < Decimal("0.00"):
            raise ValueError("Daily rate cannot be negative.")
        self._daily_rate = dec_value

    def _validate_rental_period(self) -> None:
        if (
            self._start_date is not None
            and self._expected_return_date is not None
            and self._expected_return_date <= self._start_date
        ):
            raise InvalidRentalPeriodError(
                f"Expected return date ({self._expected_return_date.isoformat()}) "
                f"must be strictly after start date ({self._start_date.isoformat()})."
            )

    def is_overdue(self, reference_date: Optional[datetime] = None) -> bool:
        """Return True when the rental is still open and past its expected return date."""
        if self._actual_return_date is not None or self._expected_return_date is None:
            return False
        now = reference_date or datetime.now()
        return self._expected_return_date < now

    def calculate_late_fee(
        self,
        reference_date: Optional[datetime] = None,
        penalty_multiplier: Decimal = _DEFAULT_LATE_MULTIPLIER,
    ) -> Decimal:
        """Compute late fee based on overdue days and daily rate."""
        if self._expected_return_date is None:
            return Decimal("0.00")
        effective_return = self._actual_return_date or reference_date or datetime.now()
        if effective_return <= self._expected_return_date:
            return Decimal("0.00")
        overdue_seconds = (effective_return - self._expected_return_date).total_seconds()
        late_days = max(1, math.ceil(overdue_seconds / 86400))
        fee = Decimal(late_days) * self._daily_rate * Decimal(str(penalty_multiplier))
        return fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def close_rental(self, return_date: datetime) -> Decimal:
        """Close the rental at ``return_date``, release the vehicle, and return total charge."""
        if self._start_date is not None and return_date < self._start_date:
            raise InvalidRentalPeriodError(
                f"Actual return date ({return_date.isoformat()}) cannot precede "
                f"start date ({self._start_date.isoformat()})."
            )
        self._actual_return_date = return_date
        if self._vehicle is not None:
            self._vehicle.status = "Available"

        planned_days = 1
        if self._start_date is not None and self._expected_return_date is not None:
            planned_seconds = (self._expected_return_date - self._start_date).total_seconds()
            planned_days = max(1, math.ceil(planned_seconds / 86400))

        base_amount = Decimal(planned_days) * self._daily_rate
        late_fee = self.calculate_late_fee(reference_date=return_date)
        return (base_amount + late_fee).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def __repr__(self) -> str:
        vid = self._vehicle.vehicle_id if self._vehicle else None
        cid = self._customer.customer_id if self._customer else None
        return (
            f"Rental(rental_id={self._rental_id}, vehicle_id={vid}, "
            f"customer_id={cid}, daily_rate={self._daily_rate})"
        )
