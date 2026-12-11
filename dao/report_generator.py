"""Collection-based fleet analytics and reporting for FleetFlow."""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Sequence

from entity.invoice import Invoice
from entity.rental import Rental
from entity.vehicle import Vehicle


class ReportGenerator:
    """Provides collection-based analytical reports with empty-input safety."""

    @staticmethod
    def get_most_rented_vehicles(
        rentals: Sequence[Rental], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """Return the top N most rented vehicles sorted by rental count descending."""
        if not rentals or top_n <= 0:
            return []

        counts: Dict[int, int] = defaultdict(int)
        vehicles_by_id: Dict[int, Vehicle] = {}
        for rental in rentals:
            if rental.vehicle is None:
                continue
            vid = rental.vehicle.vehicle_id
            counts[vid] += 1
            vehicles_by_id[vid] = rental.vehicle

        ranked = sorted(
            counts.items(),
            key=lambda item: (-item[1], item[0]),
        )[:top_n]

        results: List[Dict[str, Any]] = []
        for vid, count in ranked:
            v = vehicles_by_id[vid]
            results.append(
                {
                    "vehicle_id": vid,
                    "plate_number": v.plate_number,
                    "make_model": f"{v.make} {v.model}".strip(),
                    "category": v.category,
                    "rental_count": count,
                }
            )
        return results

    @staticmethod
    def get_overdue_rentals(
        rentals: Sequence[Rental], reference_date: Optional[datetime] = None
    ) -> List[Rental]:
        """Return all open rentals whose expected return date is before reference_date."""
        if not rentals:
            return []
        now = reference_date or datetime.now()
        return [r for r in rentals if r.is_overdue(reference_date=now)]

    @staticmethod
    def get_monthly_revenue_by_branch(
        invoices: Sequence[Invoice],
    ) -> Dict[str, Dict[int, Decimal]]:
        """Aggregate invoice TotalAmount grouped by YYYY-MM month and BranchID."""
        if not invoices:
            return {}

        revenue: Dict[str, Dict[int, Decimal]] = defaultdict(
            lambda: defaultdict(lambda: Decimal("0.00"))
        )
        for inv in invoices:
            if inv.issued_date is None or inv.rental is None or inv.rental.vehicle is None:
                continue
            month_key = inv.issued_date.strftime("%Y-%m")
            branch_id = inv.rental.vehicle.branch_id
            revenue[month_key][branch_id] = (
                revenue[month_key][branch_id] + inv.total_amount
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return {month: dict(sorted(branches.items())) for month, branches in sorted(revenue.items())}

    @staticmethod
    def get_average_rental_duration_by_category(
        rentals: Sequence[Rental],
    ) -> Dict[str, float]:
        """Compute average rental duration in days grouped by vehicle category."""
        if not rentals:
            return {}

        totals: Dict[str, float] = defaultdict(float)
        counts: Dict[str, int] = defaultdict(int)
        for rental in rentals:
            if rental.vehicle is None or rental.start_date is None:
                continue
            end_date = rental.actual_return_date or rental.expected_return_date
            if end_date is None:
                continue
            days = max(1.0, (end_date - rental.start_date).total_seconds() / 86400.0)
            category = rental.vehicle.category or rental.vehicle.__class__.__name__
            totals[category] += days
            counts[category] += 1

        return {
            category: round(totals[category] / counts[category], 2)
            for category in sorted(counts)
        }

    @staticmethod
    def get_vehicles_due_for_maintenance(
        fleet: Sequence[Vehicle], mileage_threshold: int = 50000
    ) -> List[Vehicle]:
        """Return vehicles whose mileage meets/exceeds threshold or status is Maintenance."""
        if not fleet:
            return []
        return [
            v
            for v in fleet
            if v.mileage >= mileage_threshold or v.status.lower() == "maintenance"
        ]

    @staticmethod
    def get_top_spending_customers(
        invoices: Sequence[Invoice], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """Return top N customers ranked by cumulative invoiced spend descending."""
        if not invoices or top_n <= 0:
            return []

        spend: Dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
        counts: Dict[int, int] = defaultdict(int)
        names: Dict[int, str] = {}

        for inv in invoices:
            if inv.rental is None or inv.rental.customer is None:
                continue
            cust = inv.rental.customer
            cid = cust.customer_id
            spend[cid] = (spend[cid] + inv.total_amount).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            counts[cid] += 1
            names[cid] = cust.full_name or f"Customer #{cid}"

        ranked = sorted(
            spend.items(),
            key=lambda item: (-item[1], item[0]),
        )[:top_n]

        return [
            {
                "customer_id": cid,
                "customer_name": names[cid],
                "invoice_count": counts[cid],
                "total_spent": total,
            }
            for cid, total in ranked
        ]
