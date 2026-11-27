"""Sealed champion/challenger round on fresh Singapore live data.

  python scripts/run_champion_challenger_round.py --seal            # writes protocol.json, prints RUN-ID
  python scripts/run_champion_challenger_round.py --run RUN-ID      # once >=24 h of post-seal data exist

Training uses only rows observed before the seal (consumed SG-FINAL interval excluded).
Evaluation uses only forecasts issued after the seal. One run per protocol; never re-run.
Aggregate counts only: not camera, detector or segmentation accuracy.
"""
import argparse,csv,hashlib,json,sys,time
from datetime import datetime,timedelta,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import champion_challenger as cc

DATA=ROOT/'data/processed/singapore_live_observations.csv'
CODE=['src/smart_parking/champion_challenger.py','src/smart_parking/singapore_ridge.py','scripts/run_champion_challenger_round.py']
ARCHIVE=ROOT/'models/champion_challenger/rounds.jsonl'
SEED=20261119
ROUND='CC-ROUND2'
STATUS=ROOT/'experiments/evidence/CC-ROUND2/collections/status.json'


def sha(path):return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()


def rows_and_train_hash(seal):
    rows=list(csv.DictReader(DATA.open(encoding='utf-8')))
    train=[r for r in rows if cc.instant(r['feed_timestamp'])<seal]
    h=hashlib.sha256()
    for r in sorted(train,key=lambda r:(r['feed_timestamp'],r['car_park_id'],r['lot_type'])):
        h.update(json.dumps([r['source_id'],r['car_park_id'],r['lot_type'],r['capacity'],r['available'],r['observed_at'],r['feed_timestamp']]).encode())
    return rows,train,h.hexdigest()


def seal():
    at=datetime.now(timezone.utc).replace(microsecond=0)
    run_id=ROUND+'-'+at.strftime('%Y%m%dT%H%M%SZ')
    out=ROOT/'experiments/results'/run_id
    if any((ROOT/'experiments/results').glob(ROUND+'-*/run.json')):raise SystemExit('A completed round 2 already exists; never re-run')
    out.mkdir(parents=True)
    _,train,train_hash=rows_and_train_hash(at)
    protocol=dict(run_id=run_id,sealed_at=at.isoformat(),seed=SEED,source_ids=['SRC-LIVE-001'],
        hypothesis='Residual ridge (strength 0.1) trained on pre-seal history has lower 20-45 min MAE than next-snapshot persistence on forecasts issued after the seal.',
        champion='next_snapshot_persistence_v1',challenger='same_source_ridge_residual_v1 strength=0.1 (fixed, no grid)',
        train_rows='feed_timestamp < sealed_at, consumed SG-FINAL interval (+1 h guard) excluded',train_row_count=len(train),train_rows_sha256=train_hash,
        evaluation='issued_at > sealed_at; first observation 20-45 min after issue; data from 15-minute official collection started after the seal',
        earliest_run_at=(at+timedelta(hours=24,minutes=45)).isoformat(),
        decision_rule=dict(cc.RULE,outcomes={'NOMINATE_CHALLENGER_PENDING_USER_APPROVAL':'all checks pass; switch only after the user says OK',
            'KEEP_CHAMPION':'any check fails; persistence stays live, challenger archived, round 2 needs a new seal and a changed challenger'}),
        consumed_intervals_excluded=[[a.isoformat(),b.isoformat()] for a,b in cc.CONSUMED_INTERVALS],
        code_sha256={p:sha(p) for p in CODE},
        scope='Aggregate public availability counts only; not camera/detector/segmentation accuracy; not universal accuracy.')
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n',encoding='utf-8')
    print(run_id)


def run(run_id,force_early=False):
    out=ROOT/'experiments/results'/run_id;proto_path=out/'protocol.json'
    if (out/'run.json').exists():raise SystemExit('Already completed; never re-run')
    proto=json.loads(proto_path.read_text(encoding='utf-8'));at=datetime.fromisoformat(proto['sealed_at'])
    if datetime.now(timezone.utc)<datetime.fromisoformat(proto['earliest_run_at']):raise SystemExit('Too early: wait until '+proto['earliest_run_at'])
    for p,h in proto['code_sha256'].items():
        if sha(p)!=h:raise SystemExit('Code changed since seal: '+p)
    started=time.time();rows,train,train_hash=rows_and_train_hash(at)
    if train_hash!=proto['train_rows_sha256']:raise SystemExit('Pre-seal training rows changed since seal')
    fresh=[r for r in rows if cc.instant(r['feed_timestamp'])>=at-timedelta(minutes=45)]
    result=cc.run_round(train,fresh,train_end=at,eval_start=at,seed=proto['seed'])
    cc.require_recordable(result,STATUS)
    model=result.pop('model')
    record=dict(run_id=run_id,protocol_sha256=hashlib.sha256(proto_path.read_bytes()).hexdigest(),
        started_at=datetime.fromtimestamp(started,timezone.utc).isoformat(),completed_at=datetime.now(timezone.utc).isoformat(),
        duration_seconds=round(time.time()-started,1),data_kind='real_public_observations',source_ids=['SRC-LIVE-001'],
        model=model,metrics=result,decision=result['decision'],production_switched=False,
        limitations=['Single 24 h window from one city feed','Aggregate counts only, not camera accuracy','Switch requires explicit user approval'])
    (out/'run.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    cc.archive_round(ARCHIVE,dict(run_id=run_id,decision=result['decision'],champion_mae=result.get('champion_mae'),
        challenger_mae=result.get('challenger_mae'),pairs=result['pairs'],completed_at=record['completed_at']))
    print(json.dumps({k:v for k,v in result.items()},indent=1))


if __name__=='__main__':
    ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--seal',action='store_true');g.add_argument('--run')
    a=ap.parse_args();seal() if a.seal else run(a.run)
