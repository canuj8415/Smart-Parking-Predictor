"""T5 sealed trial: robustness of occupancy_resnet18.pt to brightness -40%/+40%, Gaussian blur and a 25% occlusion patch,
on the same 360 VALIDATION crops as T4 (ufpr05, reused DEV). Accuracy-drop table + failure-case gallery.

  python scripts/trial_robustness.py --smoke | --seal | --run <RUN-ID>
"""
import csv,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import confusion_matrix,per_class_prf
from trial_occupancy_eval import CHECKPOINT,CLASSES,inputs,evaluation_data

PERTURBATIONS=['brightness_minus40','brightness_plus40','gaussian_blur_k5_s1.5','occlusion_25pct']
TRIAL=dict(prefix='T5-ROBUSTNESS',kind='validation',seed=20261125,source_ids=['SRC-DS-001','SRC-MOD-003'],
    hypothesis='No single perturbation (brightness x0.6 / x1.4, Gaussian blur k5 s1.5, 25% grey occlusion) lowers VALIDATION accuracy by more than 5 percentage points.',
    splits='pklot_crops.csv VALIDATION (ufpr05, 3 dates, 360 crops; reused DEV); TRAIN and consumed TEST unread',
    config=dict(perturbations=PERTURBATIONS,brightness_factors=[.6,1.4],blur=dict(kernel=5,sigma=1.5),
                occlusion='one 48x48 (half-side, 25% area) mid-grey square, position drawn per crop from the trial seed',
                gallery='up to 24 crops correct when clean and wrong when perturbed',batch_size=64,max_allowed_accuracy_drop=.05),
    decision_rule=dict(checks=[dict(metric='samples',op='>=',value=300),dict(metric='max_accuracy_drop',op='<=',value=.05)],
        pass_outcome='ROBUST_ON_DEV: report the drop table as reused-DEV, one-camera evidence',
        fail_outcome='NOT_ROBUST_ON_DEV: report the failing perturbation(s) and gallery as error analysis; no robustness claim'),
    code=['scripts/trial_robustness.py','scripts/trial_occupancy_eval.py','src/smart_parking/brief_numpy.py','src/smart_parking/brief_torch.py','src/smart_parking/sealed_trial.py'],
    inputs=inputs,scope='Synthetic perturbations of one camera (ufpr05) reused-DEV crops; not real weather/night robustness; not universal',
    limitations=['Perturbations are synthetic, not real lighting/weather','Same reused DEV crops as T4 (selected the head epoch)','One camera, 3 dates',
                 'Crops are already polygon-masked with grey outside the slot'],
    registry=dict(run_type='Sealed brief-gap trial T5: occupancy robustness (brightness/blur/occlusion, reused DEV)',architecture='ResNet18 frozen + linear head'))


def execute(protocol,out,ctx):
    import torch
    from smart_parking.brief_torch import predict_probabilities,perturb
    cfg=protocol['config'];model,x,y,rows=evaluation_data(ctx)
    clean=(predict_probabilities(model,x,cfg['batch_size'],ctx.check)>=.5).astype(int);base=float((clean==y).mean())
    table=[dict(condition='clean',accuracy=base,accuracy_drop=0.,macro_f1=per_class_prf(confusion_matrix(y,clean),CLASSES)['macro_f1'])]
    failures=[];perturbed={}
    for kind in cfg['perturbations']:
        rng=np.random.default_rng(protocol['seed'])
        xp=torch.stack([perturb(img,kind,rng) for img in x]);perturbed[kind]=xp
        pred=(predict_probabilities(model,xp,cfg['batch_size'],ctx.check)>=.5).astype(int);acc=float((pred==y).mean())
        table.append(dict(condition=kind,accuracy=acc,accuracy_drop=base-acc,macro_f1=per_class_prf(confusion_matrix(y,pred),CLASSES)['macro_f1'],
                          flipped_from_correct=int(((clean==y)&(pred!=y)).sum())))
        failures+=[(kind,int(i)) for i in np.flatnonzero((clean==y)&(pred!=y))]
    with (out/'robustness_table.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['condition','accuracy','accuracy_drop','macro_f1','flipped_from_correct'],lineterminator='\r\n');w.writeheader();w.writerows(table)
    chosen=[failures[i] for i in np.linspace(0,len(failures)-1,min(24,len(failures)),dtype=int)] if failures else []
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    if chosen:
        cols=6;rows_n=int(np.ceil(len(chosen)/cols));fig,axes=plt.subplots(rows_n*2,cols,figsize=(cols*1.7,rows_n*3.6),squeeze=False)
        for k,(kind,i) in enumerate(chosen):
            r,c=divmod(k,cols)
            axes[2*r,c].imshow(x[i].permute(1,2,0).numpy());axes[2*r,c].set_title(f'clean ok: {CLASSES[y[i]]}',fontsize=7)
            axes[2*r+1,c].imshow(perturbed[kind][i].permute(1,2,0).numpy());axes[2*r+1,c].set_title(f'{kind[:14]}: wrong',fontsize=7)
        for a in axes.ravel():a.axis('off')
        fig.suptitle('T5 failure cases: correct when clean, wrong when perturbed (VALIDATION ufpr05, reused DEV)',fontsize=9)
        fig.tight_layout();fig.savefig(out/'failure_gallery.png',dpi=120);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,3.6));ax.bar([t['condition'] for t in table],[t['accuracy'] for t in table],color=['grey']+['tab:orange']*len(cfg['perturbations']))
    ax.set(title='Occupancy accuracy under perturbation (VALIDATION, reused DEV)',ylabel='accuracy',ylim=(0,1));ax.tick_params(axis='x',labelsize=7,rotation=15)
    fig.tight_layout();fig.savefig(out/'robustness_accuracy.png',dpi=120);plt.close(fig)
    gate=dict(samples=len(y),clean_accuracy=base,max_accuracy_drop=max(t['accuracy_drop'] for t in table),
              worst_condition=max(table,key=lambda t:t['accuracy_drop'])['condition'])
    return dict(gate=gate,metrics=dict(table=table,failure_cases=[dict(condition=k,path=rows[i]['path'],label=int(y[i])) for k,i in failures]))


if __name__=='__main__':st.cli(TRIAL,execute)
