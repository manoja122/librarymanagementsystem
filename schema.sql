-- Drop tables if they exist (for easy resetting)
DROP TABLE IF EXISTS user;
DROP TABLE IF EXISTS book;
DROP TABLE IF EXISTS book_copy;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS complaints;
DROP TABLE IF EXISTS book_requests;
DROP TABLE IF EXISTS borrow_requests;
DROP TABLE IF EXISTS return_requests;
DROP TABLE IF EXISTS ebook;           -- <-- NEW
DROP TABLE IF EXISTS research_paper;  -- <-- NEW
DROP TABLE IF EXISTS notifications;   -- <-- NEW

-- User table
CREATE TABLE user (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('student', 'faculty', 'librarian')),
  unique_id TEXT UNIQUE NOT NULL
);

-- Book table
CREATE TABLE book (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  author TEXT NOT NULL,
  genre TEXT NOT NULL,
  department TEXT
);

-- Book Copy table
CREATE TABLE book_copy (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  book_id INTEGER NOT NULL,
  copy_uid TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'available' CHECK(status IN ('available', 'on_loan', 'in_request', 'returning', 'lost')),
  FOREIGN KEY (book_id) REFERENCES book (id)
);

-- Transaction table
CREATE TABLE transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  copy_id INTEGER NOT NULL,
  issue_date TIMESTAMP NOT NULL,
  due_date TIMESTAMP NOT NULL,
  return_date TIMESTAMP,
  fine REAL DEFAULT 0,
  FOREIGN KEY (user_id) REFERENCES user (id),
  FOREIGN KEY (copy_id) REFERENCES book_copy (id)
);

-- User Complaints
CREATE TABLE complaints (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  submitted_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  complaint_text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'resolved')),
  FOREIGN KEY (user_id) REFERENCES user (id)
);

-- User Requests for NEW books
CREATE TABLE book_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  requested_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  title TEXT NOT NULL,
  author TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected')),
  FOREIGN KEY (user_id) REFERENCES user (id)
);

-- User Requests to BORROW a book
CREATE TABLE borrow_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  copy_id INTEGER NOT NULL,
  request_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES user (id),
  FOREIGN KEY (copy_id) REFERENCES book_copy (id)
);

-- User Requests to RETURN a book
CREATE TABLE return_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  transaction_id INTEGER NOT NULL,
  request_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (transaction_id) REFERENCES transactions (id)
);

-- NEW: Ebook table
CREATE TABLE ebook (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  author TEXT NOT NULL,
  department TEXT NOT NULL,
  url TEXT NOT NULL -- Link to the ebook
);

-- NEW: Research Paper table
CREATE TABLE research_paper (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  author TEXT NOT NULL,
  department TEXT NOT NULL,
  url TEXT NOT NULL -- Link to the paper
);

-- NEW: Notifications table
CREATE TABLE notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  message TEXT NOT NULL,
  timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_read INTEGER NOT NULL DEFAULT 0, -- 0 for false, 1 for true
  FOREIGN KEY (user_id) REFERENCES user (id)
);


-- Insert sample data
INSERT INTO user (username, password, role, unique_id) VALUES
  ('student1', 'pass', 'student', '111222333'),
  ('faculty1', 'pass', 'faculty', 'FAC9001'),
  ('librarian1', 'pass', 'librarian', 'LIB8001');

-- Insert book TITLES
INSERT INTO book (title, author, genre, department) VALUES
  ('The Great Gatsby', 'F. Scott Fitzgerald', 'Fiction', 'Arts'),
  ('1984', 'George Orwell', 'Dystopian', 'Arts'),
  ('A Brief History of Time', 'Stephen Hawking', 'Science', 'Science'),
  ('Structure of C', 'E. Balagurusamy', 'Textbook', 'Engineering');

-- Insert book COPIES
INSERT INTO book_copy (book_id, copy_uid, status) VALUES
  (1, 'GATSBY-01', 'available'),
  (2, '1984-01', 'available'),
  (3, 'TIME-01', 'available'),
  (4, 'C-01', 'available');

-- Insert sample Ebooks
INSERT INTO ebook (title, author, department, url) VALUES
  ('Advanced Python', 'J. Doe', 'Engineering', 'https://example.com/ebooks/python'),
  ('Modern Art History', 'A. Smith', 'Arts', 'https://example.com/ebooks/art');
  
-- Insert sample Research Papers
INSERT INTO research_paper (title, author, department, url) VALUES
  ('AI in Structural Engineering', 'Dr. Lee', 'Engineering', 'https://example.com/papers/ai'),
  ('Quantum Mechanics Explained', 'Dr. Singh', 'Science', 'https://example.com/papers/quantum');