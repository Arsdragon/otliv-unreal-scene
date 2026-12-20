"""Package the Win64 runtime, update or launcher kit and verify every byte.

Run after BuildSvet.py and the launcher build. The base release is read-only.
No directory walks. A previous output is never replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from BuildSvet import ROOT, digest, INPUT_DIGESTS
from VerifyPartition import verify

PAKS = Path('Scenes/Content/Paks')
BASENAME = 'Priliv-Horizon-'
STEP = '1.2.1-to-1.3'
PREVIOUS = {
    'Scenes-Windows.pak': '5bf2cd119f00a05ac84a572635973cdd20948c0dd394abe7de54d56c99aea94d',
    'Scenes-Windows.utoc': 'f778f982b4f6d1d2c31d8edf9bf0ae59d19a388730438d13a625ed66db48d579',
    'Scenes-Windows_s1.ucas': 'e4d0cde576a95bd66d81ca930c131927a1a22b56507a8a0106e9d630eafd251e',
}


def valid_inputs(game, cooked):
    original = game / PAKS
    for name, checksum in INPUT_DIGESTS.items():
        if digest(original / name) != checksum:
            raise ValueError('Expected the original v1.0-scene2 file ' + name)
    verify(original, cooked)
    update = {
        'Priliv.exe': ROOT / 'Launcher' / 'Priliv.exe',
        'Chapters.exe': ROOT / 'Launcher' / 'Chapters.exe',
        'ПРИЛИВ.txt': ROOT / 'ПРИЛИВ.txt',
    }
    for suffix in ('RU.srt', 'YouTube.txt', 'Sync.html'):
        rel = 'YouTube/' + BASENAME + suffix
        update[rel] = ROOT / rel
    launcher = update.copy()
    for app in ('Priliv.exe', 'Chapters.exe'):
        with update[app].open('rb') as stream:
            if stream.read(2) != b'MZ':
                raise ValueError('Rebuild ' + app)
            stream.seek(60)
            stream.seek(int.from_bytes(stream.read(4), 'little'))
            if stream.read(6) != b'PE\0\0\x64\x86':
                raise ValueError('Expected a 64-bit Windows application in ' + app)
    for name in ('Scenes-Windows.pak', 'Scenes-Windows.utoc', 'Scenes-Windows_s1.ucas'):
        update[(PAKS / name).as_posix()] = cooked / name
    originals = json.loads((ROOT / 'ConfigPack/v1.0-scene2.json').read_text())
    if len(originals) != 30 or originals.keys() & update.keys():
        raise ValueError('Check ConfigPack/v1.0-scene2.json')
    runtime = {}
    for member, checksum in originals.items():
        path = (game / member).resolve()
        if not path.is_relative_to(game) or path.relative_to(game).as_posix() != member:
            raise ValueError('Invalid release path ' + member)
        if digest(path) != checksum:
            raise ValueError('Original runtime file changed: ' + member)
        runtime[member] = path
    result = {'Update': update, 'Win64': {'Priliv/' + k: v for k, v in (runtime | update).items()}}
    # A six-file kit is sufficient only if the installed game data is identical.
    if all(digest(cooked / k) == h for k, h in PREVIOUS.items()):
        result[STEP] = launcher
    return result


def pack(target, files):
    if target.exists():
        raise FileExistsError(target)
    stamps = {k: digest(v) for k, v in files.items()}
    with TemporaryDirectory(dir=target.parent) as tmp:
        saved = Path(tmp) / target.name
        with ZipFile(saved, 'x', compression=ZIP_DEFLATED) as archive:
            for member, source in sorted(files.items()):
                if source.is_symlink() or not source.is_file():
                    raise ValueError('Expected an ordinary file ' + member)
                entry = ZipInfo(member, date_time=(2026, 12, 20, 0, 0, 0))
                entry.compress_type = ZIP_DEFLATED
                entry.create_system = 0
                entry.external_attr = 0x20
                entry.file_size = source.stat().st_size
                with source.open('rb') as f, archive.open(entry, 'w') as out:
                    copyfileobj(f, out, length=1024 * 1024)
        with ZipFile(saved) as archive:
            if sorted(archive.namelist()) != sorted(files):
                raise ValueError('Invalid archive contents')
            for name, expected in stamps.items():
                with archive.open(name) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                        raise ValueError('Incorrect archive member ' + name)
        checksum = digest(saved)
        saved.rename(target)
        print(checksum, target.name, flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('original', type=Path, help='clean folder containing Scenes.exe from v1.0-scene2')
    cli.add_argument('cooked', type=Path, help='output folder of BuildSvet.py')
    cli.add_argument('out', type=Path, help='destination for ZIP files')
    cli.add_argument('--only', choices=['Update', 'Win64', STEP])
    args = cli.parse_args()
    if not __debug__:
        cli.error('Run without -O to enable all verification steps.')
    files = valid_inputs(args.original.resolve(), args.cooked.resolve())
    if args.only and args.only not in files:
        cli.error('The launcher-only update requires the unmodified v1.2.1 scene data.')
    args.out.mkdir(parents=True, exist_ok=True)
    for name, manifest in files.items():
        if not args.only or args.only == name:
            pack(args.out / (BASENAME + name + '.zip'), manifest)


if __name__ == '__main__':
    main()
