"""FleetFlow domain entities package."""

from entity.branch import Branch
from entity.customer import Customer
from entity.invoice import Invoice
from entity.maintenance_log import MaintenanceLog
from entity.money import Money
from entity.rental import Rental
from entity.vehicle import Car, Van, Vehicle

__all__ = [
    "Money",
    "Vehicle",
    "Car",
    "Van",
    "Customer",
    "Branch",
    "Rental",
    "MaintenanceLog",
    "Invoice",
]
