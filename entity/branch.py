"""Branch domain entity managing regional fleet composition and transfers."""

from typing import List, Optional

from entity.vehicle import Vehicle
from exception.fleet_exceptions import BranchTransferError


class Branch:
    """Represents a regional FleetFlow branch housing a fleet of vehicles."""

    def __init__(
        self,
        branch_id: int = 0,
        branch_name: str = "",
        city: str = "",
        fleet: Optional[List[Vehicle]] = None,
    ) -> None:
        self._branch_id: int = 0
        self._branch_name: str = ""
        self._city: str = ""
        self._fleet: List[Vehicle] = []

        self.branch_id = branch_id
        self.branch_name = branch_name
        self.city = city
        if fleet is not None:
            self.fleet = fleet

    @property
    def branch_id(self) -> int:
        return self._branch_id

    @branch_id.setter
    def branch_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("BranchID cannot be negative.")
        self._branch_id = int(value)

    @property
    def branch_name(self) -> str:
        return self._branch_name

    @branch_name.setter
    def branch_name(self, value: str) -> None:
        self._branch_name = value.strip()

    @property
    def city(self) -> str:
        return self._city

    @city.setter
    def city(self, value: str) -> None:
        self._city = value.strip()

    @property
    def fleet(self) -> List[Vehicle]:
        return list(self._fleet)

    @fleet.setter
    def fleet(self, vehicles: List[Vehicle]) -> None:
        self._fleet = list(vehicles)

    def add_vehicle(self, vehicle: Vehicle) -> None:
        """Register a vehicle into this branch's fleet if not already present."""
        if all(v.vehicle_id != vehicle.vehicle_id or vehicle.vehicle_id == 0 for v in self._fleet):
            if vehicle not in self._fleet:
                self._fleet.append(vehicle)
        vehicle.branch_id = self._branch_id

    def remove_vehicle(self, vehicle: Vehicle) -> None:
        """Remove a vehicle from this branch's fleet."""
        self._fleet = [
            v
            for v in self._fleet
            if v is not vehicle and (vehicle.vehicle_id == 0 or v.vehicle_id != vehicle.vehicle_id)
        ]

    def get_available_vehicles(self) -> List[Vehicle]:
        """Return all vehicles in this branch currently marked 'Available'."""
        return [v for v in self._fleet if v.status.lower() == "available"]

    def transfer_vehicle(self, vehicle: Vehicle, to_branch: "Branch") -> None:
        """Transfer a vehicle to another branch, preventing dual-branch availability.

        Raises:
            BranchTransferError: If destination is invalid/same or vehicle is on an open rental.
        """
        if to_branch is None:
            raise BranchTransferError("Destination branch cannot be None.")
        if to_branch is self or (
            self._branch_id > 0 and to_branch.branch_id == self._branch_id
        ):
            raise BranchTransferError(
                f"Vehicle {vehicle.vehicle_id} is already assigned to branch "
                f"'{self._branch_name or self._branch_id}'."
            )
        if vehicle.status.lower() == "rented":
            raise BranchTransferError(
                f"Cannot transfer vehicle {vehicle.vehicle_id} ({vehicle.plate_number}): "
                "vehicle is currently on an open rental."
            )

        self.remove_vehicle(vehicle)
        to_branch.remove_vehicle(vehicle)
        vehicle.branch_id = to_branch.branch_id
        to_branch.add_vehicle(vehicle)

    def __repr__(self) -> str:
        return (
            f"Branch(branch_id={self._branch_id}, name='{self._branch_name}', "
            f"city='{self._city}', fleet_size={len(self._fleet)})"
        )
