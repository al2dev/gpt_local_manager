import os
import sys

# Создаем файлы в текущей папке
PROJECT_ROOT = "."

files = {
    "requirements.txt": """Flask==3.0.0
openai==1.6.0
python-dotenv==1.0.0""",

    "db.py": """import sqlite3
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

    return export_data""",

    "openai_client.py": """import os
from openai import OpenAI

api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key) if api_key else None

def get_completion(messages_history, model="gpt-4o-mini"):
    if not client:
        return "Error: OPENAI_API_KEY not found in environment variables."

    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages_history
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error calling OpenAI API: {str(e)}" """,

    "app.py": """from flask import Flask, render_template, request, jsonify, Response, send_file
import db
import openai_client
import json
import io

app = Flask(__name__)

# Init DB
with app.app_context():
    db.init_db()

@app.route('/')
def index():
    return render_template('base.html')

@app.route('/chats', methods=['GET'])
def list_chats():
    chats = db.get_chats()
    return render_template('partials/chats_list.html', chats=chats)

@app.route('/chats', methods=['POST'])
def create_chat():
    new_id = db.create_chat()
    chats = db.get_chats()
    # HX-Trigger allows HTMX to trigger a client side event
    return render_template('partials/chats_list.html', chats=chats), 200, {'HX-Trigger': f'loadChat:{new_id}'}

@app.route('/chats/<int:chat_id>', methods=['GET'])
def get_chat_ui(chat_id):
    chat = db.get_chat(chat_id)
    messages = db.get_messages(chat_id)
    return render_template('partials/chat_full_view.html', chat=chat, messages=messages)

@app.route('/chats/<int:chat_id>/send', methods=['POST'])
def send_message(chat_id):
    user_content = request.form.get('user_message')
    model = request.form.get('model')

    if not user_content:
        return "", 204

    db.add_message(chat_id, 'user', user_content)

    chat = db.get_chat(chat_id)
    history = db.get_messages(chat_id)

    api_messages = []
    if chat['system_prompt']:
        api_messages.append({"role": "system", "content": chat['system_prompt']})

    for msg in history:
        api_messages.append({"role": msg['role'], "content": msg['content']})

    assistant_response = openai_client.get_completion(api_messages, model=model)

    db.add_message(chat_id, 'assistant', assistant_response)

    updated_messages = db.get_messages(chat_id)
    return render_template('partials/messages_area.html', messages=updated_messages, chat=chat)

@app.route('/chats/<int:chat_id>/context', methods=['POST'])
def update_context(chat_id):
    system_prompt = request.form.get('system_prompt')
    db.update_system_prompt(chat_id, system_prompt)
    return "Saved!", 200

@app.route('/chats/<int:chat_id>/rename', methods=['POST'])
def rename_chat(chat_id):
    new_title = request.form.get('title')
    db.rename_chat(chat_id, new_title)
    chats = db.get_chats()
    return render_template('partials/chats_list.html', chats=chats)

@app.route('/chats/<int:chat_id>/delete', methods=['POST'])
def delete_chat(chat_id):
    db.delete_chat(chat_id)
    chats = db.get_chats()
    return render_template('partials/chats_list.html', chats=chats), 200, {'HX-Trigger': 'chatDeleted'}

@app.route('/chats/<int:chat_id>/export')
def export_chat(chat_id):
    data = db.export_chat_data(chat_id)
    json_str = json.dumps(data, indent=2, ensure_ascii=False)

    return send_file(
        io.BytesIO(json_str.encode('utf-8')),
        mimetype='application/json',
        as_attachment=True,
        download_name=f"chat-{chat_id}.json"
    )

if __name__ == '__main__':
    app.run(debug=True)""",

    "templates/base.html": """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Local OpenAI Manager</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://unpkg.com/htmx.org@1.9.10"></script>
    <style>
        ::-webkit-scrollbar { width: 8px; }
        ::-webkit-scrollbar-track { background: #f1f1f1; }
        ::-webkit-scrollbar-thumb { background: #c1c1c1; border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: #a8a8a8; }
        .htmx-indicator{ display:none; }
        .htmx-request .htmx-indicator{ display:inline; }
        .htmx-request.htmx-indicator{ display:inline; }
    </style>
</head>
<body class="bg-gray-100 h-screen overflow-hidden text-sm text-gray-800" hx-ext="event-header">

    <div class="grid grid-cols-[250px_1fr_300px] h-full">

        <!-- Left: Chat List -->
        <div class="bg-gray-900 text-gray-100 flex flex-col border-r border-gray-700">
            <div class="p-4 border-b border-gray-700 flex justify-between items-center">
                <h1 class="font-bold text-lg">My Chats</h1>
                <button hx-post="/chats" hx-target="#chat-list" hx-swap="innerHTML"
                        class="bg-blue-600 hover:bg-blue-500 text-white px-2 py-1 rounded text-xs">
                    + New
                </button>
            </div>
            <div id="chat-list" class="flex-1 overflow-y-auto" hx-get="/chats" hx-trigger="load, chatDeleted from:body">
                <div class="p-4 text-gray-500 text-center">Loading...</div>
            </div>
        </div>

        <!-- Center: Messages -->
        <div id="center-pane" class="flex flex-col bg-white h-full relative">
            <div class="flex-1 flex items-center justify-center text-gray-400">
                <p>Select a chat or create a new one.</p>
            </div>
        </div>

        <!-- Right: Context -->
        <div id="right-pane" class="bg-gray-50 border-l border-gray-200 flex flex-col h-full overflow-y-auto p-4">
            <div class="text-gray-400 text-center mt-10">
                Select a chat to edit context.
            </div>
        </div>
    </div>

    <script>
        document.body.addEventListener('loadChat', function(evt){
            // Optional: Auto load the new chat if needed
        });
        function scrollToBottom() {
            const container = document.getElementById('messages-container');
            if(container) {
                container.scrollTop = container.scrollHeight;
            }
        }
        document.body.addEventListener('htmx:afterSwap', function(evt) {
            if(evt.target.id === 'messages-container' || evt.target.id === 'center-pane') {
                scrollToBottom();
            }
        });
    </script>
</body>
</html>""",

    "templates/partials/chats_list.html": """{% for chat in chats %}
<div class="border-b border-gray-800 hover:bg-gray-800 cursor-pointer transition-colors"
     hx-get="/chats/{{ chat.id }}" 
     hx-target="#center-pane" 
     hx-swap="innerHTML">
    <div class="p-3">
        <div class="font-semibold truncate text-gray-200">{{ chat.title }}</div>
        <div class="text-xs text-gray-500 mt-1">{{ chat.created_at[:16] }}</div>
    </div>
</div>
{% endfor %}""",

    "templates/partials/chat_full_view.html": """<!-- CENTER COLUMN -->
<div class="flex-1 overflow-hidden flex flex-col">
    <div class="h-12 border-b flex items-center px-4 bg-gray-50">
        <span class="font-bold text-gray-700">Chat #{{ chat.id }}</span>
        <span class="ml-2 text-gray-500 text-xs">{{ chat.title }}</span>
    </div>

    <div id="messages-container" class="flex-1 overflow-y-auto p-4 space-y-4 bg-white">
        {% include 'partials/messages_area.html' %}
    </div>

    <div class="p-4 border-t bg-gray-50">
        <form hx-post="/chats/{{ chat.id }}/send" 
              hx-target="#messages-container" 
              hx-swap="innerHTML" 
              hx-indicator="#loading-spinner"
              class="flex flex-col gap-2">

            <div class="flex justify-between items-center text-xs text-gray-600">
                <select name="model" class="bg-white border rounded px-2 py-1 outline-none">
                    <option value="gpt-4o">gpt-4o</option>
                    <option value="gpt-4o-mini" selected>gpt-4o-mini</option>
                    <option value="gpt-4">gpt-4</option>
                    <option value="o1-mini">o1-mini</option>
                </select>
                <span id="loading-spinner" class="htmx-indicator text-blue-600 font-bold">Waiting for AI...</span>
            </div>

            <div class="flex gap-2">
                <textarea name="user_message" rows="2" required placeholder="Type a message..."
                    class="flex-1 border rounded p-2 focus:ring-2 ring-blue-200 outline-none resize-none"></textarea>
                <button type="submit" class="bg-blue-600 text-white px-4 rounded hover:bg-blue-700 font-medium">
                    Send
                </button>
            </div>
        </form>
    </div>
</div>

<!-- RIGHT COLUMN (OOB) -->
<div id="right-pane" hx-swap-oob="true" class="bg-gray-50 border-l border-gray-200 flex flex-col h-full overflow-y-auto p-4">
    <div class="mb-6">
        <h3 class="font-bold mb-2 text-gray-700">Settings</h3>
        <form hx-post="/chats/{{ chat.id }}/rename" hx-target="#chat-list">
            <label class="block text-xs font-bold text-gray-500 mb-1">Chat Title</label>
            <div class="flex gap-1">
                <input type="text" name="title" value="{{ chat.title }}" class="w-full border p-1 rounded text-xs">
                <button class="bg-gray-200 px-2 rounded text-xs hover:bg-gray-300">Save</button>
            </div>
        </form>
    </div>

    <div class="mb-6 flex-1">
        <h3 class="font-bold mb-2 text-gray-700">System Context</h3>
        <form hx-post="/chats/{{ chat.id }}/context" hx-swap="none">
            <textarea name="system_prompt" rows="10" 
                class="w-full border p-2 text-xs rounded mb-2 font-mono"
                placeholder="You are a helpful assistant...">{{ chat.system_prompt }}</textarea>

            <div class="flex justify-between items-center">
                <button class="bg-green-600 text-white px-3 py-1 rounded text-xs hover:bg-green-700">Save Context</button>
                <span id="context-msg" class="text-xs text-green-600"></span>
            </div>
        </form>

        <div class="mt-4">
            <p class="text-xs font-bold text-gray-500 mb-1">Quick Snippets</p>
            <div class="flex flex-wrap gap-1">
                <button onclick="document.querySelector('[name=system_prompt]').value='You are a Python expert code reviewer.'; " 
                    class="bg-gray-200 hover:bg-gray-300 px-2 py-1 rounded text-xs cursor-pointer">Python Expert</button>
                <button onclick="document.querySelector('[name=system_prompt]').value='Translate the following to English.'; " 
                    class="bg-gray-200 hover:bg-gray-300 px-2 py-1 rounded text-xs cursor-pointer">Translator</button>
            </div>
        </div>
    </div>

    <div class="border-t pt-4 mt-auto">
        <div class="flex gap-2 flex-col">
            <a href="/chats/{{ chat.id }}/export" target="_blank" class="block w-full text-center bg-gray-200 hover:bg-gray-300 text-gray-700 px-3 py-2 rounded text-sm">
                Export JSON
            </a>
            <button hx-post="/chats/{{ chat.id }}/delete" 
                    hx-confirm="Are you sure you want to delete this chat?"
                    class="bg-red-100 hover:bg-red-200 text-red-700 px-3 py-2 rounded text-sm w-full">
                Delete Chat
            </button>
        </div>
    </div>
</div>""",

    "templates/partials/messages_area.html": """{% for msg in messages %}
    {% if msg.role == 'user' %}
    <div class="flex justify-end">
        <div class="bg-blue-600 text-white rounded-lg rounded-br-none py-2 px-3 max-w-[80%] shadow-sm">
            <div class="whitespace-pre-wrap font-sans text-sm">{{ msg.content }}</div>
        </div>
    </div>
    {% elif msg.role == 'assistant' %}
    <div class="flex justify-start">
        <div class="bg-gray-100 border border-gray-200 text-gray-800 rounded-lg rounded-bl-none py-2 px-3 max-w-[80%] shadow-sm">
            <div class="font-bold text-xs text-gray-500 mb-1">AI</div>
            <div class="whitespace-pre-wrap font-sans text-sm leading-relaxed">{{ msg.content }}</div>
        </div>
    </div>
    {% else %}
    <div class="text-center text-xs text-gray-400 italic my-2">
        System: {{ msg.content }}
    </div>
    {% endif %}
{% endfor %}""",

    "README.md": """# Local OpenAI Manager
1. Install requirements: `pip install -r requirements.txt`
2. Set API Key: `set OPENAI_API_KEY=sk-proj-...`
3. Run: `flask run`
"""
}


def create_structure():
    print(f"Deploying to: {os.path.abspath(PROJECT_ROOT)}")
    if not os.path.exists(PROJECT_ROOT):
        os.makedirs(PROJECT_ROOT)

    for file_path, content in files.items():
        full_path = os.path.join(PROJECT_ROOT, file_path)
        dir_name = os.path.dirname(full_path)

        if dir_name and not os.path.exists(dir_name):
            os.makedirs(dir_name)

        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
            print(f"Created file: {file_path}")


if __name__ == "__main__":
    try:
        create_structure()
        print("\nSuccess! Files created.")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)