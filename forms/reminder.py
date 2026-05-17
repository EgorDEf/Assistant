from flask_wtf import FlaskForm
from wtforms import StringField, DateTimeLocalField, SubmitField
from wtforms.validators import DataRequired, Length


class ReminderForm(FlaskForm):
    text = StringField(
        'Текст напоминания',
        validators=[DataRequired(), Length(min=1, max=500)]
    )
    remind_at = DateTimeLocalField(
        'Когда напомнить',
        format='%Y-%m-%dT%H:%M',
        validators=[DataRequired()]
    )
    submit = SubmitField('Создать напоминание')
