"""Vehicle DAO interface and MySQL implementation."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from mysql.connector import Error as MySQLError

from dao.database_context import DatabaseContext
from entity.vehicle import Car, Van, Vehicle
from exception.fleet_exceptions import FleetFlowError, VehicleNotFoundError
from util.db_connection import DBConnection


class IVehicleService(ABC):
    """Abstract service contract for Vehicle persistence operations."""

    @abstractmethod
    def get_vehicle_by_id(self, vehicle_id: int) -> Vehicle:
        """Retrieve a single vehicle by its ID or raise VehicleNotFoundError."""

    @abstractmethod
    def get_all_vehicles(self) -> List[Vehicle]:
        """Retrieve all vehicles in the fleet."""

    @abstractmethod
    def add_vehicle(self, vehicle: Vehicle) -> Vehicle:
        """Persist a new vehicle and return it with generated VehicleID."""

    @abstractmethod
    def update_vehicle(self, vehicle: Vehicle) -> Vehicle:
        """Update an existing vehicle record."""

    @abstractmethod
    def delete_vehicle(self, vehicle_id: int) -> bool:
        """Delete a vehicle by ID and return True if deleted."""


class VehicleService(IVehicleService):
    """MySQL implementation of IVehicleService using parameterized SQL queries."""

    connection: Any = None

    def __init__(self, connection: Optional[Any] = None) -> None:
        if connection is not None:
            self._conn = connection
        else:
            if VehicleService.connection is None:
                VehicleService.connection = DBConnection.get_connection()
            self._conn = VehicleService.connection
        self._db = DatabaseContext(self._conn)

    @staticmethod
    def _row_to_vehicle(row: Dict[str, Any]) -> Vehicle:
        category = str(row["Category"])
        common = dict(
            vehicle_id=int(row["VehicleID"]),
            plate_number=str(row["PlateNumber"]),
            category=category,
            make=str(row["Make"]),
            model=str(row["Model"]),
            mileage=int(row["Mileage"]),
            branch_id=int(row["BranchID"]),
            status=str(row["Status"]),
        )
        if "van" in category.lower():
            return Van(**common)
        return Car(**common)

    def get_vehicle_by_id(self, vehicle_id: int) -> Vehicle:
        query = (
            "SELECT VehicleID, PlateNumber, Category, Make, Model, "
            "Mileage, BranchID, Status FROM Vehicle WHERE VehicleID = %s"
        )
        row = self._db.fetch_one(query, (vehicle_id,))
        if row is None:
            raise VehicleNotFoundError(f"Vehicle with ID {vehicle_id} was not found.")
        return self._row_to_vehicle(row)

    def get_all_vehicles(self) -> List[Vehicle]:
        query = (
            "SELECT VehicleID, PlateNumber, Category, Make, Model, "
            "Mileage, BranchID, Status FROM Vehicle ORDER BY VehicleID"
        )
        rows = self._db.fetch_all(query)
        return [self._row_to_vehicle(row) for row in rows]

    def add_vehicle(self, vehicle: Vehicle) -> Vehicle:
        query = (
            "INSERT INTO Vehicle "
            "(PlateNumber, Category, Make, Model, Mileage, BranchID, Status) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)"
        )
        params = (
            vehicle.plate_number,
            vehicle.category or vehicle.__class__.__name__,
            vehicle.make,
            vehicle.model,
            vehicle.mileage,
            vehicle.branch_id,
            vehicle.status,
        )
        try:
            with self._db.transaction():
                _, new_id = self._db.execute(query, params)
                vehicle.vehicle_id = new_id
            return vehicle
        except MySQLError as exc:
            raise FleetFlowError(
                f"Failed to add vehicle '{vehicle.plate_number}'.", cause=exc
            ) from exc

    def update_vehicle(self, vehicle: Vehicle) -> Vehicle:
        query = (
            "UPDATE Vehicle SET PlateNumber = %s, Category = %s, Make = %s, "
            "Model = %s, Mileage = %s, BranchID = %s, Status = %s "
            "WHERE VehicleID = %s"
        )
        params = (
            vehicle.plate_number,
            vehicle.category,
            vehicle.make,
            vehicle.model,
            vehicle.mileage,
            vehicle.branch_id,
            vehicle.status,
            vehicle.vehicle_id,
        )
        with self._db.transaction():
            rowcount, _ = self._db.execute(query, params)
            if rowcount == 0:
                existing = self._db.fetch_one(
                    "SELECT VehicleID FROM Vehicle WHERE VehicleID = %s",
                    (vehicle.vehicle_id,),
                )
                if existing is None:
                    raise VehicleNotFoundError(
                        f"Vehicle with ID {vehicle.vehicle_id} was not found."
                    )
        return vehicle

    def delete_vehicle(self, vehicle_id: int) -> bool:
        query = "DELETE FROM Vehicle WHERE VehicleID = %s"
        with self._db.transaction():
            rowcount, _ = self._db.execute(query, (vehicle_id,))
            if rowcount == 0:
                raise VehicleNotFoundError(
                    f"Vehicle with ID {vehicle_id} was not found."
                )
        return True
