# s2_live_export_a.py — в ОТКРЫТОМ окне Blender: собрать блок-модели этапа A и выгрузить их в export/_stageA (glb + manifest.json).
#   python tools/bmcp.py @tools/s2_live_export_a.py 900
import bpy, os, io, contextlib, traceback
_T = r'C:\UnrealScenes\Models\tools'
_buf = io.StringIO()
try:
    with contextlib.redirect_stdout(_buf):
        for _f, _g in (('s2_stage_a.py', {'S2_VIEWS': ['none']}), ('s2_export_a.py', {})):
            _p = os.path.join(_T, _f)
            exec(compile(open(_p, encoding='utf-8').read(), _p, 'exec'), dict({'__name__': '__main__', '__file__': _p}, **_g))
    print('LIVE OK')
except Exception:
    _buf.write(traceback.format_exc())
    print('LIVE FAILED')
print('\n'.join(_buf.getvalue().splitlines()[-10:]))
