from utils import intent_parser
from . import session_storage


GREETING = (
    'Привет! Я ассистент. Могу рассказать погоду, показать страну, '
    'посчитать расстояние между городами. Скажи «что ты умеешь».'
)

FAREWELL_WORDS = ('пока', 'до свидания', 'выйти', 'выход', 'хватит')


def _alice_help():
    return (
        'Я умею:\n'
        '— погода в городе: «погода в Москве»\n'
        '— страна города: «в какой стране Лион»\n'
        '— расстояние: «расстояние от Москвы до Питера»\n'
        'Напоминания пока только в веб-версии.'
    )


def handle(req):
    session = req.get('session') or {}
    request_data = req.get('request') or {}

    session_id = session.get('session_id', '')
    user_id = session.get('user_id', '')
    is_new = bool(session.get('new'))

    command = (request_data.get('command') or '').strip().lower()

    end_session = False

    if is_new or not command:
        text = GREETING
    elif command in FAREWELL_WORDS:
        text = 'До встречи!'
        session_storage.clear(session_id)
        end_session = True
    elif 'что ты умеешь' in command or command in ('помощь', 'help'):
        text = _alice_help()
    else:
        reply = intent_parser.parse(command, user_name='друг')
        text = reply['text']
        if reply.get('image_url'):
            text = text + '\n' + reply['image_url']

    return {
        'version': req.get('version', '1.0'),
        'session': {
            'session_id': session_id,
            'user_id': user_id,
            'message_id': session.get('message_id', 0),
        },
        'response': {
            'text': text,
            'end_session': end_session,
        },
    }
