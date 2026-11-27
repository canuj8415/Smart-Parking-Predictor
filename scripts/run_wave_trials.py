"""Seal then run brief-gap trials one at a time with a hard memory/time guard.

  python scripts/run_wave_trials.py                      # all trials, default order (cheapest first)
  python scripts/run_wave_trials.py --trials T7,T2       # subset, in the given order
  python scripts/run_wave_trials.py --smoke              # synthetic smoke of each trial; nothing recorded

Refuses to start (and re-checks before each trial) while the CC-ROUND2 collector window is open per
experiments/evidence/CC-ROUND2/collections/status.json. Each trial runs in its own process; it is killed if its RSS
exceeds the bound or wall time exceeds the bound plus margin, and the runner then clears its active job and stops.
"""
import argparse,json,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st

TRIALS={'T7':'trial_rbm.py','T2':'trial_activations.py','T3':'trial_optimisers.py','T1':'trial_gan.py',
        'T6':'trial_transformer_forecast.py','T4':'trial_occupancy_eval.py','T5':'trial_robustness.py','T8':'trial_detection_map.py'}
KILL_RSS=int(st.MAX_RSS_BYTES*1.1);KILL_SECONDS=st.MAX_SECONDS+120;MIN_AVAILABLE=2*2**30


def guarded(args):
    """Run one child process; kill it on RSS/time breach. Returns (exit code, peak RSS, seconds, stdout)."""
    import psutil
    logs=ROOT/'outputs/wave_logs';logs.mkdir(parents=True,exist_ok=True)
    path=logs/f"{Path(args[0]).stem}_{args[1].strip('-')}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.log"
    stream=path.open('w',encoding='utf-8')  # a file, not a pipe, so a chatty child can never block on a full buffer
    child=subprocess.Popen([sys.executable,*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,text=True)
    proc=psutil.Process(child.pid);start=time.monotonic();peak=0;reason=None
    while child.poll() is None:
        try:tree=[proc,*proc.children(recursive=True)];peak=max(peak,sum(p.memory_info().rss for p in tree))  # venv python.exe is a launcher
        except psutil.NoSuchProcess:continue
        if peak>KILL_RSS:reason=f'RSS {peak} > {KILL_RSS}'
        elif time.monotonic()-start>KILL_SECONDS:reason=f'wall time > {KILL_SECONDS} s'
        if reason:
            for p in reversed(tree):
                try:p.kill()
                except psutil.NoSuchProcess:pass
            break
        time.sleep(.5)
    child.wait();stream.close();output=path.read_text(encoding='utf-8')
    return (child.returncode if reason is None else -9),peak,time.monotonic()-start,output,reason


def ready():
    import psutil
    busy,why=st.collector_running()
    if busy:raise SystemExit('Refusing: '+why)
    available=psutil.virtual_memory().available
    if available<MIN_AVAILABLE:raise SystemExit(f'Refusing: only {available} bytes RAM available (< {MIN_AVAILABLE})')
    state=st.read_json(st.STATE)
    if state['active_training_jobs'] or state['active_validation_jobs']:raise SystemExit('Refusing: an active job is recorded in automation_state.json')


def clear_job(run_id,reason):
    state=st.read_json(st.STATE)
    for slot in ('active_training_jobs','active_validation_jobs'):state[slot]=[j for j in state[slot] if j.get('run_id')!=run_id]
    st.write_state(state)
    st.write_json(st.RESULTS/run_id/f"interrupted_runner_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json",
                  dict(error='KilledByRunner',detail=reason,completed_run_counted=False))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--trials',default=','.join(TRIALS));ap.add_argument('--smoke',action='store_true');a=ap.parse_args()
    order=a.trials.split(',')
    if set(order)-set(TRIALS):raise SystemExit('Unknown trial: '+','.join(set(order)-set(TRIALS)))
    log=[]
    for key in order:
        script='scripts/'+TRIALS[key]
        if a.smoke:
            code,peak,seconds,output,reason=guarded([script,'--smoke']);log.append(dict(trial=key,smoke=True,exit=code,peak_rss=peak,seconds=round(seconds,1)))
            print(output.strip().splitlines()[-1] if output.strip() else '',flush=True)
            if code:print(output);raise SystemExit(f'{key} smoke failed ({reason or code})')
            continue
        ready()
        code,_,_,output,_=guarded([script,'--seal'])
        if code:print(output);raise SystemExit(f'{key} seal failed')
        run_id=output.strip().splitlines()[-1];print(key,'sealed',run_id,flush=True)
        code,peak,seconds,output,reason=guarded([script,'--run',run_id]);print(output,flush=True)
        log.append(dict(trial=key,run_id=run_id,exit=code,peak_rss=peak,seconds=round(seconds,1),killed=reason))
        if reason:clear_job(run_id,reason)
        if code:print(json.dumps(log,indent=1));raise SystemExit(f'{key} run failed ({reason or code}); later trials not started')
    print(json.dumps(log,indent=1))


if __name__=='__main__':main()
