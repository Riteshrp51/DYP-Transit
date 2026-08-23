from flask import Flask, render_template, request, redirect, url_for, flash, session
import os
import json
import csv
from datetime import datetime
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

# ---------- CONFIG ----------
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-change-me')

# ---------- MYSQL CONFIG ----------
db = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME"),
    port=int(os.getenv("DB_PORT", 3306))
)

cursor = db.cursor(buffered=True, dictionary=True)


def ensure_tables():
    """Create required tables if they don't exist (minimal schemas)."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255) UNIQUE,
            email VARCHAR(255),
            roll_no VARCHAR(64),
            department VARCHAR(255),
            year VARCHAR(32),
            password VARCHAR(255)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS buses (
            bus_id VARCHAR(64) PRIMARY KEY,
            driver_name VARCHAR(255),
            capacity INT DEFAULT 0,
            original_capacity INT DEFAULT 0,
            from_location VARCHAR(255),
            to_location VARCHAR(255),
            routes TEXT,
            image VARCHAR(255)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schedules (
            id INT AUTO_INCREMENT PRIMARY KEY,
            bus_id VARCHAR(64),
            route VARCHAR(255),
            departure VARCHAR(64),
            arrival VARCHAR(64),
            days VARCHAR(255)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            bus_id VARCHAR(64),
            status VARCHAR(20),
            message TEXT,
            date DATETIME
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255),
            email VARCHAR(255),
            roll_no VARCHAR(64),
            year VARCHAR(32),
            department VARCHAR(255),
            bus_id VARCHAR(64),
            from_place VARCHAR(255),
            to_place VARCHAR(255),
            pickup_route VARCHAR(255),
            date DATETIME,
            status VARCHAR(20) DEFAULT 'pending'
        )
        """
    )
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
    db.commit()


# Ensure tables and compatible columns exist at startup
ensure_tables()
# Add columns for older databases (ignore if already present)
try:
    cursor.execute("ALTER TABLE buses ADD COLUMN original_capacity INT DEFAULT 0")
    db.commit()
except mysql.connector.Error:
    pass
try:
    cursor.execute("ALTER TABLE users ADD COLUMN email VARCHAR(255)")
    db.commit()
except mysql.connector.Error:
    pass
try:
    cursor.execute("ALTER TABLE bookings ADD COLUMN status VARCHAR(20) DEFAULT 'pending'")
    db.commit()
except mysql.connector.Error:
    pass


# ---------- FILE HANDLING FUNCTIONS ----------

def load_data(file_name, default_list=None):
    """Load data from a .txt file (semicolon separated)."""
    if default_list is None:
        default_list = []

    data_list = []

    if os.path.exists(file_name):
        with open(file_name, 'r') as f:
            for line in f:
                line = line.strip()
                if line:
                    data_list.append(line)
    else:
        open(file_name, 'w').close()

    return data_list


def save_data(file_name, lines):
    """Save list of strings to a file."""
    with open(file_name, 'w') as f:
        for line in lines:
            f.write(line + '\n')


# ---------- BUSES ----------

def load_buses():
    cursor.execute("SELECT * FROM buses")
    buses = cursor.fetchall()
    for bus in buses:
        routes_val = bus.get('routes')
        if routes_val and str(routes_val).startswith('['):
            bus['routes'] = json.loads(routes_val)
        else:
            bus['routes'] = routes_val.split('|') if routes_val else []
    return buses


def save_buses(buses):
    lines = []
    for bus in buses:
        line = ';'.join([
            bus.get('bus_id', ''),
            bus.get('driver_name', ''),
            str(bus.get('capacity', 0)),
            bus.get('from', ''),
            bus.get('to', ''),
            '|'.join(bus.get('routes', [])),
            bus.get('image', '')
        ])
        lines.append(line)
    save_data('buses.txt', lines)
    flash('Buses saved successfully.')


# ---------- SCHEDULES ----------

def load_schedules():
    cursor.execute("SELECT * FROM schedules")
    schedules = cursor.fetchall()
    for s in schedules:
        s['days'] = s['days'].split(',') if s['days'] else []
    return schedules


def save_schedule(schedule):
    cursor.execute(
        """
        INSERT INTO schedules (bus_id, route, departure, arrival, days)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            schedule['bus_id'],
            schedule['route'],
            schedule['departure'],
            schedule['arrival'],
            ','.join(schedule['days']),
        ),
    )
    db.commit()


# ---------- USERS WITH MYSQL ----------

def load_user(username):
    with open('student.csv', 'r') as file:
        reader = csv.DictReader(file)
        for row in reader:
            if row['email'].strip() == username or row['name'].strip() == username:
                # Fetch year from MySQL users table
                cursor.execute("SELECT year FROM users WHERE username = %s", (row['name'].strip(),))
                year_result = cursor.fetchone()
                year = year_result['year'] if year_result and year_result['year'] else ''
                return {
                    'username': row['name'].strip(),
                    'email': row['email'].strip(),
                    'password': row['password'],
                    'roll_no': row['roll_no'].strip(),
                    'department': row['department'].strip(),
                    'year': year,
                }
    return None


def save_user(username, hashed_password):
    cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, hashed_password))
    db.commit()


# ---------- NOTIFICATIONS ----------

def load_notifications():
    cursor.execute("SELECT * FROM notifications ORDER BY date DESC")
    notifications = cursor.fetchall()
    for n in notifications:
        status = (n.get('status') or '').lower()
        if status == 'coming today':
            n['status_icon'] = 'fa-check-circle'
        elif status == 'delayed':
            n['status_icon'] = 'fa-exclamation-triangle'
        elif status == 'cancelled':
            n['status_icon'] = 'fa-times-circle'
        else:
            n['status_icon'] = 'fa-info-circle'
    return notifications


def save_notification(notification):
    cursor.execute(
        """
        INSERT INTO notifications (bus_id, status, message, date)
        VALUES (%s, %s, %s, %s)
        """,
        (
            notification['bus_id'],
            notification['status'],
            notification['message'],
            notification['date'],
        ),
    )
    db.commit()


# ---------- ROUTES ----------

@app.route('/')
def index():
    if 'username' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        # Admin login
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["username"] = username
            session["role"] = "admin"
            flash("Admin login successful!")
            return redirect(url_for("dashboard"))

        # Student login from student.csv
        try:
            with open("student.csv", "r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name_match = row.get("name", "").strip().lower() == username.lower()
                    email_match = row.get("email", "").strip().lower() == username.lower()
                    roll_match = row.get("roll_no", "").strip().lower() == username.lower()

                    if name_match or email_match or roll_match:
                        if not row.get("password", "").strip():
                            flash("You need to signup first to create a password.")
                            return redirect(url_for("signup"))
                        elif check_password_hash(row["password"].strip(), password):
                            # Fetch year from MySQL users table if available
                            try:
                                cursor.execute(
                                    "SELECT year FROM users WHERE username = %s OR email = %s",
                                    (row.get("name", "").strip(), row.get("email", "").strip())
                                )
                                year_res = cursor.fetchone()
                                year = year_res['year'] if year_res and year_res.get('year') else ''
                            except Exception:
                                year = ''

                            # Store all details in session
                            session["username"] = row.get("name", "").strip()
                            session["email"] = row.get("email", "").strip()
                            session["roll_no"] = row.get("roll_no", "").strip()
                            session["department"] = row.get("department", "").strip()
                            session["year"] = year
                            session["role"] = "student"
                            flash("Login successful!")
                            return redirect(url_for("student_dashboard"))
                        else:
                            flash("Invalid password.")
                            return redirect(url_for("login"))
        except FileNotFoundError:
            flash("Student records not found.")
            return redirect(url_for("login"))

        # Fallback check MySQL users table
        try:
            cursor.execute(
                "SELECT * FROM users WHERE username = %s OR email = %s OR roll_no = %s",
                (username, username, username)
            )
            db_user = cursor.fetchone()
            if db_user and db_user.get("password") and check_password_hash(db_user["password"], password):
                session["username"] = db_user.get("username", "").strip()
                session["email"] = db_user.get("email", "").strip() if db_user.get("email") else ""
                session["roll_no"] = db_user.get("roll_no", "").strip() if db_user.get("roll_no") else ""
                session["department"] = db_user.get("department", "").strip() if db_user.get("department") else ""
                session["year"] = db_user.get("year", "").strip() if db_user.get("year") else ""
                session["role"] = "student"
                flash("Login successful!")
                return redirect(url_for("student_dashboard"))
        except Exception:
            pass

        flash("Invalid username or password.")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        roll_no = request.form.get("roll_no", "").strip()
        department = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            flash("Passwords do not match!")
            return redirect(url_for("signup"))

        student_found = False
        updated_rows = []

        try:
            with open("student.csv", "r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if (
                        row.get("roll_no", "").strip().lower() == roll_no.lower()
                        and row.get("name", "").strip().lower() == username.lower()
                        and row.get("email", "").strip().lower() == email.lower()
                        and row.get("department", "").strip().lower() == department.lower()
                    ):
                        student_found = True
                        row["password"] = generate_password_hash(password)
                    updated_rows.append(row)
        except FileNotFoundError:
            flash("Student records not found. Please contact admin.")
            return redirect(url_for("signup"))

        if not student_found:
            flash("You are not a registered student.")
            return redirect(url_for("signup"))

        # update CSV
        with open("student.csv", "w", newline="") as f:
            fieldnames = ["roll_no", "name", "email", "department", "password"]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(updated_rows)

        # Ensure the student also gets added to MySQL 'users' table
        try:
            cursor.execute(
                """
                INSERT INTO users (username, email, roll_no, department, year, password)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (username, email, roll_no, department, year, generate_password_hash(password)),
            )
            db.commit()
        except mysql.connector.Error:
            pass  # ignore if already exists

        flash("Signup successful! Please login.")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('You have been logged out.')
    return redirect(url_for('login'))


@app.route('/dashboard')
def dashboard():
    if 'username' not in session or session.get('role') != 'admin':
        flash('Access denied. Admins only.')
        return redirect(url_for('login'))

    buses = load_buses()
    total_buses = len(buses)
    total_capacity = sum(bus.get('capacity', 0) for bus in buses)

    cursor.execute("SELECT COUNT(*) as total FROM schedules")
    total_schedules = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM notifications")
    total_notifications = cursor.fetchone()['total']

    # Count approved bookings for admin overview
    cursor.execute("SELECT COUNT(*) as total FROM bookings WHERE status = 'approved'")
    total_bookings = cursor.fetchone()['total']

    return render_template(
        'dashboard.html',
        total_buses=total_buses,
        total_capacity=total_capacity,
        total_schedules=total_schedules,
        total_notifications=total_notifications,
        total_bookings=total_bookings,
        buses=buses,
    )


@app.route('/add_bus', methods=['GET', 'POST'])
def add_bus():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        bus_id = request.form.get('bus_id')
        driver_name = request.form.get('driver_name')
        capacity = int(request.form.get('capacity') or 0)
        from_location = request.form.get('from_location')
        to_location = request.form.get('to_location')

        # Get JSON string from hidden input
        routes_raw = request.form.get('routes')

        # Convert JSON string → Python list
        try:
            cleaned_routes = json.loads(routes_raw) if routes_raw else []
        except Exception:
            cleaned_routes = []

        # Store back as JSON string
        routes_json = json.dumps(cleaned_routes)

        # Handle image upload
        bus_image = request.files.get('bus_image')
        if bus_image and bus_image.filename:
            filename = secure_filename(bus_image.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            bus_image.save(filepath)
            image_path = f'uploads/{filename}'
        else:
            image_path = 'images/default.jpg'

        try:
            cursor.execute(
                """
                INSERT INTO buses (bus_id, driver_name, capacity, original_capacity,
                    from_location, to_location, routes, image)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    bus_id,
                    driver_name,
                    capacity,
                    capacity,
                    from_location,
                    to_location,
                    routes_json,
                    image_path,
                ),
            )
            db.commit()
            flash('Bus added successfully.')
        except mysql.connector.Error as e:
            flash(f"Error adding bus: {e}")

        return redirect(url_for('dashboard'))

    return render_template('add_bus.html')


@app.route('/edit_bus/<bus_id>', methods=['GET', 'POST'])
def edit_bus(bus_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    cursor.execute("SELECT * FROM buses WHERE bus_id=%s", (bus_id,))
    bus = cursor.fetchone()

    if not bus:
        flash('Bus not found.')
        return redirect(url_for('dashboard'))

    # Parse existing routes
    routes_val = bus.get('routes')
    if routes_val and str(routes_val).startswith('['):
        bus['routes'] = json.loads(routes_val)
    else:
        bus['routes'] = [r.strip() for r in (routes_val or '').split('|') if r.strip()]

    if request.method == 'POST':
        driver_name = request.form.get('driver_name')
        capacity = int(request.form.get('capacity') or 0)
        from_location = request.form.get('from_location')
        to_location = request.form.get('to_location')

        # Get list of routes from form
        routes = request.form.getlist('routes')   # list of strings
        cleaned_routes = [r.strip() for r in routes if r.strip()]
        routes_json = json.dumps(cleaned_routes)

        # Image upload
        bus_image = request.files.get('bus_image')
        if bus_image and bus_image.filename:
            filename = secure_filename(bus_image.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            bus_image.save(filepath)
            image_path = f'uploads/{filename}'
        else:
            image_path = bus['image']

        cursor.execute(
            """
            UPDATE buses
            SET driver_name=%s, capacity=%s, original_capacity=%s,
                from_location=%s, to_location=%s, routes=%s, image=%s
            WHERE bus_id=%s
            """,
            (
                driver_name,
                capacity,
                capacity,
                from_location,
                to_location,
                routes_json,
                image_path,
                bus_id,
            ),
        )
        db.commit()
        flash('Bus edited successfully.')
        return redirect(url_for('dashboard'))

    return render_template('edit_bus.html', bus=bus)


@app.route('/delete_bus/<bus_id>')
def delete_bus(bus_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    try:
        # delete notifications first
        cursor.execute("DELETE FROM notifications WHERE bus_id=%s", (bus_id,))
        db.commit()
        # now delete the bus
        cursor.execute("DELETE FROM buses WHERE bus_id=%s", (bus_id,))
        db.commit()
        flash('Bus and related notifications deleted successfully.')
    except mysql.connector.Error as e:
        flash(f"Error deleting bus: {e}")
    return redirect(url_for('dashboard'))


@app.route('/schedules')
def manage_schedules():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    schedules = load_schedules()
    buses = load_buses()
    return render_template('schedules.html', schedules=schedules, buses=buses)


@app.route('/add_schedule', methods=['POST'])
def add_schedule():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    bus_id = request.form.get('bus_id')
    route = request.form.get('route')
    departure = request.form.get('departure')
    arrival = request.form.get('arrival')
    days = request.form.getlist('days')

    if not (bus_id and route and departure and arrival and days):
        flash('Please fill all schedule fields and select at least one day.')
        return redirect(url_for('manage_schedules'))

    save_schedule({
        'bus_id': bus_id,
        'route': route,
        'departure': departure,
        'arrival': arrival,
        'days': days,
    })
    flash('Schedule added successfully.')
    return redirect(url_for('manage_schedules'))


@app.route('/delete_schedule/<int:schedule_id>')
def delete_schedule(schedule_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    cursor.execute("DELETE FROM schedules WHERE id=%s", (schedule_id,))
    db.commit()
    flash("Schedule deleted successfully.")
    return redirect(url_for('manage_schedules'))


@app.route('/notifications')
def notifications():
    if 'username' not in session:
        return redirect(url_for('login'))

    notifications = load_notifications()
    buses = load_buses()
    return render_template('notifications.html', notifications_data=notifications, buses=buses)


@app.route('/add_notification', methods=['POST'])
def add_notification():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    bus_id = request.form.get('bus_id')
    status = request.form.get('type')
    message = request.form.get('message')
    date_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if not (bus_id and status and message):
        flash('Please fill all fields.')
        return redirect(url_for('notifications'))

    save_notification({
        'bus_id': bus_id,
        'status': status,
        'message': message,
        'date': date_str,
    })
    flash('Notification added successfully.')
    return redirect(url_for('notifications'))


@app.route('/delete_notification/<int:notification_id>')
def delete_notification(notification_id):
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    cursor.execute("DELETE FROM notifications WHERE id=%s", (notification_id,))
    db.commit()
    flash("Notification deleted successfully.")
    return redirect(url_for('notifications'))


@app.route('/student_dashboard')
def student_dashboard():
    if 'username' not in session or session.get('role') != 'student':
        flash('Access denied. Students only.')
        return redirect(url_for('login'))

    username = session['username']
    buses = load_buses()
    schedules = load_schedules()
    notifications_data = load_notifications()
    bookings = load_bookings_with_details(username)
    # Show this student's total approved bookings on their dashboard
    total_bookings = sum(1 for b in bookings if b.get('status') == 'approved')

    return render_template(
        'student_dashboard.html',
        buses=buses,
        schedules=schedules,
        notifications=notifications_data,
        bookings=bookings,
        total_bookings=total_bookings,
    )


@app.route('/book_bus/<bus_id>', methods=['GET', 'POST'])
def book_bus(bus_id):
    if 'username' not in session or session.get('role') != 'student':
        flash('Access denied. Students only.')
        return redirect(url_for('login'))

    if request.method == "GET":
        cursor.execute("SELECT * FROM buses WHERE bus_id=%s", (bus_id,))
        bus = cursor.fetchone()
        if not bus:
            flash("Bus not found.")
            return redirect(url_for('student_dashboard'))
        routes_val = bus.get('routes')
        if routes_val and str(routes_val).startswith('['):
            bus['routes'] = json.loads(routes_val)
        else:
            bus['routes'] = routes_val.split('|') if routes_val else []
        return render_template("book_bus.html", bus=bus)

    # POST: Save booking
    username = session['username']
    pickup_route = request.form.get('pickup_route')

    # Fetch bus details again
    cursor.execute("SELECT * FROM buses WHERE bus_id = %s", (bus_id,))
    bus = cursor.fetchone()
    if not bus:
        flash('Bus not found.')
        return redirect(url_for('student_dashboard'))

    from_loc = bus['from_location']
    to_loc = bus['to_location']
    date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Fetch student details from CSV + MySQL
    user = load_user(username)
    if not user:
        flash('User details not found.')
        return redirect(url_for('student_dashboard'))

    email = user['email']
    roll_no = user['roll_no']
    year = user['year']
    department = user['department']

    # Prevent multiple bookings per day per student for the same bus
    cursor.execute(
        """
        SELECT 1 FROM bookings
        WHERE bus_id = %s AND username = %s AND DATE(date) = CURDATE()
        """,
        (bus_id, username),
    )
    existing_booking = cursor.fetchone()
    if existing_booking:
        flash("You have already booked this bus today.")
        return redirect(url_for('student_dashboard'))

    # Insert new booking (pending)
    cursor.execute(
        """
        INSERT INTO bookings (username, email, roll_no, year, department, bus_id,
                              from_place, to_place, pickup_route, date, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            username,
            email,
            roll_no,
            year,
            department,
            bus_id,
            from_loc,
            to_loc,
            pickup_route,
            date_str,
            'pending',
        ),
    )
    db.commit()

    flash('Booking request sent to admin. Status: Pending approval.')
    return redirect(url_for('student_dashboard'))


def load_bookings_with_details(username=None):
    """Load all bookings (optionally for a specific user) from MySQL database."""
    cur = db.cursor(buffered=True, dictionary=True)
    if username:
        cur.execute("SELECT * FROM bookings WHERE username = %s", (username,))
    else:
        cur.execute("SELECT * FROM bookings")
    db_bookings = cur.fetchall()

    bookings = []
    for b in db_bookings:
        bookings.append(
            {
                'username': b['username'],
                'email': b['email'],
                'bus_id': b['bus_id'],
                'from': b['from_place'],
                'to': b['to_place'],
                'pickup_route': b['pickup_route'],
                'date': b['date'],
                'status': b.get('status', 'pending'),
            }
        )
    return bookings


@app.route('/student_overview')
def student_overview():
    if 'username' not in session or session.get('role') != 'student':
        flash('Access denied. Students only.')
        return redirect(url_for('login'))

    username = session['username']
    buses = load_buses()
    schedules = load_schedules()
    bookings = load_bookings_with_details(username)
    # Show this student's total approved bookings on their dashboard
    total_bookings = sum(1 for b in bookings if b.get('status') == 'approved')

    return render_template(
        'student_overview.html',
        active='overview',
        buses=buses,
        schedules=schedules,
        bookings=bookings,
        total_bookings=total_bookings,
    )


@app.route('/student_bookings')
def student_bookings():
    if 'username' not in session:
        flash('You must log in first.')
        return redirect(url_for('login'))

    username = session['username']
    cur = db.cursor(buffered=True, dictionary=True)
    cur.execute("SELECT * FROM bookings WHERE username = %s", (username,))
    bookings = cur.fetchall()

    return render_template('student_bookings.html', active='bookings', bookings=bookings)


@app.route('/delete_booking/<int:booking_id>', methods=['POST'])
def delete_booking(booking_id):
    cur = db.cursor(buffered=True, dictionary=True)

    # Get bus_id from the booking before deleting
    cur.execute("SELECT bus_id FROM bookings WHERE id = %s", (booking_id,))
    booking = cur.fetchone()
    if booking:
        bus_id = booking['bus_id']
        # Delete the booking
        cur.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
        db.commit()
        # Get current capacity and original_capacity
        cur.execute("SELECT capacity, original_capacity FROM buses WHERE bus_id = %s", (bus_id,))
        bus = cur.fetchone()
        if bus and bus['capacity'] < bus['original_capacity']:
            # Increment bus capacity by 1 only if it doesn't exceed original_capacity
            cur.execute("UPDATE buses SET capacity = capacity + 1 WHERE bus_id = %s", (bus_id,))
            db.commit()
        flash("Booking deleted successfully!")
    else:
        flash("Booking not found.")
    return redirect(url_for('student_bookings'))


@app.route('/student_notifications')
def student_notifications():
    return render_template('student_notifications.html', active='notifications', notifications=load_notifications())


@app.route('/bus_details/<bus_id>')
def bus_details(bus_id):
    if 'username' not in session or session.get('role') != 'student':
        flash('Access denied. Students only.')
        return redirect(url_for('login'))

    cursor.execute("SELECT * FROM buses WHERE bus_id=%s", (bus_id,))
    bus = cursor.fetchone()

    if not bus:
        flash('Bus not found.')
        return redirect(url_for('student_dashboard'))

    # Convert DB JSON string → Python list
    routes_raw = bus.get('routes') or ''
    if routes_raw.strip().startswith('['):
        bus['routes'] = json.loads(routes_raw)
    else:
        # fallback (old data)
        bus['routes'] = [r.strip() for r in routes_raw.split('|') if r.strip()]

    return render_template('bus_details.html', bus=bus)


@app.route('/admin/bookings')
def admin_bookings():
    cur = db.cursor(buffered=True, dictionary=True)
    # Fetch bookings with student details including status, excluding rejected ones
    cur.execute(
        """
        SELECT id, username, email, roll_no, year, department, bus_id, from_place AS `from`,
               to_place AS `to`, pickup_route, date, status
        FROM bookings
        WHERE status != 'rejected'
        ORDER BY date DESC
        """
    )
    bookings = cur.fetchall()
    return render_template('admin_bookings.html', bookings=bookings)


@app.route('/approve_booking/<int:booking_id>', methods=['POST'])
def approve_booking(booking_id):
    if 'username' not in session or session.get('role') != 'admin':
        flash('Access denied. Admins only.')
        return redirect(url_for('login'))

    cur = db.cursor(buffered=True, dictionary=True)

    # Get booking details
    cur.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    booking = cur.fetchone()
    if not booking:
        flash('Booking not found.')
        return redirect(url_for('admin_bookings'))

    if booking['status'] != 'pending':
        flash('Booking is not pending.')
        return redirect(url_for('admin_bookings'))

    # Check bus capacity
    cur.execute("SELECT capacity FROM buses WHERE bus_id = %s", (booking['bus_id'],))
    bus = cur.fetchone()
    if not bus or bus['capacity'] <= 0:
        flash('Bus is full or not available.')
        return redirect(url_for('admin_bookings'))

    # Update booking status to approved and decrement capacity
    cur.execute("UPDATE bookings SET status = 'approved' WHERE id = %s", (booking_id,))
    db.commit()
    cur.execute("UPDATE buses SET capacity = capacity - 1 WHERE bus_id = %s", (booking['bus_id'],))
    db.commit()

    flash('Booking approved successfully.')
    return redirect(url_for('admin_bookings'))


@app.route('/reject_booking/<int:booking_id>', methods=['POST'])
def reject_booking(booking_id):
    if 'username' not in session or session.get('role') != 'admin':
        flash('Access denied. Admins only.')
        return redirect(url_for('login'))

    cur = db.cursor(buffered=True, dictionary=True)

    # Get booking details
    cur.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    booking = cur.fetchone()
    if not booking:
        flash('Booking not found.')
        return redirect(url_for('admin_bookings'))

    if booking['status'] != 'pending':
        flash('Booking is not pending.')
        return redirect(url_for('admin_bookings'))

    # Update booking status to rejected
    cur.execute("UPDATE bookings SET status = 'rejected' WHERE id = %s", (booking_id,))
    db.commit()

    flash('Booking rejected successfully.')
    return redirect(url_for('admin_bookings'))


@app.route('/student_schedules')
def student_schedules():
    if 'username' not in session or session.get('role') != 'student':
        flash('Access denied. Students only.')
        return redirect(url_for('login'))

    schedules = load_schedules()
    return render_template('student_schedules.html', active='schedules', schedules=schedules)


if __name__ == '__main__':
    # For production, set FLASK_ENV=production and run with a WSGI server
    app.run(debug=True)
