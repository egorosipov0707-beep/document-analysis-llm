"""
Demo-адаптер. Возвращает заранее подготовленные ответы.
Имитирует успешный анализ, отсутствие полей и ошибки API.
"""
import json
from app.llm.base import BaseLLMAdapter, LLMResponse

class DemoAdapter(BaseLLMAdapter):
    def analyze(self, text: str, prompt_template: str) -> LLMResponse:
        # Имитация ошибки API (если в тексте есть триггер)
        if "ОШИБКА API" in text.upper():
            return LLMResponse(
                success=False, 
                error_message="Тайм-аут соединения с провайдером (демо-режим)"
            )

        # Имитация успешного ответа с фактами
        # Обратите внимание: одно поле намеренно отсутствует (будет null)
        demo_facts = {
            "doc_type": "Договор возмездного оказания услуг",
            "doc_date": "2024-03-15",
            "parties": "ООО «Ромашка» и АО «Вектор»",
            "amounts": "1 500 000 рублей",
            "deadlines": "30.06.2024",
            "obligations": None,  # Специально null для проверки сценария ТЗ
            "hallucinated_fact": "Штраф 5% в день" # Факт без цитаты в тексте
        }

        return LLMResponse(
            success=True,
            summary="Это демонстрационное резюме. Документ является учебным договором на разработку сайта.",
            facts_json=json.dumps(demo_facts, ensure_ascii=False, indent=2)
        )
