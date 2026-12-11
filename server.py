from flask import Flask, jsonify, request
from flask_cors import CORS
from google.genai import types
import uuid
from core import ask, build_system_prompt


app = Flask(__name__)
CORS(app, origins=["https://localhost:5173"])

SYSTEM_PROMPT = build_system_prompt()
conversations = {}

@app.get("/ping")
def ping():
    return jsonify({"status": "ok"})

@app.post("/chat")
def post_chat():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("message"), str):
        return jsonify({"error": "message is required"}), 400

    message = data["message"].strip()
    if not message:
        return jsonify({"error": "message is empty"}), 400

    conversation_id = data.get("conversation_id")

    if conversation_id is None:
        conversation_id = uuid.uuid4().hex
        history = []

    elif not isinstance(conversation_id, str) or conversation_id not in conversations:
        return jsonify({"error": "unknown conversation"}), 404

    else:
        history = conversations[conversation_id]

    history.append(types.Content(role="user", parts=[types.Part(text=message)]))
    reply = ask(history, SYSTEM_PROMPT)

    if reply is None:
        history.pop()
        return jsonify({"error": "The assistant is busy, please try again."}), 503

    history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
    conversations[conversation_id] = history

    return jsonify({"reply": reply, "conversation_id": conversation_id})
