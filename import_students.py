import os
import csv
import mysql.connector

# Connect to MySQL (use env vars with sensible defaults)
db = mysql.connector.connect(
    host=os.environ.get("MYSQL_HOST", "localhost"),
    user=os.environ.get("MYSQL_USER", "root"),
    password=os.environ.get("MYSQL_PASSWORD", ""),
    database=os.environ.get("MYSQL_DATABASE", "bus_campus"),
)

cursor = db.cursor()

# Ensure table exists (email unique for idempotent imports)
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS authorized_emails (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255),
        email VARCHAR(255) UNIQUE,
        department VARCHAR(255),
        password VARCHAR(255)
    )
    """
)

def clean(value: str) -> str:
    if value is None:
        return ''
    s = str(value).strip()
    return '' if s.lower() == 'nan' else s

# Read CSV safely
with open('student.csv', 'r', newline='') as f:
    reader = csv.DictReader(f)
    for i, row in enumerate(reader, start=1):
        name = clean(row.get('name'))
        email = clean(row.get('email'))
        department = clean(row.get('department'))
        password = clean(row.get('password'))

        if not email:
            print(f"Skipping row {i}: missing email -> {row}")
            continue

        try:
            cursor.execute(
                """
                INSERT INTO authorized_emails (name, email, department, password)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE name=VALUES(name), department=VALUES(department), password=VALUES(password)
                """,
                (name, email, department, password),
            )
        except Exception as e:
            print(f"Error inserting row {i}: {e}")

# Commit and close
db.commit()
cursor.close()
db.close()

print("All valid students imported successfully!")
