"""Branch DAO interface and MySQL implementation."""

from abc import ABC, abstractmethod
from typing import Any, List, Optional

from dao.database_context import DatabaseContext
from dao.vehicle_service import VehicleService
from entity.branch import Branch
from entity.vehicle import Vehicle
from exception.fleet_exceptions import (
    BranchTransferError,
    FleetFlowError,
    VehicleNotFoundError,
)
from util.db_connection import DBConnection


class IBrancheService(ABC):
    """Abstract service contract for Branche persistence and vehicle transfer operations."""

    @abstractmethod
    def get_branche_by_id(self, branch_id: int) -> Branch:
        """Retrieve a branch and its assigned fleet by BranchID."""

    @abstractmethod
    def get_all_branches(self) -> List[Branch]:
        """Retrieve all branches."""

    @abstractmethod
    def add_branche(self, branch: Branch) -> Branch:
        """Create a new branch record."""

    @abstractmethod
    def update_branche(self, branch: Branch) -> Branch:
        """Update an existing branch record."""

    @abstractmethod
    def delete_branche(self, branch_id: int) -> bool:
        """Delete a branch by BranchID."""

    @abstractmethod
    def transfer_vehicle(self, vehicle_id: int, to_branch_id: int) -> Vehicle:
        """Transfer a vehicle to another branch inside an atomic transaction."""


class BrancheService(IBrancheService):
    """MySQL implementation of IBrancheService using parameterized SQL queries."""

    connection: Any = None

    def __init__(self, connection: Optional[Any] = None) -> None:
        if connection is not None:
            self._conn = connection
        else:
            if BrancheService.connection is None:
                BrancheService.connection = DBConnection.get_connection()
            self._conn = BrancheService.connection
        self._db = DatabaseContext(self._conn)

    def _load_branch_fleet(self, branch_id: int) -> List[Vehicle]:
        rows = self._db.fetch_all(
            "SELECT VehicleID, PlateNumber, Category, Make, Model, "
            "Mileage, BranchID, Status FROM Vehicle WHERE BranchID = %s ORDER BY VehicleID",
            (branch_id,),
        )
        return [VehicleService._row_to_vehicle(r) for r in rows]

    def get_branche_by_id(self, branch_id: int) -> Branch:
        row = self._db.fetch_one(
            "SELECT BranchID, BranchName, City FROM Branche WHERE BranchID = %s",
            (branch_id,),
        )
        if row is None:
            raise FleetFlowError(f"Branch with ID {branch_id} was not found.")
        fleet = self._load_branch_fleet(branch_id)
        return Branch(
            branch_id=int(row["BranchID"]),
            branch_name=str(row["BranchName"]),
            city=str(row["City"]),
            fleet=fleet,
        )

    def get_all_branches(self) -> List[Branch]:
        rows = self._db.fetch_all(
            "SELECT BranchID, BranchName, City FROM Branche ORDER BY BranchID"
        )
        branches: List[Branch] = []
        for row in rows:
            bid = int(row["BranchID"])
            branches.append(
                Branch(
                    branch_id=bid,
                    branch_name=str(row["BranchName"]),
                    city=str(row["City"]),
                    fleet=self._load_branch_fleet(bid),
                )
            )
        return branches

    def add_branche(self, branch: Branch) -> Branch:
        query = "INSERT INTO Branche (BranchName, City) VALUES (%s, %s)"
        with self._db.transaction():
            _, new_id = self._db.execute(query, (branch.branch_name, branch.city))
            branch.branch_id = new_id
        return branch

    def update_branche(self, branch: Branch) -> Branch:
        query = "UPDATE Branche SET BranchName = %s, City = %s WHERE BranchID = %s"
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                query, (branch.branch_name, branch.city, branch.branch_id)
            )
            if rowcount == 0:
                existing = self._db.fetch_one(
                    "SELECT BranchID FROM Branche WHERE BranchID = %s",
                    (branch.branch_id,),
                )
                if existing is None:
                    raise FleetFlowError(
                        f"Branch with ID {branch.branch_id} was not found."
                    )
        return branch

    def delete_branche(self, branch_id: int) -> bool:
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                "DELETE FROM Branche WHERE BranchID = %s", (branch_id,)
            )
            if rowcount == 0:
                raise FleetFlowError(f"Branch with ID {branch_id} was not found.")
        return True

    def transfer_vehicle(self, vehicle_id: int, to_branch_id: int) -> Vehicle:
        with self._db.transaction():
            vehicle_row = self._db.fetch_one(
                "SELECT VehicleID, PlateNumber, Category, Make, Model, "
                "Mileage, BranchID, Status FROM Vehicle WHERE VehicleID = %s",
                (vehicle_id,),
            )
            if vehicle_row is None:
                raise VehicleNotFoundError(
                    f"Vehicle with ID {vehicle_id} was not found."
                )

            target_row = self._db.fetch_one(
                "SELECT BranchID, BranchName, City FROM Branche WHERE BranchID = %s",
                (to_branch_id,),
            )
            if target_row is None:
                raise BranchTransferError(
                    f"Destination branch with ID {to_branch_id} does not exist."
                )

            vehicle = VehicleService._row_to_vehicle(vehicle_row)
            open_rental_row = self._db.fetch_one(
                "SELECT COUNT(*) AS cnt FROM Rental "
                "WHERE VehicleID = %s AND ActualReturnDate IS NULL",
                (vehicle_id,),
            )
            open_count = int(open_rental_row["cnt"]) if open_rental_row else 0
            if open_count > 0 or vehicle.status.lower() == "rented":
                raise BranchTransferError(
                    f"Cannot transfer vehicle {vehicle_id} ({vehicle.plate_number}): "
                    "vehicle is currently on an open rental."
                )

            source_branch = Branch(branch_id=vehicle.branch_id, fleet=[vehicle])
            target_branch = Branch(
                branch_id=int(target_row["BranchID"]),
                branch_name=str(target_row["BranchName"]),
                city=str(target_row["City"]),
            )
            source_branch.transfer_vehicle(vehicle, target_branch)

            self._db.execute(
                "UPDATE Vehicle SET BranchID = %s WHERE VehicleID = %s",
                (to_branch_id, vehicle_id),
            )
        return vehicle
