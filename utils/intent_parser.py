import datetime
import re

import pymorphy3

from data import db_session
from data.models import Reminder
from . import maps_api, weather_api


_morph = pymorphy3.MorphAnalyzer()


def _to_nominative(phrase):
    words = []
    for w in phrase.split():
        parsed = _morph.parse(w)
        if parsed:
            words.append(parsed[0].normal_form)
        else:
            words.append(w)
    return ' '.join(words)


def _has_word(text, words):
    for w in words:
        if re.search(r'(?<!\w)' + re.escape(w) + r'(?!\w)', text):
            return True
    return False


GREETINGS = ('привет', 'здравствуй', 'здравствуйте', 'хай', 'добрый день',
             'доброе утро', 'добрый вечер')
FAREWELLS = ('пока', 'до свидания', 'прощай', 'увидимся', 'бай')
TIME_WORDS = ('время', 'который час', 'сколько времени')
DATE_WORDS = ('дата', 'какое сегодня число', 'какой сегодня день', 'какое число')
HELP_WORDS = ('что ты умеешь', 'помощь', 'help', 'команды', 'возможности')

WEEKDAYS_RU = ['понедельник', 'вторник', 'среда', 'четверг',
               'пятница', 'суббота', 'воскресенье']
MONTHS_RU = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
             'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']


def _reply(text, image_url=None):
    return {'text': text, 'image_url': image_url}


_UNIT_TO_SECONDS = {
    'секунд': 1, 'секунды': 1, 'секунду': 1, 'сек': 1, 'с': 1,
    'минут': 60, 'минуты': 60, 'минуту': 60, 'мин': 60, 'м': 60,
    'час': 3600, 'часа': 3600, 'часов': 3600, 'ч': 3600,
    'день': 86400, 'дня': 86400, 'дней': 86400, 'д': 86400,
}


def _parse_reminder_when(text, now):
    # «через 10 минут», «через 2 часа»
    m = re.search(r'через\s+(\d+)\s+([а-я]+)', text)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        sec = _UNIT_TO_SECONDS.get(unit)
        if sec:
            return now + datetime.timedelta(seconds=n * sec)

    # «завтра в 9:00» / «завтра в 9»
    m = re.search(r'завтра(?:\s+в)?\s+(\d{1,2})(?::(\d{2}))?', text)
    if m:
        h = int(m.group(1))
        mm = int(m.group(2) or 0)
        if 0 <= h < 24 and 0 <= mm < 60:
            target = (now + datetime.timedelta(days=1)).replace(
                hour=h, minute=mm, second=0, microsecond=0
            )
            return target

    # «в 18:30» / «в 18.30»
    m = re.search(r'в\s+(\d{1,2})[:.](\d{2})', text)
    if m:
        h, mm = int(m.group(1)), int(m.group(2))
        if 0 <= h < 24 and 0 <= mm < 60:
            target = now.replace(hour=h, minute=mm, second=0, microsecond=0)
            if target <= now:
                target += datetime.timedelta(days=1)
            return target

    return None


def _parse_reminder_text(text):
    s = text
    s = re.sub(r'^напомни(?:\s+мне)?\s*', '', s)
    s = re.sub(r'\s+через\s+\d+\s+[а-я]+.*$', '', s)
    s = re.sub(r'\s+завтра(?:\s+в)?\s+\d{1,2}(?::\d{2})?.*$', '', s)
    s = re.sub(r'\s+в\s+\d{1,2}[:.]\d{2}.*$', '', s)
    return s.strip(' ,.!?')


def _handle_create_reminder(text, user_id):
    now = datetime.datetime.now()
    when = _parse_reminder_when(text, now)
    if when is None:
        return _reply(
            'Не понял, когда напомнить. Скажи так: '
            '«напомни мне позвонить маме в 18:30» или «...через 10 минут».'
        )
    body = _parse_reminder_text(text)
    if not body:
        return _reply('Не понял, о чём напомнить. Напиши: «напомни мне <текст> в HH:MM».')

    db_sess = db_session.create_session()
    try:
        rem = Reminder(user_id=user_id, text=body, remind_at=when)
        db_sess.add(rem)
        db_sess.commit()
    finally:
        db_sess.close()
    return _reply(f'Ок, напомню {when.strftime("%d.%m.%Y в %H:%M")}: {body}.')


def _handle_list_reminders(user_id):
    db_sess = db_session.create_session()
    try:
        items = (db_sess.query(Reminder)
                 .filter(Reminder.user_id == user_id, Reminder.is_done.is_(False))
                 .order_by(Reminder.remind_at)
                 .all())
    finally:
        db_sess.close()
    if not items:
        return _reply('Активных напоминаний нет.')
    lines = ['Твои напоминания:']
    for i, r in enumerate(items, start=1):
        lines.append(f'{i}. {r.remind_at.strftime("%d.%m %H:%M")} — {r.text}')
    return _reply('\n'.join(lines))


def _handle_delete_reminder(text, user_id):
    m = re.search(r'(\d+)', text)
    if not m:
        return _reply('Скажи номер напоминания, например: «удали напоминание 2».')
    n = int(m.group(1))
    db_sess = db_session.create_session()
    try:
        items = (db_sess.query(Reminder)
                 .filter(Reminder.user_id == user_id, Reminder.is_done.is_(False))
                 .order_by(Reminder.remind_at)
                 .all())
        if n < 1 or n > len(items):
            return _reply(f'Нет напоминания с номером {n}. Проверь список командой «мои напоминания».')
        rem = items[n - 1]
        rem_text = rem.text
        db_sess.delete(rem)
        db_sess.commit()
    finally:
        db_sess.close()
    return _reply(f'Удалил напоминание: {rem_text}.')


def _parse_distance_cities(text):
    m = re.search(r'(?:от|из)\s+(.+?)\s+(?:до|в)\s+(.+)', text)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.search(r'между\s+(.+?)\s+и\s+(.+)', text)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None


def _parse_one_city(text, triggers):
    for t in triggers:
        idx = text.find(t)
        if idx != -1:
            tail = text[idx + len(t):].strip(' ?!.,-')
            tail = re.sub(r'^(в|во|города|городе|город)\s+', '', tail)
            if tail:
                return tail
    return None


def parse(text, user_name= 'друг', user_id= None):
    text = (text or '').strip().lower()

    if not text:
        return _reply('Я ничего не услышал. Напиши команду.')

    # Напоминания (требуют залогиненного пользователя).
    reminder_intent = (
        text.startswith('напомни')
        or 'мои напоминания' in text
        or text in ('напоминания', 'список напоминаний')
        or text.startswith('удали напоминание')
        or text.startswith('удалить напоминание')
    )
    if reminder_intent:
        if user_id is None:
            return _reply('Напоминания работают только в веб-версии после входа.')
        if text.startswith('напомни'):
            return _handle_create_reminder(text, user_id)
        if text.startswith('удали напоминание') or text.startswith('удалить напоминание'):
            return _handle_delete_reminder(text, user_id)
        return _handle_list_reminders(user_id)

    if _has_word(text, GREETINGS):
        return _reply(f'Здравствуй, {user_name}!')

    if _has_word(text, FAREWELLS):
        return _reply('До встречи!')

    if _has_word(text, TIME_WORDS):
        return _reply(f'Сейчас {datetime.datetime.now().strftime("%H:%M")}.')

    if _has_word(text, DATE_WORDS):
        now = datetime.datetime.now()
        return _reply(
            f'Сегодня {WEEKDAYS_RU[now.weekday()]}, '
            f'{now.day} {MONTHS_RU[now.month - 1]} {now.year} года.'
        )

    if _has_word(text, HELP_WORDS):
        return _reply(
            'Я умею:\n'
            '— здороваться и прощаться\n'
            '— говорить текущее время и дату\n'
            '— рассказывать погоду: «погода в Москве»\n'
            '— показывать карту города: «покажи карту Парижа»\n'
            '— считать расстояние: «расстояние от Москвы до Питера»\n'
            '— говорить страну: «в какой стране Лион»\n'
            '— напоминания: «напомни мне позвонить маме в 18:30», '
            '«мои напоминания», «удали напоминание 1»'
        )

    if 'расстояние' in text or 'между' in text:
        cities = _parse_distance_cities(text)
        if not cities:
            return _reply('Скажи так: «расстояние от Москвы до Питера».')
        c1 = _to_nominative(cities[0])
        c2 = _to_nominative(cities[1])
        d = maps_api.get_distance(c1, c2)
        if d is None:
            return _reply(f'Не смог найти один из городов: «{c1}» или «{c2}».')
        return _reply(f'Расстояние от {c1.capitalize()} до {c2.capitalize()}: {d:.0f} км.')

    if 'страна' in text or 'в какой стране' in text:
        city = _parse_one_city(text, ('в какой стране', 'страна'))
        if not city:
            return _reply('Скажи так: «в какой стране Париж».')
        city = _to_nominative(city)
        country = maps_api.get_country(city)
        if not country:
            return _reply(f'Не нашёл страну для «{city}».')
        return _reply(f'{city.capitalize()} находится в стране: {country}.')

    if 'карт' in text:
        city = _parse_one_city(text, ('карту', 'карта', 'карте'))
        if not city:
            return _reply('Скажи так: «покажи карту Москвы».')
        city = _to_nominative(city)
        url = maps_api.get_static_map_url(city)
        if not url:
            return _reply(f'Не нашёл город «{city}».')
        return _reply(f'Вот карта города {city.capitalize()}:', image_url=url)

    if 'погода' in text or 'погоду' in text:
        city = _parse_one_city(text, ('погода в', 'погоду в', 'погода', 'погоду'))
        if not city:
            return _reply('Скажи так: «погода в Москве».')
        city = _to_nominative(city)
        w = weather_api.get_weather(city)
        if w is None:
            return _reply(f'Не смог получить погоду для «{city}».')
        return _reply(
            f'Погода в городе {city.capitalize()}: {w["condition"]}, '
            f'{w["temperature"]}°C, влажность {w["humidity"]}%.'
        )

    return _reply('Я пока не понимаю эту команду. Напиши «что ты умеешь».')
