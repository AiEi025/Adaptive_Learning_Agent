
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)


class Llm_model:
    def __init__(
        self,
        model_name: str,
        reasoning_effort: str = "high",
        temperature: float = 0.3
    ):
        self.model_name = model_name
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort

    def chose_model(self):
        api_key = os.getenv("GAPGPT_API_KEY")
        base_url = os.getenv("OPENAI_BASE_URL")

        if not api_key:
            raise RuntimeError("GAPGPT_API_KEY is not set")

        if not base_url:
            raise RuntimeError("OPENAI_BASE_URL is not set")

        return ChatOpenAI(
            model=self.model_name,
            api_key=api_key,
            base_url=base_url,
            temperature=self.temperature,
            use_responses_api=True,
            max_retries=2,
            timeout=300
        )
