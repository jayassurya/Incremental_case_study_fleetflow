"""MaintenanceLog DAO interface and MySQL implementation."""

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any, List, Optional

from dao.database_context import DatabaseContext
from dao.vehicle_service import VehicleService
from entity.maintenance_log import MaintenanceLog
from entity.vehicle import Car
from exception.fleet_exceptions import FleetFlowError
from util.db_connection import DBConnection


class IMaintenanceLogService(ABC):
    """Abstract service contract for MaintenanceLog persistence operations."""

    @abstractmethod
    def get_maintenance_log_by_id(self, log_id: int) -> MaintenanceLog:
        """Retrieve a maintenance log entry by LogID."""

    @abstractmethod
    def get_all_maintenance_logs(self) -> List[MaintenanceLog]:
        """Retrieve all maintenance log entries."""

    @abstractmethod
    def get_logs_by_vehicle_id(self, vehicle_id: int) -> List[MaintenanceLog]:
        """Retrieve all maintenance logs for a given VehicleID."""

    @abstractmethod
    def add_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        """Insert a new maintenance log entry."""

    @abstractmethod
    def update_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        """Update an existing maintenance log entry."""

    @abstractmethod
    def delete_maintenance_log(self, log_id: int) -> bool:
        """Delete a maintenance log entry by LogID."""


class MaintenanceLogService(IMaintenanceLogService):
    """MySQL implementation of IMaintenanceLogService using parameterized SQL queries."""

    connection: Any = None

    def __init__(self, connection: Optional[Any] = None) -> None:
        if connection is not None:
            self._conn = connection
        else:
            if MaintenanceLogService.connection is None:
                MaintenanceLogService.connection = DBConnection.get_connection()
            self._conn = MaintenanceLogService.connection
        self._db = DatabaseContext(self._conn)

    @staticmethod
    def _row_to_log(row: dict) -> MaintenanceLog:
        if "PlateNumber" in row:
            vehicle = VehicleService._row_to_vehicle(row)
        else:
            vehicle = Car(vehicle_id=int(row["VehicleID"]))
        return MaintenanceLog(
            log_id=int(row["LogID"]),
            vehicle=vehicle,
            service_date=row["ServiceDate"],
            description=str(row["Description"]),
            cost=Decimal(str(row["Cost"])),
        )

    def get_maintenance_log_by_id(self, log_id: int) -> MaintenanceLog:
        query = (
            "SELECT m.LogID, m.VehicleID, m.ServiceDate, m.Description, m.Cost, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status "
            "FROM MaintenanceLog m "
            "JOIN Vehicle v ON m.VehicleID = v.VehicleID "
            "WHERE m.LogID = %s"
        )
        row = self._db.fetch_one(query, (log_id,))
        if row is None:
            raise FleetFlowError(f"MaintenanceLog with ID {log_id} was not found.")
        return self._row_to_log(row)

    def get_all_maintenance_logs(self) -> List[MaintenanceLog]:
        query = (
            "SELECT m.LogID, m.VehicleID, m.ServiceDate, m.Description, m.Cost, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status "
            "FROM MaintenanceLog m "
            "JOIN Vehicle v ON m.VehicleID = v.VehicleID "
            "ORDER BY m.LogID"
        )
        return [self._row_to_log(r) for r in self._db.fetch_all(query)]

    def get_logs_by_vehicle_id(self, vehicle_id: int) -> List[MaintenanceLog]:
        query = (
            "SELECT m.LogID, m.VehicleID, m.ServiceDate, m.Description, m.Cost, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status "
            "FROM MaintenanceLog m "
            "JOIN Vehicle v ON m.VehicleID = v.VehicleID "
            "WHERE m.VehicleID = %s "
            "ORDER BY m.ServiceDate DESC"
        )
        return [self._row_to_log(r) for r in self._db.fetch_all(query, (vehicle_id,))]

    def add_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        if log.vehicle is None or log.vehicle.vehicle_id <= 0:
            raise FleetFlowError("MaintenanceLog must reference a valid Vehicle.")
        if log.cost < Decimal("0.00"):
            raise ValueError("Maintenance cost cannot be negative.")
        query = (
            "INSERT INTO MaintenanceLog (VehicleID, ServiceDate, Description, Cost) "
            "VALUES (%s, %s, %s, %s)"
        )
        with self._db.transaction():
            _, new_id = self._db.execute(
                query,
                (
                    log.vehicle.vehicle_id,
                    log.service_date,
                    log.description,
                    str(log.cost),
                ),
            )
            log.log_id = new_id
        return log

    def update_maintenance_log(self, log: MaintenanceLog) -> MaintenanceLog:
        if log.vehicle is None or log.vehicle.vehicle_id <= 0:
            raise FleetFlowError("MaintenanceLog must reference a valid Vehicle.")
        query = (
            "UPDATE MaintenanceLog SET VehicleID = %s, ServiceDate = %s, "
            "Description = %s, Cost = %s WHERE LogID = %s"
        )
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                query,
                (
                    log.vehicle.vehicle_id,
                    log.service_date,
                    log.description,
                    str(log.cost),
                    log.log_id,
                ),
            )
            if rowcount == 0:
                existing = self._db.fetch_one(
                    "SELECT LogID FROM MaintenanceLog WHERE LogID = %s",
                    (log.log_id,),
                )
                if existing is None:
                    raise FleetFlowError(
                        f"MaintenanceLog with ID {log.log_id} was not found."
                    )
        return log

    def delete_maintenance_log(self, log_id: int) -> bool:
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                "DELETE FROM MaintenanceLog WHERE LogID = %s", (log_id,)
            )
            if rowcount == 0:
                raise FleetFlowError(
                    f"MaintenanceLog with ID {log_id} was not found."
                )
        return True
