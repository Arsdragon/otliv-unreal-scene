# Rebuilds the materials of the Earth and the Moon without the editor window (see s2_models_headless.py)
import sys, traceback
for p in (r'C:\UnrealScenes\Project\Scripts\scene2', r'C:\UnrealScenes\Project\Scripts\scene1'):
    if p not in sys.path: sys.path.insert(0, p)
import unreal
try:
    import s2_build as B
    B.level(); B.mat_earth(); B.mat_moon()
    print('HEADLESS DONE')
except Exception:
    unreal.log_error('HEADLESS FAILED\n' + traceback.format_exc())
