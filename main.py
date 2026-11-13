import time
from google import genai
from google.genai import errors, types


MODELS = ["gemini-3.8-flash", "gemini-3-flash-preview"]
RETRIES = 3 
RETRYABLES = (429, 500, 503, 504)

client = genai.Client(http_options=types.HttpOptions(api_version="v1beta", timeout=30000))

def ask(contents):
    for model in MODELS:
        for attempt in range(RETRIES):
            try: 
                response = client.models.generate_content(
                        model=model,
                        contents=contents,
                    )
                return response.text

            except errors.APIError as e:
                if e.code not in RETRYABLES:
                    raise

                print(f"{model} failed with {e.code}, Attempt: {attempt+1}, Waiting: {2**attempt}s")
                time.sleep(2**attempt)

    return None

start = time.perf_counter()
print(ask("Say hello."))
print(f"Took {time.perf_counter() - start:.1f}'s")
