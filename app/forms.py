from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, SubmitField, SelectField, HiddenField
from wtforms.validators import DataRequired, Optional

class UploadForm(FlaskForm):
    file = FileField('Выберите файл (TXT или PDF)', validators=[
        FileAllowed(['txt', 'pdf'], 'Допустимы только .txt и .pdf!')
    ])
    submit = SubmitField('Загрузить')

class EditFactForm(FlaskForm):
    fact_id = HiddenField('ID факта')
    field_name = StringField('Поле', render_kw={'readonly': True, 'class': 'form-control-plaintext'})
    value = TextAreaField('Значение', validators=[Optional()], render_kw={'class': 'form-control'})
    quote = TextAreaField('Цитата из текста', validators=[Optional()], render_kw={'class': 'form-control'})
    is_verified = SelectField('Статус проверки', choices=[
        ('True', '✅ Проверено'), 
        ('False', '⚠️ Не подтверждено / Ошибка')
    ], render_kw={'class': 'form-select'})
    submit = SubmitField('Сохранить изменения')
