"""
Тесты парсера документов и проверки цитат.
Запуск: pytest tests/ -v
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from app.services.pdf_parser import (
    parse_document, NoTextLayerError, TooManyPagesError,
    EmptyFileError, UnsupportedFileTypeError
)
from app.services.quote_checker import normalize_text, verify_quote


@pytest.fixture
def test_files_dir():
    return Path(__file__).resolve().parent.parent / "test_files"


class TestPdfParser:
    def test_parse_txt(self, test_files_dir):
        txt = test_files_dir / "dogovor.txt"
        if not txt.exists():
            pytest.skip("test_files/dogovor.txt не найден")
        result = parse_document(str(txt), "dogovor.txt")
        assert result.char_count > 0
        assert result.pages == 1

    def test_scanned_pdf_rejected(self, test_files_dir):
        scanned = test_files_dir / "scan_no_text.pdf"
        if not scanned.exists():
            pytest.skip("test_files/scan_no_text.pdf не найден")
        with pytest.raises(NoTextLayerError):
            parse_document(str(scanned), "scan_no_text.pdf")

    def test_too_many_pages_rejected(self, test_files_dir):
        big = test_files_dir / "too_many_pages.pdf"
        if not big.exists():
            pytest.skip("test_files/too_many_pages.pdf не найден")
        with pytest.raises(TooManyPagesError):
            parse_document(str(big), "too_many_pages.pdf")

    def test_unsupported_extension(self, tmp_path):
        bad_file = tmp_path / "test.docx"
        bad_file.write_bytes(b"fake")
        with pytest.raises(UnsupportedFileTypeError):
            parse_document(str(bad_file), "test.docx")

    def test_empty_file(self, tmp_path):
        empty = tmp_path / "empty.txt"
        empty.write_text("")
        with pytest.raises(EmptyFileError):
            parse_document(str(empty), "empty.txt")


class TestQuoteChecker:
    def test_exact_match(self):
        text = "Исполнитель обязуется разработать сайт"
        assert verify_quote(text, "Исполнитель обязуется разработать сайт") is True

    def test_normalized_whitespace(self):
        text = "Исполнитель обязуется\nразработать   сайт"
        quote = "Исполнитель  обязуется \n\n разработать сайт"
        assert verify_quote(text, quote) is True

    def test_case_insensitive(self):
        text = "Стоимость работ 100 рублей"
        quote = "стоимость РАБОТ 100 РУБЛЕЙ"
        assert verify_quote(text, quote) is True

    def test_hallucination_rejected(self):
        text = "Договор на разработку сайта"
        quote = "Штраф 5% в день"
        assert verify_quote(text, quote) is False

    def test_empty_inputs(self):
        assert verify_quote("", "цитата") is False
        assert verify_quote("текст", "") is False

    def test_normalize_function(self):
        assert normalize_text("  hello\n\nworld  ") == "hello world"
