import os
import json
import uuid
from pathlib import Path
from flask import (
    render_template, redirect, url_for, flash, request,
    current_app, jsonify, make_response
)
from app import db
from app.models import Document, Result, Fact, DocumentStatus, VerificationStatus
from app.forms import UploadForm, EditFactForm
from app.services.pdf_parser import parse_document, DocumentError
from app.llm.demo_adapter import DemoAdapter
from app.llm.gemini_adapter import GeminiAdapter
from app.llm.openrouter_adapter import OpenRouterAdapter
from app.services.quote_checker import verify_quote


def get_llm_adapter():
    """Фабрика адаптеров: возвращает нужный провайдер по настройкам."""
    provider = os.environ.get('LLM_PROVIDER', 'demo')
    if provider == 'gemini':
        return GeminiAdapter()
    elif provider == 'openrouter':
        return OpenRouterAdapter()
    elif provider == 'yandex':
        try:
            from app.llm.yandex_adapter import YandexAdapter
            return YandexAdapter()
        except ImportError:
            pass
    return DemoAdapter()


def index():
    form = UploadForm()
    documents = Document.query.order_by(Document.created_at.desc()).all()

    if form.validate_on_submit():
        file = form.file.data
        if file:
            ext = os.path.splitext(file.filename)[1].lower()
            internal_name = f"{uuid.uuid4().hex}{ext}"
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], internal_name)
            file.save(file_path)

            try:
                parsed = parse_document(file_path, file.filename)
                doc = Document(
                    title=file.filename.rsplit('.', 1)[0],
                    original_name=file.filename,
                    internal_filename=internal_name,
                    extracted_text=parsed.text,
                    status=DocumentStatus.UPLOADED
                )
                db.session.add(doc)
                db.session.commit()
                flash('Документ успешно загружен и текст извлечён!', 'success')
            except DocumentError as e:
                db.session.rollback()
                if os.path.exists(file_path):
                    os.remove(file_path)
                flash(f'Ошибка загрузки: {e}', 'danger')
            except Exception as e:
                db.session.rollback()
                flash(f'Неизвестная ошибка: {e}', 'danger')

            return redirect(url_for('index'))

    return render_template('documents.html', form=form, documents=documents)


def view_document(doc_id):
    doc = Document.query.get_or_404(doc_id)
    results = Result.query.filter_by(document_id=doc.id).order_by(Result.created_at.desc()).all()
    latest_result = results[0] if results else None

    if request.method == 'POST' and 'run_analysis' in request.form:
        provider = os.environ.get('LLM_PROVIDER', 'demo')
        provider_name = {
            'demo': 'Demo-режим (учебные данные)',
            'gemini': 'Google Gemini',
            'openrouter': 'OpenRouter',
            'yandex': 'YandexGPT',
        }.get(provider, provider)

        flash(f'Внимание: текст будет передан провайдеру {provider_name}.', 'warning')

        is_demo = (provider == 'demo')

        new_result = Result(
            document_id=doc.id,
            provider=provider_name,
            prompt_version="v1.0",
            is_demo=is_demo,
            verification_status=VerificationStatus.PENDING
        )
        db.session.add(new_result)
        db.session.flush()

        adapter = get_llm_adapter()
        response = adapter.analyze(doc.extracted_text, "Проанализируй документ и верни JSON по схеме.")

        if response.success:
            new_result.summary = response.summary[:1000] if response.summary else None
            new_result.raw_facts_json = response.facts_json
            try:
                facts_dict = json.loads(response.facts_json)
                has_warnings = False
                for field_name, value in facts_dict.items():
                    quote = None
                    if isinstance(value, dict):
                        quote = value.get('quote')
                        value = value.get('value')

                    is_verified = verify_quote(doc.extracted_text, quote) if quote else False
                    if not is_verified and value is not None:
                        has_warnings = True

                    fact = Fact(
                        result_id=new_result.id,
                        field_name=field_name,
                        value=str(value) if value is not None else None,
                        quote=quote,
                        is_verified=is_verified
                    )
                    db.session.add(fact)
                new_result.verification_status = (
                    VerificationStatus.HAS_WARNINGS if has_warnings
                    else VerificationStatus.VERIFIED
                )
            except json.JSONDecodeError:
                new_result.parse_error = "LLM вернула некорректный JSON"
                new_result.verification_status = VerificationStatus.ERROR
        else:
            new_result.parse_error = response.error_message
            new_result.verification_status = VerificationStatus.ERROR

        db.session.commit()
        flash('Анализ завершён!', 'success')
        return redirect(url_for('view_document', doc_id=doc.id))

    if request.method == 'POST' and 'edit_fact' in request.form:
        fact_id = request.form.get('fact_id')
        fact = Fact.query.get(fact_id)
        if fact:
            fact.value = request.form.get('value')
            fact.quote = request.form.get('quote')
            fact.is_verified = request.form.get('is_verified') == 'True'
            fact.is_edited = True
            db.session.commit()
            flash('Факт обновлён вручную.', 'success')
            return redirect(url_for('view_document', doc_id=doc.id))

    return render_template('view.html', doc=doc, results=results, latest_result=latest_result)


def export_json(result_id):
    result = Result.query.get_or_404(result_id)
    data = {
        "document": result.document.title,
        "analyzed_at": result.created_at.isoformat(),
        "provider": result.provider,
        "is_demo": result.is_demo,
        "verification_status": result.verification_status.value,
        "summary": result.summary,
        "doc_type": result.doc_type,
        "facts": [
            {
                "field": f.field_name,
                "value": f.value,
                "quote": f.quote,
                "verified": f.is_verified,
                "edited_manually": f.is_edited,
            }
            for f in result.facts
        ],
        "parse_error": result.parse_error,
    }
    resp = make_response(jsonify(data))
    resp.headers['Content-Disposition'] = 'attachment; filename=result.json'
    return resp


def export_markdown(result_id):
    result = Result.query.get_or_404(result_id)
    lines = [
        f"# Анализ документа: {result.document.title}",
        "",
        f"- **Дата анализа:** {result.created_at.strftime('%d.%m.%Y %H:%M')}",
        f"- **Провайдер:** {result.provider}",
        f"- **Режим:** {'DEMO (учебные данные)' if result.is_demo else 'реальный LLM'}",
        f"- **Статус проверки:** {result.verification_status.value}",
        "",
        "## Резюме",
        "",
        result.summary or "_нет_",
        "",
        "## Извлечённые факты",
        "",
        "| Поле | Значение | Цитата | Проверено | Исправлено вручную |",
        "|---|---|---|---|---|",
    ]
    for f in result.facts:
        value = (f.value or "null").replace("|", "\\|")
        quote = (f.quote or "—").replace("|", "\\|")
        verified = "✅" if f.is_verified else "⚠️ нет"
        edited = "✏️ да" if f.is_edited else "—"
        lines.append(f"| {f.field_name} | {value} | {quote} | {verified} | {edited} |")

    if result.parse_error:
        lines += ["", "## Ошибка", "", f"```\n{result.parse_error}\n```"]

    md_text = "\n".join(lines)
    resp = make_response(md_text)
    resp.headers['Content-Type'] = 'text/markdown; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=result.md'
    return resp


def settings():
    current_provider = os.environ.get('LLM_PROVIDER', 'demo')
    current_model = os.environ.get('LLM_MODEL', 'google/gemini-2.0-flash-exp:free')
    has_api_key = bool(
        os.environ.get('OPENROUTER_API_KEY') or
        os.environ.get('GEMINI_API_KEY') or
        os.environ.get('LLM_API_KEY')
    )

    if request.method == 'POST':
        provider = request.form.get('provider', 'demo')
        model = request.form.get('model', 'google/gemini-2.0-flash-exp:free')
        api_key = request.form.get('api_key', '')

        env_path = Path('.env')
        existing = {}
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if '=' in line and not line.startswith('#'):
                    k, v = line.split('=', 1)
                    existing[k.strip()] = v.strip()

        existing['LLM_PROVIDER'] = provider
        existing['LLM_MODEL'] = model

        # Сохраняем ключ в правильную переменную в зависимости от провайдера
        if api_key:
            if provider == 'openrouter':
                existing['OPENROUTER_API_KEY'] = api_key
            elif provider == 'gemini':
                existing['GEMINI_API_KEY'] = api_key
            else:
                existing['LLM_API_KEY'] = api_key

        env_content = '\n'.join(f'{k}={v}' for k, v in existing.items()) + '\n'
        env_path.write_text(env_content)
        flash('Настройки сохранены. Перезапустите сервер для применения.', 'success')
        return redirect(url_for('settings'))

    return render_template('settings.html',
                          current_provider=current_provider,
                          current_model=current_model,
                          has_api_key=has_api_key)


def register_routes(app):
    app.add_url_rule('/', view_func=index, methods=['GET', 'POST'])
    app.add_url_rule('/document/<int:doc_id>', view_func=view_document, methods=['GET', 'POST'])
    app.add_url_rule('/export/json/<int:result_id>', view_func=export_json, methods=['GET'])
    app.add_url_rule('/export/md/<int:result_id>', view_func=export_markdown, methods=['GET'])
    app.add_url_rule('/settings', view_func=settings, methods=['GET', 'POST'])
