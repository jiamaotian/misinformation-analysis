"""Copy existing validated Task 2 files and verify checksums; no joins/analysis."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import zlib
import duckdb


def checksum(path, kind):
    with path.open('rb') as f:
        if kind=='sha256': return hashlib.file_digest(f,'sha256').hexdigest()
        value=0
        while block:=f.read(8*1024*1024): value=zlib.crc32(block,value)
        return f'{value:08x}'


def copy_verified(source,target,kind,expected):
    size=source.stat().st_size
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if target.stat().st_size!=size or checksum(target,kind)!=expected:
            raise ValueError(f'Existing destination differs: {target}')
        print('Verified existing',target.name,flush=True)
        return size
    temporary=target.with_suffix(target.suffix+'.partial')
    with source.open('rb') as src,temporary.open('wb') as dst:
        shutil.copyfileobj(src,dst,8*1024*1024)
    if temporary.stat().st_size!=size or checksum(temporary,kind)!=expected:
        raise ValueError(f'Copied file checksum differs: {target}')
    temporary.rename(target)
    print(f'Copied and verified {target.name}: {size:,} bytes',flush=True)
    return size


def main():
    root=Path(__file__).resolve().parents[1]
    base=root/'outputs/julia_integration_euan_notes'
    out=root/'Task2_Handoff';out.mkdir(exist_ok=True)
    marker=out/'_PACKAGING';marker.write_text('Copying existing data; not ready yet.\n')
    report=json.loads((base/'validation_summary.json').read_text(encoding='utf-8'))
    if report['status']!='pass' or (base/'_INCOMPLETE').exists():
        raise ValueError('Base integration has not passed validation')
    n=report['counts']
    if n['repeated_rating_key_groups'] or n['excluded_missing_key_rating_rows']:
        raise ValueError('A different release requires an explicit key exclusion policy')
    sources=json.loads((base/'source_manifest.json').read_text(encoding='utf-8'))
    files=[]
    source=base/'notes_integrated.parquet'
    relative='data/notes_integrated.parquet';digest=checksum(source,'sha256')
    size=copy_verified(source,out/relative,'sha256',digest)
    files.append(dict(role='notes',path=relative,bytes=size,sha256=digest))
    ratings=[entry for entry in sources if entry.get('member','').startswith('ratings/')]
    if len(ratings)!=9: raise ValueError('Expected the selected nine Ratings shards')
    for entry in ratings:
        source=Path(entry['path']);relative='data/ratings/'+source.name
        size=copy_verified(source,out/relative,'crc32',entry['crc32'])
        files.append(dict(role='ratings',path=relative,bytes=size,crc32=entry['crc32']))
    requests=sorted((root/'Cleaned_data_final').glob('batSignals-*.zip'))
    if len(requests)!=1: raise ValueError('Select exactly one Requests archive for the handoff')
    source=requests[0];relative='data/requests/'+source.name;digest=checksum(source,'sha256')
    size=copy_verified(source,out/relative,'sha256',digest)
    files.append(dict(role='requests_archive',path=relative,bytes=size,sha256=digest,
        task2_validation='Copy integrity only; Requests eligibility, keys, coverage join and metrics belong to Task 4.'))
    with duckdb.connect(str(base/'integration.duckdb'),read_only=True) as c:
        original=[r[0] for r in c.execute('DESCRIBE notes').fetchall()]
    evidence=out/'evidence';evidence.mkdir(exist_ok=True)
    for name in ['validation_summary.json','join_validation.csv','source_manifest.json','archive_inventory.json','notes_input_comparison.json']:
        shutil.copyfile(base/name,evidence/name)
    manifest=dict(status='ready',files=files,notes_source_columns=original,source_counts=n,
        base_validation='evidence/validation_summary.json',
        rating_key_validation=dict(missing_key_rows=n['excluded_missing_key_rating_rows'],
            repeated_key_groups=n['repeated_rating_key_groups'],scope='All nine fingerprint-matched Ratings shards'),
        materialized_grain='One row per Note; 3,137,735 Notes and 89 columns.',
        on_demand_grain='One matched rating per row, or one NULL-rating row per unrated Note; 121 columns; not materialized.',
        analysis_performed=False)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    marker.unlink()
    print('Handoff data ready:',sum(e['bytes'] for e in files),'bytes; no new joins or outcome analyses executed.',flush=True)


if __name__=='__main__': main()
