-- =============================================================================
-- FleetFlow - Vehicle Rental and Logistics System
-- Database Schema (MySQL 8.0+)
-- =============================================================================

DROP DATABASE IF EXISTS FleetFlowDB;
CREATE DATABASE FleetFlowDB
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE FleetFlowDB;

-- -----------------------------------------------------------------------------
-- 1. Branche Table (Regional Hubs & Depots)
-- -----------------------------------------------------------------------------
CREATE TABLE Branche (
    BranchID INT AUTO_INCREMENT PRIMARY KEY,
    BranchName VARCHAR(100) NOT NULL,
    City VARCHAR(50) NOT NULL
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 2. Vehicle Table
-- -----------------------------------------------------------------------------
CREATE TABLE Vehicle (
    VehicleID INT AUTO_INCREMENT PRIMARY KEY,
    PlateNumber VARCHAR(20) NOT NULL,
    Category VARCHAR(30) NOT NULL,
    Make VARCHAR(50) NOT NULL,
    Model VARCHAR(50) NOT NULL,
    Mileage INT NOT NULL DEFAULT 0,
    BranchID INT NOT NULL,
    Status VARCHAR(20) NOT NULL DEFAULT 'Available',
    CONSTRAINT uq_vehicle_plate UNIQUE (PlateNumber),
    CONSTRAINT chk_vehicle_mileage CHECK (Mileage >= 0),
    CONSTRAINT fk_vehicle_branch FOREIGN KEY (BranchID)
        REFERENCES Branche (BranchID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 3. Customer Table
-- -----------------------------------------------------------------------------
CREATE TABLE Customer (
    CustomerID INT AUTO_INCREMENT PRIMARY KEY,
    FirstName VARCHAR(50) NOT NULL,
    LastName VARCHAR(50) NOT NULL,
    LicenseNumber VARCHAR(30) NOT NULL,
    Phone VARCHAR(20) NOT NULL,
    CONSTRAINT uq_customer_license UNIQUE (LicenseNumber)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 4. Rental Table
-- -----------------------------------------------------------------------------
CREATE TABLE Rental (
    RentalID INT AUTO_INCREMENT PRIMARY KEY,
    VehicleID INT NOT NULL,
    CustomerID INT NOT NULL,
    StartDate DATETIME NOT NULL,
    ExpectedReturnDate DATETIME NOT NULL,
    ActualReturnDate DATETIME NULL,
    DailyRate DECIMAL(10, 2) NOT NULL,
    CONSTRAINT chk_rental_daily_rate CHECK (DailyRate >= 0),
    CONSTRAINT chk_rental_dates CHECK (ExpectedReturnDate > StartDate),
    CONSTRAINT fk_rental_vehicle FOREIGN KEY (VehicleID)
        REFERENCES Vehicle (VehicleID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_rental_customer FOREIGN KEY (CustomerID)
        REFERENCES Customer (CustomerID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 5. MaintenanceLog Table
-- -----------------------------------------------------------------------------
CREATE TABLE MaintenanceLog (
    LogID INT AUTO_INCREMENT PRIMARY KEY,
    VehicleID INT NOT NULL,
    ServiceDate DATETIME NOT NULL,
    Description VARCHAR(200) NOT NULL,
    Cost DECIMAL(10, 2) NOT NULL,
    CONSTRAINT chk_maintenance_cost CHECK (Cost >= 0),
    CONSTRAINT fk_maintenance_vehicle FOREIGN KEY (VehicleID)
        REFERENCES Vehicle (VehicleID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 6. Invoice Table
-- -----------------------------------------------------------------------------
CREATE TABLE Invoice (
    InvoiceID INT AUTO_INCREMENT PRIMARY KEY,
    RentalID INT NOT NULL,
    TotalAmount DECIMAL(10, 2) NOT NULL,
    LateFee DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    IssuedDate DATETIME NOT NULL,
    CONSTRAINT chk_invoice_total CHECK (TotalAmount >= 0),
    CONSTRAINT chk_invoice_late_fee CHECK (LateFee >= 0),
    CONSTRAINT fk_invoice_rental FOREIGN KEY (RentalID)
        REFERENCES Rental (RentalID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- Indexes for common query paths
CREATE INDEX idx_vehicle_branch_status ON Vehicle (BranchID, Status);
CREATE INDEX idx_rental_vehicle_status ON Rental (VehicleID, ActualReturnDate);
CREATE INDEX idx_rental_customer_dates ON Rental (CustomerID, ExpectedReturnDate, ActualReturnDate);
CREATE INDEX idx_maintenance_vehicle_date ON MaintenanceLog (VehicleID, ServiceDate);
CREATE INDEX idx_invoice_issued_date ON Invoice (IssuedDate);
