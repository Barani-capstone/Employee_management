#!/usr/bin/env python3
"""
Workforce Control System - Redesigned Edition
+ Pre-populate 100 employees using Faker
"""

import sqlite3
import os
import re
import csv
from datetime import datetime, date
from tabulate import tabulate
import random
from faker import Faker

DATABASE = "employees.db"
fake = Faker()

departments_list = ["HR", "Finance", "IT", "Marketing", "Operations", "Sales"]
roles_list = ["Manager", "Analyst", "Developer", "Executive", "Intern", "Lead"]

# ======================================================
# DATABASE SESSION MANAGER
# ======================================================

class DBSession:
    def __enter__(self):
        self.conn = sqlite3.connect(DATABASE)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.cur = self.conn.cursor()
        return self

    def execute(self, query, params=()):
        self.cur.execute(query, params)
        return self.cur

    def commit(self):
        self.conn.commit()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.conn.close()

# ======================================================
# INPUT VALIDATION LAYER
# ======================================================

class Validator:
    @staticmethod
    def name(prompt):
        while True:
            value = input(prompt).strip()
            if re.fullmatch(r"[A-Za-z ]{2,}", value):
                return value
            print("Invalid input. Alphabets only.")

    @staticmethod
    def number(prompt, minimum=None, maximum=None, allow_blank=False):
        while True:
            value = input(prompt).strip()
            if allow_blank and value == "":
                return None
            if value.isdigit():
                num = int(value)
                if (minimum is None or num >= minimum) and \
                   (maximum is None or num <= maximum):
                    return num
            print("Invalid number.")

    @staticmethod
    def text(prompt, allow_blank=False):
        while True:
            value = input(prompt).strip()
            if allow_blank and value == "":
                return None
            if re.fullmatch(r"[A-Za-z0-9 .,&()-]+", value):
                return value
            print("Invalid characters.")

    @staticmethod
    def salary(prompt, allow_blank=False):
        while True:
            value = input(prompt).strip()
            if allow_blank and value == "":
                return None
            try:
                val = float(value)
                if val >= 0:
                    return val
            except:
                pass
            print("Invalid salary.")

# ======================================================
# EMPLOYEE CORE OPERATIONS
# ======================================================

class EmployeeService:

    @staticmethod
    def create_employee():
        print("\n-- Register Employee --")

        full_name = Validator.name("Full Name: ")
        age = Validator.number("Age (18-65): ", 18, 65)
        location = Validator.text("Address: ")
        contact = input("Mobile (10 digits): ").strip()
        qualification = Validator.text("Education: ")
        department = Validator.text("Department: ")
        role = Validator.text("Role: ")
        pay = Validator.salary("Monthly Salary: ")

        with DBSession() as db:
            dept_id = EmployeeService._ensure_department(db, department)
            role_id = EmployeeService._ensure_role(db, role)

            db.execute("""
                INSERT INTO employees 
                (name, age, address, mobile, education, department_id,
                 position_id, monthly_salary, doj, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (full_name, age, location, contact,
                  qualification, dept_id, role_id,
                  pay, date.today()))

            db.commit()

        print("✔ Employee successfully onboarded.")

    @staticmethod
    def view_employee():
        emp_id = Validator.number("Employee ID: ")

        with DBSession() as db:
            row = db.execute("""
                SELECT e.id, e.name, e.age, e.monthly_salary,
                       d.name as department, p.title as role
                FROM employees e
                LEFT JOIN departments d ON d.id=e.department_id
                LEFT JOIN positions p ON p.id=e.position_id
                WHERE e.id=?
            """, (emp_id,)).fetchone()

        if not row:
            print("Employee not found.")
            return

        print(tabulate([row], headers=row.keys(), tablefmt="pretty"))

    @staticmethod
    def modify_employee():
        emp_id = Validator.number("Employee ID to modify: ")

        fields = {
            "age": Validator.number("New Age (blank skip): ", 18, 65, True),
            "monthly_salary": Validator.salary("New Salary (blank skip): ", True)
        }

        updates = {k: v for k, v in fields.items() if v is not None}

        if not updates:
            print("Nothing to update.")
            return

        clause = ", ".join(f"{k}=?" for k in updates)
        params = list(updates.values()) + [emp_id]

        with DBSession() as db:
            db.execute(f"UPDATE employees SET {clause} WHERE id=?", params)
            db.commit()

        print(" Updated successfully.")

    @staticmethod
    def deactivate_employee():
        emp_id = Validator.number("Employee ID to deactivate: ")

        with DBSession() as db:
            row = db.execute("SELECT doj FROM employees WHERE id=?",
                             (emp_id,)).fetchone()

            if not row:
                print("Employee not found.")
                return

            doj = datetime.strptime(row["doj"], "%Y-%m-%d").date()
            if (date.today() - doj).days < 30:
                print("Cannot deactivate before 1 month.")
                return

            db.execute("UPDATE employees SET is_active=0 WHERE id=?",
                       (emp_id,))
            db.commit()

        print("✔ Employee deactivated.")

    # ---------------- Private helpers ----------------

    @staticmethod
    def _ensure_department(db, name):
        row = db.execute("SELECT id FROM departments WHERE name=?",
                         (name,)).fetchone()
        if row:
            return row["id"]

        db.execute("INSERT INTO departments (name) VALUES (?)", (name,))
        return db.cur.lastrowid

    @staticmethod
    def _ensure_role(db, title):
        row = db.execute("SELECT id FROM positions WHERE title=?",
                         (title,)).fetchone()
        if row:
            return row["id"]

        db.execute("INSERT INTO positions (title, level) VALUES (?, 5)",
                   (title,))
        return db.cur.lastrowid

# ======================================================
# SEARCH & REPORTING
# ======================================================

class Analytics:

    @staticmethod
    def salary_ranking(desc=False):
        order = "DESC" if desc else "ASC"
        with DBSession() as db:
            rows = db.execute(f"""
                SELECT id, name, monthly_salary
                FROM employees
                ORDER BY monthly_salary {order}
            """).fetchall()

        print(tabulate(rows, headers=rows[0].keys()
              if rows else [], tablefmt="pretty"))

    @staticmethod
    def search_by_keyword():
        key = input("Search name keyword: ").strip()
        with DBSession() as db:
            rows = db.execute("""
                SELECT id, name FROM employees
                WHERE name LIKE ?
            """, ('%'+key+'%',)).fetchall()

        if rows:
            print(tabulate(rows, headers=rows[0].keys(),
                           tablefmt="pretty"))
        else:
            print("No results.")

# ======================================================
# FILE OPERATIONS
# ======================================================

class FileSync:

    @staticmethod
    def export_data():
        filename = "employees_export.csv"
        with DBSession() as db:
            rows = db.execute("SELECT * FROM employees").fetchall()

        if not rows:
            print("No employees to export.")
            return

        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r)

        print(f"Exported to {filename}")

# ======================================================
# PRE-POPULATE DATABASE WITH 100 EMPLOYEES
# ======================================================

def populate_100_employees():
    with DBSession() as db:
        # Check if employees already exist
        count = db.execute("SELECT COUNT(*) as cnt FROM employees").fetchone()["cnt"]
        if count >= 100:
            return  # Already populated

        for _ in range(100):
            name = fake.name()
            age = random.randint(22, 60)
            address = fake.address().replace("\n", ", ")
            mobile = fake.random_number(10, True)
            education = random.choice(["B.Sc", "B.Com", "B.Tech", "MBA", "M.Sc", "PhD"])
            department = random.choice(departments_list)
            role = random.choice(roles_list)
            salary = round(random.uniform(30000, 150000), 2)
            doj = fake.date_between(start_date='-5y', end_date='today')

            dept_id = EmployeeService._ensure_department(db, department)
            role_id = EmployeeService._ensure_role(db, role)

            db.execute("""
                INSERT INTO employees 
                (name, age, address, mobile, education, department_id, position_id, monthly_salary, doj, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (name, age, address, mobile, education, dept_id, role_id, salary, doj))
        db.commit()
    print("✔ 100 employees pre-populated in the database.")

# ======================================================
# MAIN NAVIGATION
# ======================================================

def dashboard():
    while True:
        print("\n=== Workforce Control Panel ===")
        print("1. Register Employee")
        print("2. View Employee")
        print("3. Modify Employee")
        print("4. Deactivate Employee")
        print("5. Salary Ranking")
        print("6. Search Employee")
        print("7. Export Data")
        print("0. Exit")

        choice = input("Select: ").strip()

        if choice == "1":
            EmployeeService.create_employee()
        elif choice == "2":
            EmployeeService.view_employee()
        elif choice == "3":
            EmployeeService.modify_employee()
        elif choice == "4":
            EmployeeService.deactivate_employee()
        elif choice == "5":
            Analytics.salary_ranking(True)
        elif choice == "6":
            Analytics.search_by_keyword()
        elif choice == "7":
            FileSync.export_data()
        elif choice == "0":
            print("Goodbye.")
            break
        else:
            print("Invalid selection.")

# ======================================================
# ENTRY POINT
# ======================================================

if __name__ == "__main__":
    if not os.path.exists(DATABASE):
        print("Database not found.")
    else:
        populate_100_employees()  # Pre-fill 100 employees
        dashboard()