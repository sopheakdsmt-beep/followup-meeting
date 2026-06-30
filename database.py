import psycopg2
import os
from datetime import datetime

# URL should be set in Vercel Environment Variables
DB_URL = os.environ.get("DATABASE_URL")

def get_connection():
    if not DB_URL:
        raise ValueError("DATABASE_URL environment variable is not set")
    return psycopg2.connect(DB_URL)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meetings (
            id SERIAL PRIMARY KEY,
            date_str TEXT,
            time_str TEXT,
            subject TEXT,
            chairman TEXT,
            participants TEXT,
            location TEXT,
            notified INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    cursor.close()
    conn.close()

def add_meeting(date_str, time_str, subject, chairman, participants, location):
    conn = get_connection()
    cursor = conn.cursor()
    
    # Check if this exact meeting already exists to prevent duplicates
    cursor.execute('''
        SELECT id FROM meetings 
        WHERE date_str = %s AND time_str = %s AND subject = %s
    ''', (date_str, time_str, subject))
    
    if cursor.fetchone() is None:
        cursor.execute('''
            INSERT INTO meetings (date_str, time_str, subject, chairman, participants, location, notified)
            VALUES (%s, %s, %s, %s, %s, %s, 0)
        ''', (date_str, time_str, subject, chairman, participants, location))
        conn.commit()
    cursor.close()
    conn.close()

def get_meetings_for_today():
    """Returns meetings that happen today and haven't been notified yet."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Note: On Vercel, UTC is used. If we need local time checking for Cambodia (UTC+7),
    # we should handle timezone properly. But for this migration, we keep it simple.
    # The cron job triggers at 8am Cambodia time.
    today_str = datetime.now().strftime("%Y-%m-%d")
    
    cursor.execute('''
        SELECT id, time_str, subject, chairman, participants, location 
        FROM meetings 
        WHERE date_str = %s AND notified = 0
    ''', (today_str,))
    
    meetings = cursor.fetchall()
    cursor.close()
    conn.close()
    return meetings

def mark_as_notified(meeting_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE meetings SET notified = 1 WHERE id = %s', (meeting_id,))
    conn.commit()
    cursor.close()
    conn.close()
