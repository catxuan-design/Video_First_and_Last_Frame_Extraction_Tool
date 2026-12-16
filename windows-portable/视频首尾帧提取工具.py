"""Native desktop host for the local frame-extraction WebUI."""
from pathlib import Path
import json
import sys
import threading
import time
import urllib.request
from folder_runtime import prepare, publish
from product_release import VERSION


def main():
    prepare()
    from server import Application, Bridge
    resources = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    app = Application(resources)
    url = app.make_server()
    publish(status='port-bound', url=url, port=app.http.server_port, sessionId=app.session)
    import webview
    from webview.dom import DOMEventHandler
    window = webview.create_window('视频首尾帧提取工具 v' + VERSION + ' · by catxuan',
                url, js_api=Bridge(app), width=1120, height=840, min_size=(760, 640),
                background_color='#f6f7f5', text_select=True)
    app.window = window

    def dropped(event):
        paths = [f.get('pywebviewFullPath') for f in event.get('dataTransfer', {}).get('files', [])]
        paths = [p for p in paths if p]
        try:
            if not paths:
                raise ValueError('未能读取拖入文件的路径，请使用“选择视频”按钮')
            app.add_files(paths)
        except Exception as error:
            window.evaluate_js('toast(' + json.dumps(str(error)) + ')')

    def loaded():
        document = window.dom.document
        document.events.dragover += DOMEventHandler(lambda event: None, True, True, debounce=500)
        document.events.drop += DOMEventHandler(dropped, True, True)
        app.drop_bound = True
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            if app.ready and app.shown:
                frame = window.evaluate_js("({domReady:document.readyState==='complete',firstFrameReady:window.frameExtractorReady===true,width:innerWidth,height:innerHeight,title:document.title})")
                with opener.open(url + 'health', timeout=2) as response:
                    health = json.load(response)
                with opener.open(url + 'ready', timeout=2) as response:
                    ready = json.load(response)
                if frame['firstFrameReady'] and frame['width'] and frame['height'] and health['sessionId'] == ready['sessionId'] == app.session:
                    publish(status='ready', sessionId=app.session, firstFrame=frame, health=health, ready=ready,
                        durationMs=round((time.monotonic()-app.started)*1000),
                        checks=['PortBound','HealthOK','ReadyOK','SessionMatch','PageLoadOK','FirstFrameReady','WindowVisible','DropBound'])
                    return
            time.sleep(.05)
        publish(status='error', error='WebUI 首屏就绪检查超时', sessionId=app.session)

    def shown():
        app.shown = True

    window.events.shown += shown
    window.events.loaded += loaded
    try:
        webview.start(gui='edgechromium', icon=str(resources / 'assets/app.ico'), private_mode=True)
    finally:
        app.shutdown()
        publish(status='closed', normalClose=True, sessionId=app.session)


if __name__ == '__main__':
    main()
