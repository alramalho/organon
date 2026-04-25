import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ["GOOGLE_API_KEY"]
        _client = genai.Client(api_key=api_key)
    return _client


def generate(system: str, user: str, model: str = "gemini-2.5-flash-lite") -> str:
    client = _get_client()
    response = client.models.generate_content(
        model=model,
        contents=user,
        config=genai.types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=4096,
        ),
    )
    return response.text
