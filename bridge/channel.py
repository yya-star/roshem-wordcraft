"""ערוץ השליטה המקומי של WordCraft: שורת JSON לכל בקשה, שורת JSON לכל תשובה."""
import json
import socket
import threading
import time


class CommandError(Exception):
    pass


# חלון שלא מצייר מקבל מ־WordCraft תשובה מסודרת ("timeout: not run") אחרי 60 שניות. מחכים קצת יותר, כדי לקבל אותה ולא לנתק
REPLY = 75


# WordCraft מנתק חיבור שעמד 30 שניות בלי בקשה, ומי שקורא ולא מקליד מגיע לזה תמיד. לפני כן פותחים חיבור חדש
IDLE = 20


class Channel:
    def __init__(self, port, token):
        self.port, self.token = port, token
        self.lock = threading.Lock()
        self.sock, self.used, self.count = None, 0, 0
        with self.lock:
            self.connect()

    def connect(self):
        self.close()
        self.sock = socket.create_connection(('127.0.0.1', self.port), timeout=REPLY)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.replies = self.sock.makefile('rb')
        [a] = self.exchange([('auth', {'token': self.token})])
        if not a.get('ok'):
            raise CommandError(a.get('error'))

    def exchange(self, requests):
        sock, replies, lines = self.sock, self.replies, []
        if sock is None:
            raise ConnectionError('the connection was closed')
        for method, params in requests:
            self.count += 1
            lines.append(json.dumps({'id': self.count, 'method': method, 'params': params}, ensure_ascii=False))
        try:
            sock.sendall(('\n'.join(lines) + '\n').encode())
            answers = []
            for _ in requests:
                line = replies.readline()
                if not line:
                    raise ConnectionError('WordCraft closed the connection')
                answers.append(json.loads(line))
        except OSError:
            # הבקשה אולי כבר נעשתה, ולכן לא שולחים שוב. הבאה תפתח חיבור חדש, בלי תשובה מאוחרת של זאת
            self.close()
            raise
        self.used = time.monotonic()
        return answers

    def many(self, requests, quiet=False):
        """שולח כמה בקשות יחד, כדי שהחלון יענה על כולן באותו ציור. quiet: שגיאה חוזרת כתשובה."""
        with self.lock:
            if self.sock is None or time.monotonic() - self.used > IDLE:
                self.connect()
            answers = self.exchange(requests)
        out = []
        for a in answers:
            if a.get('ok'):
                out.append(a.get('result'))
            elif quiet:
                out.append(CommandError(a.get('error')))
            else:
                raise CommandError(a.get('error'))
        return out

    def run(self, command, **params):
        return self.many([execute(command, **params)])[0]

    def change(self, since, timeout):
        """מחכה עד שהמסמך או הסמן משתנים אחרי since, או עד שעוברות timeout שניות. רק בערוץ שאין בו בקשות אחרות: הוא תפוס עד התשובה."""
        return self.many([('document.waitChange', {'since': since, 'timeoutMs': max(0, round(timeout * 1000))})])[0]

    def close(self):
        sock, self.sock = self.sock, None
        if sock:
            sock.close()


def execute(command, **params):
    return 'engine.execute', {'command': command, 'params': params}
