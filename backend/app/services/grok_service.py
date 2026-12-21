from app.core.config import settings
from app.services.openai_compatible_service import OpenAICompatibleOrchestrator


class GrokOrchestrator(OpenAICompatibleOrchestrator):
    provider_name = "xAI Grok"

    def __init__(self) -> None:
        self.api_key = settings.XAI_API_KEY
        self.model = settings.XAI_MODEL
        self.base_url = "https://api.x.ai/v1/chat/completions"


grok_orchestrator = GrokOrchestrator()
