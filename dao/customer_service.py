"""Customer DAO interface and MySQL implementation."""

from abc import ABC, abstractmethod
from typing import Any, List, Optional

from mysql.connector import IntegrityError

from dao.database_context import DatabaseContext
from entity.customer import Customer
from exception.fleet_exceptions import FleetFlowError, InvalidLicenseError
from util.db_connection import DBConnection


class ICustomerService(ABC):
    """Abstract service contract for Customer persistence operations."""

    @abstractmethod
    def get_customer_by_id(self, customer_id: int) -> Customer:
        """Retrieve a customer by CustomerID."""

    @abstractmethod
    def get_all_customers(self) -> List[Customer]:
        """Retrieve all customers."""

    @abstractmethod
    def register_customer(self, customer: Customer) -> Customer:
        """Register a new customer after license validation."""
        return self.add_customer(customer)

    def add_customer(self, customer: Customer) -> Customer:
        """Validate license and insert a new customer."""

    @abstractmethod
    def register_customer(self, customer: Customer) -> Customer:
        """Alias for add_customer."""

    @abstractmethod
    def update_customer(self, customer: Customer) -> Customer:
        """Validate license and update an existing customer."""

    @abstractmethod
    def delete_customer(self, customer_id: int) -> bool:
        """Delete a customer by CustomerID."""


class CustomerService(ICustomerService):
    """MySQL implementation of ICustomerService using parameterized SQL queries."""

    connection: Any = None

    def __init__(self, connection: Optional[Any] = None) -> None:
        if connection is not None:
            self._conn = connection
        else:
            if CustomerService.connection is None:
                CustomerService.connection = DBConnection.get_connection()
            self._conn = CustomerService.connection
        self._db = DatabaseContext(self._conn)

    @staticmethod
    def _row_to_customer(row: dict) -> Customer:
        return Customer(
            customer_id=int(row["CustomerID"]),
            first_name=str(row["FirstName"]),
            last_name=str(row["LastName"]),
            license_number=str(row["LicenseNumber"]),
            phone=str(row["Phone"]),
        )

    def get_customer_by_id(self, customer_id: int) -> Customer:
        row = self._db.fetch_one(
            "SELECT CustomerID, FirstName, LastName, LicenseNumber, Phone "
            "FROM Customer WHERE CustomerID = %s",
            (customer_id,),
        )
        if row is None:
            raise FleetFlowError(f"Customer with ID {customer_id} was not found.")
        return self._row_to_customer(row)

    def get_all_customers(self) -> List[Customer]:
        rows = self._db.fetch_all(
            "SELECT CustomerID, FirstName, LastName, LicenseNumber, Phone "
            "FROM Customer ORDER BY CustomerID"
        )
        return [self._row_to_customer(r) for r in rows]

    def register_customer(self, customer: Customer) -> Customer:
        """Register a new customer after license validation."""
        return self.add_customer(customer)

    def add_customer(self, customer: Customer) -> Customer:
        customer.validate_license()
        existing = self._db.fetch_one(
            "SELECT CustomerID FROM Customer WHERE LicenseNumber = %s",
            (customer.license_number,),
        )
        if existing is not None:
            raise InvalidLicenseError(
                f"Duplicate license number '{customer.license_number}' is already registered."
            )

        query = (
            "INSERT INTO Customer (FirstName, LastName, LicenseNumber, Phone) "
            "VALUES (%s, %s, %s, %s)"
        )
        try:
            with self._db.transaction():
                _, new_id = self._db.execute(
                    query,
                    (
                        customer.first_name,
                        customer.last_name,
                        customer.license_number,
                        customer.phone,
                    ),
                )
                customer.customer_id = new_id
            return customer
        except FleetFlowError as exc:
            if isinstance(exc.__cause__, IntegrityError):
                raise InvalidLicenseError(
                    f"Duplicate license number '{customer.license_number}'.",
                    cause=exc.__cause__,
                ) from exc
            raise

    def update_customer(self, customer: Customer) -> Customer:
        customer.validate_license()
        duplicate = self._db.fetch_one(
            "SELECT CustomerID FROM Customer "
            "WHERE LicenseNumber = %s AND CustomerID <> %s",
            (customer.license_number, customer.customer_id),
        )
        if duplicate is not None:
            raise InvalidLicenseError(
                f"Duplicate license number '{customer.license_number}' belongs to another customer."
            )

        query = (
            "UPDATE Customer SET FirstName = %s, LastName = %s, "
            "LicenseNumber = %s, Phone = %s WHERE CustomerID = %s"
        )
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                query,
                (
                    customer.first_name,
                    customer.last_name,
                    customer.license_number,
                    customer.phone,
                    customer.customer_id,
                ),
            )
            if rowcount == 0:
                existing = self._db.fetch_one(
                    "SELECT CustomerID FROM Customer WHERE CustomerID = %s",
                    (customer.customer_id,),
                )
                if existing is None:
                    raise FleetFlowError(
                        f"Customer with ID {customer.customer_id} was not found."
                    )
        return customer

    def delete_customer(self, customer_id: int) -> bool:
        with self._db.transaction():
            rowcount, _ = self._db.execute(
                "DELETE FROM Customer WHERE CustomerID = %s", (customer_id,)
            )
            if rowcount == 0:
                raise FleetFlowError(f"Customer with ID {customer_id} was not found.")
        return True
