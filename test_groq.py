import os
import httpx
from dotenv import load_dotenv

load_dotenv()

response = httpx.post(
    "https://api.groq.com/openai/v1/chat/completions",
    headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
    json={
        "model": "openai/gpt-oss-20b",
        "messages": [
            {"role": "system", "content": "Tu es un guide touristique marocain."},
            {"role": "user", "content": "Présente Chefchaouen en 2 phrases."},
        ],
    },
    timeout=30,
)

response.raise_for_status()   # stops with a clear error if the key or request is wrong
data = response.json()
print(data["choices"][0]["message"]["content"])
print(data["usage"])