from pathlib import Path
import runpy
from folder_runtime import prepare
prepare()
runpy.run_path(str(Path(__file__).parent / '视频首尾帧提取工具.py'), run_name='__main__')
