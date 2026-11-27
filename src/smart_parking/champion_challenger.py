"""Champion/challenger "safe switch" for Singapore aggregate availability forecasts.

Champion = next-snapshot persistence. Challenger = same-source residual ridge
(singapore_ridge). Both forecast the same origins; both are scored on the first
observation 20-45 minutes after issue. A challenger is only ever *nominated*:
the first switch needs the user's explicit approval, and nothing is deleted
(rounds are appended to an archive ledger).

Scope: aggregate car-park counts from SRC-LIVE-001 only. This is never camera,
segmentation or detector accuracy. A replay on history collected before a round
was sealed is a plumbing check, never promotion evidence.
"""
import json,math
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from .singapore_ridge import fit_residual_ridge,predict_available

SOURCE='SRC-LIVE-001'
SINGAPORE=timezone(timedelta(hours=8))
# Consumed final holdout (SG-FINAL-20261027T105114261864Z) plus a one-hour guard each side.
CONSUMED_INTERVALS=((datetime(2026,10,26,9,0,tzinfo=timezone.utc),datetime(2026,10,27,11,51,tzinfo=timezone.utc)),)
RULE=dict(min_hours=24.0,min_pairs=10000,min_car_parks=200,min_relative_gain=0.05,
          max_fraction_car_parks_worse=0.25,worse_margin_spaces=1.0,bootstrap_samples=2000,ci=0.95)


def instant(value):
    at=datetime.fromisoformat(value)
    if at.tzinfo is None:at=at.replace(tzinfo=SINGAPORE)
    return at.astimezone(timezone.utc)


def in_consumed(at,intervals=CONSUMED_INTERVALS):
    return any(start<=at<=end for start,end in intervals)


def build_pairs(rows,start=None,end=None,intervals=CONSUMED_INTERVALS):
    """Causal origin/target pairs from snapshot rows.

    Issue time is the snapshot's feed timestamp. The previous value must be
    10-45 minutes older; the target is the first later observation 20-45
    minutes after issue. Any pair touching a consumed interval is dropped.
    """
    series={}
    for r in rows:
        if r.get('source_id')!=SOURCE:continue
        cap=int(r['capacity']);avail=int(r['available'])
        if cap<=0 or not 0<=avail<=cap:continue
        feed=instant(r['feed_timestamp']);seen=instant(r['observed_at'])
        if seen>feed:continue
        series.setdefault((r['car_park_id'],r['lot_type']),{})[feed]=(seen,cap,avail)
    pairs=[]
    for (park,lot),points in series.items():
        times=sorted(points)
        for i,issue in enumerate(times):
            if start and issue<start or end and issue>end:continue
            seen,cap,avail=points[issue]
            prev=[t for t in times[:i] if timedelta(minutes=10)<=issue-points[t][0]<=timedelta(minutes=45) and points[t][1]==cap]
            if not prev:continue
            p=prev[-1];pseen,_,pavail=points[p]
            target=[t for t in times[i+1:] if timedelta(minutes=20)<=points[t][0]-issue<=timedelta(minutes=45) and points[t][1]==cap]
            if not target:continue
            t=target[0];tseen,_,tavail=points[t]
            if any(in_consumed(x,intervals) for x in (pseen,seen,issue,tseen,t)):continue
            pairs.append(dict(car_park_id=park,lot_type=lot,capacity=cap,issued_at=issue.isoformat(),
                origin_available=avail,origin_available_at=seen.isoformat(),
                previous_available=pavail,previous_available_at=pseen.isoformat(),
                previous_gap_minutes=(issue-pseen).total_seconds()/60,
                target_available=tavail,target_observed_at=tseen.isoformat()))
    pairs.sort(key=lambda r:(r['issued_at'],r['car_park_id'],r['lot_type']))
    return pairs


def forecast_both(model,pairs):
    champion=[float(p['origin_available']) for p in pairs]
    challenger=predict_available(model,pairs) if pairs else []
    return champion,challenger


def compare(pairs,champion,challenger,seed=0,rule=RULE):
    if not len(pairs)==len(champion)==len(challenger):raise ValueError('Length mismatch')
    if not pairs:return dict(pairs=0,decision='KEEP_CHAMPION',reasons=['no scored pairs'])
    actual=np.asarray([p['target_available'] for p in pairs],float)
    e_ch=np.abs(np.asarray(champion)-actual);e_cl=np.abs(np.asarray(challenger)-actual)
    origins=np.asarray([p['issued_at'] for p in pairs]);parks=np.asarray([p['car_park_id']+'|'+p['lot_type'] for p in pairs])
    mae_ch,mae_cl=float(e_ch.mean()),float(e_cl.mean())
    gain=(mae_ch-mae_cl)/mae_ch if mae_ch>0 else 0.0
    # Paired cluster bootstrap over origins (snapshots are correlated within an origin).
    uo,inv=np.unique(origins,return_inverse=True)
    diff=np.bincount(inv,weights=e_ch-e_cl);count=np.bincount(inv)
    rng=np.random.default_rng(seed);boots=[]
    for _ in range(rule['bootstrap_samples']):
        pick=rng.integers(0,len(uo),len(uo));boots.append(diff[pick].sum()/count[pick].sum())
    alpha=(1-rule['ci'])/2;lo,hi=np.quantile(boots,[alpha,1-alpha])
    up,pinv=np.unique(parks,return_inverse=True)
    pc=np.bincount(pinv);worse=(np.bincount(pinv,weights=e_cl)/pc-np.bincount(pinv,weights=e_ch)/pc)>rule['worse_margin_spaces']
    times=[instant(o) for o in uo];hours=(max(times)-min(times)).total_seconds()/3600
    out=dict(pairs=len(pairs),origins=len(uo),car_parks=len(up),span_hours=hours,
        champion_mae=mae_ch,challenger_mae=mae_cl,relative_gain=gain,
        mae_difference_ci=[float(lo),float(hi)],fraction_car_parks_worse=float(worse.mean()))
    checks=[('span_hours',hours>=rule['min_hours']),('pairs',len(pairs)>=rule['min_pairs']),
        ('car_parks',len(up)>=rule['min_car_parks']),('relative_gain',gain>=rule['min_relative_gain']),
        ('bootstrap_ci_above_zero',lo>0),('fraction_car_parks_worse',worse.mean()<=rule['max_fraction_car_parks_worse'])]
    out['checks']={k:bool(v) for k,v in checks}
    out['decision']='NOMINATE_CHALLENGER_PENDING_USER_APPROVAL' if all(v for _,v in checks) else 'KEEP_CHAMPION'
    out['reasons']=[k for k,v in checks if not v]
    return out


def run_round(train_rows,eval_rows,train_end,eval_start,eval_end=None,strength=.1,seed=0):
    """Fit on rows strictly before train_end, evaluate on issues in [eval_start, eval_end]."""
    if eval_start<train_end:raise ValueError('Evaluation must start after training ends')
    train=build_pairs(train_rows,end=train_end-timedelta(minutes=45))
    train=[p for p in train if instant(p['target_observed_at'])<train_end]
    model=fit_residual_ridge(train,strength=strength)
    pairs=build_pairs(eval_rows,start=eval_start,end=eval_end)
    champion,challenger=forecast_both(model,pairs)
    result=compare(pairs,champion,challenger,seed=seed)
    result.update(train_pairs=len(train),model=model)
    return result


def require_recordable(result,status_path):
    """Refuse to record a round with no scored pairs or no proof that collection ran."""
    if not result.get('pairs'):raise SystemExit('Refusing to record: evaluation pairs = 0')
    status_path=Path(status_path)
    if not status_path.is_file():raise SystemExit('Refusing to record: collection status.json missing: '+str(status_path))
    try:status=json.loads(status_path.read_text(encoding='utf-8'))
    except ValueError:raise SystemExit('Refusing to record: collection status.json unreadable')
    if not status.get('completed'):raise SystemExit('Refusing to record: collection status.json shows no completed ticks')


def archive_round(path,record):
    """Append-only ledger; never rewrites or deletes earlier rounds."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as f:f.write(json.dumps(record,sort_keys=True)+'\n')
    return path
