"""Quick check that the Groq API key works.

Run from the project folder:
    venv\\Scripts\\python src\\test_groq.py
"""

import os

from dotenv import load_dotenv
from groq import Groq

# 1. Read GROQ_API_KEY from the .env file (the key is never printed).
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
if not api_key or api_key == "paste_your_key_here":
    raise SystemExit("GROQ_API_KEY is missing. Check the .env file.")

client = Groq(api_key=api_key)

# 2. Show which models Groq offers right now.
models = sorted(m.id for m in client.models.list().data)
print("Models available on Groq:")
for name in models:
    print("  -", name)

# 3. Send one short test question to a chat model.
test_model = "openai/gpt-oss-120b"

response = client.chat.completions.create(
    model=test_model,
    messages=[{"role": "user", "content": "In one sentence, what is the Universal Declaration of Human Rights?"}],
)

print("\nTest model:", test_model)
print("Answer:", response.choices[0].message.content)
