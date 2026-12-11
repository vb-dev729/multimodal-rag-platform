from backend.app.services.llm_service import LLMService


class SimulatedGeminiError(Exception):
    status_code = 429


llm_service = LLMService()


def simulate_gemini_failure(prompt):
    print("\nSimulating Gemini rate-limit error (429)...")
    raise SimulatedGeminiError("Gemini rate limit exceeded")


# Temporarily replace Gemini generation with a simulated failure
llm_service.generate_with_gemini = simulate_gemini_failure


prompt = """
Answer briefly:
What is the role of the Arithmetic Logic Unit (ALU)?
"""

try:
    answer = llm_service.generate_answer(prompt)

    print("\nGenerated Answer:")
    print(answer)

    print("\nProvider Used:")
    print(llm_service.last_provider)

    if llm_service.last_provider == "groq":
        print("\nSUCCESS: Groq fallback is working!")
    else:
        print("\nFAILURE: Groq fallback was not activated.")

except Exception as error:
    print("\nFallback Test Failed:")
    print(error)