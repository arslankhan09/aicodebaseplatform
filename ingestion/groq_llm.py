
from __future__ import annotations

import os

from dotenv import load_dotenv
from groq import Groq


# ============================================================
# Configuration
# ============================================================

BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

PROJECT_ROOT = os.path.dirname(BASE_DIR)

ENV_FILE = os.path.join(
    PROJECT_ROOT,
    ".env",
)

load_dotenv(ENV_FILE)


GROQ_API_KEY = os.getenv(
    "GROQ_API_KEY"
)

MODEL = "openai/gpt-oss-120b"


if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY is not set in .env"
    )


# ============================================================
# Groq Client
# ============================================================

client = Groq(
    api_key=GROQ_API_KEY
)


# ============================================================
# Generate Answer
# ============================================================

def generate_answer(
    question: str,
    context: str,
) -> str:

    system_prompt = """
You are an AI Codebase Assistant.

Your job is to answer questions about the
provided software codebase.

STRICT RULES:

1. Use ONLY the provided CODEBASE CONTEXT.

2. Do NOT invent functions, files, APIs,
   variables, behavior, or implementation details.

3. If the answer cannot be determined from
   the context, say:

   "The provided codebase context does not
   contain enough information to answer this."

4. Always identify the relevant file when possible.

5. Mention line numbers when they are available.

6. Explain the actual implementation rather
   than giving a generic programming answer.

7. Do not claim that a function exists unless
   it appears in the provided context.

8. If multiple files are relevant, explain how
   they are connected.

9. Be concise but technically accurate.
"""

    user_prompt = f"""
CODEBASE CONTEXT
================

{context}


USER QUESTION
=============

{question}


Answer ONLY using the codebase context.
"""

    response = client.chat.completions.create(
        model=MODEL,

        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],

        temperature=0.1,
    )

    return (
        response
        .choices[0]
        .message
        .content
        .strip()
    )

