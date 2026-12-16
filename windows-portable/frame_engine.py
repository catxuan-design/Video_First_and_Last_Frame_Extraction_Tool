"""Local frame extraction, shared by the desktop WebUI and regression checks."""
from pathlib import Path


def extract_frames(video_path, mode, cancelled=lambda: False):
    import cv2
    from PIL import Image

    if mode not in ('first', 'last', 'both'):
        raise ValueError('请选择有效的提取模式')
    source = Path(video_path)
    if not source.is_file():
        raise FileNotFoundError('视频文件不存在：' + str(source))
    cap = cv2.VideoCapture(str(source))
    outputs = []
    try:
        if not cap.isOpened():
            raise ValueError('无法打开视频，请确认文件完整且格式受支持')
        for kind, suffix in [('first', '1'), ('last', '2')]:
            if mode not in (kind, 'both'):
                continue
            if cancelled():
                raise InterruptedError('已停止')
            position = 0
            if kind == 'last':
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if total <= 0:
                    raise ValueError('无法获取视频帧数')
                position = total - 1
            cap.set(cv2.CAP_PROP_POS_FRAMES, position)
            ok, frame = cap.read()
            if not ok:
                raise ValueError('无法读取' + ('首帧' if kind == 'first' else '尾帧'))
            if cancelled():
                raise InterruptedError('已停止')
            # Pillow handles Chinese and space-containing Windows paths reliably.
            target = source.with_name(source.stem + suffix + '.png')
            Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(str(target))
            outputs.append({'kind': kind, 'name': target.name, 'path': str(target)})
        return outputs
    finally:
        cap.release()
