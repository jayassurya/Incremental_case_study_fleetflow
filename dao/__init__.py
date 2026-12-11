"""FleetFlow DAO, analytics, and concurrency package."""

from dao.branche_service import BrancheService, IBrancheService
from dao.concurrency_manager import ConcurrencyManager, ConcurrencyScenarioResult
from dao.customer_service import CustomerService, ICustomerService
from dao.database_context import DatabaseContext
from dao.invoice_service import IInvoiceService, InvoiceService
from dao.maintenance_log_service import IMaintenanceLogService, MaintenanceLogService
from dao.rental_service import IRentalService, RentalService
from dao.report_generator import ReportGenerator
from dao.vehicle_service import IVehicleService, VehicleService

__all__ = [
    "DatabaseContext",
    "IVehicleService",
    "VehicleService",
    "IBrancheService",
    "BrancheService",
    "ICustomerService",
    "CustomerService",
    "IRentalService",
    "RentalService",
    "IMaintenanceLogService",
    "MaintenanceLogService",
    "IInvoiceService",
    "InvoiceService",
    "ReportGenerator",
    "ConcurrencyManager",
    "ConcurrencyScenarioResult",
]
