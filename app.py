from flask import Flask, render_template, request, jsonify
import google.generativeai as genai
from dotenv import load_dotenv
import os
import sqlite3

# Load env
load_dotenv()

# Gemini config
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
model = genai.GenerativeModel("gemini-2.5-flash-lite")

app = Flask(__name__)

DB_NAME = "chats.db"


# =========================
# DATABASE INIT
# =========================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            role TEXT,
            content TEXT
        )
    """)

    conn.commit()
    conn.close()


init_db()


# =========================
# HOME
# =========================
@app.route("/")
def home():
    return render_template("index.html")


# =========================
# CREATE NEW CHAT
# =========================
@app.route("/new_chat", methods=["POST"])
def new_chat():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("INSERT INTO chats (title) VALUES (?)", ("New Chat",))
    chat_id = c.lastrowid

    conn.commit()
    conn.close()

    return jsonify({"chat_id": chat_id})


# =========================
# GET ALL CHATS (SIDEBAR)
# =========================
@app.route("/chats", methods=["GET"])
def get_chats():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("SELECT id, title FROM chats ORDER BY id DESC")
    chats = c.fetchall()

    conn.close()

    return jsonify(chats)


# =========================
# LOAD CHAT MESSAGES
# =========================
@app.route("/chat/<int:chat_id>", methods=["GET"])
def load_chat(chat_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute("""
        SELECT role, content FROM messages
        WHERE chat_id = ?
        ORDER BY id
    """, (chat_id,))

    messages = c.fetchall()

    conn.close()

    return jsonify(messages)


# =========================
# CHAT ENDPOINT (MAIN LOGIC)
# =========================
@app.route("/chat", methods=["POST"])
def chat():

    data = request.json
    user_message = data["message"]
    chat_id = data["chat_id"]

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Save user message
    c.execute("""
        INSERT INTO messages (chat_id, role, content)
        VALUES (?, ?, ?)
    """, (chat_id, "user", user_message))

    # Load full history
    c.execute("""
        SELECT role, content FROM messages
        WHERE chat_id = ?
        ORDER BY id
    """, (chat_id,))

    history_rows = c.fetchall()

    # Convert to Gemini format
    history = []
    for role, content in history_rows:
        history.append({
            "role": "user" if role == "user" else "model",
            "parts": [content]
        })

    # Start chat session
    chat_session = model.start_chat(history=history)

    # Send message
    response = chat_session.send_message(user_message)
    reply = response.text

    # Save assistant reply
    c.execute("""
        INSERT INTO messages (chat_id, role, content)
        VALUES (?, ?, ?)
    """, (chat_id, "assistant", reply))

    conn.commit()
    conn.close()

    return jsonify({"reply": reply})


# =========================
# RUN APP
# =========================
if __name__ == "__main__":
    app.run(debug=True)