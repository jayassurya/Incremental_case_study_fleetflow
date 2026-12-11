"""Customer domain entity for FleetFlow."""

import re

from exception.fleet_exceptions import InvalidLicenseError


class Customer:
    """Represents a FleetFlow rental customer."""

    _LICENSE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-]{4,29}$")

    def __init__(
        self,
        customer_id: int = 0,
        first_name: str = "",
        last_name: str = "",
        license_number: str = "",
        phone: str = "",
    ) -> None:
        self._customer_id: int = 0
        self._first_name: str = ""
        self._last_name: str = ""
        self._license_number: str = ""
        self._phone: str = ""

        self.customer_id = customer_id
        self.first_name = first_name
        self.last_name = last_name
        self.license_number = license_number
        self.phone = phone

    @property
    def customer_id(self) -> int:
        return self._customer_id

    @customer_id.setter
    def customer_id(self, value: int) -> None:
        if value < 0:
            raise ValueError("CustomerID cannot be negative.")
        self._customer_id = int(value)

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value: str) -> None:
        self._first_name = value.strip()

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value: str) -> None:
        self._last_name = value.strip()

    @property
    def full_name(self) -> str:
        return f"{self._first_name} {self._last_name}".strip()

    @property
    def license_number(self) -> str:
        return self._license_number

    @license_number.setter
    def license_number(self, value: str) -> None:
        self._license_number = value.strip()

    @property
    def phone(self) -> str:
        return self._phone

    @phone.setter
    def phone(self, value: str) -> None:
        self._phone = value.strip()

    def validate_license(self) -> bool:
        """Validate that the customer's license number is non-blank and well-formed.

        Returns:
            True if valid.

        Raises:
            InvalidLicenseError: If the license number is blank or malformed.
        """
        if not self._license_number or not self._license_number.strip():
            raise InvalidLicenseError("Driver license number cannot be blank.")
        if not self._LICENSE_PATTERN.match(self._license_number):
            raise InvalidLicenseError(
                f"Malformed driver license number '{self._license_number}'. "
                "Expected 5-30 alphanumeric characters or hyphens."
            )
        return True

    def __repr__(self) -> str:
        return (
            f"Customer(customer_id={self._customer_id}, "
            f"name='{self.full_name}', license='{self._license_number}')"
        )
