"""שרת הדף של הגשר עומד בעומס של טעינה אחת, בלי חלון: python page_server_check.py

החלונית מבקשת יותר ממאה קבצים כמעט יחד, כל אחד בחיבור משלו. חיבור שנדחה הוא קובץ חסר, והחלונית נשארת ריקה."""
import socket
import sys
import threading
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'bridge'))
try:
    import windows  # noqa: F401
except (AttributeError, OSError):
    sys.modules['windows'] = types.ModuleType('windows')  # רק ב־Windows יש חלונות להזיז
import main

FILES = 100  # דפדפן פותח בפועל פחות מזה; Linux מגביל תור ל־128
server = main.Server(('127.0.0.1', 0), main.handler(None, 'key'))
port = server.server_port
# כולם מתחברים לפני שהשרת הספיק לקבל אף אחד: כך זה נראה במחשב עסוק
waiting, refused = [], 0
for _ in range(FILES):
    try:
        waiting.append(socket.create_connection(('127.0.0.1', port), timeout=0.5))
    except OSError:
        refused += 1
        if refused > 3:
            break
threading.Thread(target=server.serve_forever, daemon=True).start()
answered = 0
for s in waiting:
    s.settimeout(5)
    try:
        s.sendall(f'GET /key/shell.html HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\n\r\n'.encode())
        got = b''.join(iter(lambda: s.recv(65536), b''))
        answered += got.startswith(b'HTTP/')
    except OSError:
        pass
    s.close()
good = refused == 0 and answered == FILES
print('ok    ' if good else 'FAIL  ', f'every one of {FILES} connections at once is taken and answered', '' if good else f'(refused {refused}, answered {answered})', sep='')
print('all good' if good else 'FAILED')
sys.exit(not good)
