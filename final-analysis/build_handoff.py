#!/usr/bin/env python3
"""Verify outputs, then package the English team handoff without source data."""
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'final-analysis'
OUT = BASE / 'outputs'
FILES = [
    'requests_dashboard.parquet', 'notes_dashboard.parquet',
    'dashboard_metric_definitions.md', 'dashboard_validation.md',
    'topic_summary.csv', 'requests_weekly_check.csv', 'requests_daily_check.csv',
    'notes_scope_daily.csv', 'source_manifest.json', 'validation_audit.json',
    'preflight_audit.json', 'euan_validation_extracted.txt',
]
SCRIPTS = ['README.md', 'requirements.txt', 'run_final_analysis.py',
           'verify_final_analysis.py', 'build_handoff.py']


def main():
    subprocess.run([sys.executable, str(BASE / 'verify_final_analysis.py')], check=True)
    files = [OUT / name for name in FILES] + [BASE / name for name in SCRIPTS]
    for p in files:
        if not p.is_file():
            raise FileNotFoundError(p)
        if p.suffix in {'.md', '.py', '.txt', '.json', '.csv'}:
            if any('\u3400' <= ch <= '\u9fff' for ch in p.read_text()):
                raise ValueError(f'Non-English CJK text found in handoff file: {p}')
    target = OUT / 'dashboard_handoff_english.zip'
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
        for p in files:
            archive.write(p, str(p.relative_to(ROOT)))
    with ZipFile(target) as archive:
        assert archive.testzip() is None, 'Archive integrity check failed'
        assert len(archive.namelist()) == len(files)
    print(f'Created English handoff: {target} ({target.stat().st_size:,} bytes; {len(files)} files)')


if __name__ == '__main__':
    main()
