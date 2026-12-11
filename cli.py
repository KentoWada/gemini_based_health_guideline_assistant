from google.genai import types

from core import (
        ask,
        build_system_prompt,
        chat_path,
        list_chats,
        pick_chat,
        load_chat,
        offer_save,
        save_chat,
    )

# main chat loop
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
            reply = ask(history, system_prompt)

            if reply is None:
                history.pop()
                print("Bot: Please try again.")

            else:
                history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
                print(f"Bot: {reply}")

    except(KeyboardInterrupt, EOFError):
        offer_save(history, path)
        print("\nBye.")


if __name__ == "__main__":
    chat()
