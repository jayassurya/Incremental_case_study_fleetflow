"""Custom domain exceptions for the FleetFlow Vehicle Rental and Logistics System."""

from typing import Optional


class FleetFlowError(Exception):
    """Base exception for all FleetFlow domain and persistence errors."""

    def __init__(self, message: str, cause: Optional[BaseException] = None) -> None:
        super().__init__(message)
        if cause is not None:
            self.__cause__ = cause


class VehicleUnavailableError(FleetFlowError):
    """Raised when attempting to rent a vehicle whose status is not 'Available'."""


class InvalidRentalPeriodError(FleetFlowError):
    """Raised when a rental's expected return date is on or before its start date."""


class OverdueRentalError(FleetFlowError):
    """Raised when a customer has an unresolved overdue rental."""


class InvalidLicenseError(FleetFlowError):
    """Raised when a customer's driver license number is blank, malformed, or duplicate."""


class MaintenanceOverdueError(FleetFlowError):
    """Raised when a vehicle exceeds mileage or maintenance thresholds prior to rental."""


class VehicleNotFoundError(FleetFlowError):
    """Raised when a lookup for a given VehicleID yields no matching record."""


class BranchTransferError(FleetFlowError):
    """Raised when attempting to transfer a vehicle that is currently on an open rental."""
