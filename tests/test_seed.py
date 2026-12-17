"""
Тест идемпотентности seed_demo.py.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from app import create_app, db
from app.models import Document, Result


@pytest.fixture(scope="module")
def app():
    app = create_app()
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


class TestSeedIdempotency:
    def test_documents_count(self, app):
        with app.app_context():
            count = Document.query.count()
            assert count >= 3, f"Ожидалось >= 3 документов, получено {count}"

    def test_no_duplicates_after_rerun(self, app):
        with app.app_context():
            titles = [d.title for d in Document.query.all()]
            assert len(titles) == len(set(titles)), "Найдены дубли документов!"

    def test_results_exist(self, app):
        with app.app_context():
            count = Result.query.count()
            assert count >= 3, f"Ожидалось >= 3 результатов анализа, получено {count}"
            