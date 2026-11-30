# Sound of scene 2 for the game: turns Audio/scene2/layers/layers.json (made by Audio/scene2/tools/s2_layers.py) into the
# table the game reads, Project/Content/Scene2/Data/priliv_audio.txt, and - inside the editor - imports the sounds.
#   python -I s2_audio.py                                   -> the table (no editor needed; then the game is packed again)
#   in the editor: import s2_audio; s2_audio.import_sounds() -> /Game/Scene2/Audio/L (always cooked: DefaultGame.ini)
# The table, one record per line:
#   G <first second> <step> <duck> <cut second>      L <name> <loop seconds> <gain per story second ...>
#   E <second> <name> <gain>                          V <second> <name> <gain> <length of the line>
#   B <per minute: "mid" from> <"heavy" from>         BR / BG <breaths per minute / gain per story second ...>
#   HB / HG <heart beats per minute / gain per story second ...>
# The game code is Project/Source/Scenes/PrilivSound.cpp.
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
LAY = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'Audio', 'scene2', 'layers'))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'Content', 'Scene2', 'Data', 'priliv_audio.txt'))
DEST = '/Game/Scene2/Audio/L'


def fl(v): return ('%.5f' % v).rstrip('0').rstrip('.') or '0'
def row(tag, a): return tag + ' ' + ' '.join(fl(v) for v in a)


def table():
    return json.load(open(os.path.join(LAY, 'layers.json'), encoding='utf-8'))


def names(J=None):
    J = J or table()
    return [n for n in J['files'] if os.path.exists(os.path.join(LAY, n + '.wav'))]


def export():
    J = table(); F = J['files']
    L = ['G %s %s %s %s' % (fl(J['grid_from']), fl(J['grid_step']), fl(J['duck']), fl(J['cut_at']))]
    for l in J['loops']: L.append(row('L %s %s' % (l['name'], fl(F[l['name']]['seconds'])), l['gain']))
    for e in J['events']: L.append('E %s %s %s' % (fl(e['S']), e['file'], fl(e['gain'])))
    for v in J['voice']: L.append('V %s %s %s %s' % (fl(v['S']), v['file'], fl(v['gain']), fl(v['seconds'])))
    B = J['breath']; H = J['heart']
    L.append('B %s %s' % (fl(B['mid_from_per_min']), fl(B['heavy_from_per_min'])))
    L += [row('BR', B['per_min']), row('BG', B['gain']), row('HB', H['bpm']), row('HG', H['gain'])]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='ascii', newline='\n').write('\n'.join(L) + '\n')
    missing = [n for n in J['files'] if not os.path.exists(os.path.join(LAY, n + '.wav'))]
    return 'table: %d loops, %d events, %d lines -> %s%s' % (len(J['loops']), len(J['events']), len(J['voice']), OUT,
                                                              (' | NO FILE: ' + ', '.join(missing)) if missing else '')


def import_sounds():
    """inside the editor: imports the layer sounds; the loops get the "looping" flag"""
    import unreal
    J = table(); loops = set(l['name'] for l in J['loops']); N = names(J)
    tasks = []
    for n in N:
        t = unreal.AssetImportTask(); t.filename = os.path.join(LAY, n + '.wav'); t.destination_path = DEST
        t.automated = True; t.replace_existing = True; t.save = False
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    done = 0; looped = 0
    for n in N:
        sw = unreal.load_asset('%s/%s.%s' % (DEST, n, n))
        if sw is None: continue
        if n in loops:
            sw.set_editor_property('looping', True); looped += 1
        unreal.EditorAssetLibrary.save_loaded_asset(sw, False); done += 1
    return done, looped, len(N)


if __name__ == '__main__':
    print(export())
