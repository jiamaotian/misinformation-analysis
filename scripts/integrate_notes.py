"""Join the supplied cleaned ZIP/Parquet snapshot at one row per Note.

No input is edited. Repeated rating contributor/note keys are quarantined,
never resolved by arbitrary row selection. Missing facts remain NULL.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import shutil
import re
import zipfile
import zlib

import duckdb


def literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def archive_inventory(source: Path) -> list[dict]:
    """Account for download-renamed copies instead of silently ignoring them."""
    originals = {}
    copies = []
    inventory = []
    for archive in sorted(source.glob('*.zip')):
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                if item.is_dir():
                    continue
                row = {'archive': archive.name, 'member': item.filename,
                       'bytes': item.file_size, 'crc32': f'{item.CRC:08x}'}
                folder = PurePosixPath(item.filename).parts[0]
                if folder not in {'notes', 'ratings', 'noteStatusHistory'}:
                    row['disposition'] = 'outside_task_2_scope'
                elif item.filename.endswith('.parquet'):
                    row['disposition'] = 'included'
                    originals[item.filename] = (archive, item)
                elif match := re.fullmatch(r'(.+\.parquet)\(\d+\)', item.filename):
                    row['disposition'] = 'pending_duplicate_check'
                    copies.append((archive, item, match[1], row))
                else:
                    raise ValueError(f'Unrecognized integration member: {archive.name}/{item.filename}')
                inventory.append(row)
    for archive, item, canonical, row in copies:
        if canonical not in originals:
            raise ValueError(f'Renamed Parquet has no canonical original: {item.filename}')
        original_archive, original = originals[canonical]
        if (item.file_size, item.CRC) != (original.file_size, original.CRC):
            raise ValueError(f'Renamed Parquet differs from original: {item.filename}')
        def digest(path, member):
            with zipfile.ZipFile(path) as z, z.open(member) as stream:
                return hashlib.file_digest(stream, 'sha256').hexdigest()
        print(f'Verifying duplicate download with SHA-256: {item.filename}', flush=True)
        original_hash = digest(original_archive, original)
        if digest(archive, item) != original_hash:
            raise ValueError(f'Renamed Parquet hash differs from original: {item.filename}')
        row.update(disposition='excluded_identical_download_copy',
                   duplicate_of=f'{original_archive.name}/{original.filename}', sha256=original_hash)
    return inventory


def extract_sources(
    source: Path, cache: Path,
    folders: tuple[str, ...] = ('notes', 'ratings', 'noteStatusHistory'),
) -> list[dict]:
    """Extract only integration inputs; reject conflicting archive members."""
    manifest = []
    seen = {}
    for archive in sorted(source.glob('*.zip')):
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                path = PurePosixPath(member.filename)
                if not path.parts or path.parts[0] not in folders:
                    continue
                if path.suffix != '.parquet':
                    continue
                if path.is_absolute() or '..' in path.parts or '\\' in member.filename:
                    raise ValueError(f'Unsafe archive path: {member.filename}')
                signature = (member.CRC, member.file_size)
                if member.filename in seen:
                    if seen[member.filename] != signature:
                        raise ValueError(f'Conflicting archive member: {member.filename}')
                    raise ValueError(f'Repeated archive member: {member.filename}; select one archive explicitly')
                seen[member.filename] = signature
                target = cache.joinpath(*path.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                valid = False
                if target.exists() and target.stat().st_size == member.file_size:
                    crc = 0
                    with target.open('rb') as stream:
                        while block := stream.read(8 * 1024 * 1024):
                            crc = zlib.crc32(block, crc)
                    valid = crc == member.CRC
                if not valid:
                    print(f'Extracting {member.filename}', flush=True)
                    temporary = target.with_suffix('.parquet.partial')
                    with z.open(member) as src, temporary.open('wb') as dst:
                        shutil.copyfileobj(src, dst, 8 * 1024 * 1024)
                    temporary.replace(target)  # ZipFile verifies CRC on reading to EOF.
                manifest.append({
                    'archive': archive.name, 'member': member.filename,
                    'bytes': member.file_size, 'crc32': f'{member.CRC:08x}',
                    'path': str(target.resolve()),
                })
    for folder in folders:
        if not any(PurePosixPath(m['member']).parts[0] == folder for m in manifest):
            raise ValueError(f'Missing {folder} Parquet inputs')
    return manifest


def attach(con, files: dict[str, list[Path]]) -> None:
    required = {
        'notes': {'noteId', 'tweetId'},
        'ratings': {'noteId', 'raterParticipantId', 'createdAtMillis', 'helpfulnessLevel'},
        'status': {'noteId', 'createdAtMillis', 'currentStatus', 'firstNonNMRStatus',
                   'timestampMillisOfFirstNonNMRStatus'},
    }
    for name, paths in files.items():
        paths_sql = '[' + ','.join(literal(p.resolve().as_posix()) for p in paths) + ']'
        con.execute(f'CREATE VIEW source_{name} AS SELECT * FROM read_parquet({paths_sql}, union_by_name=true)')
        schema = con.execute(f'DESCRIBE source_{name}').fetchall()
        types = {r[0]: r[1] for r in schema}
        missing = required[name] - types.keys()
        if missing:
            raise ValueError(f'{name} missing required fields: {sorted(missing)}')
        if name == 'notes':
            if not {'summary', 'summary_raw', 'summary_clean'} & types.keys():
                raise ValueError('notes missing a supported summary text field')
            if 'createdAtMillis' not in types:
                if types.get('createdAt') not in {'TIMESTAMP', 'TIMESTAMP WITH TIME ZONE', 'TIMESTAMP_MS', 'TIMESTAMP_NS', 'TIMESTAMP_S'}:
                    raise ValueError('notes requires createdAtMillis or a typed createdAt timestamp')
        # Floating point identifiers may already have lost precision; do not coerce them.
        for key in required[name] & {'noteId', 'tweetId', 'raterParticipantId'}:
            if types[key] not in {'VARCHAR', 'BIGINT', 'UBIGINT', 'HUGEINT', 'UHUGEINT', 'INTEGER'}:
                raise ValueError(f'{name}.{key} has unsafe identifier type {types[key]}')
        con.execute(f'CREATE VIEW {name} AS SELECT * REPLACE (cast(noteId AS VARCHAR) AS noteId) FROM source_{name}')


def scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def note_creation_ms(con, alias: str = 'n') -> str:
    columns = {r[0] for r in con.execute('DESCRIBE notes').fetchall()}
    if 'createdAtMillis' in columns:
        return f'try_cast({alias}.createdAtMillis AS BIGINT)'
    return f'epoch_ms({alias}.createdAt)'


def build(con, output: Path) -> dict:
    checks = []

    def check(name, actual, expected):
        checks.append({'check': name, 'actual': actual, 'expected': expected, 'pass': actual == expected})
        if actual != expected:
            raise ValueError(f'{name}: actual {actual}, expected {expected}')

    counts = {}
    for name in ('notes', 'status'):
        row = con.execute(f"SELECT count(*), count(DISTINCT noteId), count(*) FILTER (WHERE noteId IS NULL OR trim(noteId) = '') FROM {name}").fetchone()
        counts[name] = row[0]
        check(f'{name}: nonblank keys', row[2], 0)
        check(f'{name}: unique noteId', row[1], row[0])
    if counts['notes'] == 0:
        raise ValueError('Notes input is empty')
    print(f"Notes: {counts['notes']:,}; Status: {counts['status']:,}. Checking all rating keys...", flush=True)
    # Validate across ALL supplied rating shards, not one file at a time.
    key_parts = output / '_rating_key_partitions'
    if key_parts.exists():
        raise FileExistsError(f'Key partition scratch directory already exists: {key_parts}')
    con.execute(f"""COPY (SELECT noteId, raterParticipantId,
        hash(noteId, raterParticipantId) % 64 AS key_bucket FROM ratings
        WHERE noteId IS NOT NULL AND trim(noteId) <> ''
          AND raterParticipantId IS NOT NULL AND trim(cast(raterParticipantId AS VARCHAR)) <> '')
        TO {literal(key_parts.as_posix())}
        (FORMAT PARQUET, PARTITION_BY(key_bucket), COMPRESSION ZSTD, ROW_GROUP_SIZE 16384)""")
    con.execute('''CREATE TABLE repeated_rating_keys AS SELECT noteId,
        raterParticipantId, 0::BIGINT AS source_row_count FROM ratings LIMIT 0''')
    # Equal key pairs always enter the same bucket. Hashes only route rows;
    # actual equality/grouping uses both complete IDs, so collisions are safe.
    buckets = sorted(key_parts.glob('key_bucket=*'))
    for index, bucket in enumerate(buckets, 1):
        con.execute(f'''INSERT INTO repeated_rating_keys
            SELECT noteId, raterParticipantId, count(*) AS source_row_count
            FROM read_parquet({literal((bucket / '*.parquet').as_posix())})
            GROUP BY noteId, raterParticipantId HAVING count(*) > 1''')
        if index % 8 == 0 or index == len(buckets):
            print(f'  checked rating key partitions: {index}/{len(buckets)}', flush=True)
    con.execute("""CREATE VIEW ratings_labeled AS SELECT r.*,
        CASE WHEN r.noteId IS NULL OR trim(r.noteId) = ''
                   OR r.raterParticipantId IS NULL OR trim(cast(r.raterParticipantId AS VARCHAR)) = ''
             THEN 'missing_key'
             WHEN d.noteId IS NOT NULL THEN 'repeated_key'
             ELSE 'usable' END AS integration_key_state
        FROM ratings r LEFT JOIN repeated_rating_keys d
        ON r.noteId = d.noteId AND r.raterParticipantId = d.raterParticipantId""")
    con.execute("CREATE VIEW ratings_usable AS SELECT * EXCLUDE(integration_key_state) FROM ratings_labeled WHERE integration_key_state = 'usable'")
    print('Aggregating ratings before the Notes joins...', flush=True)
    con.execute("""CREATE TABLE ratings_by_note AS SELECT noteId,
        count(*)::BIGINT AS source_rating_count,
        count(*) FILTER (WHERE integration_key_state = 'usable')::BIGINT AS rating_count,
        count(*) FILTER (WHERE integration_key_state <> 'usable')::BIGINT AS excluded_rating_count,
        count(*) FILTER (WHERE integration_key_state = 'repeated_key')::BIGINT AS repeated_key_rating_count,
        count(*) FILTER (WHERE integration_key_state = 'missing_key')::BIGINT AS missing_key_rating_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND helpfulnessLevel = 'HELPFUL')::BIGINT AS helpful_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND helpfulnessLevel = 'SOMEWHAT_HELPFUL')::BIGINT AS somewhat_helpful_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND helpfulnessLevel = 'NOT_HELPFUL')::BIGINT AS not_helpful_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND helpfulnessLevel IN ('HELPFUL','SOMEWHAT_HELPFUL','NOT_HELPFUL'))::BIGINT AS valid_helpfulness_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND (helpfulnessLevel IS NULL OR trim(helpfulnessLevel) = ''))::BIGINT AS missing_helpfulness_count,
        count(*) FILTER (WHERE integration_key_state = 'usable' AND helpfulnessLevel IS NOT NULL AND trim(helpfulnessLevel) <> '' AND helpfulnessLevel NOT IN ('HELPFUL','SOMEWHAT_HELPFUL','NOT_HELPFUL'))::BIGINT AS unknown_helpfulness_count,
        min(try_cast(createdAtMillis AS BIGINT)) FILTER (WHERE integration_key_state = 'usable' AND try_cast(createdAtMillis AS BIGINT) > 0) AS first_rating_at_ms,
        max(try_cast(createdAtMillis AS BIGINT)) FILTER (WHERE integration_key_state = 'usable' AND try_cast(createdAtMillis AS BIGINT) > 0) AS last_rating_at_ms
        FROM ratings_labeled GROUP BY noteId""")
    # Preserve every Notes column. Prefix ALL Status columns to avoid collisions.
    status_fields = ', '.join(f's.{ident(r[0])} AS {ident("status_" + r[0])}' for r in con.execute('DESCRIBE status').fetchall())
    rating_fields = ', '.join(f'coalesce(r.{ident(r[0])}, 0) AS {ident(r[0])}' if r[0].endswith('_count') else f'r.{ident(r[0])}'
                              for r in con.execute('DESCRIBE ratings_by_note').fetchall() if r[0] != 'noteId')
    creation_ms = note_creation_ms(con)
    con.execute(f"""CREATE VIEW notes_integrated_work AS SELECT n.*,
        {status_fields}, {rating_fields},
        s.noteId IS NOT NULL AS status_observed,
        r.noteId IS NOT NULL AS ratings_observed,
        coalesce(r.rating_count, 0) > 0 AS usable_ratings_observed,
        CASE WHEN s.noteId IS NOT NULL THEN try_cast(s.createdAtMillis AS BIGINT) = {creation_ms} END AS status_creation_time_matches,
        CASE WHEN r.valid_helpfulness_count > 0 THEN r.helpful_count::DOUBLE / r.valid_helpfulness_count END AS observed_helpfulness_share
        FROM notes n LEFT JOIN status s ON n.noteId = s.noteId
        LEFT JOIN ratings_by_note r ON n.noteId = r.noteId""")
    print('Writing the complete Notes integration table...', flush=True)
    target = output / 'notes_integrated.parquet'
    con.execute(f'COPY notes_integrated_work TO {literal(target.as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD)')
    con.execute(f'CREATE VIEW notes_integrated AS SELECT * FROM read_parquet({literal(target.as_posix())})')
    con.execute(f"COPY ratings_by_note TO {literal((output / 'ratings_by_note.parquet').as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.execute(f"COPY repeated_rating_keys TO {literal((output / 'repeated_rating_keys.parquet').as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD)")
    check('all Notes retained', scalar(con, 'SELECT count(*) FROM notes_integrated'), counts['notes'])
    check('one output row per Note', scalar(con, 'SELECT count(DISTINCT noteId) FROM notes_integrated'), counts['notes'])
    check('no lost Notes IDs', scalar(con, 'SELECT count(*) FROM (SELECT noteId FROM notes EXCEPT SELECT noteId FROM notes_integrated)'), 0)
    check('no invented Notes IDs', scalar(con, 'SELECT count(*) FROM (SELECT noteId FROM notes_integrated EXCEPT SELECT noteId FROM notes)'), 0)
    # Exact multiset comparison also verifies that original text and provenance survived.
    note_cols = ','.join(ident(r[0]) for r in con.execute('DESCRIBE notes').fetchall())
    original_differences = 0
    for bucket in range(16):
        predicate = f'hash(noteId) % 16 = {bucket}'
        original_differences += scalar(con, f'SELECT count(*) FROM (SELECT {note_cols} FROM notes WHERE {predicate} EXCEPT ALL SELECT {note_cols} FROM notes_integrated WHERE {predicate})')
        if (bucket + 1) % 4 == 0:
            print(f'  verified original Notes fields: {bucket + 1}/16 partitions', flush=True)
    check('original Notes fields preserved', original_differences, 0)
    counts['ratings'] = scalar(con, 'SELECT count(*) FROM ratings')
    check('all rating rows accounted for', scalar(con, 'SELECT coalesce(sum(source_rating_count),0) FROM ratings_by_note'), counts['ratings'])
    check('rating exclusions reconcile', scalar(con, 'SELECT count(*) FROM ratings_by_note WHERE source_rating_count <> rating_count + excluded_rating_count'), 0)
    check('helpfulness categories reconcile', scalar(con, 'SELECT count(*) FROM ratings_by_note WHERE rating_count <> valid_helpfulness_count + missing_helpfulness_count + unknown_helpfulness_count OR valid_helpfulness_count <> helpful_count + somewhat_helpful_count + not_helpful_count'), 0)
    counts.update(dict(zip(
        ['notes_with_status', 'notes_without_status', 'notes_with_source_ratings', 'notes_without_source_ratings', 'notes_with_usable_ratings', 'status_creation_time_mismatches'],
        con.execute('''SELECT count(*) FILTER (WHERE status_observed), count(*) FILTER (WHERE NOT status_observed),
            count(*) FILTER (WHERE ratings_observed), count(*) FILTER (WHERE NOT ratings_observed),
            count(*) FILTER (WHERE usable_ratings_observed), count(*) FILTER (WHERE status_creation_time_matches = false)
            FROM notes_integrated''').fetchone())))
    counts['status_rows_without_notes'] = scalar(con, 'SELECT count(*) FROM status s ANTI JOIN notes n ON s.noteId = n.noteId')
    counts['rating_rows_without_notes'] = scalar(con, 'SELECT coalesce(sum(source_rating_count),0) FROM ratings_by_note r ANTI JOIN notes n ON r.noteId = n.noteId')
    counts['repeated_rating_key_groups'] = scalar(con, 'SELECT count(*) FROM repeated_rating_keys')
    counts['excluded_repeated_key_rating_rows'] = scalar(con, 'SELECT coalesce(sum(repeated_key_rating_count),0) FROM ratings_by_note')
    counts['excluded_missing_key_rating_rows'] = scalar(con, 'SELECT coalesce(sum(missing_key_rating_count),0) FROM ratings_by_note')
    counts['usable_rating_rows'] = scalar(con, 'SELECT coalesce(sum(rating_count),0) FROM ratings_by_note')
    check('matched and unmatched Status reconcile', counts['notes_with_status'] + counts['status_rows_without_notes'], counts['status'])
    check('matched and unmatched Ratings reconcile', scalar(con, 'SELECT sum(source_rating_count) FROM notes_integrated') + counts['rating_rows_without_notes'], counts['ratings'])
    with (output / 'join_validation.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=['check', 'actual', 'expected', 'pass'])
        writer.writeheader()
        writer.writerows(checks)
    # Full unmatched IDs in compact Parquet for handoff/debugging, without dropping sources.
    for name, query in {
        'notes_without_status': 'SELECT noteId FROM notes_integrated WHERE NOT status_observed',
        'notes_without_ratings': 'SELECT noteId FROM notes_integrated WHERE NOT ratings_observed',
        'status_without_notes': 'SELECT s.noteId FROM status s ANTI JOIN notes n ON s.noteId=n.noteId',
        'ratings_without_notes': 'SELECT r.* FROM ratings_by_note r ANTI JOIN notes n ON r.noteId=n.noteId',
    }.items():
        con.execute(f'COPY ({query}) TO {literal((output / (name + ".parquet")).as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD)')
    # Only remove scratch files created by this run, after checking the resolved
    # target is the explicitly named child of the output directory.
    if key_parts.resolve().parent != output.resolve() or key_parts.name != '_rating_key_partitions':
        raise ValueError('Unsafe scratch cleanup path')
    shutil.rmtree(key_parts)
    return {'status': 'pass', 'run_utc': datetime.now(timezone.utc).isoformat(),
            'scope': 'Only Notes, Ratings and Status Parquet members in the selected ZIP directory; no date/topic filters.',
            'counts': counts, 'checks': checks,
            'quality_review': 'Integration verified; source cleaning and snapshot completeness still require Euan review.'}


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=root / 'Cleaned_data_final')
    parser.add_argument('--notes-file', type=Path,
                        help='Use this cleaned Notes Parquet instead of all Notes ZIP members; preserve every supplied column and row.')
    parser.add_argument('--cache-dir', type=Path, default=root / 'outputs/julia_integration_inputs')
    parser.add_argument('--output-dir', type=Path, default=root / 'outputs/julia_integration_final')
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--memory-limit', default='4GB')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    source = args.input_dir.resolve()
    cache = args.cache_dir.resolve()
    notes_file = args.notes_file.resolve() if args.notes_file else None
    if notes_file is not None:
        if not notes_file.is_file():
            raise FileNotFoundError(f'Cleaned Notes file does not exist: {notes_file}')
        if output == notes_file or output in notes_file.parents or cache in notes_file.parents:
            raise ValueError('The selected Notes input must be outside output and extraction cache directories')
    if output == source or source in output.parents or output == cache or output in cache.parents or cache in output.parents:
        raise ValueError('Source, cache and output must have separate paths; output must not be inside source')
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f'Output must be absent or empty: {output}')
    output.mkdir(parents=True, exist_ok=True)
    marker = output / '_INCOMPLETE'
    marker.write_text('Integration in progress. Do not use until validation_summary.json says pass.\n')
    try:
        folders = ('ratings', 'noteStatusHistory') if notes_file else ('notes', 'ratings', 'noteStatusHistory')
        manifest = extract_sources(source, cache, folders=folders)
        if notes_file:
            with notes_file.open('rb') as stream:
                notes_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
            manifest.append({'source_kind': 'standalone_parquet', 'dataset': 'notes',
                             'file_name': notes_file.name, 'path': str(notes_file),
                             'bytes': notes_file.stat().st_size, 'sha256': notes_hash})
        (output / 'source_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        inventory = archive_inventory(source)
        if notes_file:
            for row in inventory:
                if PurePosixPath(row['member']).parts[0] == 'notes':
                    row['disposition'] = 'replaced_by_selected_notes_file'
                    row['replacement_path'] = str(notes_file)
        (output / 'archive_inventory.json').write_text(json.dumps(inventory, indent=2), encoding='utf-8')
        files = {name: [Path(m['path']) for m in manifest if (m.get('dataset') or PurePosixPath(m['member']).parts[0]) == folder]
                 for name, folder in [('notes','notes'), ('ratings','ratings'), ('status','noteStatusHistory')]}
        with duckdb.connect(str(output / 'integration.duckdb')) as con:
            con.execute(f'SET threads = {args.threads}')
            con.execute(f'SET memory_limit = {literal(args.memory_limit)}')
            con.execute("SET TimeZone = 'UTC'")
            con.execute('SET preserve_insertion_order = false')
            attach(con, files)
            report = build(con, output)
            report['input_directory'] = str(source)
            report['duckdb_version'] = duckdb.__version__
            if notes_file:
                report['scope'] = 'All rows and columns of the explicitly selected cleaned Notes Parquet; Ratings and Status from the selected ZIP directory. Original Notes ZIP members replaced, not appended. No date, topic or use_for_topics filters.'
                report['notes_source'] = str(notes_file)
                report['notes_source_sha256'] = notes_hash
                report['quality_review'] = 'Integration verified using the supplied completed Notes cleaning output. This run preserves upstream cleaning decisions; source completeness and downstream analysis eligibility remain separate questions.'
            (output / 'validation_summary.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        marker.unlink()
        print(json.dumps(report['counts'], indent=2), flush=True)
    except Exception as exc:
        (output / 'validation_summary.json').write_text(json.dumps({'status':'fail', 'error':str(exc)}, indent=2), encoding='utf-8')
        raise


if __name__ == '__main__':
    main()
