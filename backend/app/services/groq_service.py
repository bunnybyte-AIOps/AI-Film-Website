from app.core.config import settings
from app.services.openai_compatible_service import OpenAICompatibleOrchestrator


class GroqOrchestrator(OpenAICompatibleOrchestrator):
    provider_name = "Groq"

    def __init__(self) -> None:
        self.api_key = settings.GROQ_API_KEY
        self.model = settings.GROQ_MODEL
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"


groq_orchestrator = GroqOrchestrator()
