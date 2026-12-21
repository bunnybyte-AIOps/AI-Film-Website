from app.core.config import settings
from app.services.openai_compatible_service import OpenAICompatibleOrchestrator


class DeepSeekOrchestrator(OpenAICompatibleOrchestrator):
    provider_name = "DeepSeek"

    def __init__(self) -> None:
        self.api_key = settings.DEEPSEEK_API_KEY
        self.model = settings.DEEPSEEK_MODEL
        self.base_url = "https://api.deepseek.com/chat/completions"


deepseek_orchestrator = DeepSeekOrchestrator()
