"""
Генерация тестовых файлов для проверки парсера.
Запуск: python3 scripts/make_test_files.py
Файлы появятся в папке test_files/
"""
import os
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm

OUT_DIR = Path("test_files")
OUT_DIR.mkdir(exist_ok=True)


# ---------- 1. Обычный TXT ----------
def make_txt():
    text = """ДОГОВОР № 123/УЧЕБНЫЙ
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
"""
    path = OUT_DIR / "dogovor.txt"
    path.write_text(text, encoding="utf-8")
    print(f"✅ TXT создан: {path}")


# ---------- 2. Текстовый PDF (короткий договор) ----------
def make_text_pdf():
    path = OUT_DIR / "dogovor_text.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4

    lines = [
        "ДОГОВОР № 456/УЧЕБНЫЙ",
        "г. Москва, 10 мая 2024 г.",
        "",
        "ООО «Тестовая Компания» и ИП Сидоров С.С.",
        "заключили настоящий договор на оказание услуг.",
        "",
        "Стоимость услуг составляет 250 000 рублей 50 копеек.",
        "Срок оказания услуг — до 31.07.2024.",
        "",
        "Все данные в этом документе вымышлены и предназначены",
        "только для учебных целей.",
    ]

    y = height - 3 * cm
    for line in lines:
        c.drawString(2 * cm, y, line)
        y -= 0.7 * cm

    c.save()
    print(f"✅ Текстовый PDF создан: {path}")


# ---------- 3. "Сканированный" PDF (без текстового слоя) ----------
def make_scanned_pdf():
    """
    Имитация скана: рисуем только прямоугольники и линии,
    без текстовых объектов. pdfplumber вернёт пустой текст.
    """
    path = OUT_DIR / "scan_no_text.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4

    # Рисуем "страницу" как набор серых прямоугольников (имитация строк)
    c.setFillColorRGB(0.9, 0.9, 0.9)
    c.rect(1 * cm, 1 * cm, width - 2 * cm, height - 2 * cm, fill=1, stroke=0)

    c.setFillColorRGB(0.3, 0.3, 0.3)
    y = height - 2 * cm
    for i in range(25):
        # Псевдослучайная длина "строки"
        length = 10 + (i * 7) % 15
        c.rect(2 * cm, y, length * cm * 0.6, 0.3 * cm, fill=1, stroke=0)
        y -= 0.8 * cm

    c.save()
    print(f"✅ 'Сканированный' PDF создан: {path}")


# ---------- 4. PDF с 25 страницами (для проверки лимита страниц) ----------
def make_big_pages_pdf():
    path = OUT_DIR / "too_many_pages.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    for i in range(25):
        c.drawString(2 * cm, 25 * cm, f"Страница {i + 1} — учебный текст для проверки лимита страниц.")
        c.showPage()
    c.save()
    print(f"✅ PDF на 25 страниц создан: {path}")


if __name__ == "__main__":
    make_txt()
    make_text_pdf()
    make_scanned_pdf()
    make_big_pages_pdf()
    print("\n🎉 Все тестовые файлы созданы в папке test_files/")
