"""Comprehensive unit test suite for FleetFlow (TC01-TC10, positive counterparts, boundaries)."""

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from dao.branche_service import BrancheService
from dao.concurrency_manager import ConcurrencyManager
from dao.customer_service import CustomerService, ICustomerService
from dao.maintenance_log_service import IMaintenanceLogService
from dao.rental_service import RentalService
from dao.report_generator import ReportGenerator
from dao.vehicle_service import IVehicleService, VehicleService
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
from util.property_util import PropertyUtil


# =============================================================================
# Fixtures & Helpers
# =============================================================================

def _make_valid_car(vehicle_id: int = 1, status: str = "Available", mileage: int = 20000, branch_id: int = 1) -> Car:
    return Car(
        vehicle_id=vehicle_id,
        plate_number=f"FF-{1000 + vehicle_id}",
        category="Car",
        make="Toyota",
        model="Camry",
        mileage=mileage,
        branch_id=branch_id,
        status=status,
        seating_capacity=5,
    )


def _make_valid_customer(customer_id: int = 1, license_number: str = "DL-WA-884120") -> Customer:
    return Customer(
        customer_id=customer_id,
        first_name="Aarav",
        last_name="Mehta",
        license_number=license_number,
        phone="+1-206-555-0101",
    )


def _build_mocked_rental_service(
    vehicle: Vehicle,
    customer: Customer,
    all_vehicles: list[Vehicle] | None = None,
    customer_rentals: list[Rental] | None = None,
    maint_logs: list[MaintenanceLog] | None = None,
) -> tuple[RentalService, MagicMock, MagicMock, MagicMock]:
    mock_veh_svc = MagicMock(spec=IVehicleService)
    mock_veh_svc.get_vehicle_by_id.return_value = vehicle
    mock_veh_svc.get_all_vehicles.return_value = all_vehicles if all_vehicles is not None else [vehicle]
    mock_veh_svc.update_vehicle.side_effect = lambda v: v

    mock_cust_svc = MagicMock(spec=ICustomerService)
    mock_cust_svc.get_customer_by_id.return_value = customer
    mock_cust_svc.add_customer.side_effect = lambda c: c

    mock_maint_svc = MagicMock(spec=IMaintenanceLogService)
    mock_maint_svc.get_logs_by_vehicle_id.return_value = maint_logs if maint_logs is not None else []

    service = RentalService(
        vehicle_service=mock_veh_svc,
        customer_service=mock_cust_svc,
        maintenance_service=mock_maint_svc,
    )
    service.get_rentals_by_customer_id = MagicMock(
        return_value=customer_rentals if customer_rentals is not None else []
    )
    return service, mock_veh_svc, mock_cust_svc, mock_maint_svc


# =============================================================================
# TC01 - TC10 Core Specification Tests
# =============================================================================

def test_tc01_unavailable_vehicle_raises_and_suggests_alternatives() -> None:
    """TC01: Renting a non-Available vehicle raises VehicleUnavailableError with alternatives."""
    rented_car = _make_valid_car(vehicle_id=10, status="Rented", branch_id=1)
    alt_car = _make_valid_car(vehicle_id=11, status="Available", branch_id=1)
    customer = _make_valid_customer()
    service, _, _, _ = _build_mocked_rental_service(
        vehicle=rented_car,
        customer=customer,
        all_vehicles=[rented_car, alt_car],
    )

    now = datetime(2026, 12, 12, 9, 0)
    rental = Rental(
        vehicle=rented_car,
        customer=customer,
        start_date=now,
        expected_return_date=now + timedelta(days=3),
    )

    with pytest.raises(VehicleUnavailableError) as exc_info:
        service.create_rental(rental)

    msg = str(exc_info.value)
    assert "unavailable" in msg.lower()
    assert "FF-1011" in msg
    assert hasattr(exc_info.value, "alternatives")
    assert len(exc_info.value.alternatives) == 1


def test_tc02_invalid_rental_period_raises_error() -> None:
    """TC02: ExpectedReturnDate <= StartDate raises InvalidRentalPeriodError."""
    start = datetime(2026, 12, 15, 10, 0)
    with pytest.raises(InvalidRentalPeriodError) as exc_info:
        Rental(
            vehicle=_make_valid_car(),
            customer=_make_valid_customer(),
            start_date=start,
            expected_return_date=start,
        )
    assert "strictly after start date" in str(exc_info.value).lower()


def test_tc03_customer_with_unresolved_overdue_rental_raises_error() -> None:
    """TC03: Customer with open overdue rental is blocked with OverdueRentalError."""
    car = _make_valid_car(vehicle_id=1, status="Available")
    customer = _make_valid_customer(customer_id=5)
    overdue_rental = Rental(
        rental_id=99,
        vehicle=_make_valid_car(vehicle_id=2, status="Rented"),
        customer=customer,
        start_date=datetime.now() - timedelta(days=10),
        expected_return_date=datetime.now() - timedelta(days=3),
        actual_return_date=None,
        daily_rate=Decimal("60.00"),
    )
    service, _, _, _ = _build_mocked_rental_service(
        vehicle=car,
        customer=customer,
        customer_rentals=[overdue_rental],
    )

    new_rental = Rental(
        vehicle=car,
        customer=customer,
        start_date=datetime.now(),
        expected_return_date=datetime.now() + timedelta(days=2),
    )

    with pytest.raises(OverdueRentalError) as exc_info:
        service.create_rental(new_rental)

    assert "overdue rental" in str(exc_info.value).lower()


def test_tc04_blank_malformed_and_duplicate_license_raise_invalid_license_error() -> None:
    """TC04: Blank, malformed, and duplicate license numbers raise InvalidLicenseError."""
    blank_customer = _make_valid_customer(license_number="   ")
    with pytest.raises(InvalidLicenseError) as exc_blank:
        blank_customer.validate_license()
    assert "cannot be blank" in str(exc_blank.value).lower()

    bad_customer = _make_valid_customer(license_number="AB@1")
    with pytest.raises(InvalidLicenseError) as exc_bad:
        bad_customer.validate_license()
    assert "malformed" in str(exc_bad.value).lower()

    # Duplicate license in CustomerService
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_cursor.fetchone.return_value = {"CustomerID": 42}
    cust_service = CustomerService(connection=mock_conn)

    with pytest.raises(InvalidLicenseError) as exc_dup:
        cust_service.add_customer(_make_valid_customer(license_number="DL-WA-884120"))
    assert "duplicate license number" in str(exc_dup.value).lower()


def test_tc05_maintenance_overdue_raises_error() -> None:
    """TC05: Vehicle exceeding mileage or service interval raises MaintenanceOverdueError."""
    high_mileage_car = _make_valid_car(vehicle_id=3, status="Available", mileage=105000)
    customer = _make_valid_customer()
    service, _, _, _ = _build_mocked_rental_service(vehicle=high_mileage_car, customer=customer)

    rental = Rental(
        vehicle=high_mileage_car,
        customer=customer,
        start_date=datetime.now(),
        expected_return_date=datetime.now() + timedelta(days=2),
    )

    with pytest.raises(MaintenanceOverdueError) as exc_mileage:
        service.create_rental(rental, mileage_threshold=100000)
    assert "maintenance threshold" in str(exc_mileage.value).lower()

    # Service-schedule overdue test
    ok_mileage_car = _make_valid_car(vehicle_id=4, status="Available", mileage=25000)
    stale_log = MaintenanceLog(
        log_id=1,
        vehicle=ok_mileage_car,
        service_date=datetime.now() - timedelta(days=250),
        description="Old oil change",
        cost=Decimal("80.00"),
    )
    service2, _, _, _ = _build_mocked_rental_service(
        vehicle=ok_mileage_car,
        customer=customer,
        maint_logs=[stale_log],
    )
    with pytest.raises(MaintenanceOverdueError) as exc_days:
        service2.create_rental(
            Rental(
                vehicle=ok_mileage_car,
                customer=customer,
                start_date=datetime.now(),
                expected_return_date=datetime.now() + timedelta(days=2),
            ),
            maintenance_days_threshold=180,
        )
    assert "exceeding 180-day limit" in str(exc_days.value).lower()


def test_tc06_decreasing_mileage_is_strictly_rejected() -> None:
    """TC06: Vehicle.record_mileage rejects decreasing odometer values."""
    car = _make_valid_car(mileage=35000)
    with pytest.raises(ValueError) as exc_info:
        car.record_mileage(34999)
    assert "decreasing mileage" in str(exc_info.value).lower()
    assert car.mileage == 35000


def test_tc07_open_rental_branch_transfer_rejected() -> None:
    """TC07: Transferring a vehicle on an open rental raises BranchTransferError."""
    rented_van = Van(
        vehicle_id=7,
        plate_number="FF-2007",
        make="Ford",
        model="Transit",
        mileage=18000,
        branch_id=1,
        status="Rented",
    )
    north = Branch(branch_id=1, branch_name="North Hub", city="Seattle", fleet=[rented_van])
    south = Branch(branch_id=2, branch_name="South Hub", city="Austin", fleet=[])

    with pytest.raises(BranchTransferError) as exc_info:
        north.transfer_vehicle(rented_van, south)
    assert "open rental" in str(exc_info.value).lower()

    # Also verify BrancheService.transfer_vehicle rejects open rental from DB check
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_cursor.fetchone.side_effect = [
        {
            "VehicleID": 7,
            "PlateNumber": "FF-2007",
            "Category": "Van",
            "Make": "Ford",
            "Model": "Transit",
            "Mileage": 18000,
            "BranchID": 1,
            "Status": "Available",
        },
        {"BranchID": 2, "BranchName": "South Hub", "City": "Austin"},
        {"cnt": 1},
    ]
    branch_svc = BrancheService(connection=mock_conn)
    with pytest.raises(BranchTransferError) as exc_svc:
        branch_svc.transfer_vehicle(7, 2)
    assert "open rental" in str(exc_svc.value).lower()


def test_tc08_vehicle_not_found_raises_error() -> None:
    """TC08: Looking up a non-existent VehicleID raises VehicleNotFoundError."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_cursor.fetchone.return_value = None

    svc = VehicleService(connection=mock_conn)
    with pytest.raises(VehicleNotFoundError) as exc_info:
        svc.get_vehicle_by_id(9999)
    assert "9999" in str(exc_info.value)
    assert "not found" in str(exc_info.value).lower()


def test_tc09_report_generator_normal_and_empty_inputs() -> None:
    """TC09: ReportGenerator computes all 6 analytics and handles empty lists gracefully."""
    # Empty inputs
    assert ReportGenerator.get_most_rented_vehicles([]) == []
    assert ReportGenerator.get_overdue_rentals([]) == []
    assert ReportGenerator.get_monthly_revenue_by_branch([]) == {}
    assert ReportGenerator.get_average_rental_duration_by_category([]) == {}
    assert ReportGenerator.get_vehicles_due_for_maintenance([]) == []
    assert ReportGenerator.get_top_spending_customers([]) == []

    # Populated inputs
    now = datetime(2026, 12, 11, 12, 0)
    car = _make_valid_car(vehicle_id=1, mileage=60000, branch_id=1)
    van = Van(vehicle_id=2, plate_number="FF-1002", category="Van", make="Ford", model="Transit", mileage=12000, branch_id=2)
    c1 = _make_valid_customer(customer_id=1)
    c2 = Customer(customer_id=2, first_name="Sophia", last_name="Chen", license_number="DL-TX-902341", phone="555-0102")

    r1 = Rental(1, car, c1, now - timedelta(days=10), now - timedelta(days=7), now - timedelta(days=7), Decimal("57.50"))
    r2 = Rental(2, car, c2, now - timedelta(days=5), now - timedelta(days=3), now - timedelta(days=3), Decimal("57.50"))
    r3 = Rental(3, van, c2, now - timedelta(days=6), now - timedelta(days=2), None, Decimal("120.00"))

    inv1 = Invoice(1, r1, Decimal("172.50"), Decimal("0.00"), datetime(2026, 12, 4, 12, 0))
    inv2 = Invoice(2, r2, Decimal("115.00"), Decimal("0.00"), datetime(2026, 12, 8, 12, 0))

    most_rented = ReportGenerator.get_most_rented_vehicles([r1, r2, r3], top_n=1)
    assert len(most_rented) == 1
    assert most_rented[0]["vehicle_id"] == 1
    assert most_rented[0]["rental_count"] == 2

    overdue = ReportGenerator.get_overdue_rentals([r1, r2, r3], reference_date=now)
    assert [r.rental_id for r in overdue] == [3]

    monthly = ReportGenerator.get_monthly_revenue_by_branch([inv1, inv2])
    assert monthly == {"2026-12": {1: Decimal("287.50")}}

    avg_dur = ReportGenerator.get_average_rental_duration_by_category([r1, r2, r3])
    assert avg_dur["Car"] == 2.5
    assert avg_dur["Van"] == 4.0

    due = ReportGenerator.get_vehicles_due_for_maintenance([car, van], mileage_threshold=50000)
    assert [v.vehicle_id for v in due] == [1]

    top_cust = ReportGenerator.get_top_spending_customers([inv1, inv2], top_n=2)
    assert top_cust[0]["customer_id"] == 1
    assert top_cust[0]["total_spent"] == Decimal("172.50")


def test_tc10_mocked_rental_service_create_rental_succeeds() -> None:
    """TC10: Mocked RentalService.create_rental validates, computes rate, and marks vehicle Rented."""
    car = _make_valid_car(vehicle_id=1, status="Available", mileage=15000)
    customer = _make_valid_customer(customer_id=1)
    service, mock_veh_svc, mock_cust_svc, mock_maint_svc = _build_mocked_rental_service(
        vehicle=car, customer=customer
    )

    start = datetime.now()
    rental = Rental(
        vehicle=car,
        customer=customer,
        start_date=start,
        expected_return_date=start + timedelta(days=4),
    )

    created = service.create_rental(rental)

    assert created.daily_rate == car.calculate_daily_rate()
    assert car.status == "Rented"
    mock_cust_svc.get_customer_by_id.assert_called_once_with(1)
    mock_veh_svc.get_vehicle_by_id.assert_called_once_with(1)
    mock_maint_svc.get_logs_by_vehicle_id.assert_called_once_with(1)
    mock_veh_svc.update_vehicle.assert_called_once_with(car)


# =============================================================================
# Positive Counterparts for All 7 Custom Exceptions
# =============================================================================

def test_positive_available_vehicle_succeeds() -> None:
    """Positive counterpart for VehicleUnavailableError."""
    van = Van(vehicle_id=8, plate_number="FF-1008", mileage=10000, branch_id=1, status="Available", cargo_volume_m3=10.0)
    customer = _make_valid_customer()
    service, _, _, _ = _build_mocked_rental_service(vehicle=van, customer=customer)

    created = service.create_rental(
        Rental(
            vehicle=van,
            customer=customer,
            start_date=datetime.now(),
            expected_return_date=datetime.now() + timedelta(days=2),
        )
    )
    assert created.daily_rate == Decimal("120.00")
    assert van.status == "Rented"


def test_positive_valid_rental_period_succeeds() -> None:
    """Positive counterpart for InvalidRentalPeriodError."""
    start = datetime(2026, 12, 12, 9, 0)
    rental = Rental(
        vehicle=_make_valid_car(),
        customer=_make_valid_customer(),
        start_date=start,
        expected_return_date=start + timedelta(days=3),
        daily_rate=Decimal("60.00"),
    )
    assert rental.is_overdue(reference_date=start + timedelta(days=1)) is False
    total = rental.close_rental(start + timedelta(days=3))
    assert total == Decimal("180.00")


def test_positive_customer_with_closed_past_rentals_succeeds() -> None:
    """Positive counterpart for OverdueRentalError: closed rentals do not block new rentals."""
    car = _make_valid_car(vehicle_id=1, status="Available")
    customer = _make_valid_customer(customer_id=1)
    closed_rental = Rental(
        rental_id=50,
        vehicle=_make_valid_car(vehicle_id=2, status="Available"),
        customer=customer,
        start_date=datetime.now() - timedelta(days=20),
        expected_return_date=datetime.now() - timedelta(days=15),
        actual_return_date=datetime.now() - timedelta(days=14),
        daily_rate=Decimal("57.50"),
    )
    service, _, _, _ = _build_mocked_rental_service(
        vehicle=car, customer=customer, customer_rentals=[closed_rental]
    )
    created = service.create_rental(
        Rental(
            vehicle=car,
            customer=customer,
            start_date=datetime.now(),
            expected_return_date=datetime.now() + timedelta(days=2),
        )
    )
    assert created.vehicle.status == "Rented"


def test_positive_valid_unique_license_succeeds() -> None:
    """Positive counterpart for InvalidLicenseError."""
    customer = _make_valid_customer(license_number="DL-CA-998123")
    assert customer.validate_license() is True


def test_positive_vehicle_below_maintenance_threshold_succeeds() -> None:
    """Positive counterpart for MaintenanceOverdueError."""
    car = _make_valid_car(vehicle_id=5, mileage=45000, status="Available")
    recent_log = MaintenanceLog(
        log_id=10,
        vehicle=car,
        service_date=datetime.now() - timedelta(days=30),
        description="Routine inspection",
        cost=Decimal("120.00"),
    )
    customer = _make_valid_customer()
    service, _, _, _ = _build_mocked_rental_service(
        vehicle=car, customer=customer, maint_logs=[recent_log]
    )
    created = service.create_rental(
        Rental(
            vehicle=car,
            customer=customer,
            start_date=datetime.now(),
            expected_return_date=datetime.now() + timedelta(days=2),
        ),
        mileage_threshold=100000,
        maintenance_days_threshold=180,
    )
    assert created.vehicle.status == "Rented"


def test_positive_existing_vehicle_lookup_succeeds() -> None:
    """Positive counterpart for VehicleNotFoundError."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_cursor.fetchone.return_value = {
        "VehicleID": 1,
        "PlateNumber": "FF-1001",
        "Category": "Car",
        "Make": "Toyota",
        "Model": "Camry",
        "Mileage": 18450,
        "BranchID": 1,
        "Status": "Available",
    }
    svc = VehicleService(connection=mock_conn)
    found = svc.get_vehicle_by_id(1)
    assert isinstance(found, Car)
    assert found.plate_number == "FF-1001"


def test_positive_available_vehicle_branch_transfer_succeeds() -> None:
    """Positive counterpart for BranchTransferError."""
    car = _make_valid_car(vehicle_id=12, status="Available", branch_id=1)
    north = Branch(branch_id=1, branch_name="North Hub", city="Seattle", fleet=[car])
    south = Branch(branch_id=2, branch_name="South Hub", city="Austin", fleet=[])

    north.transfer_vehicle(car, south)

    assert car not in north.fleet
    assert car in south.fleet
    assert car.branch_id == 2


# =============================================================================
# Parameterized / Data-Driven Boundary Tests & Domain Unit Tests
# =============================================================================

@pytest.mark.parametrize(
    "mileage,threshold,should_fail",
    [
        (0, 100000, False),
        (99999, 100000, False),
        (100000, 100000, True),
        (100001, 100000, True),
    ],
)
def test_parameterized_mileage_threshold_boundaries(
    mileage: int, threshold: int, should_fail: bool
) -> None:
    """Parameterized boundary test around mileage maintenance threshold."""
    car = _make_valid_car(vehicle_id=20, status="Available", mileage=mileage)
    customer = _make_valid_customer()
    service, _, _, _ = _build_mocked_rental_service(vehicle=car, customer=customer)
    rental = Rental(
        vehicle=car,
        customer=customer,
        start_date=datetime.now(),
        expected_return_date=datetime.now() + timedelta(days=2),
    )

    if should_fail:
        with pytest.raises(MaintenanceOverdueError) as exc_info:
            service.create_rental(rental, mileage_threshold=threshold)
        assert str(mileage) in str(exc_info.value)
    else:
        created = service.create_rental(rental, mileage_threshold=threshold)
        assert created.vehicle.status == "Rented"


@pytest.mark.parametrize(
    "hours_offset,should_fail",
    [
        (-24, True),
        (0, True),
        (1, False),
        (48, False),
    ],
)
def test_parameterized_rental_period_boundaries(
    hours_offset: int, should_fail: bool
) -> None:
    """Parameterized boundary test for ExpectedReturnDate vs StartDate."""
    start = datetime(2026, 12, 12, 12, 0)
    expected = start + timedelta(hours=hours_offset)

    if should_fail:
        with pytest.raises(InvalidRentalPeriodError) as exc_info:
            Rental(
                vehicle=_make_valid_car(),
                customer=_make_valid_customer(),
                start_date=start,
                expected_return_date=expected,
            )
        assert "strictly after start date" in str(exc_info.value).lower()
    else:
        rental = Rental(
            vehicle=_make_valid_car(),
            customer=_make_valid_customer(),
            start_date=start,
            expected_return_date=expected,
        )
        assert rental.expected_return_date == expected


def test_polymorphic_daily_rate_without_type_branching() -> None:
    """Verify Car and Van compute distinct rates polymorphically through Vehicle base type."""
    fleet: list[Vehicle] = [
        Car(vehicle_id=1, plate_number="P1", seating_capacity=4),
        Car(vehicle_id=2, plate_number="P2", seating_capacity=7),
        Van(vehicle_id=3, plate_number="P3", cargo_volume_m3=12.0),
    ]
    rates = [v.calculate_daily_rate() for v in fleet]
    assert rates == [Decimal("50.00"), Decimal("72.50"), Decimal("127.00")]


def test_money_value_object_immutability_and_arithmetic() -> None:
    """Verify Money is immutable, validates currency/negatives, and supports arithmetic."""
    m1 = Money(Decimal("100.00"), "usd")
    m2 = Money(Decimal("25.50"), "USD")
    assert m1.add(m2) == Money(Decimal("125.50"), "USD")
    assert m1.multiply(2) == Money(Decimal("200.00"), "USD")
    with pytest.raises(FrozenInstanceError):
        m1.amount = Decimal("999.00")  # type: ignore[misc]
    with pytest.raises(ValueError):
        Money(Decimal("-1.00"), "USD")


def test_property_util_reads_config_and_preserves_root_cause(tmp_path: Path) -> None:
    """Verify PropertyUtil parses properties and chains OSError root causes."""
    prop_file = tmp_path / "test_db.properties"
    prop_file.write_text(
        "hostname=127.0.0.1\ndbname=FleetFlowDB\nusername=tester\npassword=secret\nport=3306\n",
        encoding="utf-8",
    )
    prop_str = PropertyUtil.get_property_string(str(prop_file))
    parsed = PropertyUtil.parse_property_string(prop_str)
    assert parsed == {
        "host": "127.0.0.1",
        "database": "FleetFlowDB",
        "user": "tester",
        "password": "secret",
        "port": 3306,
    }

    with pytest.raises(FleetFlowError) as exc_info:
        PropertyUtil.get_property_string(str(tmp_path / "missing.properties"))
    assert isinstance(exc_info.value.__cause__, OSError)


def test_concurrency_manager_executes_all_four_scenarios() -> None:
    """Verify all 4 ConcurrencyManager scenarios run and record timestamps & metrics."""
    now = datetime(2026, 12, 11, 12, 0)
    c1 = _make_valid_car(vehicle_id=1, status="Available", mileage=20000, branch_id=1)
    v1 = Van(vehicle_id=2, plate_number="FF-2002", mileage=65000, branch_id=2, status="Rented")
    b1 = Branch(1, "North", "Seattle", [c1])
    b2 = Branch(2, "South", "Austin", [v1])
    cu1 = _make_valid_customer()
    overdue_r = Rental(1, v1, cu1, now - timedelta(days=8), now - timedelta(days=2), None, Decimal("120.00"))
    inv = Invoice(1, overdue_r, Decimal("300.00"), Decimal("0.00"), now)

    mgr = ConcurrencyManager(max_workers=4, simulated_io_latency_s=0.005)
    r1 = mgr.run_parallel_fleet_availability_refresh([b1, b2])
    r2 = mgr.run_bulk_overdue_scan_and_invoice_queueing([b1, b2], [overdue_r], reference_date=now)
    r3 = mgr.run_nightly_maintenance_sweep([c1, v1], mileage_threshold=50000, reference_date=now)
    r4 = mgr.run_branch_manager_dashboard_load(b2, [overdue_r], [inv], reference_date=now)

    assert r1.summary["total_available"] == 1
    assert r2.summary["overdue_rentals_found"] == 1
    assert r3.summary["vehicles_due_for_maintenance"] == 1
    assert r4.summary["overdue_rentals"] == 1
    for res in (r1, r2, r3, r4):
        assert res.started_at <= res.completed_at
        assert res.concurrent_duration_ms >= 0.0
