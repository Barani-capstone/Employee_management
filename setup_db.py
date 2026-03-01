
"""Create and populate the SQLite database with sample data (100 employees)."""
import sqlite3, random, datetime
from faker import Faker

DB = 'employees.db'
fake = Faker()

departments = ['Engineering', 'Management', 'Finance', 'Sales', 'Board of Directors', 'HR', 'Support']
positions = [
    ('Intern', 1), ('Junior Engineer', 2), ('Engineer', 3), ('Senior Engineer', 4),
    ('Lead Engineer', 5), ('Manager', 6), ('Senior Manager', 7), ('Director', 8),
    ('VP', 9), ('CEO', 10)
]
techs = ['Python', 'Java', 'JavaScript', 'React', 'Node.js', 'SQL', 'AWS', 'Docker', 'Kubernetes', 'Go']

def create_schema(conn):
    with open('schema.sql', 'r') as f:
        conn.executescript(f.read())

def seed_basic(conn):
    cur = conn.cursor()
    # departments
    for d in departments:
        cur.execute('INSERT OR IGNORE INTO departments (name) VALUES (?)', (d,))
    # positions
    for title, level in positions:
        cur.execute('INSERT OR IGNORE INTO positions (title, level) VALUES (?,?)', (title, level))
    # tech stack
    for t in techs:
        cur.execute('INSERT OR IGNORE INTO tech_stack (name) VALUES (?)', (t,))
    conn.commit()

def random_doj():
    # random date in last 5 years
    start = datetime.date.today() - datetime.timedelta(days=5*365)
    days = random.randrange((datetime.date.today() - start).days + 1)
    return start + datetime.timedelta(days=days)

def seed_employees(conn, n=100):
    cur = conn.cursor()
    cur.execute('SELECT id FROM departments')
    dept_ids = [r[0] for r in cur.fetchall()]
    cur.execute('SELECT id FROM positions')
    pos_ids = [r[0] for r in cur.fetchall()]
    for i in range(n):
        name = fake.name()
        age = random.randint(21,60)
        address = fake.address().replace('\n', ', ')
        mobile = fake.phone_number()
        gender = random.choice(['Male','Female','Non-binary'])
        education = random.choice(['B.Tech','M.Tech','BBA','MBA','BSc','MSc'])
        doj = random_doj().isoformat()
        department_id = random.choice(dept_ids)
        position_id = random.choice(pos_ids)
        salary = round(random.uniform(20000,250000),2)
        cur.execute('''INSERT INTO employees (name,age,address,mobile,gender,education,doj,department_id,position_id,monthly_salary)
                       VALUES (?,?,?,?,?,?,?,?,?,?)''', (name,age,address,mobile,gender,education,doj,department_id,position_id,salary))
    conn.commit()

def seed_managers(conn):
    cur = conn.cursor()
    cur.execute('SELECT id FROM employees ORDER BY id')
    ids = [r[0] for r in cur.fetchall()]
    for eid in ids:
        # pick a manager different from employee, manager should have higher id occasionally
        mgr = random.choice(ids)
        if mgr == eid:
            mgr = ids[0] if ids[0] != eid else (ids[1] if len(ids)>1 else eid)
        try:
            cur.execute('INSERT OR REPLACE INTO managers (employee_id, manager_id) VALUES (?,?)', (eid, mgr))
        except Exception:
            pass
    conn.commit()

def seed_projects_and_assign(conn):
    cur = conn.cursor()
    project_names = ['Apollo','Hermes','Zeus','Hermione','Orion','Atlas','Helix','Nimbus','Aurora','Catalyst']
    for p in project_names:
        cur.execute('INSERT OR IGNORE INTO projects (name, description) VALUES (?,?)', (p, p + ' project'))
    conn.commit()
    cur.execute('SELECT id FROM projects')
    pids = [r[0] for r in cur.fetchall()]
    cur.execute('SELECT id FROM employees')
    eids = [r[0] for r in cur.fetchall()]
    import random, datetime
    for eid in eids:
        # 70% chance assigned to a project, otherwise leave for training (no project row)
        if random.random() < 0.7:
            pid = random.choice(pids)
            start = datetime.date.today() - datetime.timedelta(days=random.randint(30,1000))
            # 50% of those have ended
            if random.random() < 0.5:
                end = start + datetime.timedelta(days=random.randint(30,500))
                if end > datetime.date.today():
                    end = None
            else:
                end = None
            cur.execute('INSERT INTO employee_projects (employee_id, project_id, start_date, end_date, role) VALUES (?,?,?,?,?)', (eid, pid, start.isoformat(), end.isoformat() if end else None, random.choice(['Developer','QA','Lead','Analyst'])))
    conn.commit()

def seed_employee_tech(conn):
    cur = conn.cursor()
    cur.execute('SELECT id FROM tech_stack')
    tech_ids = [r[0] for r in cur.fetchall()]
    cur.execute('SELECT id, department_id FROM employees')
    for eid, dept in cur.fetchall():
        # Only engineering employees get tech entries mostly
        if dept and random.random() < 0.8:
            tech_sample = random.sample(tech_ids, k=random.randint(1,4))
            for t in tech_sample:
                cur.execute('INSERT INTO employee_tech (employee_id, tech_id, proficiency) VALUES (?,?,?)', (eid, t, random.choice(['beginner','intermediate','advanced'])))
    conn.commit()

def main():
    conn = sqlite3.connect(DB)
    create_schema(conn)
    seed_basic(conn)
    seed_employees(conn, 100)
    seed_managers(conn)
    seed_projects_and_assign(conn)
    seed_employee_tech(conn)
    conn.close()
    print('Database initialized: {}'.format(DB))

if __name__ == '__main__':
    main()
