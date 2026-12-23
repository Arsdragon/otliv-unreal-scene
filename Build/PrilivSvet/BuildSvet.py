"""Build the Windows content update from an unmodified v1.0-scene2 release.
All three files are written to a distinct output folder. No executable patching.
"""
from pathlib import Path
import argparse
import hashlib
import os
import sys
from tempfile import TemporaryDirectory
from shutil import which,copyfile
from subprocess import run,check_call,check_output

ROOT=Path(__file__).resolve().parent
SCENE=ROOT/'Project/Scripts/scene2'
INPUT_DIGESTS={
 'Scenes-Windows.utoc':'f780e132ce7142d55cb826ae716c7bc2f52b3ddb2f711048137b03bfe0b702fc',
 'Scenes-Windows.ucas':'71950f3dafefa1c3cae42f39cfa5429398d1de349df4b841f13c965b0258667c',
 'Scenes-Windows.pak':'a0d016a261885df3fa97ac5c0f713a74eaaf3ff0970aec43e6d07e2fd513220d',
}
def command(exe):
    tool=which(str(exe))
    if tool is None:
        raise FileNotFoundError(f'{exe} is not on PATH. Set --repak or --retoc to the executable path.')
    return str(Path(tool).resolve())
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path,help='original v1.0-scene2 Scenes/Content/Paks folder')
    p.add_argument('out',type=Path,help='separate destination folder for the three new files')
    p.add_argument('--repak',default='repak')
    p.add_argument('--retoc',default='retoc')
    p.add_argument('--prebaked',action='store_true',help='use the included director table and validate instead of regenerating it')
    opts=p.parse_args()
    root=opts.original.resolve()
    dest=opts.out.resolve()
    if dest==root: p.error('Use a separate output folder.')
    if not __debug__: p.error('Assertions are required. Run the interpreter without -O.')
    for name,wanted in INPUT_DIGESTS.items():
        if digest(root/name)!=wanted: p.error('Wrong release or changed input: '+name)
    dest.mkdir(parents=True,exist_ok=True)
    repak=command(opts.repak)
    retoc=command(opts.retoc)
    os.environ['OPENBLAS_NUM_THREADS']='1'
    dll='oo2core_9_win64.dll' if os.name=='nt' else 'liboo2corelinux64.so.9'
    near=Path(retoc).with_name(dll)
    if near.is_file():
        os.environ.setdefault('PRILIV_OODLE',str(near))
    sys.path[:0]=[str(SCENE),str(ROOT/'tools')]
    from blake3 import blake3
    from partition import DATA
    from rebuild import make
    with TemporaryDirectory(prefix='svet_',dir=dest) as temp:
        d=Path(temp)
        assets=d/'cooked'
        assets.mkdir()
        packed=d/'packed'
        pakroot=d/'tree'
        print('Reading',len(DATA),'cooked chunks and checking original BLAKE3 hashes')
        for label,(chunk,b3) in sorted(DATA.items()):
            target=assets/label
            # UE 5.8 package lists may not be recognized by retoc 0.1.5.
            # Named chunks are addressed by ID and checked independently.
            result=run([retoc,'get',root/'Scenes-Windows.utoc',chunk,target],capture_output=True)
            if result.returncode!=0 or not target.is_file():
                raise RuntimeError(result.stderr.decode(errors='replace'))
            assert blake3(target.read_bytes()).digest(length=20).hex()==b3,label
        make(assets,root,packed)
        from VerifyPartition import verify
        verify(root,packed)
        check_call([repak,'unpack','-q','-o',pakroot,root/'Scenes-Windows.pak'])
        copyfile(ROOT/'ConfigPack/DefaultEngine.ini',pakroot/'Scenes/Config/DefaultEngine.ini')
        data=pakroot/'Scenes/Content/Scene2/Data'
        if opts.prebaked:
            for sub in ('priliv.bin','priliv.txt','priliv_audio.txt'):
                copyfile(ROOT/'Project/Content/Scene2/Data'/sub,data/sub)
        else:
            from priliv_cut import export
            export(data)
        import Test
        Test.run(data)
        import TestRubble
        TestRubble.check(Test.read(data),*TestRubble.unpack(TestRubble.level(packed)))
        from TestArrival import check
        check(data)
        arc=packed/'Scenes-Windows.pak'
        # A parallel repak writer can emit files in a different physical order.
        # A single worker keeps the V11 archive identical between builds.
        check_call([repak,'pack','--version','V11','--path-hash-seed','334348686',pakroot,arc],
                   env=dict(os.environ, RAYON_NUM_THREADS='1'))
        assert len(check_output([repak,'list',arc]).splitlines())==1733
        for name in ('priliv.bin','priliv.txt','priliv_audio.txt','DefaultEngine.ini'):
            path=pakroot/'Scenes/Config'/name if name.endswith('.ini') else data/name
            data_name=path.relative_to(pakroot).as_posix()
            assert check_output([repak,'get',arc,data_name])==path.read_bytes(),name
        for item in ('Scenes-Windows_s1.ucas','Scenes-Windows.utoc','Scenes-Windows.pak'):
            os.replace(packed/item,dest/item)
            print(digest(dest/item),item)
if __name__=='__main__':
    main()
