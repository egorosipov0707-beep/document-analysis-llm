"""
Адаптер OpenRouter — агрегатор LLM-провайдеров.
Документация: https://openrouter.ai/docs
API совместим с OpenAI-форматом.

Важно: GLM-5.3 — reasoning-модель. Она тратит токены на поле
'reasoning' (цепочка мыслей), а финальный JSON пишет в 'content'.
Поэтому max_tokens должен быть большим, а при пустом content
мы пробуем извлечь JSON из reasoning.
"""
import json
import os
import re
import time
import requests
from app.llm.base import BaseLLMAdapter, LLMResponse

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT = 180
MAX_RETRIES = 2

SYSTEM_PROMPT = (
    "Ты — ассистент для анализа юридических документов. "
    "Верни СТРОГО JSON по схеме ниже. Никакого текста вне JSON, "
    "никаких markdown-обёрток. "
    "Если поле не можешь определить — ставь null. "
    "Для каждого непустого факта укажи дословную цитату из текста (поле quote).\n\n"
    "Схема ответа:\n"
    "{\n"
    '  "doc_type": "тип договора или null",\n'
    '  "doc_date": "YYYY-MM-DD или null",\n'
    '  "parties": "стороны договора или null",\n'
    '  "amounts": "суммы с валютами или null",\n'
    '  "deadlines": "сроки или null",\n'
    '  "obligations": "обязательства сторон или null"\n'
    "}"
)


def _extract_json(text: str):
    """
    Пытается извлечь валидный JSON-объект из текста ответа LLM.
    Возвращает dict или None.
    """
    if not text:
        return None
    text = text.strip()

    # 1. Markdown-обёртка ```json ... ```
    m = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if m:
        text = m.group(1).strip()

    # 2. Первый { ... последний }
    first = text.find('{')
    last = text.rfind('}')
    if first == -1 or last == -1 or last <= first:
        return None
    candidate = text[first:last + 1]

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return None


class OpenRouterAdapter(BaseLLMAdapter):
    def __init__(self):
        self.api_key = os.environ.get('OPENROUTER_API_KEY', '')
        # Читаем LLM_MODEL — ту же переменную, что пишет страница настроек
        self.model = os.environ.get('LLM_MODEL', 'z-ai/glm-5.3:free')

    def analyze(self, text: str, prompt_template: str) -> LLMResponse:
        if not self.api_key:
            return LLMResponse(
                success=False,
                error_message="Не задан OPENROUTER_API_KEY в окружении"
            )

        user_prompt = (
            prompt_template
            + "\n\nТекст документа:\n"
            + text[:20000]
            + "\n\nОтветь ТОЛЬКО валидным JSON по схеме. "
              "Не рассуждай вслух в поле content — сразу выдай JSON."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.2,
            # Для reasoning-моделей нужен большой бюджет:
            # размышления + сам JSON
            "max_tokens": 8000
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self.api_key,
            "HTTP-Referer": "http://localhost:8080",
            "X-Title": "LLM Document Analyzer (coursework)"
        }

        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                resp = requests.post(
                    OPENROUTER_URL,
                    json=payload,
                    headers=headers,
                    timeout=TIMEOUT
                )

                if resp.status_code >= 400:
                    try:
                        detail = resp.json().get("error", {}).get("message", "")
                    except Exception:
                        detail = resp.text[:200]
                    last_error = f"HTTP {resp.status_code}: {detail}"
                    if resp.status_code == 429 and attempt < MAX_RETRIES:
                        time.sleep(3)
                        continue
                    break

                data = resp.json()
                choices = data.get("choices", [])
                if not choices:
                    return LLMResponse(
                        success=False,
                        error_message="OpenRouter не вернула choices"
                    )

                choice = choices[0]
                msg = choice.get("message", {})
                finish = choice.get("finish_reason", "?")
                content = (msg.get("content") or "").strip()
                reasoning = (msg.get("reasoning") or "").strip()

                # Приоритет 1: JSON в content
                facts_dict = _extract_json(content)

                # Приоритет 2: JSON в reasoning (reasoning-модели)
                if facts_dict is None and reasoning:
                    facts_dict = _extract_json(reasoning)

                if facts_dict is None:
                    if finish == "length":
                        return LLMResponse(
                            success=False,
                            error_message=(
                                "Модель ушла в размышления и не успела "
                                "выдать JSON (finish_reason=length). "
                                "Попробуйте ещё раз или смените модель."
                            )
                        )
                    return LLMResponse(
                        success=False,
                        error_message=(
                            f"Не удалось извлечь JSON из ответа "
                            f"(finish_reason={finish}, "
                            f"content={len(content)} симв., "
                            f"reasoning={len(reasoning)} симв.)"
                        )
                    )

                facts_json = json.dumps(facts_dict, ensure_ascii=False)

                # Резюме: если content есть — используем его, иначе строим из фактов
                summary = content[:1000] if content else self._make_summary(facts_dict)

                return LLMResponse(
                    success=True,
                    summary=summary,
                    facts_json=facts_json
                )

            except requests.exceptions.Timeout:
                last_error = "Тайм-аут соединения с OpenRouter"
                if attempt < MAX_RETRIES:
                    time.sleep(3)
                    continue
                break
            except requests.exceptions.ConnectionError as e:
                # "Response ended prematurely" — обрыв соединения, retry помогает
                last_error = f"Обрыв соединения: {str(e)[:100]}"
                if attempt < MAX_RETRIES:
                    time.sleep(3)
                    continue
                break
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < MAX_RETRIES:
                    time.sleep(2)
                    continue
                break

        safe_error = last_error or "Неизвестная ошибка"
        if 'sk-or-' in safe_error:
            safe_error = '...(ключ скрыт)'
        return LLMResponse(
            success=False,
            error_message="Ошибка API: " + safe_error
        )

    @staticmethod
    def _make_summary(facts_dict: dict) -> str:
        """Собирает короткое резюме из фактов, если модель не вернула text-ответ."""
        parts = []
        labels = {
            "doc_type": "тип",
            "parties": "стороны",
            "amounts": "сумма",
            "deadlines": "сроки",
            "doc_date": "дата",
            "obligations": "обязательства",
        }
        for key, label in labels.items():
            val = facts_dict.get(key)
            if isinstance(val, dict):
                val = val.get("value")
            if val:
                parts.append(f"{label}: {val}")
        return "Документ проанализирован. " + "; ".join(parts) if parts else "Документ проанализирован."
