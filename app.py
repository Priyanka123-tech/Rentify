import sqlite3

from flask import*
from database import create_tables,get_db_connection
from werkzeug.security import generate_password_hash 
from werkzeug.security import check_password_hash
from flask import session
from datetime import date

app=Flask(__name__)
app.secret_key = "rentify-secret-key-change-this"
create_tables()

@app.route('/')
def home():
    return render_template('home.html')


@app.route('/rooms')
def rooms():
    conn = get_db_connection()

    rooms = conn.execute("""
        SELECT rooms.*, users.name AS landlord_name
        FROM rooms
        JOIN users ON rooms.landlord_id = users.id
        WHERE rooms.status = 'Available'
        ORDER BY rooms.id DESC
    """).fetchall()

    conn.close()

    return render_template('rooms.html', rooms=rooms)





@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()

        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']

            return redirect(url_for('dashboard'))
        
        return "Invalid email or password!"

    return render_template('login.html')



@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    return render_template('dashboard.html')


@app.route('/add_room', methods=['GET', 'POST'])
def add_room():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Access denied! Only landlords can add rooms."

    if request.method == 'POST':
        title = request.form['title']
        location = request.form['location']
        rent = request.form['rent']
        description = request.form['description']

        try:
            rent = float(rent)

            if rent <= 0:
                return "Rent must be greater than zero."

            conn = get_db_connection()

            conn.execute("""
                INSERT INTO rooms
                (landlord_id, title, location, rent, description)
                VALUES (?, ?, ?, ?, ?)
            """, (
                session['user_id'],
                title,
                location,
                rent,
                description
            ))

            conn.commit()
            conn.close()

            return redirect(url_for('rooms'))

        except ValueError:
            return "Please enter a valid rent amount."

    return render_template('add_room.html')



@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))




@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':

        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        role = request.form['role']

        if password != confirm_password:
            return "Passwords do not match!"

        if role not in ['tenant', 'landlord']:
            return "Please select a valid role!"

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users (name, email, phone, password, role)
                VALUES (?, ?, ?, ?, ?)
            """, (name, email, phone, hashed_password, role))

            conn.commit()

            return redirect(url_for('login'))

        except sqlite3.IntegrityError:
            return "This email is already registered!"

        finally:
            conn.close()

    return render_template('register.html')


@app.route('/room/<int:room_id>')
def room_details(room_id):

    conn = get_db_connection()

    room = conn.execute("""
        SELECT rooms.*, users.name AS landlord_name,
               users.phone AS landlord_phone
        FROM rooms
        JOIN users ON rooms.landlord_id = users.id
        WHERE rooms.id = ? AND rooms.status = 'Available'
    """, (room_id,)).fetchone()

    conn.close()

    if room is None:
        return "Room not found!", 404

    return render_template('room_details.html', room=room)

@app.route('/book_room/<int:room_id>', methods=['POST'])
def book_room(room_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'tenant':
        return "Only tenants can book rooms!"

    conn = get_db_connection()

    room = conn.execute("""
        SELECT * FROM rooms
        WHERE id = ? AND status = 'Available'
    """, (room_id,)).fetchone()

    if room is None:
        conn.close()
        return "Room is not available!"

    existing_booking = conn.execute("""
        SELECT * FROM bookings
        WHERE room_id = ? AND tenant_id = ?
        AND status = 'Pending'
    """, (room_id, session['user_id'])).fetchone()

    if existing_booking:
        conn.close()
        return "You have already requested this room!"

    conn.execute("""
        INSERT INTO bookings (room_id, tenant_id, booking_date)
        VALUES (?, ?, ?)
    """, (room_id, session['user_id'], date.today().isoformat()))

    conn.commit()
    conn.close()

    return "Room booking request submitted successfully!"

@app.route('/booking_requests')
def booking_requests():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can view booking requests!"

    conn = get_db_connection()

    bookings = conn.execute("""
        SELECT bookings.*, rooms.title, rooms.location,
               rooms.rent, users.name AS tenant_name,
               users.phone AS tenant_phone
        FROM bookings
        JOIN rooms ON bookings.room_id = rooms.id
        JOIN users ON bookings.tenant_id = users.id
        WHERE rooms.landlord_id = ?
        ORDER BY bookings.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template('booking_requests.html', bookings=bookings)


@app.route('/my_bookings')
def my_bookings():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'tenant':
        return "Only tenants can view their bookings!"

    conn = get_db_connection()

    bookings = conn.execute("""
        SELECT bookings.*, rooms.title,
               rooms.location, rooms.rent
        FROM bookings
        JOIN rooms ON bookings.room_id = rooms.id
        WHERE bookings.tenant_id = ?
        ORDER BY bookings.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template('my_bookings.html', bookings=bookings)


@app.route('/my_rooms')
def my_rooms():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can view their rooms!"

    conn = get_db_connection()

    rooms = conn.execute("""
        SELECT *
        FROM rooms
        WHERE landlord_id = ?
        ORDER BY id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template('my_rooms.html', rooms=rooms)


@app.route('/my_payments')
def my_payments():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'tenant':
        return "Only tenants can view payments!"

    conn = get_db_connection()

    payments = conn.execute("""
        SELECT payments.*, rooms.title, rooms.location
        FROM payments
        JOIN bookings ON payments.booking_id = bookings.id
        JOIN rooms ON bookings.room_id = rooms.id
        WHERE bookings.tenant_id = ?
        ORDER BY payments.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template('my_payments.html', payments=payments)


@app.route('/submit_complaint', methods=['GET', 'POST'])
def submit_complaint():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'tenant':
        return "Only tenants can submit complaints!"

    conn = get_db_connection()

    if request.method == 'POST':

        room_id = request.form['room_id']
        complaint_text = request.form['complaint_text']

        if not complaint_text.strip():
            conn.close()
            return "Please enter your complaint!"

        booking = conn.execute("""
            SELECT id FROM bookings
            WHERE room_id = ?
            AND tenant_id = ?
            AND status = 'Accepted'
        """, (room_id, session['user_id'])).fetchone()

        if booking is None:
            conn.close()
            return "You can only complain about your accepted booking!"

        conn.execute("""
            INSERT INTO complaints
            (tenant_id, room_id, complaint_text, complaint_date)
            VALUES (?, ?, ?, ?)
        """, (
            session['user_id'],
            room_id,
            complaint_text,
            date.today().isoformat()
        ))

        conn.commit()
        conn.close()

        return redirect(url_for('my_complaints'))

    rooms = conn.execute("""
        SELECT DISTINCT rooms.id, rooms.title
        FROM rooms
        JOIN bookings ON rooms.id = bookings.room_id
        WHERE bookings.tenant_id = ?
        AND bookings.status = 'Accepted'
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template('submit_complaint.html', rooms=rooms)

@app.route('/my_complaints')
def my_complaints():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'tenant':
        return "Only tenants can view complaints!"

    conn = get_db_connection()

    complaints = conn.execute("""
        SELECT complaints.*, rooms.title, rooms.location
        FROM complaints
        JOIN rooms ON complaints.room_id = rooms.id
        WHERE complaints.tenant_id = ?
        ORDER BY complaints.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template(
        'my_complaints.html',
        complaints=complaints
    )

@app.route('/manage_complaints')
def manage_complaints():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can manage complaints!"

    conn = get_db_connection()

    complaints = conn.execute("""
        SELECT complaints.*, rooms.title, rooms.location,
               users.name AS tenant_name
        FROM complaints
        JOIN rooms ON complaints.room_id = rooms.id
        JOIN users ON complaints.tenant_id = users.id
        WHERE rooms.landlord_id = ?
        ORDER BY complaints.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template(
        'manage_complaints.html',
        complaints=complaints
    )

@app.route('/update_complaint/<int:complaint_id>', methods=['POST'])
def update_complaint(complaint_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can update complaints!"

    conn = get_db_connection()

    complaint = conn.execute("""
        SELECT complaints.id
        FROM complaints
        JOIN rooms ON complaints.room_id = rooms.id
        WHERE complaints.id = ?
        AND rooms.landlord_id = ?
    """, (complaint_id, session['user_id'])).fetchone()

    if complaint is None:
        conn.close()
        return "Complaint not found!", 404

    conn.execute("""
        UPDATE complaints
        SET status = 'Resolved'
        WHERE id = ?
    """, (complaint_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_complaints'))

@app.route('/manage_payments')
def manage_payments():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can manage payments!"

    conn = get_db_connection()

    payments = conn.execute("""
        SELECT payments.*, rooms.title, rooms.location,
               users.name AS tenant_name
        FROM payments
        JOIN bookings ON payments.booking_id = bookings.id
        JOIN rooms ON bookings.room_id = rooms.id
        JOIN users ON bookings.tenant_id = users.id
        WHERE rooms.landlord_id = ?
        ORDER BY payments.id DESC
    """, (session['user_id'],)).fetchall()

    conn.close()

    return render_template(
        'manage_payments.html',
        payments=payments
    )


@app.route('/create_payment/<int:booking_id>', methods=['POST'])
def create_payment(booking_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can create payments!"

    conn = get_db_connection()

    booking = conn.execute("""
        SELECT bookings.id, bookings.status, rooms.rent
        FROM bookings
        JOIN rooms ON bookings.room_id = rooms.id
        WHERE bookings.id = ?
        AND rooms.landlord_id = ?
    """, (booking_id, session['user_id'])).fetchone()

    if booking is None or booking['status'] != 'Accepted':
        conn.close()
        return "Accepted booking not found!"

    existing_payment = conn.execute("""
        SELECT id FROM payments
        WHERE booking_id = ?
    """, (booking_id,)).fetchone()

    if existing_payment:
        conn.close()
        return "Payment record already exists!"

    conn.execute("""
        INSERT INTO payments
        (booking_id, amount, payment_date, payment_status)
        VALUES (?, ?, ?, 'Pending')
    """, (booking_id, booking['rent'], date.today()))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_payments'))


@app.route('/update_payment/<int:payment_id>', methods=['POST'])
def update_payment(payment_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can update payments!"

    conn = get_db_connection()

    payment = conn.execute("""
        SELECT payments.id
        FROM payments
        JOIN bookings ON payments.booking_id = bookings.id
        JOIN rooms ON bookings.room_id = rooms.id
        WHERE payments.id = ?
        AND rooms.landlord_id = ?
    """, (payment_id, session['user_id'])).fetchone()

    if payment is None:
        conn.close()
        return "Payment not found!", 404

    conn.execute("""
        UPDATE payments
        SET payment_status = 'Paid'
        WHERE id = ?
    """, (payment_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_payments'))


@app.route('/edit_room/<int:room_id>', methods=['GET', 'POST'])
def edit_room(room_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can edit rooms!"

    conn = get_db_connection()

    room = conn.execute("""
        SELECT * FROM rooms
        WHERE id = ? AND landlord_id = ?
    """, (room_id, session['user_id'])).fetchone()

    if room is None:
        conn.close()
        return "Room not found!", 404

    if request.method == 'POST':

        title = request.form['title']
        location = request.form['location']
        rent = request.form['rent']
        description = request.form['description']

        try:
            rent = float(rent)

            if rent <= 0:
                conn.close()
                return "Rent must be greater than zero!"

            conn.execute("""
                UPDATE rooms
                SET title = ?, location = ?, rent = ?, description = ?
                WHERE id = ? AND landlord_id = ?
            """, (title, location, rent, description,
                  room_id, session['user_id']))

            conn.commit()
            conn.close()

            return redirect(url_for('my_rooms'))

        except ValueError:
            conn.close()
            return "Please enter a valid rent amount!"

    conn.close()

    return render_template('edit_room.html', room=room)

@app.route('/update_booking/<int:booking_id>/<action>', methods=['POST'])
def update_booking(booking_id, action):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can manage bookings!"

    if action not in ['accept', 'reject']:
        return "Invalid action!"

    conn = get_db_connection()

    booking = conn.execute("""
        SELECT bookings.id, bookings.room_id
        FROM bookings
        JOIN rooms ON bookings.room_id = rooms.id
        WHERE bookings.id = ?
        AND rooms.landlord_id = ?
        AND bookings.status = 'Pending'
    """, (booking_id, session['user_id'])).fetchone()

    if booking is None:
        conn.close()
        return "Booking not found or already processed!"

    if action == 'accept':

        conn.execute("""
            UPDATE bookings
            SET status = 'Accepted'
            WHERE id = ?
        """, (booking_id,))

        conn.execute("""
            UPDATE rooms
            SET status = 'Booked'
            WHERE id = ?
        """, (booking['room_id'],))

        conn.execute("""
            UPDATE bookings
            SET status = 'Rejected'
            WHERE room_id = ?
            AND id != ?
            AND status = 'Pending'
        """, (booking['room_id'], booking_id))

    else:

        conn.execute("""
            UPDATE bookings
            SET status = 'Rejected'
            WHERE id = ?
        """, (booking_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('booking_requests'))


@app.route('/delete_room/<int:room_id>', methods=['POST'])
def delete_room(room_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('user_role') != 'landlord':
        return "Only landlords can delete rooms!"

    conn = get_db_connection()

    room = conn.execute("""
        SELECT id FROM rooms
        WHERE id = ? AND landlord_id = ?
    """, (room_id, session['user_id'])).fetchone()

    if room is None:
        conn.close()
        return "Room not found!", 404

    # Do not delete rooms that have booking records.
    booking = conn.execute("""
        SELECT id FROM bookings
        WHERE room_id = ?
    """, (room_id,)).fetchone()

    if booking:
        conn.close()
        return "This room has booking records and cannot be deleted!"

    conn.execute("""
        DELETE FROM rooms
        WHERE id = ? AND landlord_id = ?
    """, (room_id, session['user_id']))

    conn.commit()
    conn.close()

    return redirect(url_for('my_rooms'))


if __name__=='__main__':
    app.run(debug=True)