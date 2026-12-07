from pathlib import Path
import shutil
import sys
import unittest
import uuid
import duckdb
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import build_rating_detail as build


class DetailJoinTests(unittest.TestCase):
    def test_rating_expansion_and_null_placeholder(self):
        self.exercise(False)

    def test_separate_staging_and_final_transfer(self):
        self.exercise(True)

    def test_unique_provenance_exact_comparison(self):
        self.exercise(True,'unique')

    def test_duplicate_provenance_multiset_fallback(self):
        self.exercise(True,'duplicate')

    def exercise(self,use_staging,provenance=None):
        root=Path(__file__).resolve().parents[1]/'outputs/julia_integration_detail_tests'
        root.mkdir(parents=True,exist_ok=True);out=root/uuid.uuid4().hex;out.mkdir()
        try:
            with duckdb.connect() as c:
                c.execute('''CREATE TABLE notes_base AS SELECT noteId,
                    'clean '||noteId AS summary_clean, 'en' AS lang,
                    make_timestamptz(1700000000000000) AS createdAt,
                    noteId<>'C' AS use_for_topics, noteId<>'C' AS status_observed
                    FROM (VALUES ('A'),('B'),('C'),('D'),('E'),('F')) n(noteId);
                    CREATE TABLE ratings_labeled(noteId VARCHAR,raterParticipantId VARCHAR,
                      createdAtMillis BIGINT,helpfulnessLevel VARCHAR,integration_key_state VARCHAR,
                      _source_row BIGINT,extra VARCHAR);
                    INSERT INTO ratings_labeled VALUES
                    ('A','a1',1700003600000,'HELPFUL','usable',1,'first'),
                    ('A','a2',1700864000000,'HELPFUL','usable',2,'second'),
                    ('B','b1',1700003600000,'NOT_HELPFUL','usable',3,'third'),
                    ('D','d1',NULL,NULL,'usable',4,'missing time and label'),
                    ('E','e1',1699996400000,'NOT_HELPFUL','usable',5,'negative interval'),
                    ('F','f1',1700003600000,'HELPFUL','repeated_key',6,'repeat 1'),
                    ('F','f1',1700007200000,'HELPFUL','repeated_key',7,'repeat 2'),
                    ('orphan','z',1700003600000,'HELPFUL','usable',8,'not a supplied Note')''')
                if provenance:
                    c.execute("ALTER TABLE ratings_labeled ADD COLUMN _source_file VARCHAR DEFAULT 'source.zip'")
                    c.execute("ALTER TABLE ratings_labeled ADD COLUMN _source_member VARCHAR DEFAULT 'source.tsv'")
                    if provenance=='duplicate':
                        c.execute('UPDATE ratings_labeled SET _source_row=6 WHERE _source_row=7')
                build.partition_sources(c,out,3)
                work=out/'staging' if use_staging else None
                stats=[build.build_bucket(c,out,b,work) for b in range(3)]
                if provenance=='unique':
                    self.assertTrue(all(s['rating_validation_method']=='unique_provenance_full_outer_join_all_fields' for s in stats))
                if provenance=='duplicate':
                    self.assertTrue(any(s['rating_validation_method']=='exact_multiset_all_fields' for s in stats))
                self.assertEqual(build.build_bucket(c,out,0,work),stats[0])
                base={'counts':dict(notes=6,ratings=8,rating_rows_without_notes=1,
                    notes_without_source_ratings=1,notes_with_status=5,
                    notes_without_status=1,notes_with_source_ratings=5)}
                result=build.finish(c,out,3,stats,base,['noteId','summary_clean','lang','createdAt','use_for_topics'],work)
                self.assertEqual(result['counts']['rows'],8)
                self.assertTrue(all(x['pass'] for x in result['checks']))
                self.assertEqual(c.execute("SELECT rating_observed,rating_noteId,rating_helpfulnessLevel,rating_time_state FROM detail WHERE noteId='C'").fetchone(),(False,None,None,'no_rating'))
                self.assertEqual(c.execute("SELECT hours_since_note_creation,rating_before_note_flag FROM detail WHERE noteId='E'").fetchone(),(-1.0,True))
                self.assertEqual(c.execute("SELECT rating_observed,rating_helpfulness_level_valid,rating_time_state FROM detail WHERE noteId='D'").fetchone(),(True,False,'missing'))
                self.assertEqual(c.execute("SELECT count(*) FROM detail WHERE noteId='F' AND NOT rating_key_usable").fetchone()[0],2)
            if use_staging:
                (work/build.FILE_NAME).rename(out/build.FILE_NAME)
                with duckdb.connect() as fresh:
                    self.assertEqual(fresh.execute('SELECT count(*) FROM read_parquet(?)',[str(out/build.FILE_NAME)]).fetchone()[0],8)
        finally:
            if out.resolve().parent!=root.resolve(): raise ValueError('Unsafe cleanup path')
            shutil.rmtree(out)


if __name__=='__main__': unittest.main()
