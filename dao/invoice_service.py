"""Invoice DAO interface and MySQL implementation."""

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any, List, Optional

from dao.database_context import DatabaseContext
from dao.vehicle_service import VehicleService
from entity.customer import Customer
from entity.invoice import Invoice
from entity.rental import Rental
from exception.fleet_exceptions import FleetFlowError
from util.db_connection import DBConnection


class IInvoiceService(ABC):
    """Abstract service contract for Invoice persistence operations."""

    @abstractmethod
    def get_invoice_by_id(self, invoice_id: int) -> Invoice:
        """Retrieve an invoice by InvoiceID."""

    @abstractmethod
    def get_all_invoices(self) -> List[Invoice]:
        """Retrieve all invoices with joined Rental, Vehicle, and Customer details."""

    @abstractmethod
    def add_invoice(self, invoice: Invoice) -> Invoice:
        """Insert a new invoice record."""

    @abstractmethod
    def update_invoice(self, invoice: Invoice) -> Invoice:
        """Update an existing invoice record."""

    @abstractmethod
    def delete_invoice(self, invoice_id: int) -> bool:
        """Delete an invoice by InvoiceID."""


class InvoiceService(IInvoiceService):
    """MySQL implementation of IInvoiceService using parameterized SQL queries."""

    connection: Any = None

    def __init__(self, connection: Optional[Any] = None) -> None:
        if connection is not None:
            self._conn = connection
        else:
            if InvoiceService.connection is None:
                InvoiceService.connection = DBConnection.get_connection()
            self._conn = InvoiceService.connection
        self._db = DatabaseContext(self._conn)

    @staticmethod
    def _row_to_invoice(row: dict) -> Invoice:
        vehicle = VehicleService._row_to_vehicle(row)
        customer = Customer(
            customer_id=int(row["CustomerID"]),
            first_name=str(row["FirstName"]),
            last_name=str(row["LastName"]),
            license_number=str(row["LicenseNumber"]),
            phone=str(row["Phone"]),
        )
        rental = Rental(
            rental_id=int(row["RentalID"]),
            vehicle=vehicle,
            customer=customer,
            start_date=row["StartDate"],
            expected_return_date=row["ExpectedReturnDate"],
            actual_return_date=row["ActualReturnDate"],
            daily_rate=Decimal(str(row["DailyRate"])),
        )
        return Invoice(
            invoice_id=int(row["InvoiceID"]),
            rental=rental,
            total_amount=Decimal(str(row["TotalAmount"])),
            late_fee=Decimal(str(row["LateFee"])),
            issued_date=row["IssuedDate"],
        )

    def get_invoice_by_id(self, invoice_id: int) -> Invoice:
        query = (
            "SELECT i.InvoiceID, i.RentalID, i.TotalAmount, i.LateFee, i.IssuedDate, "
            "r.VehicleID, r.CustomerID, r.StartDate, r.ExpectedReturnDate, "
            "r.ActualReturnDate, r.DailyRate, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status, "
            "c.FirstName, c.LastName, c.LicenseNumber, c.Phone "
            "FROM Invoice i "
            "JOIN Rental r ON i.RentalID = r.RentalID "
            "JOIN Vehicle v ON r.VehicleID = v.VehicleID "
            "JOIN Customer c ON r.CustomerID = c.CustomerID "
            "WHERE i.InvoiceID = %s"
        )
        row = self._db.fetch_one(query, (invoice_id,))
        if row is None:
            raise FleetFlowError(f"Invoice with ID {invoice_id} was not found.")
        return self._row_to_invoice(row)

    def get_all_invoices(self) -> List[Invoice]:
        query = (
            "SELECT i.InvoiceID, i.RentalID, i.TotalAmount, i.LateFee, i.IssuedDate, "
            "r.VehicleID, r.CustomerID, r.StartDate, r.ExpectedReturnDate, "
            "r.ActualReturnDate, r.DailyRate, "
            "v.PlateNumber, v.Category, v.Make, v.Model, v.Mileage, v.BranchID, v.Status, "
            "c.FirstName, c.LastName, c.LicenseNumber, c.Phone "
            "FROM Invoice i "
            "JOIN Rental r ON i.RentalID = r.RentalID "
            "JOIN Vehicle v ON r.VehicleID = v.VehicleID "
            "JOIN Customer c ON r.CustomerID = c.CustomerID "
            "ORDER BY i.InvoiceID"
        )
        return [self._row_to_invoice(r) for r in self._db.fetch_all(query)]

    def add_invoice(self, invoice: Invoice) -> Invoice:
        if invoice.rental is None or invoice.rental.rental_id <= 0:
            raise FleetFlowError("Invoice must reference a valid Rental.")
        query = (
            "INSERT INTO Invoice (RentalID, TotalAmount, LateFee, IssuedDate) "
            "VALUES (%s, %s, %s, %s)"
        )
        with self._db.transaction():
            _, new_id = self._db.execute(
                query,
                (
                    invoice.rental.rental_id,
                    str(invoice.total_amount),
                    str(invoice.late_fee),
                    invoice.issued_date,
                ),
            )
            invoice.invoice_id = new_id
        return invoice

    def update_invoice(self, invoice: Invoice) -> Invoice:
        if invoice.rental is None or invoice.rental.rental_id <= 0:
            raise FleetFlowError("Invoice must reference a valid Rental.")
        query = (
            "UPDATE Invoice SET RentalID = %s, TotalAmount = %s, "
            "LateFee = %s, IssuedDate = %s WHERE InvoiceID = %s"
        )
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                query,
                (
                    invoice.rental.rental_id,
                    str(invoice.total_amount),
                    str(invoice.late_fee),
                    invoice.issued_date,
                    invoice.invoice_id,
                ),
            )
            if rowcount == 0:
                existing = self._db.fetch_one(
                    "SELECT InvoiceID FROM Invoice WHERE InvoiceID = %s",
                    (invoice.invoice_id,),
                )
                if existing is None:
                    raise FleetFlowError(
                        f"Invoice with ID {invoice.invoice_id} was not found."
                    )
        return invoice

    def delete_invoice(self, invoice_id: int) -> bool:
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                "DELETE FROM Invoice WHERE InvoiceID = %s", (invoice_id,)
            )
            if rowcount == 0:
                raise FleetFlowError(f"Invoice with ID {invoice_id} was not found.")
        return True
