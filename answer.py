import json
import re

from core import ask
from retrieval import load_store, retrieve


DOCUMENT = "UCG 2023"
MIN_QUOTE_WORDS = 3


ASK_RULES = """You answer questions from health workers using only the numbered excerpts of the Uganda Clinical Guidelines 2023 that are provided.
Use nothing outside the excerpts. Never guess.
If the excerpts do not clearly contain the answer, reply with covered set to false.
Otherwise write a short plain answer using only what one excerpt says. Then copy one quote from that same excerpt exactly, word for word, with doses exactly as written. Never rewrite, convert, round or combine doses, and put no number in the answer that is not in the quote.
If the question asks for a list (signs, causes, steps), choose the excerpt that contains the list itself, not one that only refers to it.
Reply with JSON only, in this shape: {"covered": true or false, "answer": "", "quote": "", "chunk_id": 0}"""


QUOTE_MARKS = {
    "'": "['’‘]", "’": "['’‘]", "‘": "['’‘]",
    '"': '["“”]', "“": '["“”]', "”": '["“”]',
    "-": "[-–−—]", "–": "[-–−—]", "−": "[-–−—]", "—": "[-–−—]",
}

DEBUG = False


def note(*args):
    if DEBUG:
        print("   [debug]", *args)


def clean_heading(path):
    path = re.sub(r"\s*C?ICD10 CODES?:?[^>]*", " ", path)
    return " ".join(path.split())


def page_text(chunk):
    page, end = chunk["page"], chunk["page_end"]

    if page is None:
        return ""

    return str(page) if end in (None, page) else f"{page}-{end}"


def citation(chunk):
    parts = [DOCUMENT, chunk["chapter"]]

    if chunk["section_number"]:
        parts.append(f"Section {chunk['section_number']}")

    page = page_text(chunk)

    if page:
        parts.append(f"p. {page}")

    return " · ".join(parts)


def build_source(chunk, match):
    return {
        "document": DOCUMENT,
        "chapter": chunk["chapter"],
        "section": chunk["section_number"],
        "heading": clean_heading(chunk["heading_path"]),
        "page": page_text(chunk),
        "citation": citation(chunk),
        "excerpt": chunk["text"],
        "quote_start": match.start(),
        "quote_end": match.end(),
    }


def format_context(context):
    return "\n\n".join(
        f"[id {c['id']}] {clean_heading(c['heading_path'])} (p. {page_text(c)})\n{c['text']}"
        for c in context
    )


def token_pattern(token):
    return "".join(QUOTE_MARKS.get(ch) or re.escape(ch) for ch in token)


def find_quote(quote, text, min_words=MIN_QUOTE_WORDS):
    tokens = quote.split()

    if len(tokens) < min_words:
        return None

    pattern = r"\s+(?:-\s+)?".join(token_pattern(t) for t in tokens)
    return re.search(pattern, text, flags=re.IGNORECASE)

def numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def refusal(question, reason, message):
    return {
        "ok": True,
        "status": "refused",
        "question": question,
        "reason": reason,
        "message": message,
    }


def unverified(question):
    return refusal(question, "unverified", "Could not verify an exact quote from UCG 2023.")


def answer_question(store, question):
    result = retrieve(store, question)
    note("best score:", round(result["best"], 3))

    if not result["covered"]:
        return refusal(question, "not_covered", "Not found in UCG 2023.")

    context = result["context"]
    note("chunk ids sent:", [c["id"] for c in context])

    prompt = f"EXCERPTS:\n\n{format_context(context)}\n\nQUESTION: {question}"
    reply = ask(prompt, ASK_RULES, json_mode=True)
    note("raw reply:", reply)

    if reply is None:
        return {"status": "busy"}

    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        note("reply is not valid JSON")
        return unverified(question)

    if not isinstance(data, dict):
        note("reply is JSON but not an object")
        return unverified(question)

    if not data.get("covered"):
        note("model said covered is false")
        return refusal(question, "not_covered", "Not found in UCG 2023.")

    chunk = next((c for c in context if c["id"] == data.get("chunk_id")), None)
    answer = str(data.get("answer") or "").strip()

    if chunk is None or not answer:
        note("chunk_id not among the ids sent, or empty answer:", data.get("chunk_id"))
        return unverified(question)

    match = find_quote(str(data.get("quote") or ""), chunk["text"])

    if match is None:
        note("quote not found in chunk", chunk["id"], ":", repr(data.get("quote")))
        return unverified(question)

    extra = numbers(answer) - numbers(match.group())

    if extra:
        note("numbers in the answer but not in the quote:", extra)
        return unverified(question)

    return {
        "ok": True,
        "status": "answered",
        "question": question,
        "answer": answer,
        "quote": " ".join(match.group().split()),
        "source": build_source(chunk, match),
    }

ATTEMPTS = 2


def answer_with_retry(store, question):
    result = answer_question(store, question)

    for _ in range(ATTEMPTS - 1):
        if result.get("reason") != "unverified":
            break

        result = answer_question(store, question)

    return result

if __name__ == "__main__":
    store = load_store()

    for q in [
        "What is the dose of adrenaline for anaphylaxis in a child?",
        "What are the danger signs in a child with fever?",
        "What is the treatment for Lyme disease?",
        "What is the best programming language?",
    ]:
        print()
        print(q)
        result = answer_question(store, q)
        print(json.dumps(result, indent=2, ensure_ascii=False))

        if result.get("status") == "answered":
            source = result["source"]
            print("highlight:", repr(source["excerpt"][source["quote_start"]:source["quote_end"]]))
