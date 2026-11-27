"""Overnight official Singapore collection: wait until 01:00 local, then one snapshot every 30 min to 06:00.

Uses the existing official mechanism (scripts/collect_prospective_live.py) unchanged: raw JSON, receipt,
checksum, normalisation and causal scoring of earlier frozen forecasts happen there. No backfill, no
training, no model fitting. Each tick writes its own log; a status JSON is updated after every tick so a
reviewer can see progress. Safe to stop at any time (close the window): nothing is half-written except
the current tick's log.

  python scripts/overnight_collection.py --start 01:00 --end 06:00 --every 30
"""
import argparse, json, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', default='01:00'); ap.add_argument('--end', default='06:00'); ap.add_argument('--every', type=int, default=30)
    ap.add_argument('--hours', type=float, default=None, help='Run for this many hours from start (overrides --end)')
    ap.add_argument('--out', default='experiments/evidence/OVERNIGHT-20261117/collections')
    a = ap.parse_args()
    if a.every < 1:
        raise SystemExit('Minimum polling interval is one minute')
    out = ROOT / a.out; out.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    if a.start == 'now':
        start = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
    else:
        h, m = map(int, a.start.split(':')); start = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if start <= now - timedelta(minutes=1):
            start += timedelta(days=1)
    h, m = map(int, a.end.split(':')); end = start.replace(hour=h, minute=m)
    if end <= start:
        end += timedelta(days=1)
    if a.hours is not None:
        end = start + timedelta(hours=a.hours)
    ticks = []
    t = start
    while t <= end:
        ticks.append(t); t += timedelta(minutes=a.every)
    status = dict(planned=[x.isoformat() for x in ticks], completed=[], failed=[], local_timezone='system local (Asia/Kolkata expected)',
                  note='Collection only; no training or backfill.')
    sp = out / 'status.json'

    def save():
        sp.write_text(json.dumps(status, indent=2) + '\n', encoding='utf-8')
    save()
    if sys.platform == 'win32':  # ask Windows not to sleep while THIS process runs; released automatically on exit
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    print('Waiting until', start.strftime('%Y-%m-%d %H:%M'), 'then', len(ticks), 'collections every', a.every, 'min. Leave this window open.', flush=True)
    for tick in ticks:
        wait = (tick - datetime.now()).total_seconds()
        if wait > 0:
            time.sleep(wait)
        stamp = datetime.now().strftime('%Y%m%dT%H%M%S')
        log = out / ('collection_' + stamp + '.txt')
        with log.open('w', encoding='utf-8') as f:
            rc = subprocess.call([sys.executable, str(ROOT / 'scripts/collect_prospective_live.py')], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
        entry = dict(planned=tick.isoformat(), ran_at=datetime.now().isoformat(), exit_code=rc, log=log.relative_to(ROOT).as_posix())
        (status['completed'] if rc == 0 else status['failed']).append(entry); save()
        print(stamp, 'exit', rc, flush=True)
    status['finished_at'] = datetime.now().isoformat(); save()
    print('All overnight collections done. This window can be closed.', flush=True)


if __name__ == '__main__':
    main()
