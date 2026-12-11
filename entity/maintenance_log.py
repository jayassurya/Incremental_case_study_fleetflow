"""MaintenanceLog domain entity for FleetFlow."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from entity.vehicle import Vehicle


class MaintenanceLog:
    """Represents a scheduled or completed service entry for a vehicle."""

    def __init__(
        self,
        log_id: int = 0,
        vehicle: Optional[Vehicle] = None,
        service_date: Optional[datetime] = None,
        description: str = "",
        cost: Decimal | float = Decimal("0.00"),
    ) -> None:
        self._log_id: int = 0
        self._vehicle: Optional[Vehicle] = None
        self._service_date: Optional[datetime] = None
        self._description: str = ""
        self._cost: Decimal = Decimal("0.00")

        self.log_id = log_id
        self.vehicle = vehicle
        self.service_date = service_date
        self.description = description
        self.cost = cost

    @property
    def log_id(self) -> int:
        return self._log_id

    @log_id.setter
    def log_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("LogID cannot be negative.")
        self._log_id = int(value)

    @property
    def vehicle(self) -> Optional[Vehicle]:
        return self._vehicle

    @vehicle.setter
    def vehicle(self, value: Optional[Vehicle]) -> None:
        self._vehicle = value

    @property
    def service_date(self) -> Optional[datetime]:
        return self._service_date

    @service_date.setter
    def service_date(self, value: Optional[datetime]) -> None:
        self._service_date = value

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        self._description = value.strip()

    @property
    def cost(self) -> Decimal:
        return self._cost

    @cost.setter
    def cost(self, value: Decimal | float | int) -> None:
        dec_cost = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if dec_cost < Decimal("0.00"):
            raise ValueError(f"Maintenance cost cannot be negative: {dec_cost}")
        self._cost = dec_cost

    def schedule(
        self,
        service_date: Optional[datetime] = None,
        description: Optional[str] = None,
    ) -> None:
        """Schedule maintenance for the linked vehicle and update its status."""
        if service_date is not None:
            self._service_date = service_date
        elif self._service_date is None:
            self._service_date = datetime.now()

        if description is not None:
            self.description = description

        if self._vehicle is not None:
            self._vehicle.mark_unavailable("Maintenance")

    def __repr__(self) -> str:
        vid = self._vehicle.vehicle_id if self._vehicle else None
        return (
            f"MaintenanceLog(log_id={self._log_id}, vehicle_id={vid}, "
            f"cost={self._cost}, description='{self._description}')"
        )
