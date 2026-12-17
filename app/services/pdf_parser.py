"""
Парсер документов: TXT и текстовые PDF.
Проверяет лимиты ТЗ и наличие текстового слоя в PDF.
OCR не выполняется (по ТЗ за пределами MVP).
"""
import os
from dataclasses import dataclass
from pathlib import Path

import pdfplumber
from PyPDF2 import PdfReader

# ---------- Лимиты из ТЗ ----------
MAX_FILE_SIZE = 5 * 1024 * 1024      # 5 МБ
MAX_PDF_PAGES = 20
MAX_TEXT_LENGTH = 20000

# Порог: если из PDF извлечено меньше символов — считаем, что текстового слоя нет
MIN_TEXT_FOR_LAYER = 10


# ---------- Исключения ----------
class DocumentError(Exception):
    """Базовое исключение для ошибок загрузки документа."""
    pass


class FileTooLargeError(DocumentError):
    def __init__(self, size_bytes):
        super().__init__(
            f"Файл слишком большой: {size_bytes / (1024*1024):.2f} МБ. "
            f"Максимум {MAX_FILE_SIZE / (1024*1024):.0f} МБ."
        )


class TooManyPagesError(DocumentError):
    def __init__(self, pages):
        super().__init__(
            f"В PDF слишком много страниц: {pages}. "
            f"Максимум {MAX_PDF_PAGES}."
        )


class NoTextLayerError(DocumentError):
    def __init__(self):
        super().__init__(
            "В PDF отсутствует текстовый слой — похоже, это скан. "
            "OCR в этом MVP не поддерживается. Загрузите текстовый PDF или TXT."
        )


class TextTooLongError(DocumentError):
    def __init__(self, length):
        super().__init__(
            f"Извлечённый текст слишком длинный: {length} символов. "
            f"Максимум {MAX_TEXT_LENGTH}. Файл не обрезается автоматически — "
            f"разбейте документ на части."
        )


class EmptyFileError(DocumentError):
    def __init__(self):
        super().__init__("Файл пустой или не содержит текста.")


class UnsupportedFileTypeError(DocumentError):
    def __init__(self, ext):
        super().__init__(
            f"Неподдерживаемый тип файла: {ext}. "
            f"Допустимы только .txt и .pdf."
        )


# ---------- Результат парсинга ----------
@dataclass
class ParsedDocument:
    text: str
    pages: int          # для TXT всегда 1
    char_count: int


# ---------- Главная функция ----------
def parse_document(file_path: str, original_name: str) -> ParsedDocument:
    """
    Принимает путь к файлу на диске и исходное имя.
    Возвращает ParsedDocument или бросает DocumentError с понятным сообщением.
    """
    path = Path(file_path)

    if not path.exists():
        raise DocumentError(f"Файл не найден: {file_path}")

    # 1. Проверка размера
    size = path.stat().st_size
    if size == 0:
        raise EmptyFileError()
    if size > MAX_FILE_SIZE:
        raise FileTooLargeError(size)

    # 2. Проверка расширения (по имени файла, не по содержимому)
    ext = path.suffix.lower()
    if ext == '.txt':
        return _parse_txt(path)
    elif ext == '.pdf':
        return _parse_pdf(path)
    else:
        raise UnsupportedFileTypeError(ext)


# ---------- TXT ----------
def _parse_txt(path: Path) -> ParsedDocument:
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise DocumentError(
            "TXT-файл не является валидным UTF-8. "
            "Сохраните файл в кодировке UTF-8 и загрузите заново."
        )

    text = text.strip()
    if not text:
        raise EmptyFileError()

    if len(text) > MAX_TEXT_LENGTH:
        raise TextTooLongError(len(text))

    return ParsedDocument(text=text, pages=1, char_count=len(text))


# ---------- PDF ----------
def _parse_pdf(path: Path) -> ParsedDocument:
    # Сначала проверяем количество страниц через PyPDF2 (быстро)
    try:
        reader = PdfReader(str(path))
        page_count = len(reader.pages)
    except Exception as e:
        raise DocumentError(f"Не удалось прочитать PDF: {e}")

    if page_count > MAX_PDF_PAGES:
        raise TooManyPagesError(page_count)

    # Извлекаем текст через pdfplumber (лучше справляется с реальными PDF)
    extracted_parts = []
    try:
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                extracted_parts.append(page_text)
    except Exception as e:
        raise DocumentError(f"Ошибка извлечения текста из PDF: {e}")

    full_text = "\n\n".join(extracted_parts).strip()

    # 3. Проверка текстового слоя
    if len(full_text) < MIN_TEXT_FOR_LAYER:
        raise NoTextLayerError()

    if len(full_text) > MAX_TEXT_LENGTH:
        raise TextTooLongError(len(full_text))

    return ParsedDocument(text=full_text, pages=page_count, char_count=len(full_text))
