import sqlite3
import datetime
from flask import Flask, render_template, request, redirect, url_for, session, g, flash
import os

# --- Code to build absolute paths ---
basedir = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(basedir, 'library.db')
SCHEMA = os.path.join(basedir, 'schema.sql')

# --- Function to recreate the database on every run ---
def init_db():
    print("--- Initializing new database ---")
    if os.path.exists(DATABASE):
        os.remove(DATABASE)
        print(f"Removed old '{DATABASE}'.")
    if not os.path.exists(SCHEMA):
        print(f"FATAL ERROR: '{SCHEMA}' not found. Cannot create database.")
        return
    try:
        connection = sqlite3.connect(DATABASE)
        with open(SCHEMA) as f:
            connection.executescript(f.read())
        
        print("\n--- User Logins (from schema.sql) ---")
        cursor = connection.cursor()
        cursor.execute("SELECT unique_id, password, role FROM user")
        users = cursor.fetchall()
        print(f"{'Role':<10} | {'ID (USN/Faculty)':<15} | {'Password':<10}")
        print("-" * 40)
        for user in users:
            print(f"{user[2]:<10} | {user[0]:<15} | {user[1]:<10}")
        print("----------------------------------------\n")
        
        connection.commit()
        connection.close()
        print(f"Successfully created new '{DATABASE}' from '{SCHEMA}'.")
    except Exception as e:
        print(f"ERROR creating database: {e}")

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-very-secret-key'

# --- Call the function to recreate the DB every time ---
init_db()

# --- Database Helper Functions ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    db = get_db()
    db.execute(query, args)
    db.commit()

# --- Notification Helper ---
def create_notification(user_id, message):
    try:
        execute_db("INSERT INTO notifications (user_id, message) VALUES (?, ?)", [user_id, message])
    except Exception as e:
        print(f"Error creating notification: {e}")

@app.before_request
def load_notification_count():
    if 'user_id' in session:
        count = query_db(
            'SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0',
            [session['user_id']], 
            one=True
        )['count']
        g.notification_count = count
    else:
        g.notification_count = 0

# --- Role-Based Access Control Decorator ---
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] != role:
                flash(f'You must be a {role} to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

# --- Core Routes ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        unique_id = request.form['unique_id'] 
        password = request.form['password']
        
        user = query_db('SELECT * FROM user WHERE unique_id = ? AND password = ?', 
                        [unique_id, password], one=True)
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid USN/Faculty ID or password.', 'danger')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        unique_id = request.form['unique_id']
        if role not in ['student', 'faculty']:
            flash('Invalid role selected.', 'danger')
            return render_template('register.html')
        if not username or not password or not unique_id:
            flash('All fields are required.', 'danger')
            return render_template('register.html')
        if query_db('SELECT * FROM user WHERE username = ?', [username], one=True):
            flash('Username already exists.', 'danger')
        elif query_db('SELECT * FROM user WHERE unique_id = ?', [unique_id], one=True):
            flash('That ID is already registered.', 'danger')
        else:
            execute_db('INSERT INTO user (username, password, role, unique_id) VALUES (?, ?, ?, ?)', [username, password, role, unique_id])
            flash(f"Account for '{username}' created successfully. Please log in.", 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    stats = {}
    try:
        stats['books'] = query_db('SELECT COUNT(*) as count FROM book', one=True)['count']
        stats['authors'] = query_db('SELECT COUNT(DISTINCT author) as count FROM book', one=True)['count']
        stats['genres'] = query_db('SELECT COUNT(DISTINCT genre) as count FROM book', one=True)['count']

        if session['role'] == 'librarian':
            stats['users'] = query_db("SELECT COUNT(*) as count FROM user WHERE role != 'librarian'", one=True)['count']
            stats['copies'] = query_db('SELECT COUNT(*) as count FROM book_copy', one=True)['count']
            stats['issued'] = query_db('SELECT COUNT(*) as count FROM transactions', one=True)['count']
            
            q1_complaints = query_db("SELECT COUNT(*) as count FROM complaints WHERE status = 'pending'", one=True)['count']
            q2_new_books = query_db("SELECT COUNT(*) as count FROM book_requests WHERE status = 'pending'", one=True)['count']
            stats['pending_borrows'] = query_db("SELECT COUNT(*) as count FROM borrow_requests", one=True)['count']
            stats['pending_returns'] = query_db("SELECT COUNT(*) as count FROM return_requests", one=True)['count']
            stats['other_requests'] = q1_complaints + q2_new_books
        else:
            stats['my_books_count'] = query_db('SELECT COUNT(*) as count FROM transactions WHERE user_id = ? AND return_date IS NULL', [session['user_id']], one=True)['count']
            
    except Exception as e:
        print(f"Error getting stats: {e}")
        flash("Could not load dashboard statistics.", "danger")
    return render_template('dashboard.html', stats=stats)

@app.route('/authors')
@login_required
def authors():
    authors_list = query_db('SELECT DISTINCT author FROM book ORDER BY author')
    return render_template('authors.html', authors=authors_list)

# --- SEARCH & BORROW (HEAVILY UPDATED) ---

@app.route('/search', methods=['GET', 'POST'])
@login_required
def search():
    # Always fetch authors and departments for the dropdowns
    all_authors = query_db('SELECT DISTINCT author FROM book ORDER BY author')
    all_departments = query_db('SELECT DISTINCT department FROM book WHERE department IS NOT NULL ORDER BY department')
    
    books = []
    search_performed = False
    selected_authors = []
    selected_departments = []
    
    if request.method == 'POST':
        search_performed = True
        query = "SELECT * FROM book"
        conditions = []
        params = []
        
        search_term = request.form.get('search_term')
        search_by = request.form.get('search_by', 'title')
        
        # Get lists of selected authors and departments
        selected_authors = request.form.getlist('authors')
        selected_departments = request.form.getlist('departments')

        # 1. Add text search condition
        if search_term:
            if search_by in ['title', 'author', 'genre']:
                conditions.append(f"{search_by} LIKE ?")
                params.append('%' + search_term + '%')
        
        # 2. Add department filter
        if selected_departments:
            placeholders = ','.join(['?'] * len(selected_departments))
            conditions.append(f"department IN ({placeholders})")
            params.extend(selected_departments)
            
        # 3. Add author filter
        if selected_authors:
            placeholders = ','.join(['?'] * len(selected_authors))
            conditions.append(f"author IN ({placeholders})")
            params.extend(selected_authors)

        # Build the final query
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY title"
        books = query_db(query, params)
        
    else:
        # --- NEW: On a GET request, load ALL books ---
        search_performed = False
        books = query_db("SELECT * FROM book ORDER BY title")

    return render_template('search.html', 
                           books=books,
                           all_authors=all_authors,
                           all_departments=all_departments,
                           selected_authors=selected_authors,
                           selected_departments=selected_departments,
                           search_performed=search_performed)

@app.route('/book_details/<int:book_id>')
@login_required
def book_details(book_id):
    book = query_db('SELECT * FROM book WHERE id = ?', [book_id], one=True)
    if not book:
        flash('Book title not found.', 'danger')
        return redirect(url_for('search'))
    copies = query_db('SELECT * FROM book_copy WHERE book_id = ? ORDER BY copy_uid', [book_id])
    pending_request = query_db('''
        SELECT * FROM borrow_requests br
        JOIN book_copy bc ON br.copy_id = bc.id
        WHERE br.user_id = ? AND bc.book_id = ?
    ''', [session['user_id'], book_id], one=True)
    return render_template('book_details.html', book=book, copies=copies, pending_request=pending_request)

@app.route('/request_borrow/<int:copy_id>', methods=['POST'])
@login_required
def request_borrow(copy_id):
    copy = query_db('SELECT * FROM book_copy WHERE id = ?', [copy_id], one=True)
    if not copy or copy['status'] != 'available':
        flash('This copy is not available for request.', 'danger')
        return redirect(url_for('search'))
    existing_loan = query_db('''
        SELECT * FROM transactions t
        JOIN book_copy bc ON t.copy_id = bc.id
        WHERE t.user_id = ? AND bc.book_id = ? AND t.return_date IS NULL
    ''', [session['user_id'], copy['book_id']], one=True)
    if existing_loan:
        flash('You already have a copy of this book on loan.', 'warning')
        return redirect(url_for('book_details', book_id=copy['book_id']))
    execute_db('INSERT INTO borrow_requests (user_id, copy_id) VALUES (?, ?)', [session['user_id'], copy_id])
    execute_db("UPDATE book_copy SET status = 'in_request' WHERE id = ?", [copy_id])
    flash('Borrow request submitted. You will be notified upon approval.', 'success')
    return redirect(url_for('book_details', book_id=copy['book_id']))

# --- MY BOOKS & RETURN PROCESS ---

@app.route('/my_books')
@login_required
def my_books():
    borrowed_books = query_db(
        '''
        SELECT t.id, b.title, b.author, bc.copy_uid, t.issue_date, t.due_date
        FROM transactions t
        JOIN book_copy bc ON t.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        WHERE t.user_id = ? AND t.return_date IS NULL
        ''', [session['user_id']]
    )
    pending_returns = query_db(
        '''
        SELECT transaction_id FROM return_requests rr
        JOIN transactions t ON rr.transaction_id = t.id
        WHERE t.user_id = ?
        ''', [session['user_id']]
    )
    pending_return_ids = [r['transaction_id'] for r in pending_returns]
    return render_template('my_books.html', books=borrowed_books, pending_returns=pending_return_ids)

@app.route('/request_return/<int:transaction_id>', methods=['POST'])
@login_required
def request_return(transaction_id):
    transaction = query_db('SELECT * FROM transactions WHERE id = ? AND user_id = ? AND return_date IS NULL', [transaction_id, session['user_id']], one=True)
    if not transaction:
        flash('Invalid transaction.', 'danger')
        return redirect(url_for('my_books'))
    existing_request = query_db('SELECT * FROM return_requests WHERE transaction_id = ?', [transaction_id], one=True)
    if existing_request:
        flash('A return request for this book is already pending.', 'warning')
        return redirect(url_for('my_books'))
    execute_db('INSERT INTO return_requests (transaction_id) VALUES (?)', [transaction_id])
    execute_db("UPDATE book_copy SET status = 'returning' WHERE id = ?", [transaction['copy_id']])
    flash('Return request submitted. Please hand the book to the librarian.', 'success')
    return redirect(url_for('my_books'))

# --- User Complaint/Request Routes ---

@app.route('/request_book', methods=['GET', 'POST'])
@login_required
def request_book():
    if request.method == 'POST':
        title = request.form['title']
        author = request.form['author']
        if not title or not author:
            flash('Both title and author are required.', 'danger')
        else:
            execute_db('INSERT INTO book_requests (user_id, title, author) VALUES (?, ?, ?)', [session['user_id'], title, author])
            flash('Your book request has been submitted.', 'success')
            return redirect(url_for('dashboard'))
    return render_template('request_book.html')

@app.route('/raise_complaint', methods=['GET', 'POST'])
@login_required
def raise_complaint():
    if request.method == 'POST':
        complaint_text = request.form['complaint_text']
        if not complaint_text:
            flash('Complaint cannot be empty.', 'danger')
        else:
            execute_db('INSERT INTO complaints (user_id, complaint_text) VALUES (?, ?)', [session['user_id'], complaint_text])
            flash('Your complaint has been submitted.', 'success')
            return redirect(url_for('dashboard'))
    return render_template('raise_complaint.html')

# --- Ebooks and Research Papers ---
@app.route('/ebooks', methods=['GET'])
@login_required
def ebooks():
    department = request.args.get('department', 'all')
    query = "SELECT * FROM ebook"
    params = []
    if department != 'all':
        query += " WHERE department = ?"
        params.append(department)
    query += " ORDER BY title"
    ebook_list = query_db(query, params)
    return render_template('ebooks.html', ebooks=ebook_list, selected_dept=department)

@app.route('/papers', methods=['GET'])
@login_required
def papers():
    department = request.args.get('department', 'all')
    query = "SELECT * FROM research_paper"
    params = []
    if department != 'all':
        query += " WHERE department = ?"
        params.append(department)
    query += " ORDER BY title"
    paper_list = query_db(query, params)
    return render_template('papers.html', papers=paper_list, selected_dept=department)

# --- Notification Routes ---
@app.route('/notifications')
@login_required
def notifications():
    notifs = query_db(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY timestamp DESC",
        [session['user_id']]
    )
    execute_db("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", [session['user_id']])
    return render_template('notifications.html', notifications=notifs)

@app.route('/clear_notifications', methods=['POST'])
@login_required
def clear_notifications():
    execute_db("DELETE FROM notifications WHERE user_id = ?", [session['user_id']])
    flash('All notifications cleared.', 'success')
    return redirect(url_for('notifications'))

# --- LIBRARIAN ROUTES ---

@app.route('/manage_books')
@login_required
@role_required('librarian')
def manage_books():
    books = query_db('SELECT * FROM book ORDER BY title')
    books_with_counts = []
    for book in books:
        counts = query_db('SELECT status, COUNT(*) as count FROM book_copy WHERE book_id = ? GROUP BY status', [book['id']])
        book_dict = dict(book)
        book_dict['counts'] = {c['status']: c['count'] for c in counts}
        book_dict['total'] = sum(book_dict['counts'].values())
        books_with_counts.append(book_dict)
    return render_template('manage_books.html', books=books_with_counts)

@app.route('/manage/add_title', methods=['POST'])
@login_required
@role_required('librarian')
def add_title():
    title = request.form['title']
    author = request.form['author']
    genre = request.form['genre']
    department = request.form['department']
    execute_db('INSERT INTO book (title, author, genre, department) VALUES (?, ?, ?, ?)', [title, author, genre, department])
    flash(f"Book title '{title}' added. You can now add copies.", 'success')
    return redirect(url_for('manage_books'))

@app.route('/manage/add_copies', methods=['POST'])
@login_required
@role_required('librarian')
def add_copies():
    book_id = request.form['book_id']
    quantity = request.form.get('quantity', type=int)
    book = query_db('SELECT * FROM book WHERE id = ?', [book_id], one=True)
    if not book or not quantity or quantity < 1:
        flash('Invalid book or quantity.', 'danger')
        return redirect(url_for('manage_books'))
    last_copy = query_db("SELECT copy_uid FROM book_copy WHERE book_id = ? ORDER BY id DESC LIMIT 1", [book_id], one=True)
    start_num = 1
    prefix = book['title'].upper()[:4].strip().replace(' ', '') + "-"
    if last_copy:
        try:
            start_num = int(last_copy['copy_uid'].split('-')[-1]) + 1
        except:
            pass
    for i in range(quantity):
        copy_num = start_num + i
        copy_uid = f"{prefix}{copy_num:02d}"
        if query_db('SELECT * FROM book_copy WHERE copy_uid = ?', [copy_uid], one=True):
            copy_uid += "-b"
        execute_db('INSERT INTO book_copy (book_id, copy_uid) VALUES (?, ?)', [book_id, copy_uid])
    flash(f"{quantity} new copies of '{book['title']}' added.", 'success')
    return redirect(url_for('manage_books'))

@app.route('/edit_book/<int:book_id>', methods=['GET'])
@login_required
@role_required('librarian')
def edit_book(book_id):
    book = query_db('SELECT * FROM book WHERE id = ?', [book_id], one=True)
    if book is None:
        flash('Book title not found.', 'danger')
        return redirect(url_for('manage_books'))
    return render_template('edit_book.html', book=book)

@app.route('/update_book/<int:book_id>', methods=['POST'])
@login_required
@role_required('librarian')
def update_book(book_id):
    title = request.form['title']
    author = request.form['author']
    genre = request.form['genre']
    department = request.form['department']
    execute_db('UPDATE book SET title = ?, author = ?, genre = ?, department = ? WHERE id = ?', [title, author, genre, department, book_id])
    flash(f"Book title '{title}' (ID: {book_id}) was updated successfully.", 'success')
    return redirect(url_for('manage_books'))

@app.route('/manage_users')
@login_required
@role_required('librarian')
def manage_users():
    users = query_db("SELECT * FROM user WHERE role != 'librarian' AND id != ?", [session['user_id']])
    return render_template('manage_users.html', users=users)

@app.route('/add_user', methods=['POST'])
@login_required
@role_required('librarian')
def add_user():
    username = request.form['username']
    password = request.form['password']
    role = request.form['role']
    unique_id = request.form['unique_id']
    if role not in ['student', 'faculty']:
        flash('Invalid role specified.', 'danger')
        return redirect(url_for('manage_users'))
    if query_db('SELECT * FROM user WHERE username = ?', [username], one=True):
        flash('Username already exists.', 'danger')
    elif query_db('SELECT * FROM user WHERE unique_id = ?', [unique_id], one=True):
        flash('That ID is already registered.', 'danger')
    else:
        execute_db('INSERT INTO user (username, password, role, unique_id) VALUES (?, ?, ?, ?)', [username, password, role, unique_id])
        flash(f"User '{username}' created successfully as a {role}.", 'success')
    return redirect(url_for('manage_users'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
@role_required('librarian')
def delete_user(user_id):
    user_to_delete = query_db('SELECT * FROM user WHERE id = ?', [user_id], one=True)
    if not user_to_delete:
        flash('User not found.', 'danger')
    elif user_to_delete['role'] == 'librarian':
        flash('Cannot delete a librarian account.', 'danger')
    else:
        execute_db('DELETE FROM transactions WHERE user_id = ?', [user_id])
        execute_db('DELETE FROM user WHERE id = ?', [user_id])
        flash(f"User '{user_to_delete['username']}' and all their records have been deleted.", 'success')
    return redirect(url_for('manage_users'))

@app.route('/issued_list')
@login_required
@role_required('librarian')
def issued_list():
    query = """
        SELECT t.id, b.title, b.author, bc.copy_uid, u.username, t.issue_date, t.due_date
        FROM transactions t
        JOIN book_copy bc ON t.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        JOIN user u ON t.user_id = u.id
        WHERE t.return_date IS NULL
        ORDER BY t.due_date ASC
    """
    loans_data = query_db(query)
    today = datetime.date.today()
    loans_with_overdue_status = []
    for loan in loans_data:
        due_date = datetime.datetime.strptime(loan['due_date'].split(' ')[0], '%Y-%m-%d').date()
        loan_dict = dict(loan) 
        loan_dict['is_overdue'] = today > due_date
        loans_with_overdue_status.append(loan_dict)
    return render_template('issued_list.html', loans=loans_with_overdue_status)

# --- UPDATED: Book History Route ---
@app.route('/book_history', methods=['GET', 'POST'])
@login_required
@role_required('librarian')
def book_history():
    history = []
    selected_copy_id = None
    
    # On POST, get the selected copy ID
    if request.method == 'POST':
        selected_copy_id = request.form.get('copy_id', type=int)
        if selected_copy_id:
            # Now find its history
            history = query_db('''
                SELECT t.*, u.username, b.title, bc.copy_uid
                FROM transactions t
                JOIN user u ON t.user_id = u.id
                JOIN book_copy bc ON t.copy_id = bc.id
                JOIN book b ON bc.book_id = b.id
                WHERE t.copy_id = ?
                ORDER BY t.issue_date DESC
            ''', [selected_copy_id])
            
            if not history:
                 flash(f"No history found for this copy. It may be a new book.", 'info')
        else:
            flash("Please select a book copy.", 'danger')
            
    # On GET (and also on POST), fetch all copies for the dropdown
    all_copies = query_db('''
        SELECT bc.id, bc.copy_uid, b.title 
        FROM book_copy bc
        JOIN book b ON bc.book_id = b.id
        ORDER BY b.title, bc.copy_uid
    ''')
            
    return render_template('book_history.html', 
                           history=history, 
                           all_copies=all_copies,
                           selected_copy_id=selected_copy_id)

# --- Librarian Action Center Routes (with Notifications) ---

@app.route('/manage_requests')
@login_required
@role_required('librarian')
def manage_requests():
    borrow_reqs = query_db('''
        SELECT br.id, u.username, b.title, bc.copy_uid, br.request_date
        FROM borrow_requests br
        JOIN user u ON br.user_id = u.id
        JOIN book_copy bc ON br.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        ORDER BY br.request_date ASC
    ''')
    return_reqs = query_db('''
        SELECT rr.id, u.username, b.title, bc.copy_uid, rr.request_date, t.id as transaction_id
        FROM return_requests rr
        JOIN transactions t ON rr.transaction_id = t.id
        JOIN user u ON t.user_id = u.id
        JOIN book_copy bc ON t.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        ORDER BY rr.request_date ASC
    ''')
    complaints = query_db('''
        SELECT c.id, c.complaint_text, c.submitted_date, u.username 
        FROM complaints c
        JOIN user u ON c.user_id = u.id
        WHERE c.status = 'pending'
        ORDER BY c.submitted_date ASC
    ''')
    requests = query_db('''
        SELECT r.id, r.title, r.author, r.requested_date, u.username
        FROM book_requests r
        JOIN user u ON r.user_id = u.id
        WHERE r.status = 'pending'
        ORDER BY r.requested_date ASC
    ''')
    return render_template('manage_requests.html', 
                           complaints=complaints, 
                           requests=requests,
                           borrow_reqs=borrow_reqs,
                           return_reqs=return_reqs)

@app.route('/approve_borrow/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def approve_borrow(request_id):
    req = query_db('''
        SELECT br.*, b.title 
        FROM borrow_requests br
        JOIN book_copy bc ON br.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        WHERE br.id = ?
    ''', [request_id], one=True)
    if not req:
        flash('Request not found.', 'danger')
        return redirect(url_for('manage_requests'))
        
    user = query_db('SELECT * FROM user WHERE id = ?', [req['user_id']], one=True)
    issue_date = datetime.date.today()
    due_date = issue_date + datetime.timedelta(days=14)
    if user['role'] == 'faculty':
        due_date = issue_date + datetime.timedelta(days=30)
    
    execute_db('INSERT INTO transactions (user_id, copy_id, issue_date, due_date) VALUES (?, ?, ?, ?)', [req['user_id'], req['copy_id'], issue_date, due_date])
    execute_db("UPDATE book_copy SET status = 'on_loan' WHERE id = ?", [req['copy_id']])
    execute_db('DELETE FROM borrow_requests WHERE id = ?', [request_id])
    
    create_notification(req['user_id'], f"Your request to borrow '{req['title']}' has been approved.")
    flash('Borrow request approved. Book issued.', 'success')
    return redirect(url_for('manage_requests'))

@app.route('/reject_borrow/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def reject_borrow(request_id):
    req = query_db('''
        SELECT br.*, b.title 
        FROM borrow_requests br
        JOIN book_copy bc ON br.copy_id = bc.id
        JOIN book b ON bc.book_id = b.id
        WHERE br.id = ?
    ''', [request_id], one=True)
    if req:
        execute_db("UPDATE book_copy SET status = 'available' WHERE id = ?", [req['copy_id']])
        execute_db('DELETE FROM borrow_requests WHERE id = ?', [request_id])
        create_notification(req['user_id'], f"Your request to borrow '{req['title']}' has been rejected.")
    flash('Borrow request rejected.', 'info')
    return redirect(url_for('manage_requests'))

@app.route('/approve_return/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def approve_return(request_id):
    req = query_db('SELECT * FROM return_requests WHERE id = ?', [request_id], one=True)
    if not req:
        flash('Request not found.', 'danger')
        return redirect(url_for('manage_requests'))
        
    transaction = query_db('SELECT * FROM transactions WHERE id = ?', [req['transaction_id']], one=True)
    user = query_db('SELECT * FROM user WHERE id = ?', [transaction['user_id']], one=True)
    book_info = query_db('''
        SELECT b.title FROM book_copy bc
        JOIN book b ON bc.book_id = b.id
        WHERE bc.id = ?
    ''', [transaction['copy_id']], one=True)
    
    today = datetime.date.today()
    due_date = datetime.datetime.strptime(transaction['due_date'].split(' ')[0], '%Y-%m-%d').date()
    
    fine = 0.0
    if today > due_date:
        overdue_days = (today - due_date).days
        fine = overdue_days * 0.50
        if user['role'] == 'faculty':
            fine = fine * 0.5
            
    execute_db('UPDATE transactions SET return_date = ?, fine = ? WHERE id = ?', [today, fine, transaction['id']])
    execute_db("UPDATE book_copy SET status = 'available' WHERE id = ?", [transaction['copy_id']])
    execute_db('DELETE FROM return_requests WHERE id = ?', [request_id])
    
    fine_message = f" A fine of ${fine:.2f} has been recorded." if fine > 0 else " No fine."
    create_notification(user['id'], f"Your return of '{book_info['title']}' has been approved." + fine_message)
    
    if fine > 0:
        flash(f'Return approved. A fine of ${fine:.2f} is recorded.', 'warning')
    else:
        flash('Return approved. No fine.', 'success')
    return redirect(url_for('manage_requests'))

@app.route('/reject_return/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def reject_return(request_id):
    req = query_db('SELECT * FROM return_requests WHERE id = ?', [request_id], one=True)
    if req:
        transaction = query_db('SELECT * FROM transactions WHERE id = ?', [req['transaction_id']], one=True)
        book_info = query_db('SELECT b.title FROM book_copy bc JOIN book b ON bc.book_id = b.id WHERE bc.id = ?', [transaction['copy_id']], one=True)
        
        execute_db("UPDATE book_copy SET status = 'on_loan' WHERE id = ?", [transaction['copy_id']])
        execute_db('DELETE FROM return_requests WHERE id = ?', [request_id])
        
        create_notification(transaction['user_id'], f"Your return request for '{book_info['title']}' was rejected. Please see the librarian.")
    flash('Return request rejected.', 'info')
    return redirect(url_for('manage_requests'))

@app.route('/resolve_complaint/<int:complaint_id>', methods=['POST'])
@login_required
@role_required('librarian')
def resolve_complaint(complaint_id):
    complaint = query_db('SELECT * FROM complaints WHERE id = ?', [complaint_id], one=True)
    if complaint:
        execute_db("UPDATE complaints SET status = 'resolved' WHERE id = ?", [complaint_id])
        create_notification(complaint['user_id'], f"Your complaint ('{complaint['complaint_text'][:30]}...') has been marked as resolved.")
    flash('Complaint marked as resolved.', 'success')
    return redirect(url_for('manage_requests'))

@app.route('/approve_request/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def approve_request(request_id):
    req = query_db('SELECT * FROM book_requests WHERE id = ?', [request_id], one=True)
    if req:
        execute_db("UPDATE book_requests SET status = 'approved' WHERE id = ?", [request_id])
        create_notification(req['user_id'], f"Your request for the new book '{req['title']}' has been approved and will be ordered.")
    flash('Book request approved.', 'success')
    return redirect(url_for('manage_requests'))

@app.route('/reject_request/<int:request_id>', methods=['POST'])
@login_required
@role_required('librarian')
def reject_request(request_id):
    req = query_db('SELECT * FROM book_requests WHERE id = ?', [request_id], one=True)
    if req:
        execute_db("UPDATE book_requests SET status = 'rejected' WHERE id = ?", [request_id])
        create_notification(req['user_id'], f"Your request for the new book '{req['title']}' has been rejected.")
    flash('Book request rejected.', 'info')
    return redirect(url_for('manage_requests'))
# --- End of Routes ---

if __name__ == '__main__':
    app.run(debug=True)