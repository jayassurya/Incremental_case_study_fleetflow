-- =============================================================================
-- FleetFlow - Vehicle Rental and Logistics System
-- Constraint Verification Script (UNIQUE, CHECK, DEFAULT, FK)
-- Executes one valid and one invalid insert per constraint inside a safe
-- verification harness and rolls back test records.
-- =============================================================================

USE FleetFlowDB;

DROP PROCEDURE IF EXISTS VerifyFleetFlowConstraints;

DELIMITER $$

CREATE PROCEDURE VerifyFleetFlowConstraints()
BEGIN
    DECLARE v_status VARCHAR(120);
    DECLARE v_default_mileage INT;
    DECLARE v_default_status VARCHAR(20);
    DECLARE v_default_late_fee DECIMAL(10, 2);
    DECLARE v_test_vehicle_id INT;
    DECLARE v_test_rental_id INT;

    CREATE TEMPORARY TABLE IF NOT EXISTS _VerifyResults (
        TestID INT AUTO_INCREMENT PRIMARY KEY,
        ConstraintType VARCHAR(30) NOT NULL,
        CaseType VARCHAR(20) NOT NULL,
        TestDescription VARCHAR(150) NOT NULL,
        Result VARCHAR(60) NOT NULL
    );

    -- -------------------------------------------------------------------------
    -- 1. DEFAULT Constraint Tests (Vehicle.Mileage=0, Vehicle.Status='Available', Invoice.LateFee=0)
    -- -------------------------------------------------------------------------
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('DEFAULT', 'VALID', 'Insert Vehicle omitting Mileage & Status', 'FAILED UNEXPECTEDLY');
        END;

        INSERT INTO Vehicle (PlateNumber, Category, Make, Model, BranchID)
        VALUES ('VERIFY-DEF-01', 'Car', 'Toyota', 'Yaris', 1);

        SET v_test_vehicle_id = LAST_INSERT_ID();
        SELECT Mileage, Status INTO v_default_mileage, v_default_status
        FROM Vehicle WHERE VehicleID = v_test_vehicle_id;

        IF v_default_mileage = 0 AND v_default_status = 'Available' THEN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('DEFAULT', 'VALID', 'Vehicle defaults applied (Mileage=0, Status=Available)', 'PASSED');
        ELSE
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('DEFAULT', 'VALID', 'Vehicle defaults mismatch', 'FAILED');
        END IF;
    END;

    -- Invalid DEFAULT bypass (explicit NULL into NOT NULL DEFAULT column)
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('DEFAULT / NOT NULL', 'INVALID', 'Insert Vehicle with explicit NULL Status', 'PASSED (Rejected as expected)');
        END;

        INSERT INTO Vehicle (PlateNumber, Category, Make, Model, Mileage, BranchID, Status)
        VALUES ('VERIFY-DEF-02', 'Car', 'Toyota', 'Yaris', 100, 1, NULL);

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('DEFAULT / NOT NULL', 'INVALID', 'Insert Vehicle with explicit NULL Status', 'FAILED (Should have rejected)');
    END;

    -- -------------------------------------------------------------------------
    -- 2. UNIQUE Constraint Tests (Vehicle.PlateNumber, Customer.LicenseNumber)
    -- -------------------------------------------------------------------------
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('UNIQUE', 'VALID', 'Insert Customer with unique LicenseNumber', 'FAILED UNEXPECTEDLY');
        END;

        INSERT INTO Customer (FirstName, LastName, LicenseNumber, Phone)
        VALUES ('Verify', 'User', 'DL-VERIFY-9999', '+1-555-000-9999');

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('UNIQUE', 'VALID', 'Insert Customer with unique LicenseNumber', 'PASSED');
    END;

    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('UNIQUE', 'INVALID', 'Insert duplicate Vehicle.PlateNumber (FF-1001)', 'PASSED (Rejected as expected)');
        END;

        INSERT INTO Vehicle (PlateNumber, Category, Make, Model, Mileage, BranchID, Status)
        VALUES ('FF-1001', 'Car', 'Honda', 'Civic', 500, 1, 'Available');

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('UNIQUE', 'INVALID', 'Insert duplicate Vehicle.PlateNumber (FF-1001)', 'FAILED (Should have rejected)');
    END;

    -- -------------------------------------------------------------------------
    -- 3. CHECK Constraint Tests (Rental.DailyRate >= 0, MaintenanceLog.Cost >= 0)
    -- -------------------------------------------------------------------------
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('CHECK', 'VALID', 'Insert MaintenanceLog with Cost = 125.00 (>= 0)', 'FAILED UNEXPECTEDLY');
        END;

        INSERT INTO MaintenanceLog (VehicleID, ServiceDate, Description, Cost)
        VALUES (1, '2026-12-10 10:00:00', 'Verify valid check constraint', 125.00);

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('CHECK', 'VALID', 'Insert MaintenanceLog with Cost = 125.00 (>= 0)', 'PASSED');
    END;

    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('CHECK', 'INVALID', 'Insert Rental with negative DailyRate (-25.00)', 'PASSED (Rejected as expected)');
        END;

        INSERT INTO Rental (VehicleID, CustomerID, StartDate, ExpectedReturnDate, DailyRate)
        VALUES (1, 1, '2026-12-11 09:00:00', '2026-12-15 09:00:00', -25.00);

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('CHECK', 'INVALID', 'Insert Rental with negative DailyRate (-25.00)', 'FAILED (Should have rejected)');
    END;

    -- -------------------------------------------------------------------------
    -- 4. FOREIGN KEY Constraint Tests (Vehicle.BranchID -> Branche.BranchID)
    -- -------------------------------------------------------------------------
    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('FOREIGN KEY', 'VALID', 'Insert Rental referencing existing Vehicle & Customer', 'FAILED UNEXPECTEDLY');
        END;

        INSERT INTO Rental (VehicleID, CustomerID, StartDate, ExpectedReturnDate, DailyRate)
        VALUES (1, 1, '2026-12-11 09:00:00', '2026-12-14 09:00:00', 75.00);
        SET v_test_rental_id = LAST_INSERT_ID();

        INSERT INTO Invoice (RentalID, TotalAmount, IssuedDate)
        VALUES (v_test_rental_id, 225.00, '2026-12-14 09:00:00');
        SELECT LateFee INTO v_default_late_fee FROM Invoice WHERE InvoiceID = LAST_INSERT_ID();

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('FOREIGN KEY', 'VALID', CONCAT('Valid Rental+Invoice FK insert (LateFee default=', v_default_late_fee, ')'), 'PASSED');
    END;

    BEGIN
        DECLARE EXIT HANDLER FOR SQLEXCEPTION
        BEGIN
            INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
            VALUES ('FOREIGN KEY', 'INVALID', 'Insert Vehicle with non-existent BranchID (9999)', 'PASSED (Rejected as expected)');
        END;

        INSERT INTO Vehicle (PlateNumber, Category, Make, Model, Mileage, BranchID, Status)
        VALUES ('VERIFY-FK-99', 'Van', 'Ford', 'Transit', 1000, 9999, 'Available');

        INSERT INTO _VerifyResults (ConstraintType, CaseType, TestDescription, Result)
        VALUES ('FOREIGN KEY', 'INVALID', 'Insert Vehicle with non-existent BranchID (9999)', 'FAILED (Should have rejected)');
    END;

    -- Display verification summary
    SELECT TestID, ConstraintType, CaseType, TestDescription, Result
    FROM _VerifyResults
    ORDER BY TestID;

    -- Cleanup test rows
    DELETE FROM Invoice WHERE RentalID = v_test_rental_id;
    DELETE FROM Rental WHERE RentalID = v_test_rental_id;
    DELETE FROM MaintenanceLog WHERE Description = 'Verify valid check constraint';
    DELETE FROM Customer WHERE LicenseNumber = 'DL-VERIFY-9999';
    DELETE FROM Vehicle WHERE PlateNumber = 'VERIFY-DEF-01';
    DROP TEMPORARY TABLE IF EXISTS _VerifyResults;
END$$

DELIMITER ;

CALL VerifyFleetFlowConstraints();
DROP PROCEDURE IF EXISTS VerifyFleetFlowConstraints;
