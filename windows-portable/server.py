"""Loopback-only WebUI with a native bridge; no video uploads or copied inputs."""
from pathlib import Path
import copy
import os
import threading
import time
import uuid

from flask import Flask, abort, jsonify, send_file
from werkzeug.serving import make_server
from frame_engine import extract_frames
from product_release import VERSION

EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv', '.ts', '.mts', '.m2ts', '.mpeg', '.mpg'}


class Bridge:
    """Only intentional UI commands are exposed to the WebView."""
    def __init__(self, app):
        self._app = app

    def snapshot(self):
        return self._app.snapshot()

    def choose_files(self):
        return self._app.choose_files()

    def choose_folder(self):
        return self._app.choose_folder()

    def start(self, mode):
        return self._app.start(mode)

    def cancel(self):
        return self._app.cancel()

    def clear(self):
        return self._app.clear()

    def remove(self, ident):
        return self._app.remove(ident)

    def open_folder(self, ident):
        return self._app.open_folder(ident)

    def mark_ready(self, details):
        return self._app.mark_ready(details)


class Application:
    def __init__(self, resources):
        self.resources = Path(resources)
        self.session = uuid.uuid4().hex
        self.lock = threading.RLock()
        self.jobs = []
        self.running = False
        self.scanning = False
        self.ready = False
        self.shown = False
        self.drop_bound = False
        self.stop = threading.Event()
        self.window = None
        self.worker = None
        self.last_message = ''
        self.started = time.monotonic()
        self.http = None

    def snapshot(self):
        with self.lock:
            return {'version': VERSION, 'sessionId': self.session,
                    'running': self.running, 'scanning': self.scanning, 'jobs': copy.deepcopy(self.jobs),
                    'message': self.last_message, 'dropReady': self.drop_bound}

    def add_files(self, paths):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError('请等待当前提取或扫描完成')
            if not isinstance(paths, (list, tuple)) or len(paths) > 1000:
                raise ValueError('一次最多拖入 1000 个文件或文件夹')
            self.scanning = True
            self.stop.clear()
            self.last_message = '正在扫描视频和文件夹…'
            known = {os.path.normcase(j['path']) for j in self.jobs}
        rejected = []
        count = 0
        capped = False
        def is_link(path):
            try:
                return path.is_symlink() or bool(getattr(path.lstat(), 'st_file_attributes', 0) & 0x400)
            except OSError:
                return True
        def candidates():
            for raw in paths:
                path = Path(str(raw)).resolve()
                if path.is_dir():
                    def walk_error(error):
                        rejected.append(str(error.filename or path.name))
                    for directory, dirs, files in os.walk(str(path), followlinks=False, onerror=walk_error):
                        if self.stop.is_set():
                            return
                        dirs[:] = sorted(d for d in dirs if not is_link(Path(directory, d)))
                        for name in sorted(files):
                            p = Path(directory, name)
                            if p.suffix.lower() in EXTENSIONS and not is_link(p):
                                yield p
                elif path.is_file() and path.suffix.lower() in EXTENSIONS:
                    yield path
                else:
                    rejected.append(path.name)
        try:
            for p in candidates():
                if self.stop.is_set():
                    break
                key = os.path.normcase(str(p))
                if key in known:
                    continue
                if count >= 1000:
                    capped = True
                    break
                try:
                    size = p.stat().st_size
                except OSError:
                    rejected.append(p.name)
                    continue
                with self.lock:
                    self.jobs.append({'id': uuid.uuid4().hex, 'path': str(p), 'name': p.name,
                                      'directory': str(p.parent), 'bytes': size,
                                      'status': 'pending', 'outputs': [], 'error': ''})
                known.add(key)
                count += 1
        finally:
            with self.lock:
                self.scanning = False
                self.last_message = '已添加 %d 个视频' % count
                if rejected:
                    self.last_message += '；已跳过：' + '、'.join(rejected[:5])
                if capped:
                    self.last_message += '；单批上限 1000 个视频，剩余文件未添加'
        return self.snapshot()

    def choose_files(self):
        import webview
        paths = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True,
                    file_types=('视频文件 (*.mp4;*.mov;*.mkv;*.avi;*.webm;*.m4v;*.wmv;*.flv;*.ts;*.mts;*.m2ts;*.mpeg;*.mpg)', '所有文件 (*.*)'))
        return self.add_files(paths) if paths else self.snapshot()

    def choose_folder(self):
        import webview
        paths = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        return self.add_files(paths) if paths else self.snapshot()

    def start(self, mode):
        with self.lock:
            if mode not in ('first', 'last', 'both'):
                raise ValueError('无效的提取模式')
            if self.scanning:
                raise ValueError('请等待文件夹扫描完成')
            if self.running:
                return self.snapshot()
            targets = [j for j in self.jobs if j['status'] in ('pending', 'error', 'cancelled')]
            if not targets:
                raise ValueError('请先添加需要提取的视频')
            self.stop.clear()
            self.running = True
            self.last_message = '正在提取，请稍候'
            for job in targets:
                job.update(status='pending', error='', outputs=[], mode=mode)
            self.worker = threading.Thread(target=self._run, args=(targets, mode), daemon=True)
            self.worker.start()
            return self.snapshot()

    def _run(self, targets, mode):
        try:
            for job in targets:
                with self.lock:
                    if self.stop.is_set():
                        job['status'] = 'cancelled'
                        continue
                    job['status'] = 'running'
                try:
                    outputs = extract_frames(job['path'], mode, self.stop.is_set)
                    with self.lock:
                        job.update(status='success', outputs=outputs)
                except InterruptedError:
                    with self.lock:
                        job['status'] = 'cancelled'
                except Exception as error:
                    with self.lock:
                        job.update(status='error', error=str(error))
        finally:
            with self.lock:
                self.running = False
                success = sum(j['status'] == 'success' for j in targets)
                errors = sum(j['status'] == 'error' for j in targets)
                self.last_message = ('已停止' if self.stop.is_set() else '提取完成') + ' · 成功 %d 个，失败 %d 个' % (success, errors)

    def cancel(self):
        self.stop.set()
        return self.snapshot()

    def clear(self):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError('请先等待扫描完成或停止任务')
            self.jobs.clear()
            self.last_message = '已清空列表，原视频和已保存的图片保持不变'
            return self.snapshot()

    def remove(self, ident):
        with self.lock:
            if self.running or self.scanning:
                raise ValueError('请先等待扫描完成或停止任务')
            self.jobs[:] = [j for j in self.jobs if j['id'] != ident]
            return self.snapshot()

    def open_folder(self, ident):
        with self.lock:
            job = next((j for j in self.jobs if j['id'] == ident), None)
            if not job:
                raise ValueError('任务不存在')
            directory = job['directory']
        os.startfile(directory)
        return True

    def mark_ready(self, details):
        # Called only after event binding, first snapshot and actual layout checks.
        with self.lock:
            self.ready = bool(details.get('domReady') and details.get('width', 0) > 0
                              and details.get('height', 0) > 0 and details.get('handlersBound'))
        return {'ready': self.ready, 'sessionId': self.session}

    def make_server(self):
        app = Flask(__name__, static_folder=None)

        @app.after_request
        def headers(response):
            response.headers['Cache-Control'] = 'no-store'
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'none'"
            return response

        @app.get('/')
        def index():
            return send_file(self.resources / 'web/index.html')

        @app.get('/assets/<path:name>')
        def asset(name):
            allowed = {'app.png': self.resources / 'assets/app.png', 'app.ico': self.resources / 'assets/app.ico',
                       'app.css': self.resources / 'web/app.css', 'app.js': self.resources / 'web/app.js'}
            if name not in allowed:
                abort(404)
            return send_file(allowed[name])

        @app.get('/health')
        def health():
            return jsonify(ok=True, status='ok', sessionId=self.session, version=VERSION)

        @app.get('/ready')
        def ready():
            return jsonify(ok=True, ready=self.ready, firstFrameReady=self.ready,
                           sessionId=self.session, version=VERSION, windowVisible=self.shown)

        @app.get('/result/<ident>/<kind>')
        def result(ident, kind):
            with self.lock:
                job = next((j for j in self.jobs if j['id'] == ident), None)
                output = next((p for p in job['outputs'] if p['kind'] == kind), None) if job else None
                if not output:
                    abort(404)
                path = output['path']
            return send_file(path, mimetype='image/png')

        self.http = make_server('127.0.0.1', 0, app, threaded=True)
        self.http.daemon_threads = True
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        return 'http://127.0.0.1:%d/' % self.http.server_port

    def shutdown(self):
        self.stop.set()
        if self.http:
            self.http.shutdown()
            self.http.server_close()
