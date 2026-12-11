"""Concurrent I/O-bound FleetFlow execution scenarios using ThreadPoolExecutor."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import time
from typing import Any, Callable, Dict, List, Optional, Sequence

from entity.branch import Branch
from entity.invoice import Invoice
from entity.maintenance_log import MaintenanceLog
from entity.rental import Rental
from entity.vehicle import Vehicle


@dataclass(frozen=True)
class ConcurrencyScenarioResult:
    """Captures timing and throughput metrics for sequential vs concurrent execution."""

    scenario_name: str
    started_at: datetime
    completed_at: datetime
    sequential_duration_ms: float
    concurrent_duration_ms: float
    speedup_factor: float
    worker_count: int
    items_processed: int
    summary: Dict[str, Any]


class ConcurrencyManager:
    """Executes the 4 FleetFlow I/O-bound concurrency scenarios with timing benchmarks."""

    def __init__(self, max_workers: int = 6, simulated_io_latency_s: float = 0.03) -> None:
        self._max_workers = max(1, max_workers)
        self._io_latency_s = max(0.0, simulated_io_latency_s)

    def _run_benchmark(
        self,
        scenario_name: str,
        items: Sequence[Any],
        worker_fn: Callable[[Any], Any],
        summarize_fn: Callable[[List[Any]], Dict[str, Any]],
    ) -> ConcurrencyScenarioResult:
        item_list = list(items)
        worker_count = min(self._max_workers, max(1, len(item_list)))

        # Sequential baseline
        seq_start = time.perf_counter()
        _ = [worker_fn(item) for item in item_list]
        seq_ms = (time.perf_counter() - seq_start) * 1000.0

        # Concurrent ThreadPoolExecutor run with wall-clock before/after timestamps
        started_at = datetime.now()
        conc_start = time.perf_counter()
        results: List[Any] = []
        if item_list:
            with ThreadPoolExecutor(max_workers=worker_count) as pool:
                futures = [pool.submit(worker_fn, item) for item in item_list]
                for future in as_completed(futures):
                    results.append(future.result())
        conc_ms = (time.perf_counter() - conc_start) * 1000.0
        completed_at = datetime.now()

        speedup = round(seq_ms / conc_ms, 2) if conc_ms > 0 else 1.0
        return ConcurrencyScenarioResult(
            scenario_name=scenario_name,
            started_at=started_at,
            completed_at=completed_at,
            sequential_duration_ms=round(seq_ms, 2),
            concurrent_duration_ms=round(conc_ms, 2),
            speedup_factor=speedup,
            worker_count=worker_count,
            items_processed=len(item_list),
            summary=summarize_fn(results),
        )

    def run_parallel_fleet_availability_refresh(
        self, branches: Sequence[Branch]
    ) -> ConcurrencyScenarioResult:
        """Scenario 1: Parallel fleet availability refresh across all branches."""

        def refresh_branch(branch: Branch) -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            available = branch.get_available_vehicles()
            return {
                "branch_id": branch.branch_id,
                "branch_name": branch.branch_name,
                "total_vehicles": len(branch.fleet),
                "available_count": len(available),
            }

        def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            return {
                "branches_refreshed": len(rows),
                "total_vehicles": sum(r["total_vehicles"] for r in rows),
                "total_available": sum(r["available_count"] for r in rows),
            }

        return self._run_benchmark(
            "Parallel Fleet Availability Refresh",
            branches,
            refresh_branch,
            summarize,
        )

    def run_bulk_overdue_scan_and_invoice_queueing(
        self,
        branches: Sequence[Branch],
        rentals: Sequence[Rental],
        reference_date: Optional[datetime] = None,
    ) -> ConcurrencyScenarioResult:
        """Scenario 2: Bulk overdue-rental scanning and late-fee invoice queueing across branches."""
        now = reference_date or datetime.now()

        def scan_branch(branch: Branch) -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            branch_rentals = [
                r
                for r in rentals
                if r.vehicle is not None and r.vehicle.branch_id == branch.branch_id
            ]
            queued_invoices: List[Invoice] = []
            for r in branch_rentals:
                if r.is_overdue(reference_date=now):
                    fee = r.calculate_late_fee(reference_date=now)
                    queued_invoices.append(
                        Invoice(
                            rental=r,
                            total_amount=fee,
                            late_fee=fee,
                            issued_date=now,
                        )
                    )
            return {
                "branch_id": branch.branch_id,
                "overdue_count": len(queued_invoices),
                "queued_late_fees": sum(
                    (inv.late_fee for inv in queued_invoices), Decimal("0.00")
                ),
            }

        def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            return {
                "branches_scanned": len(rows),
                "overdue_rentals_found": sum(r["overdue_count"] for r in rows),
                "queued_late_fees_total": str(
                    sum((r["queued_late_fees"] for r in rows), Decimal("0.00"))
                ),
            }

        return self._run_benchmark(
            "Bulk Overdue-Rental Scan & Invoice Queueing",
            branches,
            scan_branch,
            summarize,
        )

    def run_nightly_maintenance_sweep(
        self,
        fleet: Sequence[Vehicle],
        logs_by_vehicle: Optional[Dict[int, List[MaintenanceLog]]] = None,
        mileage_threshold: int = 50000,
        days_threshold: int = 180,
        reference_date: Optional[datetime] = None,
    ) -> ConcurrencyScenarioResult:
        """Scenario 3: Nightly parallel maintenance due-date sweep across vehicles."""
        now = reference_date or datetime.now()
        logs_map = logs_by_vehicle or {}

        def inspect_vehicle(vehicle: Vehicle) -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            reasons: List[str] = []
            if vehicle.mileage >= mileage_threshold:
                reasons.append("mileage_threshold")
            if vehicle.status.lower() == "maintenance":
                reasons.append("in_maintenance")
            v_logs = logs_map.get(vehicle.vehicle_id, [])
            dated = [lg.service_date for lg in v_logs if lg.service_date is not None]
            if dated and (now - max(dated)).days > days_threshold:
                reasons.append("service_interval_overdue")
            return {
                "vehicle_id": vehicle.vehicle_id,
                "plate_number": vehicle.plate_number,
                "due": bool(reasons),
                "reasons": reasons,
            }

        def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            due_vehicles = [r for r in rows if r["due"]]
            return {
                "vehicles_swept": len(rows),
                "vehicles_due_for_maintenance": len(due_vehicles),
                "flagged_plates": [r["plate_number"] for r in due_vehicles],
            }

        return self._run_benchmark(
            "Nightly Parallel Maintenance Due-Date Sweep",
            fleet,
            inspect_vehicle,
            summarize,
        )

    def run_branch_manager_dashboard_load(
        self,
        branch: Branch,
        rentals: Sequence[Rental],
        invoices: Sequence[Invoice],
        reference_date: Optional[datetime] = None,
    ) -> ConcurrencyScenarioResult:
        """Scenario 4: Branch manager dashboard load fetching 4 metrics concurrently."""
        now = reference_date or datetime.now()

        def fetch_availability() -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            return {"available_vehicles": len(branch.get_available_vehicles())}

        def fetch_active_rentals() -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            active = [
                r
                for r in rentals
                if r.vehicle is not None
                and r.vehicle.branch_id == branch.branch_id
                and r.actual_return_date is None
            ]
            return {"active_rentals": len(active)}

        def fetch_overdue_count() -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            overdue = [
                r
                for r in rentals
                if r.vehicle is not None
                and r.vehicle.branch_id == branch.branch_id
                and r.is_overdue(reference_date=now)
            ]
            return {"overdue_rentals": len(overdue)}

        def fetch_branch_revenue() -> Dict[str, Any]:
            if self._io_latency_s > 0:
                time.sleep(self._io_latency_s)
            total = sum(
                (
                    inv.total_amount
                    for inv in invoices
                    if inv.rental is not None
                    and inv.rental.vehicle is not None
                    and inv.rental.vehicle.branch_id == branch.branch_id
                ),
                Decimal("0.00"),
            )
            return {"branch_revenue": str(total)}

        tasks: List[Callable[[], Dict[str, Any]]] = [
            fetch_availability,
            fetch_active_rentals,
            fetch_overdue_count,
            fetch_branch_revenue,
        ]

        def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
            merged: Dict[str, Any] = {"branch_id": branch.branch_id, "branch_name": branch.branch_name}
            for row in rows:
                merged.update(row)
            return merged

        return self._run_benchmark(
            "Branch Manager Dashboard Concurrent Load",
            tasks,
            lambda fn: fn(),
            summarize,
        )
