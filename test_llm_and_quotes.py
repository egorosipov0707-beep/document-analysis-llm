"""
Тестирование Demo-адаптера и сервиса проверки цитат.
"""
import json
from app.llm.demo_adapter import DemoAdapter
from app.services.quote_checker import verify_quote

# 1. Тестируем адаптер
print("="*60)
print("🤖 Тест Demo-адаптера")
print("="*60)

adapter = DemoAdapter()
response = adapter.analyze("Обычный текст договора", "твой промпт")

print(f"Успех: {response.success}")
print(f"Резюме: {response.summary}")
print(f"Факты (JSON):")
print(response.facts_json)

# 2. Тестируем проверку цитат
print("\n" + "="*60)
print("🔍 Тест проверки цитат (Quote Checker)")
print("="*60)

# Исходный текст из нашего TXT-файла
source_text = """
1. Предмет договора
Исполнитель обязуется разработать веб-сайт, а Заказчик — принять и оплатить работы.

2. Стоимость
Общая стоимость работ составляет 1 500 000 рублей 00 копеек.
"""

# Цитата 1: Точная (как в тексте)
quote1 = "Исполнитель обязуется разработать веб-сайт"
# Цитата 2: С измененными переносами строк и лишними пробелами (как часто делает LLM)
quote2 = "Исполнитель   обязуется\nразработать веб-сайт"
# Цитата 3: Выдуманный факт (галлюцинация)
quote3 = "Штраф за просрочку составляет 5% в день"

print(f"Цитата 1 (точная): {verify_quote(source_text, quote1)}") # Должно быть True
print(f"Цитата 2 (с переносами): {verify_quote(source_text, quote2)}") # Должно быть True (магия нормализации!)
print(f"Цитата 3 (выдуманная): {verify_quote(source_text, quote3)}") # Должно быть False

# 3. Тест ошибки API
print("\n" + "="*60)
print("⛔ Тест ошибки API")
print("="*60)
error_response = adapter.analyze("ОШИБКА API в тексте", "промпт")
print(f"Успех: {error_response.success}")
print(f"Ошибка: {error_response.error_message}")
