from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import unittest
import uuid
import zlib
import duckdb

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('task2_loader',ROOT/'Task2_Handoff/load_task2.py')
loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)


class PortableLoaderTests(unittest.TestCase):
    def setUp(self):
        self.parent=ROOT/'outputs/julia_integration_handoff_tests';self.parent.mkdir(exist_ok=True)
        self.root=self.parent/uuid.uuid4().hex;self.root.mkdir()
        (self.root/'data/ratings').mkdir(parents=True)
        with duckdb.connect() as c:
            c.execute('''CREATE TABLE n AS SELECT noteId,'post'||noteId AS tweetId,
              make_timestamptz(1700000000000000) AS createdAt,noteId||' clean' AS summary_clean,
              noteId||' topic' AS topic_text,'en' AS lang,noteId<>'C' AS use_for_topics,
              noteId<>'C' AS status_observed,CASE WHEN noteId<>'C' THEN 'NEEDS_MORE_RATINGS' END AS status_currentStatus,
              CASE WHEN noteId<>'C' THEN true END AS status_creation_time_matches,
              99 AS rating_count FROM (VALUES ('A'),('B'),('C')) t(noteId);
              CREATE TABLE r(noteId VARCHAR,raterParticipantId VARCHAR,createdAtMillis BIGINT,helpfulnessLevel VARCHAR,_raw_values MAP(VARCHAR,VARCHAR));
              INSERT INTO r VALUES ('A','a1',1700003600000,'HELPFUL',map()),
                ('A','a2',1700864000000,'HELPFUL',map()),
                ('B','b1',1700003600000,NULL,map()),
                ('orphan','z',1700003600000,'NOT_HELPFUL',map())''')
            for table,path in [('n',self.root/'data/notes_integrated.parquet'),('r',self.root/'data/ratings/ratings.parquet')]:
                c.execute(f'COPY {table} TO {loader.quote(path.as_posix())} (FORMAT PARQUET)')
        files=[]
        for role,path in [('notes','data/notes_integrated.parquet'),('ratings','data/ratings/ratings.parquet')]:
            p=self.root/path;raw=p.read_bytes()
            entry=dict(role=role,path=path,bytes=len(raw))
            entry.update(sha256=hashlib.sha256(raw).hexdigest()) if role=='notes' else entry.update(crc32=f'{zlib.crc32(raw):08x}')
            files.append(entry)
        manifest=dict(status='ready',files=files,notes_source_columns=['noteId','tweetId','createdAt','summary_clean','topic_text','lang','use_for_topics'],rating_key_validation=dict(missing_key_rows=0,repeated_key_groups=0))
        (self.root/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')

    def tearDown(self):
        if self.root.resolve().parent!=self.parent.resolve(): raise ValueError('Unsafe test cleanup')
        shutil.rmtree(self.root)

    def test_portable_views_preserve_notes_and_rating_details(self):
        with loader.connect(self.root) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM notes').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT count(*) FROM ratings_source').fetchone()[0],4)
            self.assertEqual(c.execute('SELECT count(*) FROM ratings').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT count(*) FROM notes_ratings_status').fetchone()[0],4)
            self.assertEqual(c.execute("SELECT rating_observed,rating_helpfulnessLevel,rating_time_state FROM notes_ratings_status WHERE noteId='C'").fetchone(),(False,None,'no_rating'))
            self.assertEqual(c.execute("SELECT rating_observed,rating_helpfulness_level_valid FROM notes_ratings_status WHERE noteId='B'").fetchone(),(True,False))
            self.assertNotIn('rating_count',[r[0] for r in c.execute('DESCRIBE notes_ratings_status').fetchall()])
            self.assertEqual(c.execute("SELECT hours_since_note_creation FROM notes_ratings_status WHERE rating_raterParticipantId='a1'").fetchone()[0],1.0)

    def test_preview_never_assumes_unverified_keys_are_usable(self):
        with loader.connect(self.root,verify=False) as c:
            self.assertEqual(c.execute("SELECT rating_key_state,rating_key_usable FROM notes_ratings_status WHERE rating_raterParticipantId='a1'").fetchone(),('not_verified',None))

    def test_notes_only_mode_and_fingerprint_failure(self):
        with loader.connect(self.root,include_ratings=False) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM notes').fetchone()[0],3)
        p=self.root/'data/ratings/ratings.parquet'
        raw=bytearray(p.read_bytes());raw[5]^=1;p.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'Fingerprint differs'):
            loader.connect(self.root)


if __name__=='__main__': unittest.main()
