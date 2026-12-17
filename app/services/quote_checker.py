"""
Сервис проверки цитат.
Нормализует текст и проверяет, содержится ли цитата в исходном документе.
"""
import re

def normalize_text(text: str) -> str:
    """
    Нормализует текст для сравнения:
    1. Приводит к нижнему регистру.
    2. Заменяет все переносы строк, табуляции и множественные пробелы на один пробел.
    3. Убирает пробелы по краям.
    """
    if not text:
        return ""
    # \s+ находит любые пробельные символы (пробелы, \n, \t, \r)
    normalized = re.sub(r'\s+', ' ', text)
    return normalized.strip().lower()

def verify_quote(source_text: str, quote: str) -> bool:
    """
    Проверяет, содержится ли цитата в исходном тексте.
    Возвращает True, если цитата найдена после нормализации.
    """
    if not quote or not source_text:
        return False

    norm_source = normalize_text(source_text)
    norm_quote = normalize_text(quote)

    # Простой поиск подстроки
    return norm_quote in norm_source
