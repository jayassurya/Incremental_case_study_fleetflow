"""FleetFlow custom exceptions package."""

from exception.fleet_exceptions import (
    BranchTransferError,
    FleetFlowError,
    InvalidLicenseError,
    InvalidRentalPeriodError,
    MaintenanceOverdueError,
    OverdueRentalError,
    VehicleNotFoundError,
    VehicleUnavailableError,
)

__all__ = [
    "FleetFlowError",
    "VehicleUnavailableError",
    "InvalidRentalPeriodError",
    "OverdueRentalError",
    "InvalidLicenseError",
    "MaintenanceOverdueError",
    "VehicleNotFoundError",
    "BranchTransferError",
]
