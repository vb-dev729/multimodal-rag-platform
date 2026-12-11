import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv("backend/.env")

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

model = os.getenv("GROQ_MODEL")

response = client.chat.completions.create(
    model=model,
    messages=[
        {
            "role": "system",
            "content": "You are an evaluation assistant. Return valid JSON only."
        },
        {
            "role": "user",
            "content": """
            Evaluate this RAG answer.

            Question: What does an ALU do?
            Context: The Arithmetic Logic Unit performs arithmetic
            and logical operations.
            Answer: An ALU performs arithmetic and logical operations.

            Return JSON with these fields:
            {
                "faithful": true,
                "reason": "short explanation"
            }
            """
        }
    ],
    response_format={"type": "json_object"},
    temperature=0
)

result = json.loads(response.choices[0].message.content)

print("Structured output received:")
print(json.dumps(result, indent=4))