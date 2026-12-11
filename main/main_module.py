"""Menu-driven console application for FleetFlow Vehicle Rental and Logistics System."""

from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Sequence

from dao.branche_service import BrancheService
from dao.concurrency_manager import ConcurrencyManager, ConcurrencyScenarioResult
from dao.customer_service import CustomerService
from dao.invoice_service import InvoiceService
from dao.maintenance_log_service import MaintenanceLogService
from dao.rental_service import RentalService
from dao.report_generator import ReportGenerator
from dao.vehicle_service import VehicleService
from entity.branch import Branch
from entity.customer import Customer
from entity.invoice import Invoice
from entity.maintenance_log import MaintenanceLog
from entity.money import Money
from entity.rental import Rental
from entity.vehicle import Car, Van, Vehicle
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
from util.db_connection import DBConnection


class MainModule:
    """Crash-proof menu-driven console controller for FleetFlow."""

    _DATE_FORMAT = "%Y-%m-%d %H:%M"

    def __init__(
        self,
        vehicle_service: Optional[VehicleService] = None,
        branche_service: Optional[BrancheService] = None,
        customer_service: Optional[CustomerService] = None,
        rental_service: Optional[RentalService] = None,
        maintenance_service: Optional[MaintenanceLogService] = None,
        invoice_service: Optional[InvoiceService] = None,
    ) -> None:
        self._vehicle_service = vehicle_service
        self._branche_service = branche_service
        self._customer_service = customer_service
        self._rental_service = rental_service
        self._maintenance_service = maintenance_service
        self._invoice_service = invoice_service
        self._concurrency_manager = ConcurrencyManager()

    # ------------------------------------------------------------------
    # Lazy service accessors
    # ------------------------------------------------------------------
    def _vehicles(self) -> VehicleService:
        if self._vehicle_service is None:
            self._vehicle_service = VehicleService()
        return self._vehicle_service

    def _branches(self) -> BrancheService:
        if self._branche_service is None:
            self._branche_service = BrancheService()
        return self._branche_service

    def _customers(self) -> CustomerService:
        if self._customer_service is None:
            self._customer_service = CustomerService()
        return self._customer_service

    def _rentals(self) -> RentalService:
        if self._rental_service is None:
            self._rental_service = RentalService()
        return self._rental_service

    def _maintenance(self) -> MaintenanceLogService:
        if self._maintenance_service is None:
            self._maintenance_service = MaintenanceLogService()
        return self._maintenance_service

    def _invoices(self) -> InvoiceService:
        if self._invoice_service is None:
            self._invoice_service = InvoiceService()
        return self._invoice_service

    # ------------------------------------------------------------------
    # Console input/output helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _prompt_non_empty(label: str) -> str:
        while True:
            raw = input(f"{label}: ").strip()
            if raw:
                return raw
            print("  [!] Input cannot be blank. Please try again.")

    @staticmethod
    def _prompt_int(label: str, min_value: Optional[int] = None) -> int:
        while True:
            raw = input(f"{label}: ").strip()
            try:
                value = int(raw)
                if min_value is not None and value < min_value:
                    print(f"  [!] Value must be >= {min_value}.")
                    continue
                return value
            except ValueError:
                print("  [!] Invalid integer. Please try again.")

    @staticmethod
    def _prompt_decimal(label: str, min_value: Optional[Decimal] = None) -> Decimal:
        while True:
            raw = input(f"{label}: ").strip()
            try:
                value = Decimal(raw)
                if min_value is not None and value < min_value:
                    print(f"  [!] Value must be >= {min_value}.")
                    continue
                return value
            except (InvalidOperation, ValueError):
                print("  [!] Invalid decimal number. Please try again.")

    @classmethod
    def _prompt_datetime(cls, label: str, default_now: bool = False) -> datetime:
        hint = " (YYYY-MM-DD HH:MM, blank=now)" if default_now else " (YYYY-MM-DD HH:MM)"
        while True:
            raw = input(f"{label}{hint}: ").strip()
            if not raw and default_now:
                return datetime.now()
            for fmt in (cls._DATE_FORMAT, "%Y-%m-%d"):
                try:
                    return datetime.strptime(raw, fmt)
                except ValueError:
                    continue
            print("  [!] Invalid date format. Use YYYY-MM-DD HH:MM or YYYY-MM-DD.")

    @staticmethod
    def _print_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
        if not rows:
            print("  (No records found.)")
            return
        str_rows = [[str(cell) for cell in row] for row in rows]
        widths = [
            max(len(str(h)), *(len(r[idx]) for r in str_rows))
            for idx, h in enumerate(headers)
        ]
        sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
        header_line = "| " + " | ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers)) + " |"
        print(sep)
        print(header_line)
        print(sep)
        for row in str_rows:
            print("| " + " | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) + " |")
        print(sep)

    def _safe_execute(self, action: Callable[[], None]) -> None:
        try:
            action()
        except (
            VehicleUnavailableError,
            InvalidRentalPeriodError,
            OverdueRentalError,
            InvalidLicenseError,
            MaintenanceOverdueError,
            VehicleNotFoundError,
            BranchTransferError,
        ) as exc:
            print(f"\n  [Domain Error - {exc.__class__.__name__}] {exc}")
        except FleetFlowError as exc:
            print(f"\n  [FleetFlow Error] {exc}")
            if exc.__cause__:
                print(f"    Root cause: {exc.__cause__}")
        except ValueError as exc:
            print(f"\n  [Validation Error] {exc}")

    # ------------------------------------------------------------------
    # Menu 1: Vehicle Operations
    # ------------------------------------------------------------------
    def _vehicle_menu(self) -> None:
        while True:
            print("\n--- Vehicle Operations ---")
            print("1. List All Vehicles")
            print("2. Find Vehicle by ID")
            print("3. Add Vehicle")
            print("4. Update Vehicle")
            print("5. Delete Vehicle")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_vehicles,
                "2": self._find_vehicle,
                "3": self._add_vehicle,
                "4": self._update_vehicle,
                "5": self._delete_vehicle,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_vehicles(self) -> None:
        vehicles = self._vehicles().get_all_vehicles()
        rows = [
            [
                v.vehicle_id,
                v.plate_number,
                v.category,
                f"{v.make} {v.model}",
                f"{v.mileage:,}",
                v.branch_id,
                v.status,
                f"${v.calculate_daily_rate():.2f}",
            ]
            for v in vehicles
        ]
        self._print_table(
            ["ID", "Plate", "Category", "Make & Model", "Mileage", "Branch", "Status", "Daily Rate"],
            rows,
        )

    def _find_vehicle(self) -> None:
        vid = self._prompt_int("VehicleID", min_value=1)
        v = self._vehicles().get_vehicle_by_id(vid)
        self._print_table(
            ["ID", "Plate", "Category", "Make & Model", "Mileage", "Branch", "Status", "Daily Rate"],
            [[v.vehicle_id, v.plate_number, v.category, f"{v.make} {v.model}", v.mileage, v.branch_id, v.status, f"${v.calculate_daily_rate():.2f}"]],
        )

    def _add_vehicle(self) -> None:
        plate = self._prompt_non_empty("Plate Number")
        category = self._prompt_non_empty("Category (Car/Van)")
        make = self._prompt_non_empty("Make")
        model = self._prompt_non_empty("Model")
        mileage = self._prompt_int("Mileage (km)", min_value=0)
        branch_id = self._prompt_int("BranchID", min_value=1)
        status = input("Status (default Available): ").strip() or "Available"
        cls = Van if "van" in category.lower() else Car
        vehicle = cls(
            plate_number=plate,
            category=category,
            make=make,
            model=model,
            mileage=mileage,
            branch_id=branch_id,
            status=status,
        )
        created = self._vehicles().add_vehicle(vehicle)
        print(f"  [+] Vehicle created with VehicleID={created.vehicle_id}.")

    def _update_vehicle(self) -> None:
        vid = self._prompt_int("VehicleID to update", min_value=1)
        v = self._vehicles().get_vehicle_by_id(vid)
        v.plate_number = input(f"Plate [{v.plate_number}]: ").strip() or v.plate_number
        v.make = input(f"Make [{v.make}]: ").strip() or v.make
        v.model = input(f"Model [{v.model}]: ").strip() or v.model
        new_mileage_raw = input(f"Mileage [{v.mileage}]: ").strip()
        if new_mileage_raw:
            v.record_mileage(int(new_mileage_raw))
        new_branch_raw = input(f"BranchID [{v.branch_id}]: ").strip()
        if new_branch_raw:
            v.branch_id = int(new_branch_raw)
        v.status = input(f"Status [{v.status}]: ").strip() or v.status
        self._vehicles().update_vehicle(v)
        print(f"  [+] Vehicle {vid} updated.")

    def _delete_vehicle(self) -> None:
        vid = self._prompt_int("VehicleID to delete", min_value=1)
        self._vehicles().delete_vehicle(vid)
        print(f"  [+] Vehicle {vid} deleted.")

    # ------------------------------------------------------------------
    # Menu 2: Branch Operations
    # ------------------------------------------------------------------
    def _branch_menu(self) -> None:
        while True:
            print("\n--- Branch Operations ---")
            print("1. List All Branches")
            print("2. Find Branch by ID")
            print("3. Add Branch")
            print("4. Update Branch")
            print("5. Delete Branch")
            print("6. Transfer Vehicle Between Branches")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_branches,
                "2": self._find_branch,
                "3": self._add_branch,
                "4": self._update_branch,
                "5": self._delete_branch,
                "6": self._transfer_branch_vehicle,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_branches(self) -> None:
        branches = self._branches().get_all_branches()
        rows = [
            [b.branch_id, b.branch_name, b.city, len(b.fleet), len(b.get_available_vehicles())]
            for b in branches
        ]
        self._print_table(["ID", "Branch Name", "City", "Fleet Size", "Available"], rows)

    def _find_branch(self) -> None:
        bid = self._prompt_int("BranchID", min_value=1)
        b = self._branches().get_branche_by_id(bid)
        self._print_table(
            ["ID", "Branch Name", "City", "Fleet Size", "Available"],
            [[b.branch_id, b.branch_name, b.city, len(b.fleet), len(b.get_available_vehicles())]],
        )

    def _add_branch(self) -> None:
        name = self._prompt_non_empty("Branch Name")
        city = self._prompt_non_empty("City")
        created = self._branches().add_branche(Branch(branch_name=name, city=city))
        print(f"  [+] Branch created with BranchID={created.branch_id}.")

    def _update_branch(self) -> None:
        bid = self._prompt_int("BranchID to update", min_value=1)
        b = self._branches().get_branche_by_id(bid)
        b.branch_name = input(f"Branch Name [{b.branch_name}]: ").strip() or b.branch_name
        b.city = input(f"City [{b.city}]: ").strip() or b.city
        self._branches().update_branche(b)
        print(f"  [+] Branch {bid} updated.")

    def _delete_branch(self) -> None:
        bid = self._prompt_int("BranchID to delete", min_value=1)
        self._branches().delete_branche(bid)
        print(f"  [+] Branch {bid} deleted.")

    def _transfer_branch_vehicle(self) -> None:
        vid = self._prompt_int("VehicleID to transfer", min_value=1)
        to_bid = self._prompt_int("Destination BranchID", min_value=1)
        v = self._branches().transfer_vehicle(vid, to_bid)
        print(f"  [+] Vehicle {v.vehicle_id} ({v.plate_number}) transferred to Branch {v.branch_id}.")

    # ------------------------------------------------------------------
    # Menu 3: Customer Operations
    # ------------------------------------------------------------------
    def _customer_menu(self) -> None:
        while True:
            print("\n--- Customer Operations ---")
            print("1. List All Customers")
            print("2. Find Customer by ID")
            print("3. Add Customer")
            print("4. Update Customer")
            print("5. Delete Customer")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_customers,
                "2": self._find_customer,
                "3": self._add_customer,
                "4": self._update_customer,
                "5": self._delete_customer,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_customers(self) -> None:
        customers = self._customers().get_all_customers()
        rows = [
            [c.customer_id, c.first_name, c.last_name, c.license_number, c.phone]
            for c in customers
        ]
        self._print_table(["ID", "First Name", "Last Name", "License Number", "Phone"], rows)

    def _find_customer(self) -> None:
        cid = self._prompt_int("CustomerID", min_value=1)
        c = self._customers().get_customer_by_id(cid)
        self._print_table(
            ["ID", "First Name", "Last Name", "License Number", "Phone"],
            [[c.customer_id, c.first_name, c.last_name, c.license_number, c.phone]],
        )

    def _add_customer(self) -> None:
        first = self._prompt_non_empty("First Name")
        last = self._prompt_non_empty("Last Name")
        lic = self._prompt_non_empty("License Number")
        phone = self._prompt_non_empty("Phone")
        created = self._customers().add_customer(
            Customer(first_name=first, last_name=last, license_number=lic, phone=phone)
        )
        print(f"  [+] Customer created with CustomerID={created.customer_id}.")

    def _update_customer(self) -> None:
        cid = self._prompt_int("CustomerID to update", min_value=1)
        c = self._customers().get_customer_by_id(cid)
        c.first_name = input(f"First Name [{c.first_name}]: ").strip() or c.first_name
        c.last_name = input(f"Last Name [{c.last_name}]: ").strip() or c.last_name
        c.license_number = input(f"License [{c.license_number}]: ").strip() or c.license_number
        c.phone = input(f"Phone [{c.phone}]: ").strip() or c.phone
        self._customers().update_customer(c)
        print(f"  [+] Customer {cid} updated.")

    def _delete_customer(self) -> None:
        cid = self._prompt_int("CustomerID to delete", min_value=1)
        self._customers().delete_customer(cid)
        print(f"  [+] Customer {cid} deleted.")

    # ------------------------------------------------------------------
    # Menu 4: Rental Operations
    # ------------------------------------------------------------------
    def _rental_menu(self) -> None:
        while True:
            print("\n--- Rental Operations ---")
            print("1. List All Rentals (latest 25)")
            print("2. Find Rental by ID")
            print("3. Create New Rental")
            print("4. Close Rental & Generate Invoice")
            print("5. Update Rental")
            print("6. Delete Rental")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_rentals,
                "2": self._find_rental,
                "3": self._create_rental,
                "4": self._close_rental,
                "5": self._update_rental,
                "6": self._delete_rental,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_rentals(self) -> None:
        rentals = self._rentals().get_all_rentals()[-25:]
        rows = [
            [
                r.rental_id,
                r.vehicle.plate_number if r.vehicle else "-",
                r.customer.full_name if r.customer else "-",
                r.start_date.strftime(self._DATE_FORMAT) if r.start_date else "-",
                r.expected_return_date.strftime(self._DATE_FORMAT) if r.expected_return_date else "-",
                r.actual_return_date.strftime(self._DATE_FORMAT) if r.actual_return_date else "OPEN",
                f"${r.daily_rate:.2f}",
                "YES" if r.is_overdue() else "NO",
            ]
            for r in rentals
        ]
        self._print_table(
            ["ID", "Vehicle", "Customer", "Start", "Expected", "Actual", "Rate", "Overdue"],
            rows,
        )

    def _find_rental(self) -> None:
        rid = self._prompt_int("RentalID", min_value=1)
        r = self._rentals().get_rental_by_id(rid)
        self._print_table(
            ["ID", "Vehicle", "Customer", "Start", "Expected", "Actual", "Rate", "Overdue"],
            [[
                r.rental_id,
                r.vehicle.plate_number if r.vehicle else "-",
                r.customer.full_name if r.customer else "-",
                r.start_date.strftime(self._DATE_FORMAT) if r.start_date else "-",
                r.expected_return_date.strftime(self._DATE_FORMAT) if r.expected_return_date else "-",
                r.actual_return_date.strftime(self._DATE_FORMAT) if r.actual_return_date else "OPEN",
                f"${r.daily_rate:.2f}",
                "YES" if r.is_overdue() else "NO",
            ]],
        )

    def _create_rental(self) -> None:
        vid = self._prompt_int("VehicleID", min_value=1)
        cid = self._prompt_int("CustomerID", min_value=1)
        start = self._prompt_datetime("Start Date", default_now=True)
        expected = self._prompt_datetime("Expected Return Date")
        rate_raw = input("Daily Rate (blank = auto polymorphic rate): ").strip()
        rate = Decimal(rate_raw) if rate_raw else Decimal("0.00")

        rental = Rental(
            vehicle=Car(vehicle_id=vid),
            customer=Customer(customer_id=cid, license_number="TEMP-CHECK"),
            start_date=start,
            expected_return_date=expected,
            daily_rate=rate,
        )
        created = self._rentals().create_rental(rental)
        print(
            f"  [+] Rental created with RentalID={created.rental_id}, "
            f"DailyRate=${created.daily_rate:.2f}."
        )

    def _close_rental(self) -> None:
        rid = self._prompt_int("RentalID to close", min_value=1)
        ret_date = self._prompt_datetime("Actual Return Date", default_now=True)
        invoice = self._rentals().close_rental(rid, ret_date)
        print(
            f"  [+] Rental {rid} closed. InvoiceID={invoice.invoice_id}, "
            f"Total={invoice.total_money}, LateFee={invoice.late_fee_money}."
        )

    def _update_rental(self) -> None:
        rid = self._prompt_int("RentalID to update", min_value=1)
        r = self._rentals().get_rental_by_id(rid)
        exp_raw = input(
            f"New Expected Return Date [{r.expected_return_date.strftime(self._DATE_FORMAT) if r.expected_return_date else ''}] (blank=keep): "
        ).strip()
        if exp_raw:
            parsed_exp = None
            for fmt in (self._DATE_FORMAT, "%Y-%m-%d"):
                try:
                    parsed_exp = datetime.strptime(exp_raw, fmt)
                    break
                except ValueError:
                    continue
            if parsed_exp is None:
                raise ValueError("Invalid date format. Use YYYY-MM-DD HH:MM or YYYY-MM-DD.")
            r.expected_return_date = parsed_exp
        rate_raw = input(f"Daily Rate [{r.daily_rate}]: ").strip()
        if rate_raw:
            r.daily_rate = Decimal(rate_raw)
        self._rentals().update_rental(r)
        print(f"  [+] Rental {rid} updated.")

    def _delete_rental(self) -> None:
        rid = self._prompt_int("RentalID to delete", min_value=1)
        self._rentals().delete_rental(rid)
        print(f"  [+] Rental {rid} deleted.")

    # ------------------------------------------------------------------
    # Menu 5: Maintenance Log Operations
    # ------------------------------------------------------------------
    def _maintenance_menu(self) -> None:
        while True:
            print("\n--- Maintenance Log Operations ---")
            print("1. List All Maintenance Logs")
            print("2. Find Maintenance Log by ID")
            print("3. Add Maintenance Log")
            print("4. Update Maintenance Log")
            print("5. Delete Maintenance Log")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_maintenance,
                "2": self._find_maintenance,
                "3": self._add_maintenance,
                "4": self._update_maintenance,
                "5": self._delete_maintenance,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_maintenance(self) -> None:
        logs = self._maintenance().get_all_maintenance_logs()
        rows = [
            [
                lg.log_id,
                lg.vehicle.plate_number if lg.vehicle else "-",
                lg.service_date.strftime(self._DATE_FORMAT) if lg.service_date else "-",
                lg.description,
                f"${lg.cost:.2f}",
            ]
            for lg in logs
        ]
        self._print_table(["LogID", "Vehicle", "Service Date", "Description", "Cost"], rows)

    def _find_maintenance(self) -> None:
        lid = self._prompt_int("LogID", min_value=1)
        lg = self._maintenance().get_maintenance_log_by_id(lid)
        self._print_table(
            ["LogID", "Vehicle", "Service Date", "Description", "Cost"],
            [[lg.log_id, lg.vehicle.plate_number if lg.vehicle else "-", lg.service_date, lg.description, f"${lg.cost:.2f}"]],
        )

    def _add_maintenance(self) -> None:
        vid = self._prompt_int("VehicleID", min_value=1)
        service_date = self._prompt_datetime("Service Date", default_now=True)
        desc = self._prompt_non_empty("Description")
        cost = self._prompt_decimal("Cost", min_value=Decimal("0.00"))
        log = MaintenanceLog(
            vehicle=Car(vehicle_id=vid),
            service_date=service_date,
            description=desc,
            cost=cost,
        )
        created = self._maintenance().add_maintenance_log(log)
        print(f"  [+] MaintenanceLog created with LogID={created.log_id}.")

    def _update_maintenance(self) -> None:
        lid = self._prompt_int("LogID to update", min_value=1)
        lg = self._maintenance().get_maintenance_log_by_id(lid)
        lg.description = input(f"Description [{lg.description}]: ").strip() or lg.description
        cost_raw = input(f"Cost [{lg.cost}]: ").strip()
        if cost_raw:
            lg.cost = Decimal(cost_raw)
        self._maintenance().update_maintenance_log(lg)
        print(f"  [+] MaintenanceLog {lid} updated.")

    def _delete_maintenance(self) -> None:
        lid = self._prompt_int("LogID to delete", min_value=1)
        self._maintenance().delete_maintenance_log(lid)
        print(f"  [+] MaintenanceLog {lid} deleted.")

    # ------------------------------------------------------------------
    # Menu 6: Invoice Operations
    # ------------------------------------------------------------------
    def _invoice_menu(self) -> None:
        while True:
            print("\n--- Invoice Operations ---")
            print("1. List All Invoices")
            print("2. Find Invoice by ID")
            print("3. Add Invoice")
            print("4. Update Invoice")
            print("5. Delete Invoice")
            print("0. Back to Main Menu")
            choice = input("Select option: ").strip()
            if choice == "0":
                return
            actions: Dict[str, Callable[[], None]] = {
                "1": self._list_invoices,
                "2": self._find_invoice,
                "3": self._add_invoice,
                "4": self._update_invoice,
                "5": self._delete_invoice,
            }
            handler = actions.get(choice)
            if handler:
                self._safe_execute(handler)
            else:
                print("  [!] Invalid selection.")

    def _list_invoices(self) -> None:
        invoices = self._invoices().get_all_invoices()
        rows = [
            [
                inv.invoice_id,
                inv.rental.rental_id if inv.rental else "-",
                inv.rental.customer.full_name if (inv.rental and inv.rental.customer) else "-",
                str(inv.total_money),
                str(inv.late_fee_money),
                inv.issued_date.strftime(self._DATE_FORMAT) if inv.issued_date else "-",
            ]
            for inv in invoices
        ]
        self._print_table(["InvoiceID", "RentalID", "Customer", "Total", "Late Fee", "Issued Date"], rows)

    def _find_invoice(self) -> None:
        iid = self._prompt_int("InvoiceID", min_value=1)
        inv = self._invoices().get_invoice_by_id(iid)
        self._print_table(
            ["InvoiceID", "RentalID", "Customer", "Total", "Late Fee", "Issued Date"],
            [[
                inv.invoice_id,
                inv.rental.rental_id if inv.rental else "-",
                inv.rental.customer.full_name if (inv.rental and inv.rental.customer) else "-",
                str(inv.total_money),
                str(inv.late_fee_money),
                inv.issued_date,
            ]],
        )

    def _add_invoice(self) -> None:
        rid = self._prompt_int("RentalID", min_value=1)
        total = self._prompt_decimal("Total Amount", min_value=Decimal("0.00"))
        late_fee = self._prompt_decimal("Late Fee", min_value=Decimal("0.00"))
        issued = self._prompt_datetime("Issued Date", default_now=True)
        inv = Invoice(
            rental=Rental(rental_id=rid),
            total_amount=total,
            late_fee=late_fee,
            issued_date=issued,
        )
        created = self._invoices().add_invoice(inv)
        print(f"  [+] Invoice created with InvoiceID={created.invoice_id}.")

    def _update_invoice(self) -> None:
        iid = self._prompt_int("InvoiceID to update", min_value=1)
        inv = self._invoices().get_invoice_by_id(iid)
        total_raw = input(f"Total Amount [{inv.total_amount}]: ").strip()
        if total_raw:
            inv.total_amount = Decimal(total_raw)
        fee_raw = input(f"Late Fee [{inv.late_fee}]: ").strip()
        if fee_raw:
            inv.late_fee = Decimal(fee_raw)
        self._invoices().update_invoice(inv)
        print(f"  [+] Invoice {iid} updated.")

    def _delete_invoice(self) -> None:
        iid = self._prompt_int("InvoiceID to delete", min_value=1)
        self._invoices().delete_invoice(iid)
        print(f"  [+] Invoice {iid} deleted.")

    # ------------------------------------------------------------------
    # Menu 7: Domain & OOP Operations Demo
    # ------------------------------------------------------------------
    def _oop_demo(self) -> None:
        print("\n=== Domain & OOP Operations Demo ===")
        car_compact = Car(101, "DEMO-C1", "Car", "Toyota", "Corolla", 15000, 1, "Available", seating_capacity=4)
        car_suv = Car(102, "DEMO-C2", "Car", "Honda", "Pilot", 21000, 1, "Available", seating_capacity=7)
        van_cargo = Van(103, "DEMO-V1", "Van", "Ford", "Transit 250", 32000, 1, "Available", cargo_volume_m3=12.0)

        fleet: List[Vehicle] = [car_compact, car_suv, van_cargo]
        print("\n1. Runtime Polymorphism (calling calculate_daily_rate() across Vehicle list):")
        rate_rows = [
            [v.vehicle_id, v.__class__.__name__, v.plate_number, f"{v.make} {v.model}", str(Money(v.calculate_daily_rate()))]
            for v in fleet
        ]
        self._print_table(["ID", "Type", "Plate", "Vehicle", "Polymorphic Rate"], rate_rows)

        print("\n2. Odometer Mileage Recording & Decreasing Rejection:")
        car_compact.record_mileage(15450)
        print(f"  [+] Recorded valid mileage increase -> {car_compact.mileage} km")
        try:
            car_compact.record_mileage(14000)
        except ValueError as exc:
            print(f"  [+] Rejected decreasing mileage as expected -> {exc}")

        print("\n3. Branch Composition & Atomic Vehicle Transfer:")
        north = Branch(1, "North Metro Hub", "Seattle", [car_compact, van_cargo])
        south = Branch(2, "South Logistics Center", "Austin", [])
        print(f"  Before transfer -> North fleet: {len(north.fleet)}, South fleet: {len(south.fleet)}")
        north.transfer_vehicle(van_cargo, south)
        print(f"  After transfer  -> North fleet: {len(north.fleet)}, South fleet: {len(south.fleet)}, Van branch_id={van_cargo.branch_id}")

        car_compact.mark_unavailable("Rented")
        try:
            north.transfer_vehicle(car_compact, south)
        except BranchTransferError as exc:
            print(f"  [+] Blocked open-rental transfer as expected -> {exc}")

    # ------------------------------------------------------------------
    # Sample dataset fallback for offline Reports/Concurrency demos
    # ------------------------------------------------------------------
    @staticmethod
    def _build_sample_data() -> Dict[str, Any]:
        now = datetime.now()
        c1 = Car(1, "FF-1001", "Car", "Toyota", "Camry", 18450, 1, "Available")
        c2 = Car(2, "FF-1002", "Car", "Honda", "Accord", 54200, 2, "Available")
        v1 = Van(3, "FF-1003", "Van", "Ford", "Transit 250", 31200, 1, "Rented", cargo_volume_m3=11.0)
        v2 = Van(4, "FF-1004", "Van", "RAM", "ProMaster", 72400, 3, "Maintenance", cargo_volume_m3=14.0)

        b1 = Branch(1, "North Metro Hub", "Seattle", [c1, v1])
        b2 = Branch(2, "South Logistics Center", "Austin", [c2])
        b3 = Branch(3, "East Coast Depot", "Boston", [v2])

        cu1 = Customer(1, "Aarav", "Mehta", "DL-WA-884120", "+1-206-555-0101")
        cu2 = Customer(2, "Sophia", "Chen", "DL-TX-902341", "+1-512-555-0102")

        r1 = Rental(1, c1, cu1, now - timedelta(days=12), now - timedelta(days=8), now - timedelta(days=8), Decimal("57.50"))
        r2 = Rental(2, c1, cu2, now - timedelta(days=6), now - timedelta(days=2), now - timedelta(days=1), Decimal("57.50"))
        r3 = Rental(3, v1, cu2, now - timedelta(days=9), now - timedelta(days=3), None, Decimal("123.50"))
        r4 = Rental(4, c2, cu1, now - timedelta(days=4), now - timedelta(days=1), now - timedelta(days=1), Decimal("57.50"))

        inv1 = Invoice(1, r1, Decimal("230.00"), Decimal("0.00"), now - timedelta(days=8))
        inv2 = Invoice(2, r2, Decimal("316.25"), Decimal("86.25"), now - timedelta(days=1))
        inv3 = Invoice(3, r4, Decimal("172.50"), Decimal("0.00"), now - timedelta(days=1))

        logs = {
            4: [MaintenanceLog(1, v2, now - timedelta(days=220), "Overdue engine service", Decimal("450.00"))],
            1: [MaintenanceLog(2, c1, now - timedelta(days=30), "Routine oil change", Decimal("95.00"))],
        }
        return {
            "branches": [b1, b2, b3],
            "fleet": [c1, c2, v1, v2],
            "rentals": [r1, r2, r3, r4],
            "invoices": [inv1, inv2, inv3],
            "logs_by_vehicle": logs,
        }

    def _load_analytics_dataset(self) -> Dict[str, Any]:
        try:
            branches = self._branches().get_all_branches()
            fleet = self._vehicles().get_all_vehicles()
            rentals = self._rentals().get_all_rentals()
            invoices = self._invoices().get_all_invoices()
            logs = self._maintenance().get_all_maintenance_logs()
            logs_by_vehicle: Dict[int, List[MaintenanceLog]] = {}
            for lg in logs:
                if lg.vehicle is not None:
                    logs_by_vehicle.setdefault(lg.vehicle.vehicle_id, []).append(lg)
            return {
                "source": "MySQL FleetFlowDB",
                "branches": branches,
                "fleet": fleet,
                "rentals": rentals,
                "invoices": invoices,
                "logs_by_vehicle": logs_by_vehicle,
            }
        except FleetFlowError as exc:
            print(f"  [Info] Live DB unavailable ({exc}). Using sample in-memory dataset for preview.")
            sample = self._build_sample_data()
            sample["source"] = "Sample In-Memory Dataset"
            return sample

    # ------------------------------------------------------------------
    # Menu 8: Fleet Reports
    # ------------------------------------------------------------------
    def _reports_menu(self) -> None:
        data = self._load_analytics_dataset()
        rentals: List[Rental] = data["rentals"]
        invoices: List[Invoice] = data["invoices"]
        fleet: List[Vehicle] = data["fleet"]

        print(f"\n=== FleetFlow Analytics Reports ({data['source']}) ===")

        print("\n1. Most Rented Vehicles (Top 5)")
        top_v = ReportGenerator.get_most_rented_vehicles(rentals, top_n=5)
        self._print_table(
            ["VehicleID", "Plate", "Make & Model", "Category", "Rentals"],
            [[r["vehicle_id"], r["plate_number"], r["make_model"], r["category"], r["rental_count"]] for r in top_v],
        )

        print("\n2. Overdue Rentals")
        overdue = ReportGenerator.get_overdue_rentals(rentals)
        self._print_table(
            ["RentalID", "Plate", "Customer", "Expected Return", "Est. Late Fee"],
            [
                [
                    r.rental_id,
                    r.vehicle.plate_number if r.vehicle else "-",
                    r.customer.full_name if r.customer else "-",
                    r.expected_return_date.strftime(self._DATE_FORMAT) if r.expected_return_date else "-",
                    f"${r.calculate_late_fee():.2f}",
                ]
                for r in overdue
            ],
        )

        print("\n3. Monthly Revenue by Branch")
        monthly = ReportGenerator.get_monthly_revenue_by_branch(invoices)
        m_rows = [
            [month, branch_id, f"${amount:.2f}"]
            for month, branch_map in monthly.items()
            for branch_id, amount in branch_map.items()
        ]
        self._print_table(["Month", "BranchID", "Revenue"], m_rows)

        print("\n4. Average Rental Duration by Category")
        avg_dur = ReportGenerator.get_average_rental_duration_by_category(rentals)
        self._print_table(
            ["Category", "Avg Duration (days)"],
            [[cat, f"{days:.2f}"] for cat, days in avg_dur.items()],
        )

        print("\n5. Vehicles Due for Maintenance (Threshold >= 50,000 km)")
        due_v = ReportGenerator.get_vehicles_due_for_maintenance(fleet, mileage_threshold=50000)
        self._print_table(
            ["VehicleID", "Plate", "Make & Model", "Mileage", "Status"],
            [[v.vehicle_id, v.plate_number, f"{v.make} {v.model}", f"{v.mileage:,}", v.status] for v in due_v],
        )

        print("\n6. Top Spending Customers (Top 5)")
        top_c = ReportGenerator.get_top_spending_customers(invoices, top_n=5)
        self._print_table(
            ["CustomerID", "Customer Name", "Invoices", "Total Spent"],
            [[c["customer_id"], c["customer_name"], c["invoice_count"], f"${c['total_spent']:.2f}"] for c in top_c],
        )

    # ------------------------------------------------------------------
    # Menu 9: Concurrency Scenarios Demo
    # ------------------------------------------------------------------
    def _concurrency_demo(self) -> None:
        data = self._load_analytics_dataset()
        branches: List[Branch] = data["branches"]
        fleet: List[Vehicle] = data["fleet"]
        rentals: List[Rental] = data["rentals"]
        invoices: List[Invoice] = data["invoices"]
        logs_map: Dict[int, List[MaintenanceLog]] = data["logs_by_vehicle"]

        print(f"\n=== Concurrency Scenarios Benchmark ({data['source']}) ===")
        results: List[ConcurrencyScenarioResult] = [
            self._concurrency_manager.run_parallel_fleet_availability_refresh(branches),
            self._concurrency_manager.run_bulk_overdue_scan_and_invoice_queueing(branches, rentals),
            self._concurrency_manager.run_nightly_maintenance_sweep(fleet, logs_map),
            self._concurrency_manager.run_branch_manager_dashboard_load(
                branches[0], rentals, invoices
            )
            if branches
            else ConcurrencyScenarioResult(
                "Branch Manager Dashboard Concurrent Load",
                datetime.now(),
                datetime.now(),
                0.0,
                0.0,
                1.0,
                1,
                0,
                {"note": "No branches available"},
            ),
        ]

        rows = [
            [
                res.scenario_name,
                res.started_at.strftime("%H:%M:%S.%f")[:-3],
                res.completed_at.strftime("%H:%M:%S.%f")[:-3],
                res.worker_count,
                res.items_processed,
                f"{res.sequential_duration_ms:.2f} ms",
                f"{res.concurrent_duration_ms:.2f} ms",
                f"{res.speedup_factor:.2f}x",
            ]
            for res in results
        ]
        self._print_table(
            ["Scenario", "Started", "Completed", "Workers", "Items", "Sequential", "Concurrent", "Speedup"],
            rows,
        )
        for res in results:
            print(f"  * {res.scenario_name} summary: {res.summary}")

    # ------------------------------------------------------------------
    # Main Loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Start the interactive FleetFlow console menu loop."""
        print("============================================================")
        print("   FleetFlow - Vehicle Rental and Logistics System (CLI)")
        print("============================================================")
        menu_handlers: Dict[str, Callable[[], None]] = {
            "1": self._vehicle_menu,
            "2": self._branch_menu,
            "3": self._customer_menu,
            "4": self._rental_menu,
            "5": self._maintenance_menu,
            "6": self._invoice_menu,
            "7": lambda: self._safe_execute(self._oop_demo),
            "8": lambda: self._safe_execute(self._reports_menu),
            "9": lambda: self._safe_execute(self._concurrency_demo),
        }

        try:
            while True:
                print("\n--- Main Menu ---")
                print("1. Vehicle Operations (CRUD)")
                print("2. Branch Operations (CRUD + Transfer)")
                print("3. Customer Operations (CRUD)")
                print("4. Rental Operations (CRUD + Create/Close Rental)")
                print("5. Maintenance Log Operations (CRUD)")
                print("6. Invoice Operations (CRUD)")
                print("7. Domain & OOP Operations Demo")
                print("8. Fleet Reports (ReportGenerator)")
                print("9. Concurrency Scenarios Demo")
                print("0. Exit")

                choice = input("Enter choice (0-9): ").strip()
                if choice == "0":
                    print("Exiting FleetFlow. Goodbye!")
                    break
                handler = menu_handlers.get(choice)
                if handler is None:
                    print("  [!] Invalid menu choice. Enter a number from 0 to 9.")
                    continue
                handler()
        except (KeyboardInterrupt, EOFError):
            print("\nSession terminated. Goodbye!")
        finally:
            DBConnection.close_connection()


if __name__ == "__main__":
    MainModule().run()
