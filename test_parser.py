"""
Ручная проверка парсера на всех тестовых файлах.
Запуск: python3 test_parser.py
"""
from pathlib import Path
from app.services.pdf_parser import (
    parse_document, DocumentError, NoTextLayerError, TooManyPagesError
)

test_dir = Path("test_files")

files = [
    ("dogovor.txt", "обычный TXT"),
    ("dogovor_text.pdf", "текстовый PDF"),
    ("scan_no_text.pdf", "скан без текстового слоя"),
    ("too_many_pages.pdf", "PDF на 25 страниц"),
]

for fname, description in files:
    path = test_dir / fname
    print(f"\n{'='*60}")
    print(f"📄 {fname} — {description}")
    print('='*60)
    try:
        result = parse_document(str(path), fname)
        print(f"✅ УСПЕХ: {result.char_count} символов, {result.pages} стр.")
        print(f"   Начало текста: {result.text[:100]}...")
    except NoTextLayerError as e:
        print(f"⛔ ОТКЛОНЁН (нет текстового слоя): {e}")
    except TooManyPagesError as e:
        print(f"⛔ ОТКЛОНЁН (много страниц): {e}")
    except DocumentError as e:
        print(f"⛔ ОТКЛОНЁН: {e}")
