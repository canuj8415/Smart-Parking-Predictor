"""Project status read from the saved records, so new runs and metrics appear without code changes."""
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from .provenance import ROOT


def run_family(run_id):
    """'OCCUPANCY-HEAD-2026…Z' -> 'OCCUPANCY'; 'CC-ROUND1-…' -> 'CC-ROUND' (two-letter prefixes keep their second word)."""
    parts=[p for p in str(run_id).split('-') if p and not re.fullmatch(r'\d[\dTZ]*',p)]
    if not parts:return 'OTHER'
    return re.sub(r'\d+$','','-'.join(parts[:2])) if len(parts[0])<=2 and len(parts)>1 else parts[0]


def _iso(value):
    try:return datetime.fromisoformat(value)
    except (TypeError,ValueError):return None


def registry_summary(root=ROOT):
    with (Path(root)/'experiments/EXPERIMENT_REGISTRY.csv').open(encoding='utf-8',newline='') as stream:rows=list(csv.DictReader(stream))
    stamps=[t for r in rows for t in (_iso(r.get('finished_at')),_iso(r.get('started_at'))) if t]
    results=Path(root)/'experiments/results'
    return dict(total=len(rows),families=Counter(run_family(r['experiment_id']) for r in rows),
        last_run=max(stamps).isoformat(timespec='minutes') if stamps else None,
        result_folders=sum(1 for p in results.iterdir() if p.is_dir()) if results.exists() else 0)


def training_datasets(root=ROOT):
    """Admitted dataset sources with their recorded use (candidates, rejected and research-only sources are left out)."""
    out=[]
    with (Path(root)/'data/source_manifest.csv').open(encoding='utf-8',newline='') as stream:
        for r in csv.DictReader(stream):
            used=r.get('used_by','').lower();status=r.get('status','').lower()
            if 'dataset' not in r.get('resource_type','').lower() or status.startswith(('candidate','rejected','deferred')):continue
            if 'research only' in used or 'planning only' in used:continue
            out.append(dict(source_id=r['source_id'],name=r['resource'],license=r['license'],status=r['status'],used_by=r.get('used_by','')))
    return out


def _json(root,relative):
    return json.loads((Path(root)/relative).read_text(encoding='utf-8'))


def measured_metrics(root=ROOT):
    """(name, value, scope, source file). A missing file is reported as such, never filled with a remembered number."""
    out=[];root=Path(root)
    def add(name,source,read,scope):
        try:value=read()
        except (OSError,ValueError,KeyError,TypeError,IndexError) as error:value=f'not available ({type(error).__name__})'
        out.append(dict(name=name,value=value,scope=scope,source=source))
    try:
        with (root/'reports/tables/verified_metrics.csv').open(encoding='utf-8',newline='') as stream:
            for r in csv.DictReader(stream):
                value=float(r['value']);scope=r['scope']
                if r['metric']=='Accuracy' and 'ResNet18' in r['module']:scope+=' (one camera, ufpr05)'
                if 'LSTM' in r['module']:scope+=' (LSTM is worse than the baseline)'
                out.append(dict(name=f"{r['module']} — {r['metric']}",value=f'{value:.4g}',scope=scope,source='reports/tables/verified_metrics.csv'))
    except (OSError,ValueError,KeyError) as error:
        out.append(dict(name='Verified metrics table',value=f'not available ({type(error).__name__})',scope='',source='reports/tables/verified_metrics.csv'))
    uvg='models/uvg_detector_development.json'
    for model,label in (('fasterrcnn','Faster R-CNN'),('maskrcnn','Mask R-CNN')):
        for key,size in (('baseline_results','640 px'),('candidate_results','960 px')):
            def read(model=model,key=key):
                e=_json(root,uvg)[key][model]['eligible_provided'];return f"{e['matched_positives']}/{e['provided_positives']}"
            add(f'{label} eligible recall at {size}',uvg,read,'UVG highway DEVELOPMENT frames; not parking-lot accuracy')
    summary='data/processed/singapore_prospective/summary.json'
    add('Persistence prospective MAE (spaces)',summary,lambda:(lambda s:f"{s['baseline_mae_spaces']:.2f} over {s['scores_total']:,} scores")(_json(root,summary)),
        'Singapore aggregate counts, 20-45 min ahead; not camera accuracy')
    perf='models/performance_benchmark.json'
    for model,label in (('fasterrcnn','Faster R-CNN'),('maskrcnn','Mask R-CNN')):
        add(f'{label} CPU throughput (FPS)',perf,lambda model=model:f"{_json(root,perf)['app_pipeline'][model]['end_to_end']['fps_at_median']:.3f}",'End-to-end app pipeline, CPU, median')
    runs=sorted((root/'experiments/results').glob('MLP-2*/run.json'))
    add('MLP from scratch — gradient check max error',str(runs[-1].relative_to(root)).replace('\\','/') if runs else 'experiments/results/MLP-*/run.json',
        lambda:f"{json.loads(runs[-1].read_text(encoding='utf-8'))['gradient_max_absolute_error']:.3g}",'Analytic vs numerical gradients; correctness check, not accuracy')
    # Sealed trials of 21 Nov (newest run of each kind); values read from run.json, never remembered
    def trial(prefix,name,pick,scope):
        found=sorted((root/'experiments/results').glob(f'{prefix}-2*/run.json'))
        add(name,str(found[-1].relative_to(root)).replace('\\','/') if found else f'experiments/results/{prefix}-*/run.json',
            lambda:pick(json.loads(found[-1].read_text(encoding='utf-8'))['metrics']),scope)
    trial('T8-DETECTION-MAP','Detector mAP@0.5 — Faster R-CNN vs RetinaNet',
          lambda m:f"{m['results']['fasterrcnn']['map_50']:.3f} vs {m['results']['retinanet']['map_50']:.3f}",'UVG DEV, 153 boxes; reused DEV, COCO-pretrained, not independent')
    trial('T4-OCCUPANCY-EVAL','Occupancy macro-F1 (validation)',lambda m:f"{m['per_class']['macro_f1']:.3f}",'360 ufpr05 validation crops; reused DEV, one camera')
    trial('T5-ROBUSTNESS','Occupancy accuracy under blur / occlusion',
          lambda m:' / '.join(f"{r['accuracy']:.3f}" for r in m['table'] if r['condition'].startswith(('gaussian','occlusion'))),'Same 360 crops; clean accuracy is higher (weakness, not robust)')
    trial('T6-TRANSFORMER-FORECAST','Forecast MAE slots: persistence / Transformer / LSTM',
          lambda m:f"{m['persistence_mae_slots']:.1f} / {m['results']['transformer']['validation_mae_slots_mean']:.1f} / {m['results']['lstm']['validation_mae_slots_mean']:.1f}",'Birmingham VALIDATION; persistence is best')
    trial('T3-OPTIMISERS','MLP balanced accuracy: GD / SGD / Momentum / Nesterov',
          lambda m:' / '.join(f"{m['optimisers'][k]['balanced_accuracy_mean']:.3f}" for k in ('gd','sgd','momentum','nesterov')),'Birmingham VALIDATION, equal epochs, 3 seeds')
    rounds=root/'models/champion_challenger/rounds.jsonl'
    add('Champion/challenger latest round (MAE persistence vs ridge)','models/champion_challenger/rounds.jsonl',
        lambda:(lambda r:f"{r['champion_mae']:.2f} vs {r['challenger_mae']:.2f} → {r['decision']}")(json.loads(rounds.read_text(encoding='utf-8').strip().splitlines()[-1])),
        'Fresh Singapore feed after seal; not camera accuracy')
    return out
