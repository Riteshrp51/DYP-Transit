# DYP Transit (Bus-Campus) 🚌

A full-stack campus transit management system built with Python, Flask, and MySQL. This platform is designed to streamline daily college commutes by allowing students to book bus seats and helping administrators manage routes, schedules, and real-time notifications.

---

## ✨ Key Features

### 👨‍🎓 For Students
*   **Secure Authentication:** Role-based login and signup system for students.
*   **Bus Booking System:** Students can view available buses, capacities, and book their seats for the day.
*   **Real-time Notifications:** Dashboard alerts for bus delays, cancellations, and arrivals.
*   **Schedule Viewing:** Access to updated, interactive bus schedules and route maps.

### 👑 For Administrators
*   **Centralized Dashboard:** A comprehensive view of total buses, capacity, schedules, and active bookings.
*   **Fleet Management:** Add, edit, or remove buses along with route management and image uploads.
*   **Notification Engine:** Instantly broadcast status updates (e.g., *Delayed*, *Cancelled*, *Coming Today*) to all students.
*   **Schedule Management:** Create and maintain dynamic bus schedules based on days of the week.

---

## 🛠️ Technology Stack

*   **Backend:** Python, Flask, Werkzeug
*   **Database:** MySQL (mysql-connector-python)
*   **Frontend:** HTML5, CSS3, Jinja2 Templates
*   **Environment Management:** python-dotenv

---

## 🚀 Installation & Setup

Follow these steps to run the project locally.

### 1. Prerequisites
*   [Python 3.8+](https://www.python.org/downloads/) installed.
*   [MySQL Server](https://dev.mysql.com/downloads/installer/) installed and running.

### 2. Clone the Repository
```bash
git clone https://github.com/Riteshrp51/DYP-Transit.git
cd DYP-Transit
```

### 3. Install Dependencies
It is recommended to use a virtual environment.
```bash
# Create and activate a virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install required packages
pip install -r requirements.txt
```

### 4. Environment Variables
Create a `.env` file in the root directory and configure your credentials:

```ini
# Admin Credentials
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin123

# MySQL Database Configuration
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=bus_campus1
DB_PORT=3306

# Flask Secret Key
SECRET_KEY=dev-secret-change-me
```

### 5. Database Setup
Ensure that your MySQL server is running and you have created a database named `bus_campus1` (or whatever you set in your `.env` file). The application will automatically create the necessary tables on its first run.

### 6. Run the Application
```bash
python app.py
```
*The app will start running at `http://127.0.0.1:5000/`*

---

## 🔒 Default Login Credentials
If you are testing locally, the default admin login (unless changed in `.env`) is:
*   **Username:** `admin`
*   **Password:** `admin123`