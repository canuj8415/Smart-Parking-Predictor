"""Shared seal / run / record helpers for the bounded brief-gap trials (scripts/trial_*.py).

--seal   writes experiments/results/<RUN-ID>/protocol.json (hypothesis, seed, fixed config, split names,
         numeric decision rule, SHA-256 of code and inputs) before any data is decoded.
--run    refuses if the collector is running, a job is active, hashes changed, or a run.json of the same
         trial kind exists; writes run.json, registry row and automation_state (CRLF, indent 2, ASCII).
--smoke  synthetic data only, under outputs/smoke/, never recorded.
"""
import argparse,csv,hashlib,json,os,platform,shutil,sys,time,traceback
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .provenance import ROOT

RESULTS=ROOT/'experiments/results'
REGISTRY=ROOT/'experiments/EXPERIMENT_REGISTRY.csv'
STATE=ROOT/'data/automation_state.json'
COLLECTOR_STATUS=ROOT/'experiments/evidence/CC-ROUND2/collections/status.json'
MAX_SECONDS=600
MAX_RSS_BYTES=int(1.5*2**30)
OPS={'>=':lambda a,b:a>=b,'<=':lambda a,b:a<=b,'>':lambda a,b:a>b,'<':lambda a,b:a<b,'==':lambda a,b:a==b}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def rel(path):return Path(path).resolve().relative_to(ROOT).as_posix()
def read_json(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def write_json(path,value):Path(path).write_bytes((json.dumps(value,indent=2)+'\n').encode('utf-8'))
def utc():return datetime.now(timezone.utc)


def files_digest(paths):
    """One digest over (relative path, file sha) pairs, for large crop sets."""
    h=hashlib.sha256()
    for p in sorted(rel(x) for x in paths):h.update(f'{p}:{sha(ROOT/p)}\n'.encode())
    return h.hexdigest()


def input_hashes(sets):
    return {name:dict(count=len(paths),sha256=files_digest(paths)) for name,paths in sets.items()}


def collector_running(path=COLLECTOR_STATUS,now=None,grace_minutes=30):
    """status.json planned slots are naive local times; running until the last slot + grace has passed."""
    path=Path(path)
    if not path.exists():return True,'collector status.json missing: cannot show the collector finished'
    status=json.loads(path.read_text(encoding='utf-8'));planned=status.get('planned') or []
    if not planned:return True,'collector status.json has no planned slots'
    last=max(datetime.fromisoformat(p) for p in planned);now=now or datetime.now()
    done={r['planned'] for r in status.get('completed',[])+status.get('failed',[])}
    pending=sum(p not in done for p in planned)
    if now<=last+timedelta(minutes=grace_minutes):
        return True,f'collector window open until {(last+timedelta(minutes=grace_minutes)).isoformat()} local ({pending} slots pending)'
    return False,f'collector window closed ({pending} slots never recorded)'


def decide(rule,gate):
    """rule: dict(checks=[dict(metric,op,value)], pass_outcome, fail_outcome). Missing/NaN metric fails."""
    checks=[]
    for c in rule['checks']:
        v=gate.get(c['metric']);ok=v is not None and v==v and bool(OPS[c['op']](v,c['value']))
        checks.append(dict(c,observed=v,passed=ok))
    passed=all(c['passed'] for c in checks)
    return dict(checks=checks,all_passed=passed,outcome=rule['pass_outcome'] if passed else rule['fail_outcome'])


def write_state(state):
    STATE.write_bytes((json.dumps(state,indent=2,ensure_ascii=True).replace('\n','\r\n')+'\r\n').encode('ascii'))


class Context:
    """Bounds every trial: wall time and process RSS, checked inside loops via ctx.check()."""
    def __init__(self,seed,smoke=False,max_seconds=MAX_SECONDS,max_rss=MAX_RSS_BYTES):
        import psutil
        self.seed=seed;self.smoke=smoke;self.max_seconds=max_seconds;self.max_rss=max_rss
        self.start=time.monotonic();self.proc=psutil.Process();self.peak_rss=self.proc.memory_info().rss
    def check(self):
        rss=self.proc.memory_info().rss;self.peak_rss=max(self.peak_rss,rss)
        if rss>self.max_rss:raise MemoryError(f'RSS {rss} exceeds bound {self.max_rss}')
        if time.monotonic()-self.start>self.max_seconds:raise TimeoutError(f'Trial exceeded {self.max_seconds} s bound')


def seal(trial):
    prefix=trial['prefix']
    done=sorted(p.parent.name for p in RESULTS.glob(prefix+'-*/run.json'))
    if done:raise SystemExit('Completed trial of this kind exists; never re-run: '+done[0])
    if trial.get('preflight'):trial['preflight']()
    at=utc();run_id=prefix+'-'+at.strftime('%Y%m%dT%H%M%S%fZ');out=RESULTS/run_id;out.mkdir(parents=True,exist_ok=False)
    sets=trial['inputs']() if trial.get('inputs') else {}
    protocol=dict(run_id=run_id,sealed_at=at.isoformat(),trial=prefix,hypothesis=trial['hypothesis'],seed=trial['seed'],
        source_ids=trial['source_ids'],splits=trial['splits'],config=trial['config'],decision_rule=trial['decision_rule'],
        code_sha256={p:sha(ROOT/p) for p in trial['code']},input_sha256=input_hashes(sets),
        bounds=dict(max_seconds=MAX_SECONDS,max_rss_bytes=MAX_RSS_BYTES),scope=trial['scope'],limitations=trial['limitations'],
        closed_data_not_opened='ACPDS TEST, Birmingham TEST, consumed/quarantined PKLot groups (incl. pklot_crops test split), SG-FINAL-20261027T105114261864Z')
    write_json(out/'protocol.json',protocol);print(run_id);return run_id


def verify(trial,protocol):
    for p,h in protocol['code_sha256'].items():
        if sha(ROOT/p)!=h:raise SystemExit('Code changed since seal: '+p)
    current=input_hashes(trial['inputs']()) if trial.get('inputs') else {}
    if current!=protocol['input_sha256']:raise SystemExit('Input files changed since seal')


def registry_row(trial,protocol,record):
    reg=trial.get('registry',{});env=record['environment']
    return dict(experiment_id=record['run_id'],run_type=reg.get('run_type',trial['prefix']),started_at=record['started_at'],
        finished_at=record['finished_at'],source_ids=';'.join(protocol['source_ids']),split_ids=protocol['splits'],
        configuration=f"experiments/results/{record['run_id']}/protocol.json",architecture=reg.get('architecture',''),model_version='',
        optimizer=reg.get('optimizer',''),learning_rate=reg.get('learning_rate',''),epochs=reg.get('epochs',''),batch_size=reg.get('batch_size',''),
        random_seed=protocol['seed'],hardware=env['processor'],execution_environment=f"Python {env['python']}/torch {env.get('torch','n/a')}",
        training_duration=round(record['duration_seconds'],1),loss_curves=f"experiments/results/{record['run_id']}" if record['figures'] else '',
        evaluation_metrics=json.dumps(record['gate'],sort_keys=True),logs=f"experiments/results/{record['run_id']}",checkpoints='',
        code_revision_basis='Sealed code hashes in protocol',implementation_sha256=protocol['code_sha256'][trial['code'][0]],
        conclusions=f"{record['decision']['outcome']}; {protocol['scope']}")


def append_registry(row):
    with REGISTRY.open(encoding='utf-8',newline='') as f:rows=list(csv.reader(f))
    header=rows[0]
    if any(r and r[0]==row['experiment_id'] for r in rows[1:]):raise SystemExit('Duplicate registry ID')
    if set(row)!=set(header):raise ValueError('Registry columns changed')
    with REGISTRY.open('a',encoding='utf-8',newline='') as f:csv.DictWriter(f,fieldnames=header,lineterminator='\r\n').writerow(row)


def environment():
    env=dict(python=platform.python_version(),processor=platform.processor() or platform.machine(),os=platform.platform())
    if 'torch' in sys.modules:env['torch']=sys.modules['torch'].__version__
    if 'numpy' in sys.modules:env['numpy']=sys.modules['numpy'].__version__
    return env


def run(trial,execute,run_id):
    prefix=trial['prefix'];out=RESULTS/run_id;proto_path=out/'protocol.json'
    if not run_id.startswith(prefix+'-') or not proto_path.exists():raise SystemExit('No sealed protocol for this trial: '+run_id)
    if (out/'run.json').exists():raise SystemExit('Already completed; never re-run')
    if any(RESULTS.glob(prefix+'-*/run.json')):raise SystemExit('A completed trial of this kind exists')
    busy,why=collector_running()
    if busy:raise SystemExit('Refusing: '+why)
    protocol=read_json(proto_path);verify(trial,protocol)
    state=read_json(STATE)
    if state['active_training_jobs'] or state['active_validation_jobs']:raise SystemExit('Another job is active in automation_state.json')
    slot='active_training_jobs' if trial.get('kind')=='training' else 'active_validation_jobs'
    state[slot]=[dict(run_id=run_id,pid=os.getpid(),phase=trial['prefix']+' bounded trial')];write_state(state)
    started=utc();ctx=Context(protocol['seed']);record=None
    try:
        result=execute(protocol,out,ctx);ctx.check();verify(trial,protocol)
        decision=decide(protocol['decision_rule'],result['gate'])
        record=dict(run_id=run_id,protocol_sha256=sha(proto_path),started_at=started.isoformat(),finished_at=utc().isoformat(),
            duration_seconds=time.monotonic()-ctx.start,peak_sampled_rss_bytes=ctx.peak_rss,environment=environment(),
            gate=result['gate'],decision=decision,metrics=result['metrics'],figures=sorted(p.name for p in out.glob('*.png')),
            scope=protocol['scope'],limitations=protocol['limitations'])
        write_json(out/'run.json',record);append_registry(registry_row(trial,protocol,record))
        print(json.dumps(dict(run_id=run_id,outcome=decision['outcome'],gate=result['gate']),indent=1))
        return record
    except BaseException as error:
        write_json(out/f"interrupted_{utc().strftime('%Y%m%dT%H%M%SZ')}.json",dict(error=type(error).__name__,detail=str(error),
            traceback=traceback.format_exc(),completed_run_counted=False));raise
    finally:
        state=read_json(STATE);state[slot]=[]
        if record:
            state['completed_recorded_runs_since_schedule']+=1;state['completed_run_ids'].append(run_id)
            state['last_completed_run']=run_id;state['last_updated_at']=utc().isoformat()
        write_state(state)


def smoke(trial,execute,out=None):
    out=Path(out) if out else ROOT/'outputs/smoke'/trial['prefix']
    if out.exists():shutil.rmtree(out)
    out.mkdir(parents=True)
    protocol=dict(run_id='SMOKE',seed=trial['seed'],config=trial['config'],decision_rule=trial['decision_rule'])
    ctx=Context(trial['seed'],smoke=True);result=execute(protocol,out,ctx)
    decision=decide(trial['decision_rule'],result['gate'])
    write_json(out/'smoke.json',dict(gate=result['gate'],decision=decision,metrics=result['metrics'],note='Synthetic smoke; never recorded'))
    return result,decision


def cli(trial,execute,argv=None):
    ap=argparse.ArgumentParser(description=trial['hypothesis']);g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--seal',action='store_true');g.add_argument('--run');g.add_argument('--smoke',action='store_true')
    a=ap.parse_args(argv)
    if a.seal:seal(trial)
    elif a.run:run(trial,execute,a.run)
    else:
        _,decision=smoke(trial,execute);print('SMOKE',decision['outcome'])
