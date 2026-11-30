# s2_live_final.py — в открытом окне Blender: материалы на текстурах и экспорт (d_final.py), затем очередь приёмочных
# кадров (s2_shots.py). Перед этим открыть src/<id>.blend (tools/s2_live_open.py). Переменные:
#   LIVE_ID = 'moon_frags'; LIVE_FINAL = True (False — только кадры); LIVE_SAMPLES = 40; LIVE_VIEWS = [...] (необязательно)
#   exec(open('C:/UnrealScenes/Models/tools/s2_live_final.py', encoding='utf-8').read())
import io, os, contextlib, traceback, bpy

_T = 'C:/UnrealScenes/Models/tools/'
_done = 'C:/UnrealScenes/Models/shots/_tmp/live_done.txt'
print('file:', bpy.data.filepath)
_ok = True
if globals().get('LIVE_FINAL', True):
    assert bpy.data.filepath.replace('\\', '/').endswith('src/%s.blend' % LIVE_ID), 'открыт не тот файл'
    os.environ['D_ID'] = LIVE_ID
    _buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(_buf):
            exec(compile(open(_T + 'd_final.py', encoding='utf-8').read(), _T + 'd_final.py', 'exec'), {'__name__': '__main__', '__file__': _T + 'd_final.py'})
    except Exception:
        _ok = False
        _buf.write(traceback.format_exc())
    print('d_final', 'OK' if _ok else 'FAILED')
    print('\n'.join(_buf.getvalue().splitlines()[-5:]))
if _ok:
    if os.path.exists(_done):
        os.remove(_done)
    _ns = {'__name__': '__main__', '__file__': _T + 's2_shots.py', 'S2_ID': LIVE_ID, 'LIVE_SAMPLES': globals().get('LIVE_SAMPLES', 40)}
    if globals().get('LIVE_VIEWS'):
        _ns['LIVE_VIEWS'] = LIVE_VIEWS
    _buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(_buf):
            exec(compile(open(_T + 's2_shots.py', encoding='utf-8').read(), _T + 's2_shots.py', 'exec'), _ns)
    except Exception:
        _buf.write(traceback.format_exc())
    print('\n'.join(_buf.getvalue().splitlines()[-4:]))
