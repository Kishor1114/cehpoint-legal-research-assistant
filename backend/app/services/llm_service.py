from groq import Groq

from app.config import GROQ_API_KEY, GROQ_MODEL


class LLMServiceError(Exception):
    pass


def normalize_llm_output(text: str) -> str:
    """
    Normalize common mojibake sequences generated in LLM responses.
    Preserve valid Unicode text and citation markers.
    """

    replacements = {
        "â¯": " ",
        "âs": "'s",
        "â€™": "'",
        "â€˜": "'",
        "â€œ": '"',
        "â€\x9d": '"',
        "â€“": "–",
        "â€”": "—",
        "â€¢": "•",
        "â¢": "•",
        "Â ": " ",
        "Â": "",
        "�": "",
    }

    for corrupted, corrected in replacements.items():
        text = text.replace(corrupted, corrected)

    return text.strip()


class GroqService:

    def __init__(self):
        self.api_key = GROQ_API_KEY
        self.model = GROQ_MODEL
        self.client = None

    def _get_client(self):
        """
        Initialize the Groq client only when an AI request is made.
        This allows the application and non-AI endpoints to start
        without configured Groq credentials.
        """

        if not self.api_key:
            raise LLMServiceError(
                "GROQ_API_KEY is missing from the environment. "
                "Configure it in the root .env file to enable AI answers."
            )

        if not self.model:
            raise LLMServiceError(
                "GROQ_MODEL is missing from the environment. "
                "Configure a supported Groq model in the root .env file."
            )

        if self.client is None:
            self.client = Groq(api_key=self.api_key)

        return self.client

    def generate_answer(
        self,
        system_prompt: str,
        user_prompt: str
    ) -> str:

        try:
            client = self._get_client()

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                temperature=0.1,
                max_completion_tokens=2000,
                reasoning_effort="low",
            )

            if not response.choices:
                raise LLMServiceError(
                    "The AI model returned no response choices."
                )

            choice = response.choices[0]
            answer = choice.message.content

            if not answer or not answer.strip():
                print("\n========== GROQ EMPTY RESPONSE ==========")
                print("Model:", self.model)
                print("Finish reason:", choice.finish_reason)
                print("Usage:", response.usage)
                print("=========================================\n")

                if choice.finish_reason == "length":
                    raise LLMServiceError(
                        "The AI model exhausted its response token limit. "
                        "Please try a shorter question."
                    )

                raise LLMServiceError(
                    "The AI model returned an empty response. "
                    "Please try again."
                )

            return normalize_llm_output(answer)

        except LLMServiceError:
            raise

        except Exception as exc:
            print("\n========== GROQ API ERROR ==========")
            print("Model:", self.model)
            print("Error type:", type(exc).__name__)
            print("Error:", repr(exc))
            print("====================================\n")

            raise LLMServiceError(
                f"Groq API request failed: {type(exc).__name__}: {exc}"
            ) from exc