import sqlite3
import hashlib
import os

DB_PATH = "users.db"

def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT NOT NULL,
            input TEXT NOT NULL,
            prediction TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def register_user(email, password):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO users (email, password) VALUES (?, ?)",
                  (email, hash_password(password)))
        conn.commit()
        conn.close()
        return True, "Registration successful!"
    except sqlite3.IntegrityError:
        return False, "Email already registered."

def login_user(email, password):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=? AND password=?",
              (email, hash_password(password)))
    user = c.fetchone()
    conn.close()
    return user is not None

def save_result(user, input_text, prediction):
    conn = get_connection()
    c = conn.cursor()
    c.execute("INSERT INTO results (user, input, prediction) VALUES (?, ?, ?)",
              (user, input_text, prediction))
    conn.commit()
    conn.close()

def get_user_results(user):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT input, prediction, timestamp FROM results WHERE user=? ORDER BY timestamp DESC",
              (user,))
    rows = c.fetchall()
    conn.close()
    return rows
