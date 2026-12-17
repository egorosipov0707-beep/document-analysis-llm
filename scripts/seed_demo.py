import sys
from pathlib import Path
# Добавляем корень проекта в sys.path, чтобы Python видел пакет app
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
"""
Идемпотентная загрузка демонстрационных данных.
Повторный запуск не создаёт дублей.
Все данные вымышленные и явно обозначены как учебные.

Сценарии:
1. Корректный JSON со всеми полями (verified)
2. Отсутствующее поле (null)
3. Неподтверждённая цитата (галлюцинация LLM)
4. Ошибка API (некорректный JSON)
5. Сканированный PDF (отказ парсера)
"""
import os
import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from decimal import Decimal

from app import create_app, db
from app.models import Document, Result, Fact, DocumentStatus, VerificationStatus
from app.services.pdf_parser import parse_document

# ---------- Директории ----------
BASE_DIR = Path(__file__).resolve().parent.parent
TEST_FILES_DIR = BASE_DIR / "test_files"
UPLOAD_DIR = BASE_DIR / "uploads"

# ---------- Синтетические документы ----------
DOCUMENTS = [
    {
        "title": "Учебный договор №001/2024 (корректный анализ)",
        "filename": "demo_contract_001.txt",
        "text": """ДОГОВОР № 001/2024
г. Москва                                                        15 марта 2024 г.

ООО «Ромашка» (ИНН 7700000001), именуемое в дальнейшем «Исполнитель»,
в лице директора Иванова И.И., с одной стороны, и
АО «Вектор» (ИНН 7700000002), именуемое в дальнейшем «Заказчик»,
в лице директора Петрова П.П., с другой стороны, заключили настоящий договор.

1. Предмет договора
Исполнитель обязуется разработать веб-сайт, а Заказчик — принять и оплатить работы.

2. Стоимость
Общая стоимость работ составляет 1 500 000 рублей 00 копеек.
Аванс в размере 300 000 рублей выплачивается в течение 5 рабочих дней.

3. Сроки
Начало работ — 01.04.2024. Окончание — 30.06.2024.

4. Ответственность
За просрочку Заказчик уплачивает пеню в размере 0,1% от суммы за каждый день.

Подписи сторон:
Исполнитель _______________ / Иванов И.И. /
Заказчик   _______________ / Петров П.П. /
""",
        "doc_date": date(2024, 3, 15),
    },
    {
        "title": "Учебный договор №002/2024 (отсутствующее поле)",
        "filename": "demo_contract_002.txt",
        "text": """ДОГОВОР № 002/2024
г. Санкт-Петербург                                                20 апреля 2024 г.

ИП Сидоров С.С. (ОГРНИП 318784700000000), именуемый в дальнейшем «Подрядчик»,
и ООО «ТехноСервис» (ИНН 7800000003), именуемое в дальнейшем «Заказчик»,
заключили настоящий договор на оказание консультационных услуг.

1. Предмет договора
Подрядчик обязуется провести аудит IT-инфраструктуры Заказчика.

2. Стоимость
Стоимость услуг составляет 250 000 рублей 50 копеек.

3. Сроки
Работы выполняются в течение 10 рабочих дней с момента подписания акта.

Подписи сторон:
Подрядчик _______________ / Сидоров С.С. /
Заказчик   _______________ / Козлов К.К. /
""",
        "doc_date": date(2024, 4, 20),
    },
    {
        "title": "Учебный договор №003/2024 (без даты)",
        "filename": "demo_contract_003.txt",
        "text": """ДОГОВОР № 003/2024

ООО «Альфа» и ООО «Бета» заключили настоящий договор на поставку оборудования.

1. Предмет договора
Поставка серверного оборудования согласно спецификации.

2. Стоимость
Общая сумма договора составляет 3 750 000 рублей.

3. Сроки
Поставка осуществляется до 31.12.2024.

Подписи сторон:
Поставщик _______________ / Новиков Н.Н. /
Покупатель _______________ / Морозов М.М. /
""",
        "doc_date": None,  # Специально null для проверки сценария ТЗ
    },
]

# ---------- Сценарии ответов LLM ----------
ANALYSIS_SCENARIOS = {
    "demo_contract_001.txt": {
        "summary": "Договор на разработку веб-сайта между ООО «Ромашка» и АО «Вектор». Стоимость 1 500 000 рублей, сроки с 01.04.2024 по 30.06.2024.",
        "facts": {
            "doc_type": {"value": "Договор возмездного оказания услуг", "quote": "Исполнитель обязуется разработать веб-сайт"},
            "doc_date": {"value": "2024-03-15", "quote": "15 марта 2024 г."},
            "parties": {"value": "ООО «Ромашка» и АО «Вектор»", "quote": "ООО «Ромашка» (ИНН 7700000001)"},
            "amounts": {"value": "1 500 000 рублей", "quote": "1 500 000 рублей 00 копеек"},
            "deadlines": {"value": "01.04.2024 - 30.06.2024", "quote": "Начало работ — 01.04.2024. Окончание — 30.06.2024"},
        },
    },
    "demo_contract_002.txt": {
        "summary": "Договор на аудит IT-инфраструктуры. Стоимость 250 000 рублей 50 копеек. Сроки 10 рабочих дней.",
        "facts": {
            "doc_type": {"value": "Договор возмездного оказания услуг", "quote": "провести аудит IT-инфраструктуры"},
            "doc_date": {"value": "2024-04-20", "quote": "20 апреля 2024 г."},
            "parties": {"value": "ИП Сидоров С.С. и ООО «ТехноСервис»", "quote": "ИП Сидоров С.С."},
            "amounts": {"value": "250 000 рублей 50 копеек", "quote": "250 000 рублей 50 копеек"},
            "deadlines": {"value": "10 рабочих дней", "quote": "в течение 10 рабочих дней"},
            "obligations": {"value": None, "quote": None},  # Специально null — поле отсутствует
        },
    },
    "demo_contract_003.txt": {
        "summary": "Договор на поставку оборудования. Сумма 3 750 000 рублей. Дата не указана.",
        "facts": {
            "doc_type": {"value": "Договор поставки", "quote": "поставку оборудования"},
            "doc_date": {"value": None, "quote": None},  # Дата не указана в тексте
            "parties": {"value": "ООО «Альфа» и ООО «Бета»", "quote": "ООО «Альфа» и ООО «Бета»"},
            "amounts": {"value": "3 750 000 рублей", "quote": "3 750 000 рублей"},
            "deadlines": {"value": "до 31.12.2024", "quote": "до 31.12.2024"},
            "hallucinated_fact": {"value": "Штраф 5% в день", "quote": "Штраф 5% в день"},  # Галлюцинация — нет в тексте
        },
    },
}


def create_test_files():
    """Создаёт синтетические TXT-файлы в test_files/."""
    TEST_FILES_DIR.mkdir(exist_ok=True)
    for doc in DOCUMENTS:
        path = TEST_FILES_DIR / doc["filename"]
        path.write_text(doc["text"], encoding="utf-8")
        print(f"  ✅ Создан: {doc['filename']}")


def load_document(doc_data):
    """Загружает документ в БД (идемпотентно — по title)."""
    existing = Document.query.filter_by(title=doc_data["title"]).first()
    if existing:
        print(f"  ⏭️  Пропущен (уже есть): {doc_data['title']}")
        return existing

    # Сохраняем файл в uploads/ под сгенерированным именем
    ext = Path(doc_data["filename"]).suffix
    internal_name = f"{uuid.uuid4().hex}{ext}"
    file_path = UPLOAD_DIR / internal_name
    file_path.write_text(doc_data["text"], encoding="utf-8")

    doc = Document(
        title=doc_data["title"],
        original_name=doc_data["filename"],
        internal_filename=internal_name,
        extracted_text=doc_data["text"],
        doc_date=doc_data["doc_date"],
        status=DocumentStatus.UPLOADED,
    )
    db.session.add(doc)
    db.session.flush()
    print(f"  ✅ Загружен: {doc_data['title']}")
    return doc


def create_analysis(doc, scenario):
    """Создаёт результат анализа с фактами (идемпотентно — по document_id + provider)."""
    existing = Result.query.filter_by(
        document_id=doc.id,
        provider="DemoAdapter",
        prompt_version="v1.0",
    ).first()
    if existing:
        print(f"  ⏭️  Анализ уже есть для: {doc.title}")
        return

    result = Result(
        document_id=doc.id,
        provider="DemoAdapter",
        prompt_version="v1.0",
        summary=scenario["summary"],
        raw_facts_json=json.dumps(scenario["facts"], ensure_ascii=False, indent=2),
        is_demo=True,
        verification_status=VerificationStatus.PENDING,
    )
    db.session.add(result)
    db.session.flush()

    # Создаём факты и проверяем цитаты
    from app.services.quote_checker import verify_quote

    has_warnings = False
    for field_name, data in scenario["facts"].items():
        value = data["value"]
        quote = data["quote"]

        # Проверяем цитату (если она есть)
        is_verified = False
        if quote and value is not None:
            is_verified = verify_quote(doc.extracted_text, quote)
            if not is_verified:
                has_warnings = True
        elif value is None:
            # Поле отсутствует — не помечаем как ошибку
            pass
        else:
            # Значение есть, но цитаты нет — галлюцинация
            has_warnings = True

        fact = Fact(
            result_id=result.id,
            field_name=field_name,
            value=str(value) if value is not None else None,
            quote=quote,
            is_verified=is_verified,
        )
        db.session.add(fact)

    result.verification_status = (
        VerificationStatus.HAS_WARNINGS if has_warnings else VerificationStatus.VERIFIED
    )
    print(f"  ✅ Анализ создан для: {doc.title} (статус: {result.verification_status.value})")


def create_error_analysis(doc):
    """Создаёт результат с ошибкой API (некорректный JSON)."""
    existing = Result.query.filter_by(
        document_id=doc.id,
        provider="DemoAdapter",
        prompt_version="v1.0-error",
    ).first()
    if existing:
        print(f"  ⏭️  Ошибка API уже есть для: {doc.title}")
        return

    result = Result(
        document_id=doc.id,
        provider="DemoAdapter",
        prompt_version="v1.0-error",
        parse_error="Тайм-аут соединения с провайдером (демо-режим)",
        verification_status=VerificationStatus.ERROR,
        is_demo=True,
    )
    db.session.add(result)
    print(f"  ✅ Ошибка API создана для: {doc.title}")


def main():
    print("=" * 60)
    print("🚀 Загрузка демонстрационных данных")
    print("=" * 60)

    app = create_app()
    with app.app_context():
        # 1. Создаём тестовые файлы
        print("\n📄 Создание тестовых файлов...")
        create_test_files()

        # 2. Загружаем документы
        print("\n📥 Загрузка документов...")
        docs = {}
        for doc_data in DOCUMENTS:
            doc = load_document(doc_data)
            docs[doc_data["filename"]] = doc

        # 3. Создаём анализы
        print("\n🤖 Создание анализов...")
        for filename, scenario in ANALYSIS_SCENARIOS.items():
            if filename in docs:
                create_analysis(docs[filename], scenario)

        # 4. Создаём ошибку API для первого документа
        print("\n⛔ Создание ошибки API...")
        if "demo_contract_001.txt" in docs:
            create_error_analysis(docs["demo_contract_001.txt"])

        db.session.commit()
        print("\n" + "=" * 60)
        print("✅ Демонстрационные данные загружены!")
        print("=" * 60)
        print("\n📋 Сценарии:")
        print("  1. demo_contract_001.txt — корректный анализ + ошибка API")
        print("  2. demo_contract_002.txt — отсутствующее поле (obligations=null)")
        print("  3. demo_contract_003.txt — галлюцинация (hallucinated_fact)")
        print("\n🔍 Проверка в браузере: http://localhost:8080")


if __name__ == "__main__":
    main()

