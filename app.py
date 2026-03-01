#!/usr/bin/env python3
"""
Employee Management CLI - Final All-in-one Version (No email/PAN)

Features:
- Add / View / Update (name immutable) / Soft-delete (>= 1 month) employees
- List employees (department, position, gender)
- Calculate monthly salary per employee (or all)
- Export / Import CSV
- Assign project (keeps project history), view & update project entries
- Assign manager & view manager + mentees (ensures manager exists)
- Add / View tech stack for employees
- Search by name, tech stack, project name
- Sort employees by salary
- Validation for Add & Update (re-prompt until valid)
- Menu redisplays after each action
Requires: tabulate, SQLite DB with the schema (employees, departments, positions,
managers, projects, employee_projects, tech_stack, employee_tech).
"""
import sqlite3
import os
import re
import datetime
import csv
from datetime import datetime as dt
from tabulate import tabulate

DB = "employees.db"

# -----------------------
# DB helpers
# -----------------------
def connect():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def fetch_one(query, params=()):
    c = connect()
    r = c.execute(query, params).fetchone()
    c.close()
    return r

def fetch_all(query, params=()):
    c = connect()
    r = c.execute(query, params).fetchall()
    c.close()
    return r

def execute(query, params=()):
    c = connect()
    cur = c.cursor()
    cur.execute(query, params)
    c.commit()
    last = cur.lastrowid
    c.close()
    return last

# -----------------------
# Validation helpers (support allow_blank for update flows)
# -----------------------
def input_alpha(prompt, allow_blank=False):
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        if re.fullmatch(r"[A-Za-z ]+", val):
            return val
        print("❌ Invalid — letters and spaces only.")

def input_age(prompt="Age: ", allow_blank=False):
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        if val.isdigit() and 18 <= int(val) <= 65:
            return int(val)
        print("❌ Invalid age — must be an integer between 18 and 65.")

def input_mobile(prompt="Mobile (10 digits): ", allow_blank=False):
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        if re.fullmatch(r"\d{10}", val):
            return val
        print("❌ Invalid mobile — must be exactly 10 digits (numbers only).")

def input_gender(prompt="Gender (Male/Female/Non-binary): ", allow_blank=False):
    valid = {"male","female","non-binary"}
    while True:
        val = input(prompt).strip().lower()
        if allow_blank and val == "":
            return ""
        if val in valid:
            return val.capitalize()
        print("❌ Invalid — choose Male, Female, or Non-binary.")

def input_date(prompt="Date (YYYY-MM-DD): ", allow_blank=False):
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        if val == "":
            # default to today if not allowing blank (used in add)
            return datetime.date.today().isoformat()
        try:
            dt.strptime(val, "%Y-%m-%d")
            return val
        except ValueError:
            print("❌ Invalid date — format must be YYYY-MM-DD.")

def input_salary(prompt="Monthly Salary: ", allow_blank=False):
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        try:
            s = float(val)
            if s >= 0:
                return s
        except Exception:
            pass
        print("❌ Invalid salary — enter a non-negative number (e.g., 50000).")

def input_text(prompt, allow_blank=False):
    # allow some punctuation commonly found in dept/position names
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return ""
        if val == "" and allow_blank:
            return ""
        if re.fullmatch(r"[A-Za-z0-9 .,&()-]+", val):
            return val
        print("❌ Invalid text — letters, numbers and common punctuation only.")

# -----------------------
# Utility helpers
# -----------------------
def print_table(rows, headers=None):
    if not rows:
        print("No results.")
        return
    print(tabulate(rows, headers=headers, tablefmt="pretty"))

def require_db():
    if not os.path.exists(DB):
        print("❌ Database not found. Run setup_db.py to create employees.db and schema.")
        return False
    return True

def get_or_create_department(name):
    if not name:
        return None
    row = fetch_one("SELECT id FROM departments WHERE name=?", (name,))
    if row:
        return row["id"]
    return execute("INSERT INTO departments (name) VALUES (?)", (name,))

def get_or_create_position(title, level=5):
    if not title:
        return None
    row = fetch_one("SELECT id FROM positions WHERE title=?", (title,))
    if row:
        return row["id"]
    return execute("INSERT INTO positions (title, level) VALUES (?,?)", (title, level))

def choose_manager_auto():
    # choose most senior active employee by position.level
    row = fetch_one("""SELECT e.id FROM employees e
                       JOIN positions p ON e.position_id=p.id
                       WHERE e.is_active=1
                       ORDER BY p.level DESC LIMIT 1""")
    if row:
        return row["id"]
    r2 = fetch_one("SELECT id FROM employees WHERE is_active=1 LIMIT 1")
    if r2:
        return r2["id"]
    return None

# -----------------------
# Core features
# -----------------------
def add_employee_interactive():
    """Add a new employee (validated inputs)"""
    print("\n-- Add New Employee --")
    name = input_alpha("Name: ")
    age = input_age("Age: ")
    address = input_text("Address: ")
    mobile = input_mobile("Mobile (10 digits): ")
    gender = input_gender("Gender (Male/Female/Non-binary): ")
    education = input_text("Education: ")
    doj = input_date("Date of Joining (YYYY-MM-DD) [blank=today]: ")
    department = input_text("Department (e.g., Engineering): ")
    position = input_text("Position (e.g., Engineer): ")
    monthly_salary = input_salary("Monthly Salary: ")

    dept_id = get_or_create_department(department) if department else None
    pos_id = get_or_create_position(position) if position else None

    # manager assignment
    mgr_input = input("Manager ID (leave blank to auto-assign): ").strip()
    if mgr_input:
        try:
            mgr_id = int(mgr_input)
            chk = fetch_one("SELECT id FROM employees WHERE id=? AND is_active=1", (mgr_id,))
            if not chk:
                print("⚠️ Manager not found/ inactive; auto-assigning senior manager.")
                mgr_id = choose_manager_auto()
        except ValueError:
            mgr_id = choose_manager_auto()
    else:
        mgr_id = choose_manager_auto()

    conn = connect()
    cur = conn.cursor()
    cur.execute("""INSERT INTO employees
                 (name, age, address, mobile, gender, education, doj, department_id, position_id, monthly_salary, is_active, created_at, updated_at)
                 VALUES (?,?,?,?,?,?,?,?,?,?,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                (name, age, address, mobile, gender, education, doj, dept_id, pos_id, monthly_salary))
    emp_id = cur.lastrowid
    if mgr_id:
        try:
            cur.execute("INSERT OR REPLACE INTO managers (employee_id, manager_id) VALUES (?,?)", (emp_id, mgr_id))
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    print(f"✅ Added employee id={emp_id} name={name}")

def view_employee():
    try:
        eid = int(input("Employee ID: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    row = fetch_one("""SELECT e.*, d.name as department, p.title as position
                       FROM employees e
                       LEFT JOIN departments d ON e.department_id=d.id
                       LEFT JOIN positions p ON e.position_id=p.id
                       WHERE e.id=?""", (eid,))
    if not row:
        print("Employee not found.")
        return
    print("\n--- Employee Details ---")
    for k, v in dict(row).items():
        print(f"{k}: {v}")

    # manager
    mgr = fetch_one("""SELECT em.id, em.name FROM managers m JOIN employees em ON em.id=m.manager_id WHERE m.employee_id=?""", (eid,))
    if mgr:
        print("\nManager:", mgr["name"])
    else:
        print("\nManager: Not assigned")

    # projects
    projs = fetch_all("""SELECT ep.id, pr.name, ep.start_date, ep.end_date, ep.role
                        FROM employee_projects ep JOIN projects pr ON pr.id=ep.project_id
                        WHERE ep.employee_id=? ORDER BY ep.start_date DESC""", (eid,))
    if projs:
        print("\nProjects (most recent first):")
        print_table([(r["id"], r["name"], r["start_date"], r["end_date"] or "present", r["role"]) for r in projs],
                    headers=["ep_id","project","start","end","role"])
    else:
        print("\nProjects: None (Training)")

    # tech
    techs = fetch_all("""SELECT t.name, et.proficiency FROM employee_tech et JOIN tech_stack t ON t.id=et.tech_id WHERE et.employee_id=?""", (eid,))
    if techs:
        print("\nTech Stack:")
        print_table([(r["name"], r["proficiency"]) for r in techs], headers=["tech","proficiency"])
    else:
        print("\nTech Stack: None")

def update_employee():
    """Update employee with validation (name cannot be updated)"""
    try:
        eid = int(input("Employee ID to update: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    row = fetch_one("SELECT * FROM employees WHERE id=?", (eid,))
    if not row:
        print("Employee not found.")
        return
    print("Leave blank to keep current value.\n(You will be re-prompted until valid or blank to keep)")

    # age - allow blank keep
    age = input_age("Age: ", allow_blank=True)
    age = row["age"] if age == "" else age

    address = input_text("Address: ", allow_blank=True)
    address = row["address"] if address == "" else address

    mobile = input_mobile("Mobile (10 digits): ", allow_blank=True)
    mobile = row["mobile"] if mobile == "" else mobile

    gender = input_gender("Gender (Male/Female/Non-binary): ", allow_blank=True)
    gender = row["gender"] if gender == "" else gender

    education = input_text("Education: ", allow_blank=True)
    education = row["education"] if education == "" else education

    doj = input_date("Date of Joining (YYYY-MM-DD): ", allow_blank=True)
    doj = row["doj"] if doj == "" else doj

    department = input_text("Department: ", allow_blank=True)
    position = input_text("Position: ", allow_blank=True)

    monthly_salary = input_salary("Monthly Salary: ", allow_blank=True)
    monthly_salary = row["monthly_salary"] if monthly_salary == "" else monthly_salary

    updates = {
        "age": age,
        "address": address,
        "mobile": mobile,
        "gender": gender,
        "education": education,
        "doj": doj,
        "monthly_salary": monthly_salary
    }
    if department != "":
        updates["department_id"] = get_or_create_department(department)
    if position != "":
        updates["position_id"] = get_or_create_position(position)

    set_clause = ", ".join([f"{k}=?" for k in updates.keys()])
    params = list(updates.values()) + [eid]
    execute(f"UPDATE employees SET {set_clause}, updated_at=CURRENT_TIMESTAMP WHERE id=?", params)
    print("✅ Employee updated.")

def soft_delete_employee():
    try:
        eid = int(input("Employee ID to soft-delete: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    row = fetch_one("SELECT doj, is_active FROM employees WHERE id=?", (eid,))
    if not row:
        print("Employee not found.")
        return
    if row["is_active"] == 0:
        print("Already inactive.")
        return
    try:
        doj = datetime.date.fromisoformat(row["doj"])
    except Exception:
        print("Invalid DOJ in DB — cannot delete.")
        return
    if (datetime.date.today() - doj).days < 30:
        print("❌ Cannot delete — employee worked less than 1 month.")
        return
    execute("UPDATE employees SET is_active=0, updated_at=CURRENT_TIMESTAMP WHERE id=?", (eid,))
    print("🗑️ Employee soft-deleted (is_active=0).")

def list_employees():
    rows = fetch_all("""SELECT e.id, e.name, d.name as department, p.title as position, e.gender, e.monthly_salary, e.is_active
                        FROM employees e
                        LEFT JOIN departments d ON d.id=e.department_id
                        LEFT JOIN positions p ON p.id=e.position_id
                        ORDER BY e.id""")
    print_table([(r["id"], r["name"], r["department"], r["position"], r["gender"], r["monthly_salary"], "active" if r["is_active"] else "inactive") for r in rows],
                headers=["ID","Name","Department","Position","Gender","Monthly Salary","Status"])

def calc_monthly_salary():
    inp = input("Employee ID (leave blank to list all): ").strip()
    if inp:
        try:
            eid = int(inp)
        except ValueError:
            print("Invalid ID.")
            return
        row = fetch_one("SELECT id, name, monthly_salary FROM employees WHERE id=?", (eid,))
        if not row:
            print("Employee not found.")
            return
        print_table([(row["id"], row["name"], row["monthly_salary"])], headers=["ID","Name","Monthly Salary"])
    else:
        rows = fetch_all("SELECT id, name, monthly_salary FROM employees ORDER BY monthly_salary DESC")
        print_table([(r["id"], r["name"], r["monthly_salary"]) for r in rows], headers=["ID","Name","Monthly Salary"])

# -----------------------
# CSV Export / Import
# -----------------------
def export_csv():
    path = input("Export CSV path (default export_employees.csv): ").strip() or "export_employees.csv"
    rows = fetch_all("""SELECT e.id, e.name, e.age, e.address, e.mobile, e.gender, e.education,
                               e.doj, d.name as department, p.title as position, e.monthly_salary, e.is_active
                        FROM employees e
                        LEFT JOIN departments d ON d.id=e.department_id
                        LEFT JOIN positions p ON p.id=e.position_id""")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id","name","age","address","mobile","gender","education","doj","department","position","monthly_salary","is_active"])
        for r in rows:
            writer.writerow([r["id"], r["name"], r["age"], r["address"], r["mobile"], r["gender"], r["education"], r["doj"], r["department"], r["position"], r["monthly_salary"], r["is_active"]])
    print(f"✅ Exported {len(rows)} rows to {path}")

def import_csv():
    path = input("CSV path to import (header required - name, doj, department, position, monthly_salary): ").strip()
    if not os.path.exists(path):
        print("File not found.")
        return
    inserted = 0
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        conn = connect()
        cur = conn.cursor()
        for row in reader:
            name = row.get("name")
            if not name:
                print("Skipping row w/o name.")
                continue
            # minimal validation attempts; heavy validation handled in interactive add
            age = int(row.get("age")) if row.get("age") and row.get("age").isdigit() else None
            address = row.get("address") or ""
            mobile = row.get("mobile") or ""
            gender = row.get("gender") or ""
            education = row.get("education") or ""
            doj = row.get("doj") or datetime.date.today().isoformat()
            dept = row.get("department") or ""
            pos = row.get("position") or ""
            try:
                salary = float(row.get("monthly_salary") or 0)
            except Exception:
                salary = 0.0
            dept_id = get_or_create_department(dept) if dept else None
            pos_id = get_or_create_position(pos) if pos else None
            cur.execute("""INSERT INTO employees (name, age, address, mobile, gender, education, doj, department_id, position_id, monthly_salary, is_active, created_at, updated_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                        (name, age, address, mobile, gender, education, doj, dept_id, pos_id, salary))
            emp_id = cur.lastrowid
            # auto-assign manager if possible
            mgr = choose_manager_auto()
            if mgr:
                try:
                    cur.execute("INSERT OR REPLACE INTO managers (employee_id, manager_id) VALUES (?,?)", (emp_id, mgr))
                except sqlite3.IntegrityError:
                    pass
            inserted += 1
        conn.commit()
        conn.close()
    print(f"✅ Imported {inserted} employees from {path}")

# -----------------------
# Project features
# -----------------------
def assign_project():
    try:
        eid = int(input("Employee ID to assign project: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    pname = input_text("Project name: ")
    if not pname:
        print("Project name required.")
        return
    role = input_text("Role (Developer/QA/Lead/Analyst): ")
    if role == "":
        role = "Developer"
    start_date = input_date("Start date (YYYY-MM-DD) [blank=today]: ")
    # ensure project exists
    p = fetch_one("SELECT id FROM projects WHERE name=?", (pname,))
    if p:
        pid = p["id"]
    else:
        pid = execute("INSERT INTO projects (name, description) VALUES (?,?)", (pname, pname + " project"))
    # end existing current project entries
    execute("UPDATE employee_projects SET end_date=? WHERE employee_id=? AND end_date IS NULL", (start_date, eid))
    execute("INSERT INTO employee_projects (employee_id, project_id, start_date, end_date, role) VALUES (?,?,?,?,?)", (eid, pid, start_date, None, role))
    print(f"✅ Assigned project '{pname}' to employee {eid} starting {start_date}")

def view_projects():
    try:
        eid = int(input("Employee ID to view projects: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    rows = fetch_all("""SELECT ep.id, pr.name, ep.start_date, ep.end_date, ep.role
                        FROM employee_projects ep JOIN projects pr ON pr.id=ep.project_id
                        WHERE ep.employee_id=? ORDER BY ep.start_date DESC""", (eid,))
    if not rows:
        print("No projects for this employee (Training).")
        return
    print_table([(r["id"], r["name"], r["start_date"], r["end_date"] or "present", r["role"]) for r in rows],
                headers=["ep_id","project","start","end","role"])

def update_project_entry():
    try:
        ep_id = int(input("employee_projects id (ep_id) to update: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    row = fetch_one("SELECT * FROM employee_projects WHERE id=?", (ep_id,))
    if not row:
        print("Project entry not found.")
        return
    print("Current entry:", dict(row))
    new_role = input_text(f"New role (current: {row['role']}) [blank to keep]: ", allow_blank=True)
    new_end = input_date(f"New end date (current: {row['end_date'] or 'NULL'}) [blank to keep]: ", allow_blank=True)
    updates = {}
    if new_role != "":
        updates["role"] = new_role
    if new_end != "":
        updates["end_date"] = new_end
    if not updates:
        print("Nothing to update.")
        return
    set_clause = ", ".join([f"{k}=?" for k in updates.keys()])
    params = list(updates.values()) + [ep_id]
    execute(f"UPDATE employee_projects SET {set_clause} WHERE id=?", params)
    print("✅ Project entry updated.")

# -----------------------
# Manager features
# -----------------------
def assign_manager():
    try:
        eid = int(input("Employee ID to assign manager: ").strip())
        mid = int(input("Manager ID: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    # check manager exists & active
    m = fetch_one("SELECT id FROM employees WHERE id=? AND is_active=1", (mid,))
    if not m:
        print("Manager not found or inactive.")
        return
    execute("INSERT OR REPLACE INTO managers (employee_id, manager_id) VALUES (?,?)", (eid, mid))
    print("✅ Manager assigned.")

def view_manager_details():
    try:
        eid = int(input("Employee ID to view manager: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    mgr = fetch_one("""SELECT m.manager_id, e.name FROM managers m JOIN employees e ON e.id=m.manager_id WHERE m.employee_id=?""", (eid,))
    if not mgr:
        print("Manager not assigned.")
        return
    print("Manager:", mgr["name"])
    mentees = fetch_all("""SELECT e.id, e.name FROM managers m JOIN employees e ON e.id=m.employee_id WHERE m.manager_id=?""", (mgr["manager_id"],))
    if mentees:
        print("\nMentees:")
        print_table([(r["id"], r["name"]) for r in mentees], headers=["ID","Name"])
    else:
        print("No mentees found.")

# -----------------------
# Tech stack features
# -----------------------
def add_tech():
    try:
        eid = int(input("Employee ID to add tech: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    tech = input_text("Tech name (e.g., Python): ")
    if tech == "":
        print("Tech required.")
        return
    prof = input_text("Proficiency (beginner/intermediate/advanced) [default intermediate]: ", allow_blank=True)
    if prof == "":
        prof = "intermediate"
    t = fetch_one("SELECT id FROM tech_stack WHERE name=?", (tech,))
    if t:
        tid = t["id"]
    else:
        tid = execute("INSERT INTO tech_stack (name) VALUES (?)", (tech,))
    execute("INSERT INTO employee_tech (employee_id, tech_id, proficiency) VALUES (?,?,?)", (eid, tid, prof))
    print("✅ Tech added.")

def view_tech():
    try:
        eid = int(input("Employee ID to view tech stack: ").strip())
    except ValueError:
        print("Invalid ID.")
        return
    rows = fetch_all("""SELECT t.name, et.proficiency FROM employee_tech et JOIN tech_stack t ON t.id=et.tech_id WHERE et.employee_id=?""", (eid,))
    if not rows:
        print("No techs recorded.")
        return
    print_table([(r["name"], r["proficiency"]) for r in rows], headers=["Tech","Proficiency"])

# -----------------------
# Search & Sort
# -----------------------
def search_by_name():
    q = input("Name query (partial match): ").strip()
    if not q:
        print("Query required.")
        return
    rows = fetch_all("SELECT id, name FROM employees WHERE name LIKE ?", ('%'+q+'%',))
    if not rows:
        print("No matches.")
        return
    print_table([(r["id"], r["name"]) for r in rows], headers=["ID","Name"])

def search_by_tech():
    q = input("Tech query (partial): ").strip()
    if not q:
        print("Query required.")
        return
    rows = fetch_all("""SELECT e.id, e.name, t.name as tech FROM employee_tech et
                        JOIN employees e ON e.id=et.employee_id
                        JOIN tech_stack t ON t.id=et.tech_id
                        WHERE t.name LIKE ?""", ('%'+q+'%',))
    if not rows:
        print("No matches.")
        return
    print_table([(r["id"], r["name"], r["tech"]) for r in rows], headers=["ID","Name","Tech"])

def search_by_project():
    q = input("Project name query (partial): ").strip()
    if not q:
        print("Query required.")
        return
    rows = fetch_all("""SELECT DISTINCT e.id, e.name, pr.name as project FROM employee_projects ep
                        JOIN employees e ON e.id=ep.employee_id
                        JOIN projects pr ON pr.id=ep.project_id
                        WHERE pr.name LIKE ?""", ('%'+q+'%',))
    if not rows:
        print("No matches.")
        return
    print_table([(r["id"], r["name"], r["project"]) for r in rows], headers=["ID","Name","Project"])

def sort_by_salary():
    desc = input("Sort by salary descending? (y/N): ").strip().lower() == "y"
    rows = fetch_all("SELECT id, name, monthly_salary FROM employees ORDER BY monthly_salary " + ("DESC" if desc else "ASC"))
    print_table([(r["id"], r["name"], r["monthly_salary"]) for r in rows], headers=["ID","Name","Monthly Salary"])

# -----------------------
# Main menu
# -----------------------
def main_menu():
    if not require_db():
        return
    while True:
        print("\n=========== EMPLOYEE MANAGEMENT SYSTEM ===========")
        print("1. Add new employee")
        print("2. View employee")
        print("3. Update employee info (name cannot be updated)")
        print("4. Delete employee (soft; must have worked > 1 month)")
        print("5. List employees (dept, position, gender)")
        print("6. Calculate monthly salary (single or all)")
        print("7. Export employees to CSV")
        print("8. Import employees from CSV")
        print("9. Assign project to employee")
        print("10. View employee's projects (past & present)")
        print("11. Update employee's project entry (preserves past entries)")
        print("12. Assign manager to employee")
        print("13. View manager details (and mentees)")
        print("14. Add tech stack for employee")
        print("15. View employee's tech stack")
        print("16. Search employees by name")
        print("17. Search employees by tech stack")
        print("18. Search employees by project name")
        print("19. Sort employees by salary")
        print("0. Exit")
        print("==================================================")
        opt = input("Select option: ").strip()
        try:
            opt_i = int(opt)
        except ValueError:
            print("Invalid option.")
            continue

        try:
            if opt_i == 0:
                print("Bye 👋")
                break
            elif opt_i == 1:
                add_employee_interactive()
            elif opt_i == 2:
                view_employee()
            elif opt_i == 3:
                update_employee()
            elif opt_i == 4:
                soft_delete_employee()
            elif opt_i == 5:
                list_employees()
            elif opt_i == 6:
                calc_monthly_salary()
            elif opt_i == 7:
                export_csv()
            elif opt_i == 8:
                import_csv()
            elif opt_i == 9:
                assign_project()
            elif opt_i == 10:
                view_projects()
            elif opt_i == 11:
                update_project_entry()
            elif opt_i == 12:
                assign_manager()
            elif opt_i == 13:
                view_manager_details()
            elif opt_i == 14:
                add_tech()
            elif opt_i == 15:
                view_tech()
            elif opt_i == 16:
                search_by_name()
            elif opt_i == 17:
                search_by_tech()
            elif opt_i == 18:
                search_by_project()
            elif opt_i == 19:
                sort_by_salary()
            else:
                print("Invalid option.")
        except Exception as e:
            print("An error occurred:", e)
        # menu auto redisplays after each action

if __name__ == "__main__":
    main_menu()