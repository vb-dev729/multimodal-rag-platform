import os
import asyncio

from dotenv import load_dotenv
from openai import OpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness


load_dotenv("backend/.env")

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

llm = llm_factory(
    os.getenv("GROQ_MODEL"),
    provider="groq",
    client=client
)

faithfulness = Faithfulness(llm=llm)


async def main():

    result = await faithfulness.ascore(
        user_input="What does an ALU do?",
        response="An ALU performs arithmetic and logical operations.",
        retrieved_contexts=[
            "The Arithmetic Logic Unit performs arithmetic "
            "and logical operations."
        ]
    )

    print("\nGroq + Ragas Faithfulness Test")
    print("--------------------------------")

    print("Score:", result.value)


if __name__ == "__main__":
    asyncio.run(main())