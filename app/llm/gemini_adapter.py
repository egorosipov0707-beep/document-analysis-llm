"""
Реальный адаптер Google Gemini (Google AI Studio).
Документация: https://ai.google.dev/api/generate-content
Ключ бесплатный, не протухает за 12 часов (в отличие от Yandex IAM).
"""
import json
import os
import time
import requests
from app.llm.base import BaseLLMAdapter, LLMResponse

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
TIMEOUT = 60
MAX_RETRIES = 1

SYSTEM_PROMPT = """Ты — ассистент для анализа юридических документов.
Верни СТРОГО JSON по схеме ниже. Никакого текста вне JSON, никаких markdown-обёрток.
Если поле не можешь определить — ставь null.
Для каждого непустого факта укажи дословную цитату из текста (поле quote).

Схема ответа:
{
  "doc_type": "тип договора или null",
  "doc_date": "YYYY-MM-DD или null",
  "parties": "стороны договора или null",
  "amounts": "суммы с валютами или null",
  "deadlines": "сроки или null",
  "obligations": "обязательства сторон или null"
}
"""


class GeminiAdapter(BaseLLMAdapter):
    def __init__(self):
        self.api_key = os.environ.get('GEMINI_API_KEY', '')

    def analyze(self, text: str, prompt_template: str) -> LLMResponse:
        if not self.api_key:
            return LLMResponse(
                success=False,
                error_message="Не задан GEMINI_API_KEY в окружении"
            )

        user_prompt = f"{prompt_template}\n\nТекст документа:\n{text[:20000]}"

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": SYSTEM_PROMPT},
                        {"text": user_prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 1500
            }
        }

        url = f"{GEMINI_API_URL}?key={self.api_key}"
        headers = {"Content-Type": "application/json"}

        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                resp = requests.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=TIMEOUT
                )
                resp.raise_for_status()
                data = resp.json()

                # Извлекаем текст из ответа Gemini
                candidates = data.get("candidates", [])
                if not candidates:
                    return LLMResponse(
                        success=False,
                        error_message="Gemini не вернула кандидатов в ответе"
                    )

                parts = candidates[0].get("content", {}).get("parts", [])
                if not parts:
                    return LLMResponse(
                        success=False,
                        error_message="Gemini вернула пустой ответ"
                    )

                result_text = parts[0].get("text", "")

                # Очищаем от markdown-обёртки ```json ... ``` (Gemini любит её добавлять)
                result_text = result_text.strip()
                if result_text.startswith("```"):
                    lines = result_text.split("\n")
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]
                    result_text = "\n".join(lines).strip()

                # Парсим JSON
                try:
                    facts_dict = json.loads(result_text)
                    facts_json = json.dumps(facts_dict, ensure_ascii=False)
                except json.JSONDecodeError:
                    return LLMResponse(
                        success=False,
                        error_message="LLM вернула некорректный JSON"
                    )

                return LLMResponse(
                    success=True,
                    summary=result_text[:1000],
                    facts_json=facts_json
                )

            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < MAX_RETRIES:
                    time.sleep(2)
                    continue

        return LLMResponse(
            success=False,
            error_message=f"Ошибка API после {MAX_RETRIES + 1} попыток: {last_error}"
        )
