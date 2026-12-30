"""ערוץ השליטה המקומי של WordCraft: שורת JSON לכל בקשה, שורת JSON לכל תשובה."""
import json
import socket
import threading


class CommandError(Exception):
    pass


# חלון שלא מצייר מקבל מ־WordCraft תשובה מסודרת ("timeout: not run") אחרי 60 שניות. מחכים קצת יותר, כדי לקבל אותה ולא לנתק
REPLY = 75


class Channel:
    def __init__(self, port, token):
        self.sock = socket.create_connection(('127.0.0.1', port), timeout=REPLY)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.replies = self.sock.makefile('rb')
        self.lock = threading.Lock()
        self.count = 0
        self.many([('auth', {'token': token})])

    def many(self, requests, quiet=False):
        """שולח כמה בקשות יחד, כדי שהחלון יענה על כולן באותו ציור. quiet: שגיאה חוזרת כתשובה."""
        with self.lock:
            lines = []
            for method, params in requests:
                self.count += 1
                lines.append(json.dumps({'id': self.count, 'method': method, 'params': params}, ensure_ascii=False))
            self.sock.sendall(('\n'.join(lines) + '\n').encode())
            answers = []
            for _ in requests:
                line = self.replies.readline()
                if not line:
                    raise ConnectionError('WordCraft closed the connection')
                answers.append(json.loads(line))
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
        self.sock.close()


def execute(command, **params):
    return 'engine.execute', {'command': command, 'params': params}
