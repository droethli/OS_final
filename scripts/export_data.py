"""Verify sealed runs and create a lossless archive + independent SHA256 index."""
import argparse
from pathlib import Path
import tarfile
from scripts.common import check_seal, sha, write_json


def export(root, out):
    root,out=Path(root).resolve(),Path(out).resolve()
    if out.exists() or Path(str(out)+'.index.json').exists() or out.is_relative_to(root):
        raise ValueError('use a new archive path outside raw data')
    runs=sorted(root.rglob('manifest.json'))
    if not runs:
        raise ValueError('no raw runs')
    for path in runs:
        errors=check_seal(path.parent)
        if errors:
            raise ValueError(str(path.parent)+': '+str(errors))
    if any(p.is_symlink() for p in root.rglob('*')):
        raise ValueError('symlinks forbidden')
    with tarfile.open(out,'x:gz') as archive:
        archive.add(root,arcname='raw')
    with tarfile.open(out,'r:gz') as archive:
        file_count=sum(f.isfile() for f in archive.getmembers())
    write_json(str(out)+'.index.json',dict(archive=out.name,sha256=sha(out),runs=len(runs),files=file_count,
                                          source=str(root),retrieval='Local archive; copy to a second physical storage location.'))
    print('Archive SHA256:',sha(out))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();export(a.root,a.out)
