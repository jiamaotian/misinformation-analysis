#!/usr/bin/env python3
"""Independent saved-output checks against supplied Parquets; no mutations."""
from pathlib import Path
import duckdb
from run_final_analysis import ROOT, FEEDS, REQUEST_CUTOFF, sqlstr

out=ROOT/'final-analysis/outputs'
assert not (out/'_INCOMPLETE').exists(), 'Incomplete run'
c=duckdb.connect();c.execute("SET TimeZone='UTC'");c.execute("SET memory_limit='2GB'");c.execute('SET threads=4')
for name in ['requests_dashboard','notes_dashboard']:
    c.execute(f'CREATE VIEW {name} AS SELECT * FROM read_parquet({sqlstr(out/(name+".parquet"))})')
c.execute(f"CREATE VIEW topic_summary AS SELECT * FROM read_csv_auto({sqlstr(out/'topic_summary.csv')})")
c.execute(f"CREATE VIEW weeks AS SELECT * FROM read_csv_auto({sqlstr(out/'requests_weekly_check.csv')})")
# Different algorithm: raw epoch millis + grouped MIN of (time, ID) structs,
# independently verifies production's existing UTC fields + window row_number choice.
r=ROOT/'data/dashboard_handoff/Euan_Validation/batSignals-00000.parquet'
n=ROOT/'data/dashboard_handoff/Notes_Join/notes_integrated.parquet'
rc='TIMESTAMPTZ '+sqlstr(REQUEST_CUTOFF)
parts=[f"SELECT tweetId tweet_id,{sqlstr(feed)} feed,to_timestamp({col}/1000.0) eligible_at FROM read_parquet({sqlstr(r)}) WHERE {col}>0 AND to_timestamp({col}/1000.0)<={rc}" for feed,col in FEEDS.items()]
c.execute('CREATE VIEW raw_eligibility AS '+' UNION ALL '.join(parts))
c.execute(f"""CREATE TEMP TABLE independently_matched AS
 SELECT e.tweet_id,e.feed,e.eligible_at,
   min(CASE WHEN n.noteId IS NOT NULL THEN struct_pack(at_utc:=n.createdAt,id:=n.noteId) END) first_note
 FROM raw_eligibility e LEFT JOIN read_parquet({sqlstr(n)}) n
 ON e.tweet_id=n.tweetId AND trim(n.tweetId)<>''
 AND n.createdAt>=e.eligible_at AND n.createdAt<=e.eligible_at+INTERVAL 7 DAY AND n.createdAt<={rc}
 GROUP BY 1,2,3""")
expected=f"""SELECT tweet_id,feed,eligible_at,first_note.id note_id,first_note.at_utc note_time,
 CASE WHEN eligible_at+INTERVAL 7 DAY<={rc} THEN first_note IS NOT NULL END covered FROM independently_matched"""
actual="SELECT tweet_id,feed,eligible_at_utc,first_qualifying_note_id,first_qualifying_note_at_utc,covered_within_7d FROM requests_dashboard"
assert c.execute(f'SELECT count(*) FROM (({expected} EXCEPT {actual}) UNION ALL ({actual} EXCEPT {expected}))').fetchone()[0]==0
print('PASS: Every Requests row, earliest Note, tie-break and coverage independently reproduced from source files.')
checks=c.execute('''SELECT s.topic FROM topic_summary s JOIN (
 SELECT topic,count(*) n,sum(helpful_count) h,sum(valid_helpfulness_count) v,
 count(first_status_within_7d) d,count(*) FILTER(WHERE first_status_within_7d) k,
 median(hours_to_first_status) FILTER(WHERE first_status_within_7d) med
 FROM notes_dashboard GROUP BY topic) n USING(topic)
 WHERE s.notes<>n.n OR s.helpful_count<>n.h OR s.valid_helpfulness_count<>n.v
 OR s.completion_denominator<>n.d OR s.completed_within_7d<>n.k
 OR abs(s.helpful_share-n.h::DOUBLE/nullif(n.v,0))>1e-12
 OR abs(s.completion_rate_7d-n.k::DOUBLE/nullif(n.d,0))>1e-12
 OR s.median_hours_completed_7d IS DISTINCT FROM n.med''').fetchall()
assert not checks, checks
print('PASS: Every Topic count, pooled share, completion fraction and completed-only median matches saved CSV.')
assert c.execute('''SELECT count(*) FROM weeks WHERE
 cohort_posts<>eligible_posts+incomplete_followup_posts OR
 eligible_posts<>covered_posts+no_qualifying_note_posts OR
 (eligible_posts=0 AND coverage_rate IS NOT NULL) OR
 (eligible_posts>0 AND abs(coverage_rate-covered_posts::DOUBLE/eligible_posts)>1e-12)''').fetchone()[0]==0
print('PASS: Weekly fractions use weighted totals and NULL for zero denominators.')
