import backend.app.main as main_module

from fastapi.testclient import TestClient


class SimulatedGeminiError(Exception):
    status_code = 429


def simulate_gemini_failure(prompt):
    print("\nSimulating Gemini rate-limit error (429)...")
    raise SimulatedGeminiError("Gemini rate limit exceeded")


# Use the actual FastAPI application
client = TestClient(main_module.app)

# Replace Gemini generation with a simulated failure
main_module.llm_service.generate_with_gemini = simulate_gemini_failure


payload = {
    "query": "What is the role of the Arithmetic Logic Unit (ALU) in a computer system?",
    "top_k": 3,
    "candidate_k": 20
}


try:
    response = client.post("/ask", json=payload)

    print("\nHTTP Status Code:")
    print(response.status_code)

    print("\nResponse:")
    print(response.json())

    if response.status_code == 200:

        result = response.json()

        print("\nProvider Used:")
        print(result.get("llm_provider"))

        if result.get("llm_provider") == "groq":
            print("\nSUCCESS: Complete /ask endpoint fallback is working!")
        else:
            print("\nFAILURE: Groq was not used.")

    else:
        print("\nAPI request failed.")

except Exception as error:
    print("\nIntegration Test Failed:")
    print(error)

finally:
    client.close()