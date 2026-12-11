# FleetFlow – Vehicle Rental and Logistics System

A layered, object-oriented Python 3.13+ console application backed by **MySQL 8** (`mysql-connector-python`), complete with custom domain exceptions, transactional DAO services, collection analytics (`ReportGenerator`), `ThreadPoolExecutor` concurrency benchmarks, and a comprehensive `pytest` + `unittest.mock` unit test suite.

---

## Project Structure

```text
fleetflow/
├── sql/
│   ├── schema.sql          # DDL for FleetFlowDB (6 tables, PK/FK/CHECK/UNIQUE/DEFAULT)
│   ├── seed.sql            # Seed data (10 branches, 24 vehicles, 20 customers, 210 rentals, 15 logs, 20 invoices)
│   ├── verify.sql          # Valid & invalid constraint verification harness
│   └── er_diagram.md       # Mermaid Entity-Relationship Diagram for FleetFlowDB
├── entity/
│   ├── __init__.py
│   ├── money.py            # Immutable Money value object
│   ├── vehicle.py          # Abstract Vehicle, Car, Van (polymorphic calculate_daily_rate)
│   ├── customer.py         # Customer with license validation
│   ├── branch.py           # Branch fleet composition & vehicle transfer rules
│   ├── rental.py           # Rental lifecycle, overdue & late-fee calculation
│   ├── maintenance_log.py  # MaintenanceLog scheduling & cost rules
│   └── invoice.py          # Invoice entity with Money projections
├── exception/
│   ├── __init__.py
│   └── fleet_exceptions.py # 7 custom FleetFlow domain exceptions + FleetFlowError base
├── util/
│   ├── __init__.py
│   ├── db.properties       # External MySQL configuration (no hardcoded credentials)
│   ├── property_util.py    # PropertyUtil.get_property_string()
│   └── db_connection.py    # DBConnection.get_connection()
├── dao/
│   ├── __init__.py
│   ├── database_context.py # Connection lifecycle, transaction commit/rollback, parameterized SQL
│   ├── vehicle_service.py  # IVehicleService & VehicleService
│   ├── branche_service.py  # IBrancheService & BrancheService (includes transfer_vehicle)
│   ├── customer_service.py # ICustomerService & CustomerService
│   ├── rental_service.py   # IRentalService & RentalService (create/close rental transactions)
│   ├── maintenance_log_service.py # IMaintenanceLogService & MaintenanceLogService
│   ├── invoice_service.py  # IInvoiceService & InvoiceService
│   ├── report_generator.py # ReportGenerator (6 analytical reports)
│   └── concurrency_manager.py # 4 ThreadPoolExecutor I/O-bound concurrency benchmarks
├── main/
│   ├── __init__.py
│   ├── __main__.py
│   └── main_module.py      # Crash-proof menu-driven CLI (options 0–9)
├── tests/
│   ├── __init__.py
│   └── test_fleetflow.py   # 25+ mocked/unit & boundary tests
└── requirements.txt
```

---

## Database ER Diagram

See [sql/er_diagram.md](sql/er_diagram.md) for the full Mermaid Entity-Relationship diagram covering `Branche`, `Vehicle`, `Customer`, `Rental`, `MaintenanceLog`, and `Invoice`.

---

## Setup Instructions

### 1. Install Dependencies
```bash
python -m pip install -r requirements.txt
```

### 2. Configure Database Credentials
Copy `util/db.properties.example` to `util/db.properties` and update it with your MySQL 8 host, port, user, and password (`util/db.properties` is gitignored so credentials are not committed):
```properties
hostname=localhost
dbname=FleetFlowDB
username=root
password=your_mysql_password
port=3306
```

### 3. SQL Execution Order
Run the SQL scripts against MySQL 8 in this exact order:
```bash
mysql -u root -p < sql/schema.sql
mysql -u root -p < sql/seed.sql
mysql -u root -p < sql/verify.sql
```
- `sql/schema.sql`: Drops/creates `FleetFlowDB` and all 6 tables (`Branche`, `Vehicle`, `Customer`, `Rental`, `MaintenanceLog`, `Invoice`) with constraints and indexes.
- `sql/seed.sql`: Populates 10 regional branches, 24 vehicles, 20 customers, **210 rentals** (completed, active on-time, and overdue), 15 maintenance logs, and 20 invoices.
- `sql/verify.sql`: Executes one valid and one invalid insert per constraint (`DEFAULT`, `UNIQUE`, `CHECK`, `FOREIGN KEY`) and outputs a pass/fail table before cleaning up test records.

---

## Running the Application & Tests

### Run the Console Application
From the `fleetflow/` directory:
```bash
python -m main.main_module
```

### Run the Unit Test Suite
```bash
python -m pytest -v
```

---

## Sample Console Walkthrough

```text
============================================================
   FleetFlow - Vehicle Rental and Logistics System (CLI)
============================================================

--- Main Menu ---
1. Vehicle Operations (CRUD)
2. Branch Operations (CRUD + Transfer)
3. Customer Operations (CRUD)
4. Rental Operations (CRUD + Create/Close Rental)
5. Maintenance Log Operations (CRUD)
6. Invoice Operations (CRUD)
7. Domain & OOP Operations Demo
8. Fleet Reports (ReportGenerator)
9. Concurrency Scenarios Demo
0. Exit
Enter choice (0-9): 7

=== Domain & OOP Operations Demo ===

1. Runtime Polymorphism (calling calculate_daily_rate() across Vehicle list):
+-----+------+---------+---------------+------------------+
| ID  | Type | Plate   | Vehicle       | Polymorphic Rate |
+-----+------+---------+---------------+------------------+
| 101 | Car  | DEMO-C1 | Toyota Corolla| USD 50.00        |
| 102 | Car  | DEMO-C2 | Honda Pilot   | USD 72.50        |
| 103 | Van  | DEMO-V1 | Ford Transit  | USD 127.00       |
+-----+------+---------+---------------+------------------+

Enter choice (0-9): 9
=== Concurrency Scenarios Benchmark (MySQL FleetFlowDB) ===
+---------------------------------------------+--------------+--------------+---------+-------+------------+------------+---------+
| Scenario                                    | Started      | Completed    | Workers | Items | Sequential | Concurrent | Speedup |
+---------------------------------------------+--------------+--------------+---------+-------+------------+------------+---------+
| Parallel Fleet Availability Refresh         | 14:40:01.102 | 14:40:01.168 | 6       | 10    | 305.12 ms  | 64.80 ms   | 4.71x   |
...
```
