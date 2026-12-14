from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from answer import answer_with_retry
from check import check_description
from retrieval import load_store


app = Flask(__name__)
CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"])

STORE = load_store()
MAX_QUESTION_CHARS = 500
MAX_DESCRIPTION_CHARS = 2000


def error(code, message, status):
    return jsonify({"ok": False, "error": {"code": code, "message": message}}), status


def read_text_field(name, max_chars):
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not isinstance(data.get(name), str):
        return None, error("bad_request", f"{name} is required", 400)

    text = data[name].strip()

    if not text:
        return None, error("bad_request", f"{name} is empty", 400)

    if len(text) > max_chars:
        return None, error("bad_request", f"{name} is too long", 400)

    return text, None


@app.get("/ping")
def ping():
    return jsonify({"status": "ok"})


@app.post("/api/ask")
def api_ask():
    question, problem = read_text_field("question", MAX_QUESTION_CHARS)

    if problem:
        return problem

    result = answer_with_retry(STORE, question)

    if result.get("status") == "busy":
        return error("busy", "The assistant is busy, please try again.", 503)

    return jsonify(result)

@app.post("/api/check")
def api_check():
    description, problem = read_text_field("description", MAX_DESCRIPTION_CHARS)

    if problem:
        return problem

    result = check_description(STORE, description)

    if result.get("status") == "busy":
        return error("busy", "The assistant is busy, please try again.", 503)

    return jsonify(result)

@app.errorhandler(HTTPException)
def http_error(e):
    return error("bad_request", e.description, e.code)


@app.errorhandler(Exception)
def unexpected(e):
    app.logger.exception("unexpected error")
    return error("internal", "Something went wrong.", 500)
