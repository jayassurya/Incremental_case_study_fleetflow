"""Vehicle hierarchy (abstract Vehicle, Car, Van) for FleetFlow."""

from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP


class Vehicle(ABC):
    """Abstract base class representing a fleet vehicle."""

    def __init__(
        self,
        vehicle_id: int = 0,
        plate_number: str = "",
        category: str = "",
        make: str = "",
        model: str = "",
        mileage: int = 0,
        branch_id: int = 0,
        status: str = "Available",
    ) -> None:
        self._vehicle_id: int = 0
        self._plate_number: str = ""
        self._category: str = ""
        self._make: str = ""
        self._model: str = ""
        self._mileage: int = 0
        self._branch_id: int = 0
        self._status: str = "Available"

        self.vehicle_id = vehicle_id
        self.plate_number = plate_number
        self.category = category
        self.make = make
        self.model = model
        self.mileage = mileage
        self.branch_id = branch_id
        self.status = status

    @property
    def vehicle_id(self) -> int:
        return self._vehicle_id

    @vehicle_id.setter
    def vehicle_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("VehicleID cannot be negative.")
        self._vehicle_id = int(value)

    @property
    def plate_number(self) -> str:
        return self._plate_number

    @plate_number.setter
    def plate_number(self, value: str) -> None:
        self._plate_number = value.strip()

    @property
    def category(self) -> str:
        return self._category

    @category.setter
    def category(self, value: str) -> None:
        self._category = value.strip()

    @property
    def make(self) -> str:
        return self._make

    @make.setter
    def make(self, value: str) -> None:
        self._make = value.strip()

    @property
    def model(self) -> str:
        return self._model

    @model.setter
    def model(self, value: str) -> None:
        self._model = value.strip()

    @property
    def mileage(self) -> int:
        return self._mileage

    @mileage.setter
    def mileage(self, value: int) -> None:
        if value < 0:
            raise ValueError("Mileage cannot be negative.")
        self._mileage = int(value)

    @property
    def branch_id(self) -> int:
        return self._branch_id

    @branch_id.setter
    def branch_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("BranchID cannot be negative.")
        self._branch_id = int(value)

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Vehicle status cannot be blank.")
        self._status = cleaned

    def mark_unavailable(self, status: str = "Unavailable") -> None:
        """Mark this vehicle as unavailable for new rentals."""
        self.status = status

    def record_mileage(self, km: int) -> None:
        """Update odometer mileage, strictly rejecting decreasing values."""
        if km < 0:
            raise ValueError(f"Mileage cannot be negative (received {km}).")
        if km < self._mileage:
            raise ValueError(
                f"Cannot record decreasing mileage: current={self._mileage} km, "
                f"attempted={km} km."
            )
        self._mileage = int(km)

    @abstractmethod
    def calculate_daily_rate(self) -> Decimal:
        """Compute the daily rental rate for this vehicle subtype."""

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(vehicle_id={self._vehicle_id}, "
            f"plate='{self._plate_number}', make='{self._make}', "
            f"model='{self._model}', mileage={self._mileage}, "
            f"branch_id={self._branch_id}, status='{self._status}')"
        )


class Car(Vehicle):
    """Passenger car subtype with seating-capacity pricing."""

    _BASE_DAILY_RATE = Decimal("50.00")
    _EXTRA_SEAT_SURCHARGE = Decimal("7.50")

    def __init__(
        self,
        vehicle_id: int = 0,
        plate_number: str = "",
        category: str = "Car",
        make: str = "",
        model: str = "",
        mileage: int = 0,
        branch_id: int = 0,
        status: str = "Available",
        seating_capacity: int = 5,
    ) -> None:
        super().__init__(
            vehicle_id=vehicle_id,
            plate_number=plate_number,
            category=category or "Car",
            make=make,
            model=model,
            mileage=mileage,
            branch_id=branch_id,
            status=status,
        )
        self._seating_capacity: int = 5
        self.seating_capacity = seating_capacity

    @property
    def seating_capacity(self) -> int:
        return self._seating_capacity

    @seating_capacity.setter
    def seating_capacity(self, value: int) -> None:
        if value < 1:
            raise ValueError("Seating capacity must be at least 1.")
        self._seating_capacity = int(value)

    def calculate_daily_rate(self) -> Decimal:
        """Return base car rate plus surcharge for seats beyond 4."""
        extra_seats = max(0, self._seating_capacity - 4)
        rate = self._BASE_DAILY_RATE + (self._EXTRA_SEAT_SURCHARGE * extra_seats)
        return rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Van(Vehicle):
    """Commercial cargo van subtype with volume-based pricing."""

    _BASE_DAILY_RATE = Decimal("85.00")
    _RATE_PER_CUBIC_METER = Decimal("3.50")

    def __init__(
        self,
        vehicle_id: int = 0,
        plate_number: str = "",
        category: str = "Van",
        make: str = "",
        model: str = "",
        mileage: int = 0,
        branch_id: int = 0,
        status: str = "Available",
        cargo_volume_m3: float = 10.0,
    ) -> None:
        super().__init__(
            vehicle_id=vehicle_id,
            plate_number=plate_number,
            category=category or "Van",
            make=make,
            model=model,
            mileage=mileage,
            branch_id=branch_id,
            status=status,
        )
        self._cargo_volume_m3: float = 10.0
        self.cargo_volume_m3 = cargo_volume_m3

    @property
    def cargo_volume_m3(self) -> float:
        return self._cargo_volume_m3

    @cargo_volume_m3.setter
    def cargo_volume_m3(self, value: float) -> None:
        if value <= 0:
            raise ValueError("Cargo volume must be greater than 0 m3.")
        self._cargo_volume_m3 = float(value)

    def calculate_daily_rate(self) -> Decimal:
        """Return base van rate plus cargo-volume surcharge."""
        rate = self._BASE_DAILY_RATE + (
            self._RATE_PER_CUBIC_METER * Decimal(str(self._cargo_volume_m3))
        )
        return rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
