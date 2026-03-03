
-- Schema for Employee Management System (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT UNIQUE NOT NULL,
    level INTEGER NOT NULL -- Nineleaps-like hierarchy level
    
    
);

CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    age INTEGER,
    address TEXT,
    mobile TEXT,
    gender TEXT,
    education TEXT,
    doj DATE, -- date of joining
    department_id INTEGER,
    position_id INTEGER,
    monthly_salary REAL DEFAULT 0,
    is_active INTEGER DEFAULT 1, -- soft delete flag (1 active, 0 deleted)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(department_id) REFERENCES departments(id),
    FOREIGN KEY(position_id) REFERENCES positions(id)
);

CREATE TABLE IF NOT EXISTS managers (
    employee_id INTEGER PRIMARY KEY, -- mentee
    manager_id INTEGER NOT NULL, -- manager (must be an employee)
    FOREIGN KEY(employee_id) REFERENCES employees(id),
    FOREIGN KEY(manager_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS employee_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    project_id INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NULL, -- null indicates current project
    role TEXT,
    FOREIGN KEY(employee_id) REFERENCES employees(id),
    FOREIGN KEY(project_id) REFERENCES projects(id)
);

CREATE TABLE IF NOT EXISTS tech_stack (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS employee_tech (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    tech_id INTEGER NOT NULL,
    proficiency TEXT, -- e.g., beginner/intermediate/advanced
    FOREIGN KEY(employee_id) REFERENCES employees(id),
    FOREIGN KEY(tech_id) REFERENCES tech_stack(id)
);
