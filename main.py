import time
from google import genai
from google.genai import errors


MODELS = ["gemini-3.8-flash", "gemini-3-flash-preview"]
RETRIES = 3 
RETRYABLES = (429, 500, 503)

client = genai.Client()

def ask(contents):
    for model in MODELS:
        for attempt in range(RETRIES):
            try: 
                reponse = client.models.generate_content(
                        model=model,
                        contents=contents,
                    )
                return response.text

            except errors.APIError as e:
                if e.code not in RETRYABLES:
                    raise
                time.sleep(2**attempt)

    return None

print(ask("Say hello."))
