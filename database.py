
import sqlite3

DATABASE_NAME = "rentify.db"

def get_db_connection():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def create_tables():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT,
            role TEXT NOT NULL CHECK(role IN ('landlord', 'tenant'))
        )
    """)

    # 2. Rooms table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            landlord_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            location TEXT NOT NULL,
            rent REAL NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'Available',
            FOREIGN KEY (landlord_id) REFERENCES users(id)
        )
    """)

    # 3. Bookings table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            booking_date TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (room_id) REFERENCES rooms(id),
            FOREIGN KEY (tenant_id) REFERENCES users(id)
        )
    """)

    # 4. Payments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            payment_date TEXT NOT NULL,
            payment_status TEXT DEFAULT 'Pending',
            FOREIGN KEY (booking_id) REFERENCES bookings(id)
        )
    """)

    # 5. Complaints table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            room_id INTEGER NOT NULL,
            complaint_text TEXT NOT NULL,
            complaint_date TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY (tenant_id) REFERENCES users(id),
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        )
    """)

    conn.commit()
    conn.close()

    print("RENTIFY database and tables created successfully!")

if __name__ == "__main__":
    create_tables() 