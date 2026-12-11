# FleetFlowDB Entity-Relationship Diagram

```mermaid
erDiagram
    Branche ||--o{ Vehicle : "houses (BranchID)"
    Vehicle ||--o{ Rental : "rented in (VehicleID)"
    Customer ||--o{ Rental : "books (CustomerID)"
    Vehicle ||--o{ MaintenanceLog : "serviced in (VehicleID)"
    Rental ||--o{ Invoice : "billed by (RentalID)"

    Branche {
        INT BranchID PK "AUTO_INCREMENT"
        VARCHAR(100) BranchName "NOT NULL"
        VARCHAR(50) City "NOT NULL"
    }

    Vehicle {
        INT VehicleID PK "AUTO_INCREMENT"
        VARCHAR(20) PlateNumber "UNIQUE, NOT NULL"
        VARCHAR(30) Category "NOT NULL"
        VARCHAR(50) Make "NOT NULL"
        VARCHAR(50) Model "NOT NULL"
        INT Mileage "DEFAULT 0, CHECK >= 0"
        INT BranchID FK "-> Branche.BranchID"
        VARCHAR(20) Status "DEFAULT 'Available'"
    }

    Customer {
        INT CustomerID PK "AUTO_INCREMENT"
        VARCHAR(50) FirstName "NOT NULL"
        VARCHAR(50) LastName "NOT NULL"
        VARCHAR(30) LicenseNumber "UNIQUE, NOT NULL"
        VARCHAR(20) Phone "NOT NULL"
    }

    Rental {
        INT RentalID PK "AUTO_INCREMENT"
        INT VehicleID FK "-> Vehicle.VehicleID"
        INT CustomerID FK "-> Customer.CustomerID"
        DATETIME StartDate "NOT NULL"
        DATETIME ExpectedReturnDate "NOT NULL, > StartDate"
        DATETIME ActualReturnDate "NULL"
        DECIMAL(10_2) DailyRate "CHECK >= 0"
    }

    MaintenanceLog {
        INT LogID PK "AUTO_INCREMENT"
        INT VehicleID FK "-> Vehicle.VehicleID"
        DATETIME ServiceDate "NOT NULL"
        VARCHAR(200) Description "NOT NULL"
        DECIMAL(10_2) Cost "CHECK >= 0"
    }

    Invoice {
        INT InvoiceID PK "AUTO_INCREMENT"
        INT RentalID FK "-> Rental.RentalID"
        DECIMAL(10_2) TotalAmount "CHECK >= 0"
        DECIMAL(10_2) LateFee "DEFAULT 0.00, CHECK >= 0"
        DATETIME IssuedDate "NOT NULL"
    }
```
