"""Portable Task 2 tables and on-demand joins; does not calculate outcomes.

Use connect() once per notebook. It verifies the supplied release and registers
DuckDB views; it never materializes the 200-million-row joined detail table.
"""
from pathlib import Path
import hashlib
import json
import zlib
import duckdb


def quote(value):
    return "'"+str(value).replace("'","''")+"'"


def identifier(value):
    return '"'+value.replace('"','""')+'"'


def resolve_file(root, entry):
    path=(root/entry['path']).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Manifest path leaves the handoff directory')
    if not path.is_file() or path.stat().st_size!=entry['bytes']:
        raise ValueError(f'Missing or changed release file: {path}')
    return path


def verify_file(path, entry):
    with path.open('rb') as stream:
        if entry.get('sha256'):
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
            expected=entry['sha256']
        else:
            crc=0
            while block:=stream.read(8*1024*1024):
                crc=zlib.crc32(block,crc)
            actual=f'{crc:08x}';expected=entry['crc32']
    if actual!=expected:
        raise ValueError(f'Fingerprint differs from the validated release: {path}')


def register_views(con, notes_path, rating_paths, note_columns, verified):
    """Register views only. verified must reflect a full release fingerprint check."""
    con.execute(f'CREATE VIEW notes AS SELECT * FROM read_parquet({quote(notes_path.as_posix())})')
    paths='['+','.join(quote(p.as_posix()) for p in rating_paths)+']'
    con.execute(f'CREATE VIEW ratings_source AS SELECT * FROM read_parquet({paths},union_by_name=true)')
    label="'usable'" if verified else "'not_verified'"
    con.execute(f'''CREATE VIEW ratings AS SELECT r.*,
        CASE WHEN r.noteId IS NULL OR trim(r.noteId)='' OR r.raterParticipantId IS NULL
                  OR trim(r.raterParticipantId)='' THEN 'missing_key'
             ELSE {label} END AS integration_key_state
        FROM ratings_source r SEMI JOIN notes n ON r.noteId=n.noteId''')
    all_notes=[r[0] for r in con.execute('DESCRIBE notes').fetchall()]
    fields=list(note_columns)+[name for name in all_notes if name.startswith('status_')]
    con.execute('CREATE VIEW notes_status AS SELECT '+','.join(map(identifier,fields))+' FROM notes')
    rating_fields=[r[0] for r in con.execute('DESCRIBE ratings_source').fetchall() if r[0]!='_raw_values']
    select=','.join(f'r.{identifier(name)} AS {identifier("rating_"+name)}' for name in rating_fields)
    ms='try_cast(r.createdAtMillis AS BIGINT)'
    valid=f'{ms}>0 AND try(epoch_ms({ms})) IS NOT NULL'
    con.execute(f'''CREATE VIEW notes_ratings_status AS SELECT n.*,{select},
        r.noteId IS NOT NULL AS rating_observed,
        r.integration_key_state AS rating_key_state,
        CASE WHEN r.noteId IS NULL THEN false
             WHEN r.integration_key_state='not_verified' THEN NULL
             ELSE r.integration_key_state='usable' END AS rating_key_usable,
        CASE WHEN r.noteId IS NOT NULL THEN coalesce(r.helpfulnessLevel IN
            ('HELPFUL','SOMEWHAT_HELPFUL','NOT_HELPFUL'),false) END AS rating_helpfulness_level_valid,
        CASE WHEN r.noteId IS NULL THEN 'no_rating' WHEN r.createdAtMillis IS NULL THEN 'missing'
             WHEN {ms} IS NULL THEN 'invalid_numeric' WHEN {ms}<=0 THEN 'nonpositive'
             WHEN try(epoch_ms({ms})) IS NULL THEN 'out_of_range' ELSE 'valid_positive' END AS rating_time_state,
        CASE WHEN ({valid}) AND n.createdAt IS NOT NULL
             THEN try({ms}-epoch_ms(n.createdAt))/3600000.0 END AS hours_since_note_creation,
        CASE WHEN ({valid}) AND n.createdAt IS NOT NULL THEN {ms}<epoch_ms(n.createdAt) END AS rating_before_note_flag
        FROM notes_status n LEFT JOIN ratings r ON n.noteId=r.noteId''')


def connect(data_root=None, *, verify=True, include_ratings=True, memory_limit='4GB'):
    """Open a handoff folder and register views, with portable relative paths.

    verify=False is for previews only: rating keys are marked not_verified and
    rating_key_usable stays NULL for nonblank keys, never silently assumed valid.
    include_ratings=False supports Task 3 with only the Note-level Parquet.
    """
    root=Path(data_root).resolve() if data_root else Path(__file__).resolve().parent
    if (root/'_PACKAGING').exists():
        raise ValueError('This handoff is still being prepared')
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if manifest['status']!='ready':
        raise ValueError('The handoff manifest is not ready')
    key_validation=manifest['rating_key_validation']
    if include_ratings and (key_validation['missing_key_rows']!=0 or key_validation['repeated_key_groups']!=0):
        raise ValueError('This loader requires a new exclusion/key-policy file for this release')
    entries=[e for e in manifest['files'] if e['role']=='notes' or (include_ratings and e['role']=='ratings')]
    paths={e['path']:resolve_file(root,e) for e in entries}
    if verify:
        for entry in entries:
            verify_file(paths[entry['path']],entry)
    con=duckdb.connect()
    try:
        con.execute("SET TimeZone='UTC'")
        con.execute(f'SET memory_limit={quote(memory_limit)}')
        con.execute('SET threads=4')
        con.execute('SET prefetch_all_parquet_files=true')
        notes_path=next(paths[e['path']] for e in entries if e['role']=='notes')
        if include_ratings:
            ratings=[paths[e['path']] for e in entries if e['role']=='ratings']
            register_views(con,notes_path,ratings,manifest['notes_source_columns'],verify)
        else:
            con.execute(f'CREATE VIEW notes AS SELECT * FROM read_parquet({quote(notes_path.as_posix())})')
        return con
    except Exception:
        con.close()
        raise
