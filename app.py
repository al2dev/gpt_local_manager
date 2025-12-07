from flask import Flask, render_template, request, jsonify, Response, send_file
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
    app.run(debug=True)