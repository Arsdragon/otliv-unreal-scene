# Rebuilds the material of the killer fragment with the fine relief of rock_detail, without the editor window
import sys, traceback
for p in (r'C:\UnrealScenes\Project\Scripts\scene2', r'C:\UnrealScenes\Project\Scripts\scene1'):
    if p not in sys.path: sys.path.insert(0, p)
import unreal
try:
    import s2_build as B, s2_models as SM
    B.level()
    SM._frag_mat('M_FragD', False, SM._texset('moon_frag_hero', 'T_MoonFragHeroA'), detail=1.0)
    print('HEADLESS DONE')
except Exception:
    unreal.log_error('HEADLESS FAILED\n' + traceback.format_exc())
