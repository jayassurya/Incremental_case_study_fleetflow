"""Rental DAO interface and transactional MySQL implementation."""

from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from dao.customer_service import CustomerService, ICustomerService
from dao.database_context import DatabaseContext
from dao.invoice_service import IInvoiceService, InvoiceService
from dao.maintenance_log_service import IMaintenanceLogService, MaintenanceLogService
from dao.vehicle_service import IVehicleService, VehicleService
from entity.customer import Customer
from entity.invoice import Invoice
from entity.rental import Rental
from entity.vehicle import Vehicle
from exception.fleet_exceptions import (
    FleetFlowError,
    InvalidLicenseError,
    InvalidRentalPeriodError,
    MaintenanceOverdueError,
    OverdueRentalError,
    VehicleNotFoundError,
    VehicleUnavailableError,
)
from util.db_connection import DBConnection


class IRentalService(ABC):
    """Abstract service contract for Rental lifecycle and persistence operations."""

    @abstractmethod
    def get_rental_by_id(self, rental_id: int) -> Rental:
        """Retrieve a rental by RentalID."""

    @abstractmethod
    def get_all_rentals(self) -> List[Rental]:
        """Retrieve all rentals."""

    @abstractmethod
    def get_rentals_by_customer_id(self, customer_id: int) -> List[Rental]:
        """Retrieve all rentals belonging to a specific customer."""

    @abstractmethod
    def add_rental(
        self,
        rental: Rental,
        mileage_threshold: int = 100000,
        maintenance_days_threshold: int = 180,
    ) -> Rental:
        """Validate domain invariants and create a rental transactionally."""

    @abstractmethod
    def create_rental(
        self,
        rental: Rental,
        mileage_threshold: int = 100000,
        maintenance_days_threshold: int = 180,
    ) -> Rental:
        """Alias for add_rental."""

    @abstractmethod
    def update_rental(self, rental: Rental) -> Rental:
        """Update an existing rental record."""

    @abstractmethod
    def delete_rental(self, rental_id: int) -> bool:
        """Delete a rental record by RentalID."""

    @abstractmethod
    def close_rental(
        self, rental_id: int, return_date: Optional[datetime] = None
    ) -> Invoice:
        """Close an open rental, release its vehicle, and generate an Invoice."""


class RentalService(IRentalService):
    """MySQL implementation of IRentalService with full domain validation."""

    connection: Any = None

    def __init__(
        self,
        connection: Optional[Any] = None,
        vehicle_service: Optional[IVehicleService] = None,
        customer_service: Optional[ICustomerService] = None,
        maintenance_service: Optional[IMaintenanceLogService] = None,
        invoice_service: Optional[IInvoiceService] = None,
    ) -> None:
        if connection is not None:
            self._conn = connection
        elif (
            vehicle_service is not None
            or customer_service is not None
            or maintenance_service is not None
        ):
            self._conn = None
        else:
            if RentalService.connection is None:
                RentalService.connection = DBConnection.get_connection()
            self._conn = RentalService.connection

        self._db = DatabaseContext(self._conn) if self._conn is not None else None
        self._vehicle_service: Optional[IVehicleService] = vehicle_service
        self._customer_service: Optional[ICustomerService] = customer_service
        self._maintenance_service: Optional[IMaintenanceLogService] = maintenance_service
        self._invoice_service: Optional[IInvoiceService] = invoice_service

    def _get_vehicle_service(self) -> IVehicleService:
        if self._vehicle_service is None:
            self._vehicle_service = VehicleService(self._conn)
        return self._vehicle_service

    def _get_customer_service(self) -> ICustomerService:
        if self._customer_service is None:
            self._customer_service = CustomerService(self._conn)
        return self._customer_service

    def _get_maintenance_service(self) -> IMaintenanceLogService:
        if self._maintenance_service is None:
            self._maintenance_service = MaintenanceLogService(self._conn)
        return self._maintenance_service

    def _get_invoice_service(self) -> IInvoiceService:
        if self._invoice_service is None:
            self._invoice_service = InvoiceService(self._conn)
        return self._invoice_service

    def _require_db(self) -> DatabaseContext:
        if self._db is None:
            if RentalService.connection is None:
                RentalService.connection = DBConnection.get_connection()
            self._conn = RentalService.connection
            self._db = DatabaseContext(self._conn)
        return self._db

    @staticmethod
    def _row_to_rental(row: dict) -> Rental:
        vehicle = VehicleService._row_to_vehicle(row)
        customer = Customer(
            customer_id=int(row["CustomerID"]),
            first_name=str(row["FirstName"]),
            last_name=str(row["LastName"]),
            license_number=str(row["LicenseNumber"]),
            phone=str(row["Phone"]),
        )
        return Rental(
            rental_id=int(row["RentalID"]),
            vehicle=vehicle,
            customer=customer,
            start_date=row["StartDate"],
            expected_return_date=row["ExpectedReturnDate"],
            actual_return_date=row["ActualReturnDate"],
            daily_rate=Decimal(str(row["DailyRate"])),
        )

    def get_rental_by_id(self, rental_id: int) -> Rental:
        db = self._require_db()
        query = (
            "SELECT r.RentalID, r.VehicleID, r.CustomerID, r.StartDate, "
            "r.ExpectedReturnDate, r.ActualReturnDate, r.DailyRate, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status, "
            "c.FirstName, c.LastName, c.LicenseNumber, c.Phone "
            "FROM Rental r "
            "JOIN Vehicle v ON r.VehicleID = v.VehicleID "
            "JOIN Customer c ON r.CustomerID = c.CustomerID "
            "WHERE r.RentalID = %s"
        )
        row = db.fetch_one(query, (rental_id,))
        if row is None:
            raise FleetFlowError(f"Rental with ID {rental_id} was not found.")
        return self._row_to_rental(row)

    def get_all_rentals(self) -> List[Rental]:
        db = self._require_db()
        query = (
            "SELECT r.RentalID, r.VehicleID, r.CustomerID, r.StartDate, "
            "r.ExpectedReturnDate, r.ActualReturnDate, r.DailyRate, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status, "
            "c.FirstName, c.LastName, c.LicenseNumber, c.Phone "
            "FROM Rental r "
            "JOIN Vehicle v ON r.VehicleID = v.VehicleID "
            "JOIN Customer c ON r.CustomerID = c.CustomerID "
            "ORDER BY r.RentalID"
        )
        return [self._row_to_rental(r) for r in db.fetch_all(query)]

    def get_rentals_by_customer_id(self, customer_id: int) -> List[Rental]:
        db = self._require_db()
        query = (
            "SELECT r.RentalID, r.VehicleID, r.CustomerID, r.StartDate, "
            "r.ExpectedReturnDate, r.ActualReturnDate, r.DailyRate, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status, "
            "c.FirstName, c.LastName, c.LicenseNumber, c.Phone "
            "FROM Rental r "
            "JOIN Vehicle v ON r.VehicleID = v.VehicleID "
            "JOIN Customer c ON r.CustomerID = c.CustomerID "
            "WHERE r.CustomerID = %s ORDER BY r.RentalID"
        )
        return [self._row_to_rental(r) for r in db.fetch_all(query, (customer_id,))]

    def _suggest_alternatives(self, unavailable_vehicle: Vehicle) -> List[Vehicle]:
        all_vehicles = self._get_vehicle_service().get_all_vehicles()
        available = [
            v
            for v in all_vehicles
            if v.vehicle_id != unavailable_vehicle.vehicle_id
            and v.status.lower() == "available"
        ]
        available.sort(
            key=lambda v: (
                0 if v.branch_id == unavailable_vehicle.branch_id else 1,
                0 if v.category.lower() == unavailable_vehicle.category.lower() else 1,
                v.vehicle_id,
            )
        )
        return available[:3]

    def create_rental(
        self,
        rental: Rental,
        mileage_threshold: int = 100000,
        maintenance_days_threshold: int = 180,
    ) -> Rental:
        """Create a rental after checking all FleetFlow business invariants."""
        return self.add_rental(
            rental=rental,
            mileage_threshold=mileage_threshold,
            maintenance_days_threshold=maintenance_days_threshold,
        )

    def add_rental(
        self,
        rental: Rental,
        mileage_threshold: int = 100000,
        maintenance_days_threshold: int = 180,
    ) -> Rental:
        # 1. Validate rental dates
        if (
            rental.start_date is None
            or rental.expected_return_date is None
            or rental.expected_return_date <= rental.start_date
        ):
            raise InvalidRentalPeriodError(
                "Rental must have valid start_date and expected_return_date strictly after start_date."
            )

        # 2. Validate customer & driver license
        if rental.customer is None:
            raise InvalidLicenseError("A valid customer is required to create a rental.")
        rental.customer.validate_license()

        customer_svc = self._get_customer_service()
        if rental.customer.customer_id > 0:
            persisted_customer = customer_svc.get_customer_by_id(rental.customer.customer_id)
            persisted_customer.validate_license()
            customer = persisted_customer
        else:
            customer = customer_svc.add_customer(rental.customer)

        # 3. Check unresolved overdue rentals for this customer
        now = datetime.now()
        existing_rentals = self.get_rentals_by_customer_id(customer.customer_id)
        overdue = [r for r in existing_rentals if r.is_overdue(reference_date=now)]
        if overdue:
            raise OverdueRentalError(
                f"Customer {customer.customer_id} ({customer.full_name}) has "
                f"{len(overdue)} unresolved overdue rental(s) and cannot open a new rental."
            )

        # 4. Lookup & verify vehicle
        if rental.vehicle is None or rental.vehicle.vehicle_id <= 0:
            raise VehicleNotFoundError("A valid VehicleID must be provided.")
        vehicle_svc = self._get_vehicle_service()
        vehicle = vehicle_svc.get_vehicle_by_id(rental.vehicle.vehicle_id)

        # 5. Verify vehicle availability & suggest alternatives if unavailable
        if vehicle.status.lower() != "available":
            alternatives = self._suggest_alternatives(vehicle)
            alt_text = (
                ", ".join(
                    f"ID={a.vehicle_id} ({a.make} {a.model}, {a.plate_number}, Branch {a.branch_id})"
                    for a in alternatives
                )
                if alternatives
                else "No alternative available vehicles found."
            )
            err = VehicleUnavailableError(
                f"Vehicle {vehicle.vehicle_id} ({vehicle.plate_number}) is currently "
                f"'{vehicle.status}' and unavailable for rental. Alternatives: {alt_text}"
            )
            err.alternatives = alternatives  # type: ignore[attr-defined]
            raise err

        # 6. Check maintenance threshold & service schedule
        if vehicle.mileage >= mileage_threshold:
            raise MaintenanceOverdueError(
                f"Vehicle {vehicle.vehicle_id} ({vehicle.plate_number}) mileage "
                f"({vehicle.mileage} km) meets or exceeds maintenance threshold "
                f"({mileage_threshold} km)."
            )

        maint_logs = self._get_maintenance_service().get_logs_by_vehicle_id(
            vehicle.vehicle_id
        )
        dated_logs = [log for log in maint_logs if log.service_date is not None]
        if dated_logs:
            latest_service = max(log.service_date for log in dated_logs if log.service_date)
            days_since = (now - latest_service).days
            if days_since > maintenance_days_threshold:
                raise MaintenanceOverdueError(
                    f"Vehicle {vehicle.vehicle_id} ({vehicle.plate_number}) last serviced "
                    f"{days_since} days ago, exceeding {maintenance_days_threshold}-day limit."
                )

        # 7. Calculate daily rate polymorphically if not explicitly overridden
        if rental.daily_rate <= Decimal("0.00"):
            rental.daily_rate = vehicle.calculate_daily_rate()

        rental.vehicle = vehicle
        rental.customer = customer

        # 8. Persist rental and update vehicle status atomically
        if self._db is not None:
            with self._db.transaction():
                insert_query = (
                    "INSERT INTO Rental "
                    "(VehicleID, CustomerID, StartDate, ExpectedReturnDate, "
                    "ActualReturnDate, DailyRate) "
                    "VALUES (%s, %s, %s, %s, %s, %s)"
                )
                _, new_id = self._db.execute(
                    insert_query,
                    (
                        vehicle.vehicle_id,
                        customer.customer_id,
                        rental.start_date,
                        rental.expected_return_date,
                        rental.actual_return_date,
                        str(rental.daily_rate),
                    ),
                )
                rental.rental_id = new_id
                vehicle.mark_unavailable("Rented")
                vehicle_svc.update_vehicle(vehicle)
        else:
            # In-memory / mocked-DAO path without a live DB connection
            vehicle.mark_unavailable("Rented")
            vehicle_svc.update_vehicle(vehicle)

        return rental

    def update_rental(self, rental: Rental) -> Rental:
        db = self._require_db()
        if rental.vehicle is None or rental.customer is None:
            raise FleetFlowError("Rental update requires both Vehicle and Customer.")
        query = (
            "UPDATE Rental SET VehicleID = %s, CustomerID = %s, StartDate = %s, "
            "ExpectedReturnDate = %s, ActualReturnDate = %s, DailyRate = %s "
            "WHERE RentalID = %s"
        )
        with db.transaction():
            rowcount, _ = db.execute(
                query,
                (
                    rental.vehicle.vehicle_id,
                    rental.customer.customer_id,
                    rental.start_date,
                    rental.expected_return_date,
                    rental.actual_return_date,
                    str(rental.daily_rate),
                    rental.rental_id,
                ),
            )
            if rowcount == 0:
                existing = db.fetch_one(
                    "SELECT RentalID FROM Rental WHERE RentalID = %s",
                    (rental.rental_id,),
                )
                if existing is None:
                    raise FleetFlowError(
                        f"Rental with ID {rental.rental_id} was not found."
                    )
        return rental

    def delete_rental(self, rental_id: int) -> bool:
        db = self._require_db()
        with db.transaction():
            rowcount, _ = db.execute(
                "DELETE FROM Rental WHERE RentalID = %s", (rental_id,)
            )
            if rowcount == 0:
                raise FleetFlowError(f"Rental with ID {rental_id} was not found.")
        return True

    def close_rental(
        self, rental_id: int, return_date: Optional[datetime] = None
    ) -> Invoice:
        db = self._require_db()
        effective_return = return_date or datetime.now()

        with db.transaction():
            rental = self.get_rental_by_id(rental_id)
            if rental.actual_return_date is not None:
                raise FleetFlowError(f"Rental {rental_id} is already closed.")

            late_fee = rental.calculate_late_fee(reference_date=effective_return)
            total_amount = rental.close_rental(effective_return)

            db.execute(
                "UPDATE Rental SET ActualReturnDate = %s WHERE RentalID = %s",
                (effective_return, rental_id),
            )
            if rental.vehicle is not None:
                db.execute(
                    "UPDATE Vehicle SET Status = %s WHERE VehicleID = %s",
                    ("Available", rental.vehicle.vehicle_id),
                )

            invoice = Invoice(
                rental=rental,
                total_amount=total_amount,
                late_fee=late_fee,
                issued_date=effective_return,
            )
            return self._get_invoice_service().add_invoice(invoice)
