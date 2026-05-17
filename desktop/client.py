import re

import requests


DEFAULT_BASE_URL = 'http://127.0.0.1:5000'

_CSRF_TAG_RE = re.compile(r'<input[^>]*name="csrf_token"[^>]*>')
_VALUE_RE = re.compile(r'value="([^"]+)"')


def _extract_csrf(html):
    tag = _CSRF_TAG_RE.search(html)
    if not tag:
        return None
    val = _VALUE_RE.search(tag.group(0))
    return val.group(1) if val else None


class AssistantClient:
    def __init__(self, base_url=DEFAULT_BASE_URL, timeout=15):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.session = requests.Session()
        self._logged_in = False

    @property
    def logged_in(self):
        return self._logged_in

    def login(self, email, password):
        r = self.session.get(self.base_url + '/login', timeout=self.timeout)
        if not r.ok:
            return False
        csrf = _extract_csrf(r.text)
        if not csrf:
            return False

        r = self.session.post(
            self.base_url + '/login',
            data={'csrf_token': csrf, 'email': email, 'password': password,
                  'remember_me': 'y', 'submit': 'Войти'},
            timeout=self.timeout,
            allow_redirects=True,
        )
        self._logged_in = r.ok and not r.url.rstrip('/').endswith('/login')
        return self._logged_in

    def ask(self, text):
        r = self.session.post(
            self.base_url + '/api/ask',
            json={'text': text},
            timeout=self.timeout,
        )
        if not r.ok:
            return {'answer': 'Ошибка сервера: ' + str(r.status_code), 'image_url': None}
        return r.json()

    def history(self):
        r = self.session.get(self.base_url + '/api/history', timeout=self.timeout)
        if not r.ok:
            return []
        return r.json().get('messages', [])

    def fetch_image(self, url):
        try:
            r = requests.get(
                url,
                headers={'User-Agent': 'AssistantDesktop/1.0'},
                timeout=self.timeout,
            )
        except requests.RequestException:
            return None
        if not r.ok:
            return None
        return r.content
