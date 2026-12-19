"""ADB UI helpers. No private Chaoxing APIs or automatic submissions."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET


def adb_path(explicit=None):
    candidates = [explicit, os.environ.get('ADB'), shutil.which('adb')]
    if os.environ.get('LOCALAPPDATA'):
        candidates.append(str(Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/platform-tools/adb.exe'))
    for item in candidates:
        if item and Path(item).is_file():
            return str(item)
    raise RuntimeError('找不到ADB；请指定 --adb 或配置PATH。')


def run(base, *args):
    result = subprocess.run([*base, *map(str, args)], capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace'))
    return result.stdout


def nodes(path):
    return [dict(n.attrib) for n in ET.parse(path).iter('node')]


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--adb')
    p.add_argument('--serial')
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('devices')
    for name in ('inspect', 'screenshot'):
        s = sub.add_parser(name)
        s.add_argument('--out', required=True)
    s = sub.add_parser('tap')
    s.add_argument('x', type=int)
    s.add_argument('y', type=int)
    s = sub.add_parser('swipe')
    for key in ('x1', 'y1', 'x2', 'y2'):
        s.add_argument(key, type=int)
    s.add_argument('--duration', type=int, default=400)
    sub.add_parser('back')
    s = sub.add_parser('text')
    s.add_argument('--file', required=True)
    a = p.parse_args()
    base = [adb_path(a.adb)]
    if a.action == 'devices':
        print(run(base, 'devices', '-l').decode('utf-8', errors='replace').rstrip())
        return
    if not a.serial:
        p.error('控制设备必须指定 --serial；先运行 devices。')
    base += ['-s', a.serial]
    if run(base, 'get-state').strip() != b'device':
        raise RuntimeError('设备未就绪或未授权。')
    if a.action in ('inspect', 'screenshot'):
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        if a.action == 'screenshot':
            data = run(base, 'exec-out', 'screencap', '-p')
            if not data.startswith(b'\x89PNG\r\n\x1a\n'):
                raise RuntimeError('截图输出不是PNG。')
            out.write_bytes(data)
        else:
            remote = '/sdcard/codex-ui-' + uuid.uuid4().hex + '.xml'
            try:
                run(base, 'shell', 'uiautomator', 'dump', remote)
                data = run(base, 'exec-out', 'cat', remote)
                ET.fromstring(data)  # Never overwrite evidence with invalid output.
                out.write_bytes(data)
            finally:
                run(base, 'shell', 'rm', '-f', remote)
            for n in nodes(out):
                if n.get('text') or n.get('content-desc'):
                    print(json.dumps({k: n.get(k, '') for k in
                          ('text', 'content-desc', 'bounds', 'checked', 'selected', 'clickable')}, ensure_ascii=False))
    elif a.action == 'tap':
        run(base, 'shell', 'input', 'tap', a.x, a.y)
    elif a.action == 'swipe':
        run(base, 'shell', 'input', 'swipe', a.x1, a.y1, a.x2, a.y2, a.duration)
    elif a.action == 'back':
        run(base, 'shell', 'input', 'keyevent', 4)
    elif a.action == 'text':
        current = run(base, 'shell', 'settings', 'get', 'secure', 'default_input_method').decode().strip()
        if current != 'com.android.adbkeyboard/.AdbIME':
            raise RuntimeError('当前不是已验证支持ADB_INPUT_B64的ADB Keyboard；先检查输入法。')
        payload = base64.b64encode(Path(a.file).read_text(encoding='utf-8-sig').rstrip().encode()).decode()
        print(run(base, 'shell', 'am', 'broadcast', '-a', 'ADB_INPUT_B64', '--es', 'msg', payload).decode())


if __name__ == '__main__':
    main()
