
from app.services.llm_service import GroqService


def main():
    service = GroqService()

    answer = service.generate_answer(
        system_prompt="You are a helpful assistant.",
        user_prompt="Reply with exactly: Groq connection successful.",
    )

    print("GROQ RESPONSE:")
    print(answer)


if __name__ == "__main__":
    main()
