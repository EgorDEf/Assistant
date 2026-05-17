import logging
import os
from functools import wraps

from flask import Flask, render_template, redirect, url_for, request, jsonify, abort, flash
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)
from sqlalchemy import func

from data import db_session
from data.models import User, Message, Reminder
from forms.user import LoginForm, RegisterForm
from forms.reminder import ReminderForm
from utils import intent_parser, reminders_checker
from alice import handler as alice_handler

LOG_PATH = 'logs/app.log'
os.makedirs('logs', exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    filename=LOG_PATH,
    format='%(asctime)s %(levelname)s %(name)s %(message)s',
)
log = logging.getLogger('assistant')

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY', 'yandexlyceum_secret_key_assistant'
)


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    db_sess = db_session.create_session()
    return db_sess.get(User, int(user_id))


@app.route('/')
def index():
    return render_template('index.html', title='Ассистент')


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        db_sess = db_session.create_session()
        if db_sess.query(User).filter(User.email == form.email.data).first():
            return render_template(
                'register.html', title='Регистрация',
                form=form, message='Такой пользователь уже есть'
            )
        user = User(name=form.name.data, email=form.email.data)
        user.set_password(form.password.data)
        db_sess.add(user)
        db_sess.commit()
        return redirect(url_for('login'))
    return render_template('register.html', title='Регистрация', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        db_sess = db_session.create_session()
        user = db_sess.query(User).filter(User.email == form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            return redirect(url_for('index'))
        return render_template(
            'login.html', title='Вход',
            form=form, message='Неверная почта или пароль'
        )
    return render_template('login.html', title='Вход', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/api/ask', methods=['POST'])
@login_required
def api_ask():
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Пустой запрос'}), 400

    log.info('ask user=%s text=%r', current_user.email, text)
    reply = intent_parser.parse(text, user_name=current_user.name, user_id=current_user.id)
    answer_text = reply['text']
    image_url = reply.get('image_url')

    stored = answer_text if not image_url else f'{answer_text}\n[image] {image_url}'

    db_sess = db_session.create_session()
    db_sess.add(Message(user_id=current_user.id, text=text, is_user=True))
    db_sess.add(Message(user_id=current_user.id, text=stored, is_user=False))
    db_sess.commit()

    return jsonify({'answer': answer_text, 'image_url': image_url})


@app.route('/api/history')
@login_required
def api_history():
    db_sess = db_session.create_session()
    msgs = (db_sess.query(Message)
            .filter(Message.user_id == current_user.id)
            .order_by(Message.created_date)
            .all())
    return jsonify({'messages': [m.to_dict() for m in msgs]})


@app.route('/reminders', methods=['GET', 'POST'])
@login_required
def reminders():
    form = ReminderForm()
    db_sess = db_session.create_session()
    if form.validate_on_submit():
        rem = Reminder(
            user_id=current_user.id,
            text=form.text.data.strip(),
            remind_at=form.remind_at.data,
        )
        db_sess.add(rem)
        db_sess.commit()
        flash('Напоминание создано', 'success')
        return redirect(url_for('reminders'))

    active = (db_sess.query(Reminder)
              .filter(Reminder.user_id == current_user.id, Reminder.is_done.is_(False))
              .order_by(Reminder.remind_at)
              .all())
    done = (db_sess.query(Reminder)
            .filter(Reminder.user_id == current_user.id, Reminder.is_done.is_(True))
            .order_by(Reminder.remind_at.desc())
            .limit(10)
            .all())
    return render_template(
        'reminders.html', title='Напоминания',
        form=form, active=active, done=done,
    )


@app.route('/webhook', methods=['POST'])
def alice_webhook():
    body = request.get_json(silent=True) or {}
    return jsonify(alice_handler.handle(body))


@app.route('/reminders/<int:reminder_id>/delete', methods=['POST'])
@login_required
def reminder_delete(reminder_id):
    db_sess = db_session.create_session()
    rem = db_sess.get(Reminder, reminder_id)
    if not rem or rem.user_id != current_user.id:
        abort(404)
    db_sess.delete(rem)
    db_sess.commit()
    flash('Напоминание удалено', 'success')
    return redirect(url_for('reminders'))


@app.route('/admin')
@admin_required
def admin_dashboard():
    db_sess = db_session.create_session()
    stats = {
        'users': db_sess.query(func.count(User.id)).scalar(),
        'messages': db_sess.query(func.count(Message.id)).scalar(),
        'reminders_active': db_sess.query(func.count(Reminder.id))
                                   .filter(Reminder.is_done.is_(False)).scalar(),
        'reminders_done': db_sess.query(func.count(Reminder.id))
                                 .filter(Reminder.is_done.is_(True)).scalar(),
    }
    return render_template('admin/dashboard.html', title='Админка', stats=stats)


@app.route('/admin/users')
@admin_required
def admin_users():
    db_sess = db_session.create_session()
    rows = (db_sess.query(
                User,
                func.count(Message.id).label('msg_count'),
            )
            .outerjoin(Message, Message.user_id == User.id)
            .group_by(User.id)
            .order_by(User.created_date.desc())
            .all())
    return render_template('admin/users.html', title='Пользователи', rows=rows)


@app.route('/admin/users/<int:user_id>/toggle_admin', methods=['POST'])
@admin_required
def admin_toggle_admin(user_id):
    if user_id == current_user.id:
        flash('Себя нельзя разжаловать', 'warning')
        return redirect(url_for('admin_users'))
    db_sess = db_session.create_session()
    u = db_sess.get(User, user_id)
    if not u:
        abort(404)
    u.is_admin = not u.is_admin
    db_sess.commit()
    log.info('admin %s toggled is_admin for user=%s -> %s',
             current_user.email, u.email, u.is_admin)
    flash(f'Пользователь {u.email}: is_admin={u.is_admin}', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/dialogs')
@admin_required
def admin_dialogs():
    db_sess = db_session.create_session()
    msgs = (db_sess.query(Message, User)
            .join(User, User.id == Message.user_id)
            .order_by(Message.created_date.desc())
            .limit(200)
            .all())
    return render_template('admin/dialogs.html', title='Диалоги', msgs=msgs)


@app.route('/admin/logs')
@admin_required
def admin_logs():
    try:
        with open(LOG_PATH, encoding='utf-8') as f:
            lines = f.readlines()[-300:]
    except FileNotFoundError:
        lines = []
    return render_template('admin/logs.html', title='Логи', lines=lines)


def main():
    db_session.global_init('db/assistant.sqlite')
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '1') == '1'
    # В debug-режиме Flask запускает дочерний процесс через reloader;
    # фоновый поток поднимаем только в нём, чтобы не было двух копий.
    if not debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        reminders_checker.start()
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    main()
