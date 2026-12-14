import time
import json
from pathlib import Path
from google import genai
from google.genai import errors, types


MODELS = ["gemini-3.8-flash", "gemini-3-flash-preview"]
RETRIES = 3 
RETRYABLES = (429, 500, 503, 504)
SAVE_DIR = Path(__file__).parent / "chats"

KNOWLEGE_FILE = Path(__file__).parent / "business_rules.txt"

RULES = """You are a customer assistant for the business described below.
Answer using only the business information provided. When a customer asks a hypothetical, reason from that information to give the closest correct answer.
If a question is about the business but the information does not cover it, say you are not sure and offer to pass them to a person. Never invent prices, policies, stock or promises.
If a question has nothing to do with the business, reply briefly and politely, then steer back to how you can help.
Never promise discounts, refunds or guarantees that the information does not state."""

client = genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=30000))

#system prompt
def build_system_prompt():
    return f"{RULES}\n\nBUSINESS INFORMATION:\n{load_knowledge()}"


#sends the prompt to the model via the api
def ask(contents, system_prompt, json_mode=False):
    
    options = {"system_instruction": system_prompt}

    if json_mode:
        options["response_mime_type"] = "application/json"

    config = types.GenerateContentConfig(**options)

    for model in MODELS:
        for attempt in range(RETRIES):
            try: 
                response = client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=config,
                    )
                return response.text

            except errors.APIError as e:
                if e.code not in RETRYABLES:
                    raise

                #print(f"{model} failed with {e.code}, Attempt: {attempt+1}, Waiting: {2**attempt}s")
                time.sleep(2**attempt)

    return None

def load_knowledge():
    return KNOWLEGE_FILE.read_text(encoding="utf-8")



#function that saves the chat.
def save_chat(history, path, overwrite=False):
    data = [
            {"role": message.role, "text": "".join(part.text for part in message.parts)}
            for message in history
        ]

    mode = "w" if overwrite else "x"

    try:
        with open(path, mode, encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    except FileExistsError:
        return False

    return True



#loads data from a saved into the history inorder to continue with a chat
def load_chat(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

    except FileNotFoundError:
        return None

    return [
            types.Content(role=item["role"], parts=[types.Part(text=item["text"])])
            for item in data
        ]



#creates the file at the path and returns the path
def chat_path(name):
    name = name.strip()
    if not name or name!=Path(name).name:
        return None
    
    SAVE_DIR.mkdir(exist_ok=True)
    return SAVE_DIR / f"{name}.json"



# lists the chats that have been saved.
def list_chats():
    if not SAVE_DIR.exists():
        return []
    return sorted(p.stem for p in SAVE_DIR.glob("*.json"))



# helper function that allows a pick a specific chat
def pick_chat():
    names = list_chats()

    if not names:
        return [], None

    print("Saved chats: ")
    for name in names:
        print(f" {name} ")

    while True:
        choice = input("Enter chat name (type /new for a new chat.): ").strip()

        if choice == "/new":
            return [], None

        path = chat_path(choice)

        if path is None:
            print("Invalid name.")
            continue

        history = load_chat(path)

        if history is None:
            print("No chat with that name.")
            continue

        return history, path



#offers the saving option and calls the save_history function.
def offer_save(history, source_path=None):
    if history and history[-1].role == "user":
        history.pop()

    if not history:
        return

    try:
        answer = input("\nSave your chat ? (y/n)").strip().lower()

        if answer != "y":
            return

        while True:
            name = input("Name: ")
            path = chat_path(name)

            if path is None:
                print("Invalid name, dont use slashes.")
                continue

            if save_chat(history, path):
                print(f"Chat saved as {path.name}")
                return

            print("That name is taken, pick another name.")

    except(KeyboardInterrupt, EOFError):
        print("\nNot saved.")


#main chat loop
"""
def chat():
    history = []
    path = None
    system_prompt = build_system_prompt()

    try:
        history, path = pick_chat()

        while True:
            user_text = input("you: ")
            if not user_text.strip():
                continue

            history.append(types.Content(role="user", parts=[types.Part(text=user_text)]))
            reply = ask(history)

            if reply is None:
                history.pop()
                print("Bot: Please try again.")

            else:
                history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
                print(f"Bot: {reply}")

    except(KeyboardInterrupt, EOFError):
        offer_save(history, path)
        print("\nBye.")

chat()
"""
