"""Initialize product-owned paths and structured startup observations."""
from pathlib import Path
import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime
ROOT = None
INFO = None
START = time.monotonic()
_LOCK = threading.RLock()

def publish(**values):
    with _LOCK:
        target = ROOT / 'logs' / ('startup-' + str(os.getpid()) + '.json')
        target.parent.mkdir(parents=True, exist_ok=True)
        state = {'version': INFO['version'], 'pid': os.getpid(), 'architecture': 'folder-package'}
        if target.exists():
            state.update(json.loads(target.read_text(encoding='utf-8')))
        state.update(values)
        state['timestamp'] = datetime.now().astimezone().isoformat()
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temp, target)

def prepare():
    global ROOT, INFO
    if ROOT is not None:
        return
    resources = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    INFO = json.loads((resources / 'release.json').read_text(encoding='utf-8'))
    default = Path(sys.executable).resolve().parent.parent if getattr(sys, 'frozen', False) else resources.parent
    ROOT = Path(os.environ.get('WEBUI_APP_ROOT', str(default))).resolve()
    os.chdir(ROOT)
    publish(status='starting', root=str(ROOT), cwd=os.getcwd())
    old_hook = sys.excepthook
    def error_hook(kind, error, tb):
        publish(status='error', exceptionType=kind.__name__, error=''.join(traceback.format_exception(kind, error, tb)))
        if old_hook:
            old_hook(kind, error, tb)
    sys.excepthook = error_hook
