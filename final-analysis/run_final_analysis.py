#!/usr/bin/env python3
"""Final-round dashboard handoff. Run from any directory; DuckDB >=1.5 required.
No raw cleaning, classification, or Ratings/Status join is rebuilt.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, hashlib, json, zipfile, xml.etree.ElementTree as ET
import duckdb

ROOT = Path(__file__).resolve().parents[1]
FEEDS = {'Standard':'noteRequestFeedEligibleAtMillis','Small':'apiSmallFeedEligibleAtMillis',
         'Large':'apiLargeFeedEligibleAtMillis','XL':'apiXlFeedEligibleAtMillis'}
REQUEST_CUTOFF = '2026-09-30 04:01:00+00'
LABELS = "('CURRENTLY_RATED_HELPFUL','CURRENTLY_RATED_NOT_HELPFUL')"

def sqlstr(x): return "'" + str(x).replace("'", "''") + "'"
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''): h.update(b)
    return h.hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output-dir',type=Path,default=ROOT/'final-analysis/outputs');args=ap.parse_args()
    out=args.output_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'_INCOMPLETE').write_text('Run in progress; do not consume outputs.\n')
    c=duckdb.connect();c.execute("SET TimeZone='UTC'");c.execute("SET memory_limit='2GB'");c.execute('SET threads=4')
    c.execute(f"SET temp_directory={sqlstr(out/'duckdb_tmp')}")
    audit={}; gates=[]; generated=datetime.now(timezone.utc).isoformat()
    def rows(q):
        r=c.execute(q);cols=[x[0] for x in r.description];return [dict(zip(cols,x)) for x in r.fetchall()]
    def record(k,q):
        audit[k]=rows(q);return audit[k]
    def gate(name,value):
        gates.append({'check':name,'passed':bool(value)})
        if not value: raise RuntimeError('Validation failed: '+name)
    def copy(q,name,fmt='PARQUET'):
        opts="FORMAT PARQUET, COMPRESSION ZSTD" if fmt=='PARQUET' else "FORMAT CSV, HEADER TRUE"
        c.execute(f"COPY ({q}) TO {sqlstr(out/name)} ({opts})")
    sources={'n':ROOT/'data/dashboard_handoff/Notes_Join/notes_integrated.parquet',
             't':ROOT/'data/dashboard_handoff/Topic Classification/note_topics_v1.parquet',
             'r':ROOT/'data/dashboard_handoff/Euan_Validation/batSignals-00000.parquet'}
    manifest={}
    for name,p in sources.items():
        c.execute(f'CREATE VIEW {name} AS SELECT * FROM read_parquet({sqlstr(p)})')
        schema=rows(f'DESCRIBE {name}')
        manifest[name]={'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p),'schema':schema}
        key='tweetId' if name=='r' else 'noteId'
        a=record(name+'_identity',f"SELECT count(*) rows,count(DISTINCT {key}) distinct_ids,count(*) FILTER(WHERE {key} IS NULL OR trim({key})='') invalid_ids FROM {name}")[0]
        gate(name+' unique nonblank string IDs',a['rows']==a['distinct_ids'] and a['invalid_ids']==0 and next(x for x in schema if x['column_name']==key)['column_type']=='VARCHAR')
    print('Source IDs, schemas and fingerprints checked',flush=True)
    # Documentary evidence is extracted losslessly by paragraph, without modifying the Word file.
    doc=ROOT/'data/dashboard_handoff/Euan_Validation/Data Validation Ratings, Status History & Requests.docx'
    xml=ET.fromstring(zipfile.ZipFile(doc).read('word/document.xml')); ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    text='\n'.join(''.join(t.text or '' for t in p.iter(ns+'t')) for p in xml.iter(ns+'p'))
    (out/'euan_validation_extracted.txt').write_text(text)
    manifest['validation_report']={'path':str(doc),'sha256':digest(doc)}
    record('topic_scope',"SELECT topic_status,topic,count(*) notes FROM t GROUP BY ALL ORDER BY 1,2")
    record('mapping_versions',"SELECT mapping_version,count(*) notes FROM t GROUP BY 1")
    match=record('topic_join',"SELECT count(*) joined_rows,count(*) FILTER(WHERE t.noteId IS NULL) notes_without_mapping FROM n LEFT JOIN t USING(noteId)")[0]
    extra=record('mapping_without_note',"SELECT count(*) rows FROM t ANTI JOIN n USING(noteId)")[0]['rows']
    gate('Topic join exact one-to-one ID set',match['joined_rows']==audit['n_identity'][0]['rows'] and match['notes_without_mapping']==0 and extra==0)
    gate('Classified topics nonblank',c.execute("SELECT count(*) FROM t WHERE topic_status='classified' AND (topic IS NULL OR trim(topic)='')").fetchone()[0]==0)
    record('notes_range',"""SELECT min(createdAt) min_created,max(createdAt) max_created,
      count(*) FILTER(WHERE createdAt IS NULL OR epoch_ms(createdAt)<=0) invalid_created,
      count(*) FILTER(WHERE tweetId IS NULL OR trim(tweetId)='') unusable_tweet_ids,
      count(DISTINCT nullif(trim(tweetId),'')) distinct_tweets,
      count(*) FILTER(WHERE status_observed) status_matched,
      count(*) FILTER(WHERE ratings_observed) ratings_matched,
      min(first_rating_at_ms) first_rating_ms,max(last_rating_at_ms) last_rating_ms FROM n""")
    record('scoring_runs',"""SELECT status_timestampMinuteOfFinalScoringOutput scoring_minute,
      to_timestamp(status_timestampMinuteOfFinalScoringOutput*60) scoring_utc,count(*) notes
      FROM n WHERE status_observed GROUP BY 1 ORDER BY 1""")
    runs=audit['scoring_runs'];gate('One positive scoring-run minute on matched Status',len(runs)==1 and (runs[0]['scoring_minute'] or 0)>0)
    status_cutoff=runs[0]['scoring_utc'].isoformat(); sc=f'TIMESTAMPTZ {sqlstr(status_cutoff)}';rc=f'TIMESTAMPTZ {sqlstr(REQUEST_CUTOFF)}'
    # Strict lower bound of scoring minute; event timestamps do not establish snapshot completeness.
    record('status_lock_evidence',"SELECT status_lockedStatus locked_status,count(*) notes FROM n WHERE status_observed AND status_firstNonNMRStatus IS NULL AND status_currentStatus='NEEDS_MORE_RATINGS' GROUP BY 1")
    record('status_label_time_pairs',"""SELECT status_firstNonNMRStatus first_status,status_currentStatus current_status,
      status_timestampMillisOfFirstNonNMRStatus_utc IS NOT NULL first_time_present,count(*) notes FROM n GROUP BY ALL""")
    record('status_time_audit',f"""SELECT count(*) FILTER(WHERE status_observed AND status_creation_time_matches IS NOT TRUE) creation_mismatch_or_unknown,
      count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus<=0) first_raw_nonpositive,
      count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus_utc<createdAt) first_before_creation,
      count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus_utc>{sc}) first_after_cutoff,
      count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus_utc=createdAt+INTERVAL 7 DAY) first_exact_7d,
      count(*) FILTER(WHERE createdAt+INTERVAL 7 DAY={sc}) maturity_exact_7d,
      count(*) FILTER(WHERE status_timestampMillisOfCurrentStatus_utc>{sc}) current_after_cutoff,
      max(status_timestampMillisOfMostRecentStatusChange_utc) max_status_change,
      max(status_timestampMillisOfFirstNonNMRStatus_utc) max_first_status,
      count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus>0 AND
       status_timestampMillisOfFirstNonNMRStatus_utc IS DISTINCT FROM to_timestamp(status_timestampMillisOfFirstNonNMRStatus/1000.0)) first_ms_utc_mismatch,
      count(*) FILTER(WHERE createdAt>{sc}) notes_after_status_cutoff,
      count(*) FILTER(WHERE createdAt>{rc}) notes_after_request_cutoff FROM n""")
    rat=record('rating_reconciliation',"""SELECT
      count(*) FILTER(WHERE valid_helpfulness_count IS DISTINCT FROM helpful_count+somewhat_helpful_count+not_helpful_count) valid_mismatch,
      count(*) FILTER(WHERE rating_count IS DISTINCT FROM valid_helpfulness_count+missing_helpfulness_count+unknown_helpfulness_count) usable_mismatch,
      count(*) FILTER(WHERE source_rating_count IS DISTINCT FROM rating_count+excluded_rating_count) source_mismatch,
      count(*) FILTER(WHERE excluded_rating_count IS DISTINCT FROM repeated_key_rating_count+missing_key_rating_count) excluded_mismatch,
      count(*) FILTER(WHERE least(source_rating_count,rating_count,helpful_count,somewhat_helpful_count,not_helpful_count,valid_helpfulness_count,missing_helpfulness_count,unknown_helpfulness_count,excluded_rating_count)<0) negative_counts,
      sum(source_rating_count) source_ratings,sum(rating_count) usable_ratings,sum(helpful_count) helpful,
      sum(somewhat_helpful_count) somewhat_helpful,sum(not_helpful_count) not_helpful,
      sum(valid_helpfulness_count) valid,sum(missing_helpfulness_count) missing,sum(unknown_helpfulness_count) unknown,
      count(*) FILTER(WHERE first_rating_at_ms<epoch_ms(createdAt)) first_rating_before_note,
      count(*) FILTER(WHERE last_rating_at_ms>1790740907000) last_rating_after_documented_second
      FROM n""")[0]
    gate('Per-note and total Rating identities',all(rat[x]==0 for x in ['valid_mismatch','usable_mismatch','source_mismatch','excluded_mismatch','negative_counts']))
    unions=[]
    for feed,col in FEEDS.items():
        record(feed+'_eligibility_source',f"""SELECT count(*) rows,
          count(*) FILTER(WHERE {col} IS NULL) missing,
          count(*) FILTER(WHERE {col}=0) zero,count(*) FILTER(WHERE {col}<0) negative,
          count(*) FILTER(WHERE {col}>0) positive,
          count(*) FILTER(WHERE {col}>0 AND {col}_utc IS NULL) positive_missing_utc,
          count(*) FILTER(WHERE {col}>0 AND {col}_utc IS DISTINCT FROM to_timestamp({col}/1000.0)) ms_utc_mismatch,
          count(*) FILTER(WHERE {col}>0 AND {col}_utc>{rc}) after_cutoff,
          min({col}_utc) min_eligible,max({col}_utc) max_eligible FROM r""")
        gate(feed+' eligibility UTC conversion',audit[feed+'_eligibility_source'][0]['positive_missing_utc']==0 and audit[feed+'_eligibility_source'][0]['ms_utc_mismatch']==0)
        record(feed+'_eligibility_states',f'SELECT {col}_state state,count(*) rows FROM r GROUP BY 1')
        unions.append(f"SELECT tweetId tweet_id,{sqlstr(feed)} feed,{col}_utc eligible_at_utc FROM r WHERE {col}>0 AND {col}_utc IS NOT NULL")
    c.execute('CREATE TEMP TABLE eligibility_all AS '+' UNION ALL '.join(unions))
    gate('Unique tweet x feed eligibility events',c.execute('SELECT count(*)-count(DISTINCT (tweet_id,feed)) FROM eligibility_all').fetchone()[0]==0)
    (out/'preflight_audit.json').write_text(json.dumps(audit,default=str,indent=2))
    print('Full preflight complete; calculating metrics',flush=True)
    # Project only needed columns; full supplied Notes, no Topic / language filter.
    c.execute("CREATE TEMP TABLE note_events AS SELECT noteId note_id,tweetId tweet_id,createdAt note_at FROM n WHERE tweetId IS NOT NULL AND trim(tweetId)<>'' AND createdAt IS NOT NULL AND epoch_ms(createdAt)>0")
    c.execute(f'CREATE TEMP TABLE eligible AS SELECT * FROM eligibility_all WHERE eligible_at_utc<={rc}')
    # Audit all candidate note pairs. These overlapping pair counts are not request-level exclusions.
    record('request_note_pair_audit',f"""SELECT count(*) matched_note_pairs,
       count(*) FILTER(WHERE n.createdAt IS NULL OR epoch_ms(n.createdAt)<=0) unusable_note_time_pairs,
       count(*) FILTER(WHERE n.createdAt<e.eligible_at_utc) before_eligibility_pairs,
       count(*) FILTER(WHERE n.createdAt>e.eligible_at_utc+INTERVAL 7 DAY) after_7d_pairs,
       count(*) FILTER(WHERE n.createdAt>{rc}) after_cutoff_pairs,
       count(*) FILTER(WHERE n.createdAt=e.eligible_at_utc) exact_start_pairs,
       count(*) FILTER(WHERE n.createdAt=e.eligible_at_utc+INTERVAL 7 DAY) exact_end_pairs
       FROM eligible e JOIN n ON n.tweetId=e.tweet_id""")
    record('requests_without_any_supplied_note',"SELECT feed,count(*) posts FROM eligible e ANTI JOIN note_events n ON e.tweet_id=n.tweet_id GROUP BY 1")
    c.execute(f"""CREATE TEMP TABLE first_notes AS SELECT e.tweet_id,e.feed,n.note_id,n.note_at,
       row_number() OVER(PARTITION BY e.tweet_id,e.feed ORDER BY n.note_at,n.note_id) rn
       FROM eligible e JOIN note_events n ON e.tweet_id=n.tweet_id
       AND n.note_at BETWEEN e.eligible_at_utc AND e.eligible_at_utc+INTERVAL 7 DAY
       AND n.note_at<={rc}""")
    c.execute(f"""CREATE TEMP TABLE requests_dashboard AS
       SELECT e.*,CAST(eligible_at_utc AS DATE) eligibility_date_utc,
       CAST(date_trunc('week',eligible_at_utc) AS DATE) eligibility_week_utc,
       {rc} snapshot_cutoff_utc,7::INTEGER observation_window_days,
       eligible_at_utc+INTERVAL 7 DAY<={rc} has_complete_7d_followup,
       n.note_id first_qualifying_note_id,n.note_at first_qualifying_note_at_utc,
       CASE WHEN eligible_at_utc+INTERVAL 7 DAY<={rc} THEN n.note_id IS NOT NULL END covered_within_7d,
       CASE WHEN eligible_at_utc+INTERVAL 7 DAY<={rc} AND n.note_id IS NOT NULL
        THEN epoch(n.note_at-eligible_at_utc)/3600 END hours_to_first_note
       FROM eligible e LEFT JOIN first_notes n ON e.tweet_id=n.tweet_id AND e.feed=n.feed AND n.rn=1""")
    copy('SELECT * FROM requests_dashboard ORDER BY feed,eligible_at_utc,tweet_id','requests_dashboard.parquet')
    # A supported still-NMR snapshot must contain no contradictory first/latest/lock evidence.
    c.execute(f"""CREATE TEMP TABLE notes_base AS SELECT
       n.noteId note_id,n.createdAt note_created_at_utc,t.topic,t.topic_status,t.mapping_version topic_mapping_version,
       n.lang language,n.ratings_observed,n.rating_count usable_rating_count,
       n.helpful_count,n.somewhat_helpful_count,n.not_helpful_count,n.valid_helpfulness_count,
       n.missing_helpfulness_count,n.unknown_helpfulness_count,n.source_rating_count,n.excluded_rating_count,
       n.status_observed,n.status_creation_time_matches,n.status_firstNonNMRStatus first_non_nmr_status,
       n.status_timestampMillisOfFirstNonNMRStatus_utc first_non_nmr_at_utc,
       n.status_currentStatus current_status,n.status_timestampMillisOfCurrentStatus_utc current_status_at_utc,
       n.status_timestampMinuteOfFinalScoringOutput scoring_run_epoch_minute,
       CASE WHEN NOT n.status_observed THEN 'no_status_record'
        WHEN n.createdAt IS NULL OR epoch_ms(n.createdAt)<=0 THEN 'invalid_note_creation'
        WHEN n.status_creation_time_matches IS NOT TRUE THEN 'creation_mismatch_or_unknown'
        WHEN n.createdAt>{sc} THEN 'note_after_status_cutoff'
        WHEN n.status_timestampMinuteOfFinalScoringOutput IS NULL THEN 'missing_scoring_run'
        WHEN n.status_firstNonNMRStatus IN {LABELS}
         AND n.status_timestampMillisOfFirstNonNMRStatus>0
         AND n.status_timestampMillisOfFirstNonNMRStatus_utc>=n.createdAt
         AND n.status_timestampMillisOfFirstNonNMRStatus_utc<={sc}
         AND n.status_timestampMillisOfFirstNonNMRStatus_utc=to_timestamp(n.status_timestampMillisOfFirstNonNMRStatus/1000.0)
         THEN 'valid_first_event'
        WHEN n.status_firstNonNMRStatus IS NULL
         AND (n.status_timestampMillisOfFirstNonNMRStatus IS NULL OR n.status_timestampMillisOfFirstNonNMRStatus<=0)
         AND n.status_timestampMillisOfFirstNonNMRStatus_utc IS NULL
         AND n.status_currentStatus='NEEDS_MORE_RATINGS'
         AND n.status_timestampMillisOfCurrentStatus_utc BETWEEN n.createdAt AND {sc}
         AND n.status_mostRecentNonNMRStatus IS NULL
         AND n.status_timestampMillisOfLatestNonNMRStatus_utc IS NULL
         AND (n.status_lockedStatus IS NULL OR n.status_lockedStatus='NEEDS_MORE_RATINGS')
         AND (n.status_timestampMillisOfStatusLock_utc IS NULL OR n.status_timestampMillisOfStatusLock_utc<={sc})
         THEN 'supported_still_nmr'
        ELSE 'inconsistent_or_unusable_history' END status_history_reason
       FROM n JOIN t USING(noteId) WHERE t.topic_status='classified' AND t.topic IS NOT NULL AND trim(t.topic)<>''""")
    c.execute(f"""CREATE TEMP TABLE notes_dashboard AS WITH flags AS (
       SELECT *, status_history_reason IN ('valid_first_event','supported_still_nmr') status_history_usable,
       coalesce(epoch_ms(note_created_at_utc)>0 AND note_created_at_utc+INTERVAL 7 DAY<={sc},false) has_complete_7d_followup
       FROM notes_base)
       SELECT *,CASE WHEN status_history_usable AND has_complete_7d_followup
          THEN status_history_reason='valid_first_event' AND first_non_nmr_at_utc<=note_created_at_utc+INTERVAL 7 DAY
          END first_status_within_7d,
       CASE WHEN status_history_reason='valid_first_event' THEN epoch(first_non_nmr_at_utc-note_created_at_utc)/3600 END hours_to_first_status,
       {sc} snapshot_cutoff_utc,{sc} status_snapshot_cutoff_utc,
       NULL::TIMESTAMPTZ notes_snapshot_cutoff_utc,NULL::TIMESTAMPTZ ratings_snapshot_cutoff_utc,
       TIMESTAMPTZ '2026-09-30 04:01:33.534+00' notes_latest_observed_at_utc,
       TIMESTAMPTZ '2026-09-30 04:01:47.205+00' ratings_latest_observed_at_utc,
       7::INTEGER observation_window_days FROM flags""")
    copy('SELECT * FROM notes_dashboard ORDER BY topic,note_created_at_utc,note_id','notes_dashboard.parquet')
    topic_query="""SELECT topic,count(*) notes,count(*)::DOUBLE/(SELECT count(*) FROM notes_dashboard) classified_note_share,
      count(*) FILTER(WHERE ratings_observed) notes_with_source_ratings,
      count(*) FILTER(WHERE NOT ratings_observed) notes_without_source_ratings,
      count(*) FILTER(WHERE ratings_observed AND usable_rating_count=0) source_but_no_usable_ratings,
      count(*) FILTER(WHERE usable_rating_count>0) notes_with_usable_ratings,
      count(*) FILTER(WHERE usable_rating_count=0) notes_without_usable_ratings,
      count(*) FILTER(WHERE usable_rating_count>0)::DOUBLE/count(*) rating_coverage_rate,
      count(*) FILTER(WHERE valid_helpfulness_count>0) notes_with_valid_ratings,
      count(*) FILTER(WHERE valid_helpfulness_count=0) notes_without_valid_ratings,
      sum(usable_rating_count) usable_rating_count,sum(helpful_count) helpful_count,
      sum(somewhat_helpful_count) somewhat_helpful_count,sum(not_helpful_count) not_helpful_count,
      sum(valid_helpfulness_count) valid_helpfulness_count,sum(missing_helpfulness_count) missing_helpfulness_count,
      sum(unknown_helpfulness_count) unknown_helpfulness_count,
      sum(helpful_count)::DOUBLE/nullif(sum(valid_helpfulness_count),0) helpful_share,
      count(*) FILTER(WHERE status_observed) notes_with_status,
      count(*) FILTER(WHERE NOT status_observed) notes_without_status,
      count(*) FILTER(WHERE status_history_usable) usable_status_histories,
      count(*) FILTER(WHERE NOT status_history_usable) unusable_status_histories,
      count(*) FILTER(WHERE has_complete_7d_followup) mature_notes,
      count(*) FILTER(WHERE NOT has_complete_7d_followup) incomplete_followup_notes,
      count(*) FILTER(WHERE first_status_within_7d IS NOT NULL) completion_denominator,
      count(*) FILTER(WHERE first_status_within_7d) completed_within_7d,
      count(*) FILTER(WHERE first_status_within_7d=false) not_completed_within_7d,
      count(*) FILTER(WHERE first_status_within_7d IS NULL) undetermined_or_immature,
      count(*) FILTER(WHERE first_status_within_7d)::DOUBLE/nullif(count(first_status_within_7d),0) completion_rate_7d,
      median(hours_to_first_status) FILTER(WHERE first_status_within_7d) median_hours_completed_7d,
      quantile_cont(hours_to_first_status,.25) FILTER(WHERE first_status_within_7d) p25_hours_completed_7d,
      quantile_cont(hours_to_first_status,.75) FILTER(WHERE first_status_within_7d) p75_hours_completed_7d
      FROM notes_dashboard GROUP BY topic ORDER BY notes DESC"""
    copy(topic_query,'topic_summary.csv','CSV')
    copy("SELECT CAST(n.createdAt AS DATE) note_created_date_utc,t.topic_status,count(*) notes FROM n JOIN t USING(noteId) GROUP BY 1,2 ORDER BY 1,2",'notes_scope_daily.csv','CSV')
    audit['topic_summary']=rows(topic_query)
    record('classified_status_reasons','SELECT status_history_reason,count(*) notes FROM notes_dashboard GROUP BY 1')
    record('requests_summary',"""SELECT feed,count(*) cohort_posts,
      count(*) FILTER(WHERE has_complete_7d_followup) eligible_posts,
      count(*) FILTER(WHERE NOT has_complete_7d_followup) incomplete_followup_posts,
      count(*) FILTER(WHERE covered_within_7d) covered_posts,
      count(*) FILTER(WHERE covered_within_7d=false) no_qualifying_note_posts,
      count(*) FILTER(WHERE covered_within_7d)::DOUBLE/nullif(count(covered_within_7d),0) coverage_rate
      FROM requests_dashboard GROUP BY 1 ORDER BY 1""")
    # Calendar-complete grid: seven daily positions for every week and Feed, including zero denominators.
    c.execute("""CREATE TEMP TABLE daily_counts AS SELECT feed,eligibility_date_utc d,count(*) cohort_posts,
      count(*) FILTER(WHERE has_complete_7d_followup) eligible_posts,
      count(*) FILTER(WHERE NOT has_complete_7d_followup) incomplete_followup_posts,
      count(*) FILTER(WHERE covered_within_7d) covered_posts,
      count(*) FILTER(WHERE covered_within_7d=false) no_qualifying_note_posts
      FROM requests_dashboard GROUP BY 1,2""")
    c.execute(f"""CREATE TEMP TABLE daily_check AS WITH grid AS (
      SELECT f.feed,CAST(d AS DATE) eligibility_date_utc FROM (SELECT DISTINCT feed FROM eligible) f,
      generate_series((SELECT date_trunc('week',min(eligible_at_utc)) FROM eligible),
       date_trunc('week',{rc})+INTERVAL 6 DAY,INTERVAL 1 DAY) s(d))
      SELECT g.*,CAST(date_trunc('week',g.eligibility_date_utc) AS DATE) eligibility_week_utc,
      g.eligibility_date_utc>CAST({rc} AS DATE) outside_snapshot_date,
      g.eligibility_date_utc=CAST({rc} AS DATE) partial_snapshot_day,
      coalesce(d.cohort_posts,0) cohort_posts,coalesce(d.eligible_posts,0) eligible_posts,
      coalesce(d.incomplete_followup_posts,0) incomplete_followup_posts,
      coalesce(d.covered_posts,0) covered_posts,coalesce(d.no_qualifying_note_posts,0) no_qualifying_note_posts,
      d.covered_posts::DOUBLE/nullif(d.eligible_posts,0) coverage_rate
      FROM grid g LEFT JOIN daily_counts d ON g.feed=d.feed AND g.eligibility_date_utc=d.d""")
    copy('SELECT * FROM daily_check ORDER BY feed,eligibility_date_utc','requests_daily_check.csv','CSV')
    weekly=f"""SELECT feed,eligibility_week_utc,eligibility_week_utc+6 week_end_date_utc,
      eligibility_week_utc+INTERVAL 7 DAY>{rc} partial_calendar_week,
      eligibility_week_utc BETWEEN CAST(date_trunc('week',{rc})-INTERVAL 21 DAY AS DATE)
       AND CAST(date_trunc('week',{rc}) AS DATE) default_four_weeks,
      sum(cohort_posts) cohort_posts,sum(eligible_posts) eligible_posts,
      sum(incomplete_followup_posts) incomplete_followup_posts,sum(covered_posts) covered_posts,
      sum(no_qualifying_note_posts) no_qualifying_note_posts,
      sum(covered_posts)::DOUBLE/nullif(sum(eligible_posts),0) coverage_rate
      FROM daily_check GROUP BY feed,eligibility_week_utc ORDER BY feed,eligibility_week_utc"""
    c.execute('CREATE TEMP TABLE weekly_check AS '+weekly)
    copy('SELECT * FROM weekly_check ORDER BY feed,eligibility_week_utc','requests_weekly_check.csv','CSV')
    print('Dashboard datasets and summaries written; validating saved files',flush=True)
    # Independent reopened outputs and aggregate reconciliation, rather than only trusting in-memory tables.
    v=duckdb.connect();v.execute("SET TimeZone='UTC'")
    for table in ['requests_dashboard','notes_dashboard']:
        v.execute(f'CREATE VIEW {table} AS SELECT * FROM read_parquet({sqlstr(out/(table+".parquet"))})')
        expected=c.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        gate(table+' saved row count',v.execute(f'SELECT count(*) FROM {table}').fetchone()[0]==expected)
    gate('Request output unique keys',v.execute('SELECT count(*)=count(DISTINCT (tweet_id,feed)) FROM requests_dashboard').fetchone()[0])
    gate('Note output unique keys',v.execute('SELECT count(*)=count(DISTINCT note_id) FROM notes_dashboard').fetchone()[0])
    gate('Classified counts reconcile',v.execute('SELECT count(*) FROM notes_dashboard').fetchone()[0]==c.execute("SELECT count(*) FROM t WHERE topic_status='classified'").fetchone()[0])
    gate('Request left join preserves every eligible post',v.execute('SELECT count(*) FROM requests_dashboard').fetchone()[0]==c.execute('SELECT count(*) FROM eligible').fetchone()[0])
    gate('Request NULL and duration policy',v.execute("""SELECT count(*)=0 FROM requests_dashboard WHERE
      (NOT has_complete_7d_followup AND (covered_within_7d IS NOT NULL OR hours_to_first_note IS NOT NULL)) OR
      (covered_within_7d AND (first_qualifying_note_at_utc<eligible_at_utc OR first_qualifying_note_at_utc>eligible_at_utc+INTERVAL 7 DAY OR first_qualifying_note_at_utc>snapshot_cutoff_utc OR hours_to_first_note NOT BETWEEN 0 AND 168)) OR
      (covered_within_7d=false AND first_qualifying_note_id IS NOT NULL)""").fetchone()[0])
    gate('Status NULL and duration policy',v.execute("""SELECT count(*)=0 FROM notes_dashboard WHERE
      ((NOT status_history_usable OR NOT has_complete_7d_followup) AND first_status_within_7d IS NOT NULL) OR
      (first_status_within_7d AND (hours_to_first_status IS NULL OR hours_to_first_status NOT BETWEEN 0 AND 168)) OR
      (hours_to_first_status<0)""").fetchone()[0])
    for level,name in [('daily','requests_daily_check.csv'),('weekly','requests_weekly_check.csv')]:
        v.execute(f'CREATE VIEW {level} AS SELECT * FROM read_csv_auto({sqlstr(out/name)},header=true)')
        for col,expr in [('cohort_posts','count(*)'),('eligible_posts','count(covered_within_7d)'),('covered_posts','count(*) FILTER(WHERE covered_within_7d)'),('no_qualifying_note_posts','count(*) FILTER(WHERE covered_within_7d=false)'),('incomplete_followup_posts','count(*) FILTER(WHERE NOT has_complete_7d_followup)')]:
            gate(level+' '+col+' reconciles per feed',v.execute(f"SELECT feed,sum({col}) FROM {level} GROUP BY 1 ORDER BY 1").fetchall()==v.execute(f'SELECT feed,{expr} FROM requests_dashboard GROUP BY 1 ORDER BY 1').fetchall())
    gate('Seven daily positions in every feed-week',v.execute('SELECT count(*) FROM (SELECT feed,eligibility_week_utc,count(*) n FROM daily GROUP BY 1,2 HAVING n<>7)').fetchone()[0]==0)
    gate('Every daily bucket sums to its weekly bucket',v.execute('''SELECT count(*) FROM (
      (SELECT feed,eligibility_week_utc,sum(cohort_posts),sum(eligible_posts),sum(covered_posts) FROM daily GROUP BY 1,2
       EXCEPT SELECT feed,eligibility_week_utc,cohort_posts,eligible_posts,covered_posts FROM weekly)
      UNION ALL
      (SELECT feed,eligibility_week_utc,cohort_posts,eligible_posts,covered_posts FROM weekly EXCEPT
       SELECT feed,eligibility_week_utc,sum(cohort_posts),sum(eligible_posts),sum(covered_posts) FROM daily GROUP BY 1,2))''').fetchone()[0]==0)
    v.execute(f'CREATE VIEW ts AS SELECT * FROM read_csv_auto({sqlstr(out/"topic_summary.csv")},header=true)')
    gate('Saved Topic count and Rating sums reconcile',v.execute('SELECT sum(notes),sum(usable_rating_count),sum(valid_helpfulness_count),sum(helpful_count),sum(completed_within_7d),sum(completion_denominator) FROM ts').fetchone()==v.execute('SELECT count(*),sum(usable_rating_count),sum(valid_helpfulness_count),sum(helpful_count),count(*) FILTER(WHERE first_status_within_7d),count(first_status_within_7d) FROM notes_dashboard').fetchone())
    gate('Daily scope preserves every supplied Note',v.execute(f"SELECT sum(notes) FROM read_csv_auto({sqlstr(out/'notes_scope_daily.csv')})").fetchone()[0]==audit['n_identity'][0]['rows'])
    record('notes_overall',"""SELECT count(*) notes,count(*) FILTER(WHERE usable_rating_count>0) rated_notes,
      sum(helpful_count)::DOUBLE/nullif(sum(valid_helpfulness_count),0) helpful_share,
      count(first_status_within_7d) completion_denominator,count(*) FILTER(WHERE first_status_within_7d) completed,
      count(*) FILTER(WHERE first_status_within_7d=false) not_completed,
      count(*) FILTER(WHERE first_status_within_7d)::DOUBLE/nullif(count(first_status_within_7d),0) completion_rate,
      median(hours_to_first_status) FILTER(WHERE first_status_within_7d) median_completed_hours FROM notes_dashboard""")
    # Minute-boundary sensitivity kept separate from the canonical conservative output.
    record('status_minute_boundary_sensitivity',f"""SELECT count(*) FILTER(WHERE status_timestampMillisOfFirstNonNMRStatus_utc>{sc} AND status_timestampMillisOfFirstNonNMRStatus_utc<{sc}+INTERVAL 1 MINUTE) first_events_in_scoring_minute,
      count(*) FILTER(WHERE status_timestampMillisOfCurrentStatus_utc>{sc} AND status_timestampMillisOfCurrentStatus_utc<{sc}+INTERVAL 1 MINUTE) current_events_in_scoring_minute FROM n""")
    inventory={}
    for name in ['requests_dashboard.parquet','notes_dashboard.parquet','topic_summary.csv','requests_weekly_check.csv','requests_daily_check.csv','notes_scope_daily.csv']:
        relation='read_parquet' if name.endswith('.parquet') else 'read_csv_auto'
        src=f'{relation}({sqlstr(out/name)})'
        inventory[name]={'path':str(out/name),'rows':c.execute(f'SELECT count(*) FROM {src}').fetchone()[0], 'columns':rows('DESCRIBE SELECT * FROM '+src)}
    manifest.update({'generated_at_utc':generated,'duckdb_version':duckdb.__version__,'analysis_version':'final-round-v1',
      'topic_mapping_versions':audit['mapping_versions'],'request_cutoff_utc':REQUEST_CUTOFF,'status_cutoff_utc':status_cutoff,
      'artifacts':inventory,'checks':gates})
    (out/'source_manifest.json').write_text(json.dumps(manifest,default=str,indent=2))
    (out/'validation_audit.json').write_text(json.dumps(audit,default=str,indent=2))
    write_docs(out,audit,manifest,status_cutoff,generated,gates)
    (out/'_INCOMPLETE').unlink()
    print(json.dumps({'checks_passed':len(gates),'requests':audit['requests_summary'],'notes':audit['notes_overall'],'output_dir':str(out)},default=str,indent=2))


def mdtable(data):
    if not data:
        return 'No records.\n'
    keys = list(data[0])
    return ('| ' + ' | '.join(keys) + ' |\n|' + '|'.join(['---'] * len(keys)) + '|\n'
            + '\n'.join('| ' + ' | '.join(str(r[k]) if r[k] is not None else 'NULL' for k in keys) + ' |' for r in data) + '\n')


def write_docs(out, a, m, sc, generated, gates):
    field_notes = {
        'tweet_id': 'r.tweetId, preserved as a string; exact match to the complete supplied n.tweetId. Blank IDs never match.',
        'feed': 'Four independent feeds; see source mapping below. Feeds overlap, so no deduplicated Overall is supplied.',
        'eligible_at_utc': 'Existing feed-specific _utc value for a positive source epoch-millisecond value. Full-data preflight verifies conversion equality.',
        'eligibility_date_utc': 'UTC calendar date of eligible_at_utc.',
        'eligibility_week_utc': 'UTC Monday date of the eligibility week.',
        'snapshot_cutoff_utc': 'Requests: Euan-recommended common cutoff. Notes: conservative Status cutoff; this is not a Ratings cutoff.',
        'observation_window_days': 'Fixed at 7. Other Requests windows require rerunning against all supplied Notes; do not extrapolate from the selected earliest event.',
        'has_complete_7d_followup': 'Cohort timestamp + 7 days <= the relevant cutoff. Missing or invalid Note creation times yield false and a separate history reason.',
        'first_qualifying_note_id': 'Earliest supplied Note with eligibility <= createdAt <= eligibility + 7 days and createdAt <= Requests cutoff. Ties use ascending string noteId. Observed events can be retained on immature rows.',
        'first_qualifying_note_at_utc': 'Creation timestamp of the selected qualifying Note; NULL if none was observed.',
        'covered_within_7d': 'Mature rows: true if a qualifying Note exists, otherwise false. Immature rows: NULL.',
        'hours_to_first_note': 'Only when covered_within_7d=true: elapsed seconds from eligibility to the first qualifying Note / 3600. Otherwise NULL.',
        'note_id': 'n.noteId string, matched one-to-one to t.noteId.',
        'note_created_at_utc': 'n.createdAt, the existing UTC TIMESTAMPTZ; no recleaning.',
        'topic': 't.topic; only nonblank substantive labels with topic_status=classified are included.',
        'topic_status': 't.topic_status; always classified in this output.',
        'topic_mapping_version': 't.mapping_version.',
        'language': 'n.lang; missing values are retained, with no language inference.',
        'usable_rating_count': 'n.rating_count; cumulative usable Rating rows in the supplied snapshot.',
        'first_non_nmr_status': 'n.status_firstNonNMRStatus; never substituted with current status.',
        'first_non_nmr_at_utc': 'n.status_timestampMillisOfFirstNonNMRStatus_utc, checked against the source epoch-millisecond value.',
        'status_history_usable': 'True when status_history_reason is valid_first_event or supported_still_nmr.',
        'status_history_reason': 'Mutually exclusive history-quality reason; detailed rules below.',
        'first_status_within_7d': 'Only mature, usable histories are evaluable. True for a valid first event by creation + 7 days; false for a known later event or supported still-NMR history; otherwise NULL.',
        'hours_to_first_status': 'Duration to a valid first event, which may exceed 168 hours. Completed-within-seven-days medians must filter first_status_within_7d=true.',
        'current_status': 'n.status_currentStatus, retained for auditing; not a substitute for first status.',
        'current_status_at_utc': 'n.status_timestampMillisOfCurrentStatus_utc, used to support still-NMR evaluation.',
        'scoring_run_epoch_minute': 'n.status_timestampMinuteOfFinalScoringOutput; epoch minutes, not milliseconds.',
        'status_snapshot_cutoff_utc': 'Start of the UTC scoring-run minute, used as a conservative cutoff. The second-level boundary awaits confirmation.',
        'notes_snapshot_cutoff_utc': 'NULL: independent exact snapshot metadata was not supplied. The latest creation event does not establish a snapshot cutoff.',
        'ratings_snapshot_cutoff_utc': 'NULL: the report says the files came from the same download, but supplies no exact snapshot-completion metadata.',
        'notes_latest_observed_at_utc': 'Maximum createdAt in all supplied Notes; an event maximum only.',
        'ratings_latest_observed_at_utc': 'Maximum last_rating_at_ms among matched Ratings in the integrated table; an event maximum only.',
    }
    for col in ['ratings_observed', 'status_observed', 'status_creation_time_matches', 'helpful_count',
                'somewhat_helpful_count', 'not_helpful_count', 'valid_helpfulness_count',
                'missing_helpfulness_count', 'unknown_helpfulness_count', 'source_rating_count', 'excluded_rating_count']:
        field_notes[col] = f'Directly reused from Julia\'s n.{col}. The original JOIN is not rebuilt; source missing-value and match semantics are preserved.'
    definitions = f'''# Dashboard Metric and Field Definitions

Generated at {generated}. Analysis version: final-round-v1. DuckDB: {m['duckdb_version']}. All timestamps use UTC; IDs remain strings. Program: `{ROOT / 'final-analysis/run_final_analysis.py'}`.

## Sources and cutoffs

Requests use the complete supplied `Euan_Validation/batSignals-00000.parquet`. Coverage is matched against Julia's complete supplied Notes file (3,137,735 rows), with no Topic, language, use_for_topics, or single-shard filter. This does not establish coverage of deleted or unsupplied platform Notes.

Requests cutoff: **{REQUEST_CUTOFF}**. Evidence: the "Note requests (batSignals)" and "Hand-off" sections of Euan's Word validation report explicitly recommend cutting at 2026-09-30 04:01 UTC because Requests were downloaded approximately one day after Notes. This is a documented teammate recommendation, not a cutoff inferred from maximum eligibility. The older phase2-euan October 16 cutoff belongs to a different source batch and is not reused. Eligibility after this cutoff is counted separately and excluded from the Dashboard table. Earlier eligibility with incomplete seven-day follow-up remains in the table with a NULL outcome.

Status cutoff: **{sc}**. Every matched Status record has scoring-run value {a['scoring_runs'][0]['scoring_minute']} in epoch minutes; multiplying by 60 converts it to epoch seconds. Minute precision does not identify the snapshot's second-level completion boundary. The analysis conservatively uses the start of that minute. The latest observed change, {a['status_time_audit'][0]['max_status_change']}, is later than that boundary; affected history evidence is treated as unevaluable. Rerun after the team confirms the scoring-run/snapshot boundary. An event maximum is not evidence of snapshot completeness. The report's single-run finding for the full Status source agrees with the full check of locally matched records. The 446,672 original Status rows without supplied Notes were not provided separately and are not claimed to have been revalidated here.

Independent exact Notes and Ratings snapshot cutoffs were not supplied, so their dedicated fields remain NULL. In the Notes output, snapshot_cutoff_utc explicitly means the Status metric cutoff. Latest observed Note creation: {a['notes_range'][0]['max_created']}. Latest matched Rating: {datetime.fromtimestamp(a['notes_range'][0]['last_rating_ms'] / 1000, timezone.utc)}. These describe event ranges only. All Rating aggregates are cumulative within the supplied snapshot, not first-day or fixed-seven-day Rating activity. Minimum/maximum Rating times cannot reconstruct a fixed activity window. The report rounds the latest Rating to 04:01:47; the observed .205 millisecond component does not contradict its second-level precision.

Supplied Topic mapping versions: {a['mapping_versions']}. The actual number of substantive Topics is {len(a['topic_summary'])}; labels are not hardcoded. The team supplied v1; approval as the final release mapping remains to be confirmed. Topics describe English Note content, not the original post's subject or the truth of a claim. Held-out agreement was 63/100 overall and 54/62 among substantive assignments. Comparisons describe this selected classified subset.

## Feed source mapping

''' + mdtable([{'feed': k, 'source_epoch_ms': v, 'source_utc': v + '_utc'} for k, v in FEEDS.items()]) + '''
## Status history rules

Require a matched Status record, valid Note creation time, status_creation_time_matches=true, Note creation no later than the cutoff, and a scoring-run value. A valid first event must have label CURRENTLY_RATED_HELPFUL or CURRENTLY_RATED_NOT_HELPFUL, a positive raw millisecond timestamp equal to the supplied UTC conversion, and an event time between Note creation and the Status cutoff, inclusive. Such a record is valid_first_event, even if its current status has returned to NMR.

A supported_still_nmr history requires all of the following: first-event label and UTC time are NULL; its raw first-event time is NULL or a nonpositive sentinel; current status is NEEDS_MORE_RATINGS; current-status time falls between creation and cutoff; latest non-NMR label and time are NULL; lockedStatus is NULL or NEEDS_MORE_RATINGS; and lock time is NULL or no later than cutoff. An NMR lock does not establish a substantive first status. The retired retro-lock mechanism is ignored following Euan's report. Only this consistent evidence supports a still-NMR outcome. Matched records with a missing first event but an already substantive current status remain unusable; no event is invented.

Other mutually exclusive reasons are no_status_record, invalid_note_creation, creation_mismatch_or_unknown, note_after_status_cutoff, missing_scoring_run, and inconsistent_or_unusable_history. These are summary-history records, not a complete transition log.

The seven-day denominator is status_history_usable AND has_complete_7d_followup. A false result means a known first event after seven days or a supported still-NMR history. Missing history, inconsistent evidence, and immature follow-up yield NULL. Flags across different dimensions can overlap and must not be added as mutually exclusive exclusions. Both event-window endpoints and the maturity boundary are inclusive.

## Metric formulas and Dashboard scope text

Requests date filters select feed eligibility cohorts. Compute feeds independently. eligible_posts is the count of non-NULL covered_within_7d values; covered_posts counts true outcomes; no_qualifying_note_posts counts false outcomes. coverage_rate = covered_posts / eligible_posts; display N/A for zero denominators. Eligible posts without matching supplied Notes stay in the denominator. "No supplied Note observed" does not establish platform-wide absence of Notes. Notes before eligibility, after seven days, or after cutoff do not qualify. Source tweet IDs are unique within each Feed, so arbitrary deduplication is unnecessary. Feeds overlap.

UTC calendar weeks run Monday 00:00 to the next Monday 00:00. Sum weekly numerators and denominators before dividing; do not average daily rates. The default four weeks start on 2026-09-07, 09-14, 09-21, and 09-28. The September 28 calendar week is incomplete at cutoff, separately from cohort immaturity. The daily check includes seven positions per feed-week. Dates outside the snapshot or user-selected date range should be left blank in the chart; zero mature denominators display N/A. Selected UTC dates use [start, end + 1 day). For arbitrary date filters, aggregate the row-level Parquet; static CSVs reconcile the full available range.

Notes date filters use note_created_at_utc; comparisons include only classified Notes. Topic distribution is the Topic Note count divided by all classified Notes in the same date range. Rating coverage is count(usable_rating_count > 0) divided by all Notes in that Topic. Distinguish no source Rating match from a source match with zero usable Ratings. Rating category totals sum the three recognized categories; pooled helpful_share = SUM(helpful_count) / SUM(valid_helpfulness_count). Missing and unknown helpfulness remain separate and do not enter this denominator.

Seven-day first-status completion = count(first_status_within_7d=true) / count(non-NULL first_status_within_7d). Compute median, P25, and P75 from original durations where first_status_within_7d=true. Do not assign zero to noncompleters. For multiple Topics, recompute fractions and medians from filtered rows; do not average Topic rates or medians. A single-Topic benchmark uses all classified Topics in the same creation-date range, independent of the selected Topic. No additional language or original Note-type filter is currently applied.

Each chart should state source and cutoff, cohort dates, seven-day observation window, analysis unit (Note or tweet x Feed), actual numerator and denominator, immature/missing/unevaluable counts, and Topic selection. Show N/A with a readable reason when data are unavailable. Topic views should also show excluded classification-status counts. Use notes_scope_daily.csv with the same UTC date filter to dynamically summarize all topic_status groups. The classified-only Parquet does not contain excluded Notes.

## Field dictionary

'''
    for name in ['requests_dashboard.parquet', 'notes_dashboard.parquet']:
        definitions += '\n### ' + name + '\n\n' + mdtable([
            {'field': x['column_name'], 'type': x['column_type'],
             'source_and_semantics': field_notes.get(x['column_name'], 'See metric rules above.')}
            for x in m['artifacts'][name]['columns']])
    definitions += '''
## Static reconciliation tables

`topic_summary.csv` has one row per Topic. notes counts Notes; *_count fields count cumulative Ratings; *_rate/share fields are fractions from 0 to 1; *_hours fields are hours. completion_denominator counts non-NULL first_status_within_7d values; completed_within_7d / completion_denominator is the completion rate. undetermined_or_immature counts NULL outcomes. notes_with/without_* fields count flags and can overlap across dimensions. Static CSVs reconcile the full range and must not be used to average medians.

`notes_scope_daily.csv`: note_created_date_utc is the UTC creation date, topic_status is the supplied mapping status, and notes is the count. This supports exclusion-group totals for arbitrary selected creation dates.

`requests_weekly_check.csv` and `requests_daily_check.csv`: cohort_posts counts all eligibility events no later than cutoff; eligible_posts is the mature denominator; incomplete_followup_posts counts immature events; covered_posts is the numerator; no_qualifying_note_posts counts mature uncovered events; coverage_rate is a fraction from 0 to 1. partial_calendar_week flags a week truncated by cutoff; partial_snapshot_day flags the final incomplete date; outside_snapshot_date flags dates outside the observed snapshot; default_four_weeks identifies the default view.
'''
    (out / 'dashboard_metric_definitions.md').write_text(definitions)
    report = f'''# Dashboard Validation and Team Handoff

Status: local analysis and validation completed. No Git commit, publication, or deployment was performed. Generated at {generated}; analysis version final-round-v1. All {len(gates)} full-data checks passed. Program: `{ROOT / 'final-analysis/run_final_analysis.py'}`. Reproduce with `python final-analysis/run_final_analysis.py`, using DuckDB {m['duckdb_version']}. Original inputs remain unchanged. Do not consume results while `_INCOMPLETE` exists. Existing .gitignore rules exclude all analysis outputs and large source data.

## Deliverable inventory

''' + mdtable([{'file': k, 'absolute_path': v['path'], 'rows': v['rows'],
               'version': 'final-round-v1', 'generated_utc': generated}
              for k, v in m['artifacts'].items()]) + f'''
Documentation files: `{out / 'dashboard_metric_definitions.md'}` and `{out / 'dashboard_validation.md'}`. These are text documents without a data-row grain; their version and generation time are given above. The field dictionary lists fields, types, sources, and UTC semantics. source_manifest.json records complete output field lists, input schemas, SHA-256 fingerprints, and file sizes. validation_audit.json preserves aggregate evidence; preflight_audit.json records checks performed before metric calculation; euan_validation_extracted.txt contains the source report's extracted text.

Requests cutoff: {REQUEST_CUTOFF}, explicitly recommended by Euan's Word report. Status cutoff: {sc}, the conservative start of the scoring-run minute. Exact Notes and Ratings snapshot-completion times were not supplied; their dedicated cutoff fields remain NULL. See the metric definitions for source evidence and interpretation.

## Source identity and scope

'''
    for key in ['n_identity', 't_identity', 'r_identity', 'notes_range', 'mapping_versions',
                'topic_join', 'mapping_without_note', 'scoring_runs', 'status_lock_evidence',
                'status_time_audit', 'status_minute_boundary_sensitivity']:
        report += '\n### ' + key + '\n\n' + mdtable(a[key])
    report += '\n## Topic inclusion and exclusions\n\n' + mdtable(a['topic_scope'])
    report += (f"\nThe mapping and Notes have exactly the same ID set, with no JOIN expansion. "
               f"Only classified substantive Topics enter comparisons; all other statuses appear above. "
               f"Topic counts sum to {sum(x['notes'] for x in a['topic_summary']):,}.\n")
    report += '\n## Full Rating reconciliation\n\n' + mdtable(a['rating_reconciliation'])
    report += '''
Per-Note identities and full-table sums were verified. Source counts here refer only to Ratings matched to supplied Notes. Julia's integration report records 235,530,477 source Ratings from nine distinct shards, with 212,762,691 matched and 22,767,786 unmatched. Unmatched Ratings do not enter Notes metrics. This program neither rebuilds the original JOIN nor claims to revalidate raw Rating events. Julia's input selection already handled the duplicate file identified in Euan's report; no source file is deleted here.
'''
    report += '\n## Classified Notes results\n\n' + mdtable(a['notes_overall']) + '\n' + mdtable(a['classified_status_reasons'])
    report += '''
For each Topic, topic_summary.csv reports source Rating matches, usable Ratings, recognized helpfulness, Status matches, usable histories, complete/incomplete follow-up, and true/false/NULL completion outcomes. These dimensions overlap and must not be added as mutually exclusive exclusions.
'''
    report += '\n## Requests scope and results\n\n' + mdtable(a['requests_summary'])
    for feed in FEEDS:
        report += '\n### ' + feed + ' source eligibility checks\n\n' + mdtable(a[feed + '_eligibility_source']) + '\n' + mdtable(a[feed + '_eligibility_states'])
    report += '''
The source has one row per tweet and no repeated eligibility event within a Feed. Duplicate keys: zero; no arbitrary deduplication is applied. Negative, zero, and NULL eligibility values are ineligible. Positive eligibility after cutoff is counted separately and excluded. Earlier immature rows are retained. A LEFT JOIN preserves eligible posts without Notes. Feeds can overlap; the sum of four Feed counts is not a deduplicated Overall.
'''
    report += '\n### Matching Note event checks\n\n' + mdtable(a['request_note_pair_audit']) + '\n' + mdtable(a['requests_without_any_supplied_note'])
    report += '''
Candidate time counts use tweet x Feed x Note pairs. Reasons can overlap and are not counts of distinct posts. Invalid Note creation times and blank tweet IDs appear in notes_range. Coverage uses all supplied Notes with usable tweet/time values and does not inherit Topic filters or use only a single Notes shard. Events before eligibility, after the seven-day window, or after cutoff are explicitly excluded.
'''
    report += '\n## Reconciliation checks\n\n' + mdtable(gates)
    report += '''
The independent verifier, `final-analysis/verify_final_analysis.py`, reproduces every Requests row, selected earliest Note, and Coverage result from source epoch-millisecond eligibility values using grouped MIN(time, noteId). This differs from the production program's row_number algorithm. It also verifies each Topic's pooled shares, completion fraction, and completed-only median. Run `python final-analysis/verify_final_analysis.py`.

Saved Parquet and CSV files are reopened through an independent DuckDB connection. Daily, weekly, and overall totals reconcile per Feed, including each week's seven daily positions. Topic counts, Rating sums, and completion numerators/denominators also reconcile. Zero-denominator fractions are NULL in CSVs and should display N/A. UTC/ID types and inclusive seven-day boundaries are checked across the full data. A zero count of exact-boundary events means no such event was observed; it does not change the endpoint policy.

## Completion status and items requiring confirmation

- Completed: full identity, schema, scope, and match checks on all three supplied files; all six requested deliverables plus daily reconciliation tables; Topic, cumulative Rating, seven-day first-status, completed-only response median, and four-Feed Coverage analyses; saved-output verification.
- Completed: Coverage uses the complete supplied Notes file and preserves eligible posts without Notes. No recleaning, reclassification, or rebuilding of the original Ratings/Status JOIN was performed.
- Pending confirmation: whether the supplied batSignals and v1 Topic mapping are the team's final approved versions. The Word report describes 17 Requests columns; the local file has 22, including cleaning-derived and provenance fields. Local schemas are recorded; row counts agree with the report.
- Pending confirmation: the second-level snapshot boundary within the Status scoring-run minute. The reproducible conservative minute-start cutoff is used; later history evidence is not silently converted into failure.
- Pending confirmation: exact Notes and Ratings snapshot-completion times. Dedicated fields remain NULL, with latest observed events reported separately. Requests use Euan's explicitly recommended 04:01 UTC cutoff. Event maxima do not prove snapshot completeness.
- Not derivable from supplied aggregates: fixed-seven-day Rating activity or separate population-sampled Rating distributions. Ratings are delivered as cumulative snapshot totals; these extensions require raw Rating events.
- Pending confirmation: whether the supplied Notes represent the intended platform population. All 3,137,735 supplied rows are read, but deleted or unsupplied Notes cannot be recovered from these files.
- Completed: notes_scope_daily.csv covers all supplied Notes by UTC creation date and topic_status, supporting dynamic exclusion counts. notes_dashboard contains only classified Notes, as required by the contract.
'''
    (out / 'dashboard_validation.md').write_text(report)


if __name__ == '__main__':
    main()
