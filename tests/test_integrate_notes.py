"""Small adversarial join fixtures; no large project inputs required."""
import importlib.util
from pathlib import Path
from contextlib import contextmanager
import shutil
import uuid
import zipfile
import unittest

import duckdb

SPEC = importlib.util.spec_from_file_location('integration', Path(__file__).resolve().parents[1] / 'scripts/integrate_notes.py')
integration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(integration)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(__file__).resolve().parents[1] / 'outputs' / 'julia_integration_tests'
        self.work.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def temporary_output(self):
        # Ordinary inherited Windows ACLs; Python 3.14 TemporaryDirectory's
        # restrictive mode is inaccessible to this managed workspace session.
        path = self.work / uuid.uuid4().hex
        path.mkdir()
        try:
            yield path
        finally:
            if path.resolve().parent != self.work.resolve():
                raise ValueError('Unsafe test cleanup path')
            shutil.rmtree(path)

    def fixture(self, con):
        con.execute("""CREATE TABLE notes(noteId VARCHAR, tweetId VARCHAR, createdAtMillis BIGINT, summary VARCHAR);
            INSERT INTO notes VALUES ('100','p1',100,'one'),('101','p1',100,'two'),('102','p2',100,NULL);
            CREATE TABLE status(noteId VARCHAR, createdAtMillis BIGINT, currentStatus VARCHAR, firstNonNMRStatus VARCHAR, timestampMillisOfFirstNonNMRStatus BIGINT);
            INSERT INTO status VALUES ('100',100,'NEEDS_MORE_RATINGS',NULL,NULL),('orphan',100,'HELPFUL','HELPFUL',200);
            CREATE TABLE ratings(noteId VARCHAR, raterParticipantId VARCHAR, createdAtMillis BIGINT, helpfulnessLevel VARCHAR);
            INSERT INTO ratings VALUES
            ('100','a',110,'HELPFUL'), ('100','b',120,'NOT_HELPFUL'), ('100','c',130,NULL),
            ('100','repeat',140,'HELPFUL'),('100','repeat',150,'NOT_HELPFUL'),
            ('101','d',160,'SOMEWHAT_HELPFUL'),('101','e',170,'LEGACY'),
            ('101',NULL,180,'HELPFUL'),('orphan','f',180,'HELPFUL'),(NULL,'g',190,'HELPFUL')""")

    def test_preservation_denominators_quarantine_and_orphans(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            report = integration.build(con, Path(tmp))
            self.assertTrue(all(c['pass'] for c in report['checks']))
            self.assertEqual(report['counts']['notes'], 3)
            self.assertEqual(report['counts']['excluded_repeated_key_rating_rows'], 2)
            self.assertEqual(report['counts']['excluded_missing_key_rating_rows'], 2)
            self.assertEqual(report['counts']['rating_rows_without_notes'], 2)
            self.assertEqual(con.execute("SELECT rating_count, valid_helpfulness_count, observed_helpfulness_share FROM notes_integrated WHERE noteId='100'").fetchone(), (3, 2, .5))
            self.assertEqual(con.execute("SELECT rating_count, status_observed, status_currentStatus, observed_helpfulness_share, summary FROM notes_integrated WHERE noteId='102'").fetchone(), (0, False, None, None, None))
            self.assertEqual(con.execute("SELECT valid_helpfulness_count, unknown_helpfulness_count FROM notes_integrated WHERE noteId='101'").fetchone(), (1, 1))

    def test_duplicate_status_fails_before_join(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            con.execute("INSERT INTO status SELECT * FROM status WHERE noteId='100'")
            with self.assertRaisesRegex(ValueError, 'unique noteId'):
                integration.build(con, Path(tmp))
            self.assertFalse((Path(tmp) / 'notes_integrated.parquet').exists())

    def test_duplicate_notes_fail_instead_of_dropping_notes(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            con.execute("INSERT INTO notes SELECT * FROM notes WHERE noteId='100'")
            with self.assertRaisesRegex(ValueError, 'unique noteId'):
                integration.build(con, Path(tmp))

    def test_renamed_download_is_verified_and_excluded(self):
        with self.temporary_output() as tmp:
            for name, member in [('a.zip', 'ratings/ratings-00006.parquet'), ('b.zip', 'ratings/ratings-00006.parquet(1)')]:
                with zipfile.ZipFile(tmp / name, 'w') as z:
                    z.writestr(member, b'identical data')
            rows = integration.archive_inventory(tmp)
            self.assertEqual([r['disposition'] for r in rows], ['included', 'excluded_identical_download_copy'])
            self.assertEqual(len(rows[1]['sha256']), 64)

    def test_empty_ratings_still_keeps_all_notes(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            con.execute('DELETE FROM ratings')
            report = integration.build(con, tmp)
            self.assertEqual(report['counts']['notes_without_source_ratings'], 3)
            self.assertEqual(report['counts']['usable_rating_rows'], 0)

    def test_all_missing_rating_keys_are_accounted_for(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            con.execute('DELETE FROM ratings')
            con.execute("INSERT INTO ratings VALUES ('100',NULL,150,'HELPFUL')")
            report = integration.build(con, tmp)
            self.assertEqual(report['counts']['excluded_missing_key_rating_rows'], 1)
            self.assertEqual(con.execute("SELECT rating_count, source_rating_count FROM notes_integrated WHERE noteId='100'").fetchone(), (0, 1))

    def test_renamed_conflicting_download_fails(self):
        with self.temporary_output() as tmp:
            for name, member, content in [('a.zip', 'ratings/x.parquet', b'first'), ('b.zip', 'ratings/x.parquet(1)', b'other')]:
                with zipfile.ZipFile(tmp / name, 'w') as z:
                    z.writestr(member, content)
            with self.assertRaisesRegex(ValueError, 'differs from original'):
                integration.archive_inventory(tmp)

    def test_euan_notes_schema_preserves_text_flags_and_timestamp(self):
        with self.temporary_output() as tmp, duckdb.connect() as con:
            self.fixture(con)
            con.execute('''CREATE TABLE cleaned_notes AS SELECT noteId, tweetId,
                make_timestamptz(createdAtMillis * 1000) AS createdAt,
                summary AS summary_raw, upper(summary) AS summary_clean,
                summary AS topic_text, noteId = '100' AS use_for_topics FROM notes''')
            files = {}
            for name, table in [('notes', 'cleaned_notes'), ('ratings', 'ratings'), ('status', 'status')]:
                path = tmp / (name + '.parquet')
                con.execute(f'COPY {table} TO {integration.literal(path.as_posix())} (FORMAT PARQUET)')
                files[name] = [path]
            with duckdb.connect() as fresh:
                integration.attach(fresh, files)
                result_dir = tmp / 'result'
                result_dir.mkdir()
                report = integration.build(fresh, result_dir)
                self.assertEqual(report['counts']['notes'], 3)
                self.assertEqual(report['counts']['status_creation_time_mismatches'], 0)
                self.assertEqual(fresh.execute("SELECT summary_raw, summary_clean, topic_text, use_for_topics, epoch_ms(createdAt), status_creation_time_matches FROM notes_integrated WHERE noteId='100'").fetchone(), ('one', 'ONE', 'one', True, 100, True))
                self.assertEqual(fresh.execute('SELECT count(*) FROM notes_integrated WHERE NOT use_for_topics').fetchone()[0], 2)

    def test_notes_override_skips_notes_zip_members(self):
        with self.temporary_output() as tmp:
            source = tmp / 'source'
            cache = tmp / 'cache'
            source.mkdir()
            with zipfile.ZipFile(source / 'snapshot.zip', 'w') as z:
                for folder in ('notes', 'ratings', 'noteStatusHistory'):
                    z.writestr(folder + '/data.parquet', b'test member')
            manifest = integration.extract_sources(source, cache, folders=('ratings', 'noteStatusHistory'))
            self.assertEqual(len(manifest), 2)
            self.assertFalse((cache / 'notes').exists())


if __name__ == '__main__':
    unittest.main()
