import os
from dotenv import load_dotenv
from flask import Flask
from flask_wtf.csrf import CSRFProtect
from app.config import Config
from app.database import db
from app.models import Document, Result, Fact

# Загружаем .env в переменные окружения
load_dotenv()

csrf = CSRFProtect()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    with app.app_context():
        db.create_all()

    from app.routes import register_routes
    register_routes(app)

    return app
