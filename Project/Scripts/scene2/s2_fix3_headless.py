# The fixes after draft5 (s2_models.fix3) without the editor window (no GPU: the editor crashes on this laptop when memory is short):
#   UnrealEditor-Cmd.exe Scenes.uproject -run=pythonscript -script=<this file> -nullrhi -unattended -nosplash
# Does what the editor session would: the level, the models (s2_models.run), the save. The pictures come from the game.
import sys, traceback
for p in (r'C:\UnrealScenes\Project\Scripts\scene2', r'C:\UnrealScenes\Project\Scripts\scene1'):
    if p not in sys.path: sys.path.insert(0, p)
import unreal
try:
    import s2_build as B
    B.level()
    import s2_models as SM
    SM.fix3()
    print('HEADLESS DONE')
except Exception:
    unreal.log_error('HEADLESS FAILED\n' + traceback.format_exc())
