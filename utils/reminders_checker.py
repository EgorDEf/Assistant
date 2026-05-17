import datetime
import threading

from data import db_session
from data.models import Reminder, Message


CHECK_INTERVAL_SEC = 30

_thread = None
_stop_event = threading.Event()


def _tick():
    now = datetime.datetime.now()
    db_sess = db_session.create_session()
    try:
        due = (db_sess.query(Reminder)
               .filter(Reminder.is_done.is_(False))
               .filter(Reminder.remind_at <= now)
               .all())
        for rem in due:
            rem.is_done = True
            db_sess.add(Message(
                user_id=rem.user_id,
                text='Напоминание: ' + rem.text,
                is_user=False,
            ))
        if due:
            db_sess.commit()
    finally:
        db_sess.close()


def _loop():
    while not _stop_event.is_set():
        try:
            _tick()
        except Exception as e:
            print('reminders_checker tick failed:', e)
        _stop_event.wait(CHECK_INTERVAL_SEC)


def start():
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_loop, name='reminders-checker', daemon=True)
    _thread.start()


def stop():
    _stop_event.set()
