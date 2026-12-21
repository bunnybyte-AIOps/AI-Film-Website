from fastapi import HTTPException

from app.core.config import settings
from app.schemas.ai_schemas import AIProvider
from app.services.gemini_service import gemini_orchestrator
from app.services.groq_service import groq_orchestrator
from app.services.grok_service import grok_orchestrator
from app.services.deepseek_service import deepseek_orchestrator
from app.services.openai_service import openai_orchestrator


def get_ai_provider(provider: AIProvider):
    if provider == "gemini":
        if not settings.GEMINI_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="GEMINI_API_KEY chưa được cấu hình ở backend.",
            )
        return gemini_orchestrator
    if provider == "groq":
        if not settings.GROQ_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="Groq chưa được cấu hình. Thêm GROQ_API_KEY vào backend/.env rồi khởi động lại backend.",
            )
        return groq_orchestrator
    if provider == "deepseek":
        if not settings.DEEPSEEK_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="DeepSeek chưa được cấu hình. Thêm DEEPSEEK_API_KEY vào backend/.env rồi khởi động lại backend.",
            )
        return deepseek_orchestrator
    if provider == "openai":
        if not settings.OPENAI_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="OpenAI chưa được cấu hình. Thêm OPENAI_API_KEY vào backend/.env rồi khởi động lại backend.",
            )
        return openai_orchestrator
    if not settings.XAI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Grok chưa được cấu hình. Thêm XAI_API_KEY vào backend/.env rồi khởi động lại backend.",
        )
    return grok_orchestrator
