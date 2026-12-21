from app.core.config import settings
from app.services.openai_compatible_service import OpenAICompatibleOrchestrator


class OpenAIOrchestrator(OpenAICompatibleOrchestrator):
    provider_name = "OpenAI"

    def __init__(self) -> None:
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL
        self.base_url = "https://api.openai.com/v1/chat/completions"


openai_orchestrator = OpenAIOrchestrator()
