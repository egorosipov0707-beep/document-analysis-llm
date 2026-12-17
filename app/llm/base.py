"""
Абстрактный базовый класс для LLM-адаптеров.
Позволяет легко переключаться между провайдерами (Yandex, OpenAI, Demo).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

@dataclass
class LLMResponse:
    """Структурированный ответ от LLM."""
    success: bool
    summary: Optional[str] = None
    facts_json: Optional[str] = None
    error_message: Optional[str] = None

class BaseLLMAdapter(ABC):
    @abstractmethod
    def analyze(self, text: str, prompt_template: str) -> LLMResponse:
        """
        Отправляет текст на анализ и возвращает структурированный ответ.
        """
        pass
