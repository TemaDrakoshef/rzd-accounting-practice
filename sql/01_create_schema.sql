SET NAMES utf8mb4;
CREATE DATABASE IF NOT EXISTS rzd_training
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE rzd_training;

CREATE TABLE departments (
    department_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    code VARCHAR(30) NOT NULL,
    name VARCHAR(150) NOT NULL,
    description TEXT NULL DEFAULT NULL,
    PRIMARY KEY (department_id),
    UNIQUE KEY uq_departments_code (code)
) ENGINE=InnoDB;

CREATE TABLE positions (
    position_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description TEXT NULL DEFAULT NULL,
    PRIMARY KEY (position_id),
    UNIQUE KEY uq_positions_name (name)
) ENGINE=InnoDB;

CREATE TABLE employees (
    employee_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    personnel_number VARCHAR(20) NOT NULL,
    last_name VARCHAR(80) NOT NULL,
    first_name VARCHAR(80) NOT NULL,
    middle_name VARCHAR(80) NULL DEFAULT NULL,
    department_id INT UNSIGNED NOT NULL,
    position_id INT UNSIGNED NOT NULL,
    hire_date DATE NOT NULL,
    dismissal_date DATE NULL DEFAULT NULL,
    PRIMARY KEY (employee_id),
    UNIQUE KEY uq_employees_personnel_number (personnel_number),
    KEY idx_employees_department_position (department_id, position_id),
    CONSTRAINT fk_employees_department FOREIGN KEY (department_id)
        REFERENCES departments (department_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_employees_position FOREIGN KEY (position_id)
        REFERENCES positions (position_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_employees_dismissal_date
        CHECK (dismissal_date IS NULL OR dismissal_date >= hire_date)
) ENGINE=InnoDB;

CREATE TABLE shifts (
    shift_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    department_id INT UNSIGNED NOT NULL,
    name VARCHAR(80) NOT NULL,
    starts_at DATETIME NOT NULL,
    ends_at DATETIME NOT NULL,
    notes VARCHAR(500) NULL DEFAULT NULL,
    PRIMARY KEY (shift_id),
    UNIQUE KEY uq_shifts_department_name_start
        (department_id, name, starts_at),
    KEY idx_shifts_department_start (department_id, starts_at),
    CONSTRAINT fk_shifts_department FOREIGN KEY (department_id)
        REFERENCES departments (department_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_shifts_dates CHECK (ends_at > starts_at)
) ENGINE=InnoDB;

CREATE TABLE shift_employees (
    shift_id INT UNSIGNED NOT NULL,
    employee_id INT UNSIGNED NOT NULL,
    attendance_status ENUM('planned', 'present', 'absent')
        NOT NULL DEFAULT 'planned',
    PRIMARY KEY (shift_id, employee_id),
    KEY idx_shift_employees_employee_shift (employee_id, shift_id),
    CONSTRAINT fk_shift_employees_shift FOREIGN KEY (shift_id)
        REFERENCES shifts (shift_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_shift_employees_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE event_categories (
    category_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    description TEXT NULL DEFAULT NULL,
    PRIMARY KEY (category_id),
    UNIQUE KEY uq_event_categories_name (name)
) ENGINE=InnoDB;

CREATE TABLE event_types (
    event_type_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    category_id INT UNSIGNED NOT NULL,
    name VARCHAR(150) NOT NULL,
    description TEXT NULL DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (event_type_id),
    UNIQUE KEY uq_event_types_category_name (category_id, name),
    CONSTRAINT fk_event_types_category FOREIGN KEY (category_id)
        REFERENCES event_categories (category_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_event_types_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB;

CREATE TABLE position_requirements (
    requirement_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    position_id INT UNSIGNED NOT NULL,
    event_type_id INT UNSIGNED NOT NULL,
    frequency_type ENUM('per_shift', 'interval', 'once', 'on_demand') NOT NULL,
    interval_months SMALLINT UNSIGNED NULL DEFAULT NULL,
    effective_from DATE NOT NULL,
    notes VARCHAR(500) NULL DEFAULT NULL,
    PRIMARY KEY (requirement_id),
    UNIQUE KEY uq_position_requirements_position_type
        (position_id, event_type_id),
    KEY idx_position_requirements_type_position (event_type_id, position_id),
    CONSTRAINT fk_position_requirements_position FOREIGN KEY (position_id)
        REFERENCES positions (position_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_position_requirements_type FOREIGN KEY (event_type_id)
        REFERENCES event_types (event_type_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_position_requirements_interval CHECK (
        (frequency_type = 'interval'
            AND interval_months IS NOT NULL AND interval_months > 0)
        OR (frequency_type <> 'interval' AND interval_months IS NULL)
    )
) ENGINE=InnoDB;

CREATE TABLE events (
    event_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_type_id INT UNSIGNED NOT NULL,
    department_id INT UNSIGNED NOT NULL,
    instructor_id INT UNSIGNED NOT NULL,
    topic VARCHAR(255) NOT NULL,
    reason TEXT NULL DEFAULT NULL,
    starts_at DATETIME NOT NULL,
    ends_at DATETIME NULL DEFAULT NULL,
    location VARCHAR(150) NULL DEFAULT NULL,
    status ENUM('planned', 'held', 'cancelled') NOT NULL DEFAULT 'planned',
    protocol_number VARCHAR(50) NULL DEFAULT NULL,
    notes TEXT NULL DEFAULT NULL,
    PRIMARY KEY (event_id),
    KEY idx_events_type_status_start (event_type_id, status, starts_at),
    KEY idx_events_department_start (department_id, starts_at),
    CONSTRAINT fk_events_type FOREIGN KEY (event_type_id)
        REFERENCES event_types (event_type_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_events_department FOREIGN KEY (department_id)
        REFERENCES departments (department_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_events_instructor FOREIGN KEY (instructor_id)
        REFERENCES employees (employee_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT chk_events_dates CHECK (ends_at IS NULL OR ends_at >= starts_at)
) ENGINE=InnoDB;

CREATE TABLE event_results (
    event_id INT UNSIGNED NOT NULL,
    employee_id INT UNSIGNED NOT NULL,
    result ENUM('pending', 'completed', 'failed', 'absent')
        NOT NULL DEFAULT 'pending',
    document_number VARCHAR(50) NULL DEFAULT NULL,
    recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT NULL DEFAULT NULL,
    PRIMARY KEY (event_id, employee_id),
    KEY idx_event_results_employee_result_event (employee_id, result, event_id),
    CONSTRAINT fk_event_results_event FOREIGN KEY (event_id)
        REFERENCES events (event_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_event_results_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE employee_supervisors (
    employee_id INT UNSIGNED NOT NULL,
    supervisor_id INT UNSIGNED NOT NULL,
    PRIMARY KEY (employee_id),
    KEY idx_employee_supervisors_supervisor (supervisor_id),
    CONSTRAINT fk_employee_supervisors_employee FOREIGN KEY (employee_id)
        REFERENCES employees (employee_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_employee_supervisors_supervisor FOREIGN KEY (supervisor_id)
        REFERENCES employees (employee_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE event_shifts (
    event_id INT UNSIGNED NOT NULL,
    shift_id INT UNSIGNED NOT NULL,
    PRIMARY KEY (event_id),
    KEY idx_event_shifts_shift (shift_id),
    CONSTRAINT fk_event_shifts_event FOREIGN KEY (event_id)
        REFERENCES events (event_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_event_shifts_shift FOREIGN KEY (shift_id)
        REFERENCES shifts (shift_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;
