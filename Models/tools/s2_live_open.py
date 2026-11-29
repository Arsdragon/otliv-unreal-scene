# s2_live_open.py — открыть файл из src в ОТКРЫТОМ окне Blender (отложенно, таймером); готовность — shots/_tmp/open_done.txt.
#   python tools/bmcp.py "LIVE_OPEN='suit_fp_final.blend'; exec(open(r'C:/UnrealScenes/Models/tools/s2_live_open.py', encoding='utf-8').read())"
import bpy, os

_done = 'C:/UnrealScenes/Models/shots/_tmp/open_done.txt'
_path = os.path.join('C:/UnrealScenes/Models/src', LIVE_OPEN)
if os.path.exists(_done):
    os.remove(_done)


def _open():
    msg = 'ok ' + _path
    try:
        w = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.open_mainfile(filepath=_path)
    except Exception as e:
        msg = 'open_mainfile: %s' % e
    open(_done, 'w', encoding='utf-8').write(msg)
    return None


bpy.app.timers.register(_open, first_interval=0.5)
print('открытие запланировано:', _path)
