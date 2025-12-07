import sqlite3
import json
from datetime import datetime

DB_NAME = 'chat.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT DEFAULT 'New Chat',
            system_prompt TEXT DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            role TEXT,
            content TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
        )
    ''')

    conn.commit()
    conn.close()

def create_chat(title="New Chat"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO chats (title) VALUES (?)', (title,))
    chat_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return chat_id

def get_chats():
    conn = get_db_connection()
    chats = conn.execute('SELECT * FROM chats ORDER BY created_at DESC').fetchall()
    conn.close()
    return chats

def get_chat(chat_id):
    conn = get_db_connection()
    chat = conn.execute('SELECT * FROM chats WHERE id = ?', (chat_id,)).fetchone()
    conn.close()
    return chat

def rename_chat(chat_id, new_title):
    conn = get_db_connection()
    conn.execute('UPDATE chats SET title = ? WHERE id = ?', (new_title, chat_id))
    conn.commit()
    conn.close()

def update_system_prompt(chat_id, prompt):
    conn = get_db_connection()
    conn.execute('UPDATE chats SET system_prompt = ? WHERE id = ?', (prompt, chat_id))
    conn.commit()
    conn.close()

def delete_chat(chat_id):
    conn = get_db_connection()
    conn.execute('DELETE FROM messages WHERE chat_id = ?', (chat_id,))
    conn.execute('DELETE FROM chats WHERE id = ?', (chat_id,))
    conn.commit()
    conn.close()

def add_message(chat_id, role, content):
    conn = get_db_connection()
    conn.execute('INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)', 
                 (chat_id, role, content))
    conn.commit()
    conn.close()

def get_messages(chat_id):
    conn = get_db_connection()
    messages = conn.execute('SELECT * FROM messages WHERE chat_id = ? ORDER BY id ASC', (chat_id,)).fetchall()
    conn.close()
    return messages

def export_chat_data(chat_id):
    chat = get_chat(chat_id)
    if not chat:
        return None
    msgs = get_messages(chat_id)

    export_data = {
        "id": chat['id'],
        "title": chat['title'],
        "system_prompt": chat['system_prompt'],
        "created_at": chat['created_at'],
        "messages": []
    }

    for m in msgs:
        export_data["messages"].append({
            "role": m['role'],
            "content": m['content'],
            "created_at": m['created_at']
        })

    return export_data