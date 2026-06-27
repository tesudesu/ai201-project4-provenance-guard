import os
from groq import Groq

SYSTEM_PROMPT = (
    "You are an AI text detection classifier. Given a piece of text, estimate the "
    "probability that it was written by an AI rather than a human. "
    "Respond with only a single decimal number between 0.0 and 1.0. "
    "0.0 means certainly human-written. 1.0 means certainly AI-generated. "
    "Do not include any explanation or other text."
)


def get_llm_score(text: str) -> float:
    client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        temperature=0,
        max_tokens=10,
    )
    raw = response.choices[0].message.content.strip()
    score = float(raw)
    return max(0.0, min(1.0, score))
