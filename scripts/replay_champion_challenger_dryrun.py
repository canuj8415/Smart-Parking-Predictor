"""DRY RUN of the champion/challenger loop on already-collected Singapore history.

Not a counted trial and not promotion evidence: all of this data existed before
any challenger round was sealed, and post-final rows have been seen in earlier
work. Train = rows before the consumed final interval; replay = rows after it.
The consumed SG-FINAL interval (+1 h guard) is excluded and never rescored.
"""
import csv,hashlib,json,sys,time
from datetime import timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import champion_challenger as cc

DATA=ROOT/'data/processed/singapore_live_observations.csv'
OUT=ROOT/'reports/champion_challenger_dryrun.json'
start=time.time()
rows=list(csv.DictReader(DATA.open(encoding='utf-8')))
guard_start,guard_end=cc.CONSUMED_INTERVALS[0]
train=[r for r in rows if cc.instant(r['feed_timestamp'])<guard_start]
replay=[r for r in rows if cc.instant(r['feed_timestamp'])>guard_end]
result=cc.run_round(train,replay,train_end=guard_start,eval_start=guard_end,seed=20261117)
model=result.pop('model')
report=dict(kind='DRY_RUN_PLUMBING_CHECK',counted_trial=False,promotion_evidence=False,
    note='History collected before any sealed round; checks the loop end to end only. SG-FINAL interval excluded, not rescored.',
    data_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
    code_sha256=hashlib.sha256((ROOT/'src/smart_parking/champion_challenger.py').read_bytes()).hexdigest(),
    train_rows=len(train),replay_rows=len(replay),excluded_interval_utc=[guard_start.isoformat(),guard_end.isoformat()],
    rule=cc.RULE,model_coefficients=model['coefficients'],seconds=round(time.time()-start,1),**result)
OUT.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in('model_coefficients','rule')},indent=1))
