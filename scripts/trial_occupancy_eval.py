"""T4 sealed trial: confusion matrix and per-class precision/recall/F1 of models/checkpoints/occupancy_resnet18.pt on the
VALIDATION crops already defined by training.prepare_pklot (pklot_crops.csv split=validation: ufpr05, 3 dates, 360 crops).

  python scripts/trial_occupancy_eval.py --smoke | --seal | --run <RUN-ID>
The crop TEST split is a consumed historical holdout and is never read. VALIDATION chose the head's best epoch in
training.py, so this is reused DEV, not independent evidence.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import confusion_matrix,per_class_prf

CHECKPOINT=ROOT/'models/checkpoints/occupancy_resnet18.pt'
CLASSES=['empty','occupied']


def inputs():
    from smart_parking.brief_torch import CROP_MANIFEST,crop_paths
    return {'crop_manifest':[CROP_MANIFEST],'validation_crops':crop_paths('validation'),'checkpoint':[CHECKPOINT]}


TRIAL=dict(prefix='T4-OCCUPANCY-EVAL',kind='validation',seed=20261124,source_ids=['SRC-DS-001','SRC-MOD-003'],
    hypothesis='The existing ResNet18 occupancy head reaches macro-F1 >= 0.90 on the 360 VALIDATION crops (ufpr05, reused DEV).',
    splits='pklot_crops.csv VALIDATION (ufpr05; 2013-02-26, 2013-03-09, 2013-03-14; development_exposed); TRAIN and consumed TEST unread',
    config=dict(model='occupancy_resnet18.pt (frozen ImageNet ResNet18 + project linear head)',preprocessing='96x96 RGB, ImageNet normalisation (vision.normalize_crop)',
                decision='argmax of 2 logits (P(occupied) >= 0.5)',classes=CLASSES,batch_size=64),
    decision_rule=dict(checks=[dict(metric='samples',op='>=',value=300),dict(metric='macro_f1',op='>=',value=.90)],
        pass_outcome='MEETS_DEV_TARGET: report confusion matrix as reused-DEV, one-camera evidence only',
        fail_outcome='BELOW_DEV_TARGET: report error analysis; no accuracy claim beyond the measured number'),
    code=['scripts/trial_occupancy_eval.py','src/smart_parking/brief_numpy.py','src/smart_parking/brief_torch.py','src/smart_parking/sealed_trial.py'],
    inputs=inputs,scope='One camera (ufpr05), 3 dates, 360 crops; reused DEV (selected the head epoch), not independent; not universal accuracy',
    limitations=['VALIDATION selected the head epoch in training.py: optimistic','Single camera and 3 capture dates','Adjacent slot crops from the same frame are correlated',
                 'Raw scores uncalibrated'],
    registry=dict(run_type='Sealed brief-gap trial T4: occupancy confusion matrix / per-class P,R,F1 (reused DEV)',architecture='ResNet18 frozen + linear head'))


def evaluation_data(ctx):
    """Returns model, crops (N,3,H,W) in [0,1], labels, rows. Smoke: tiny random CNN and random crops."""
    import torch
    from torch import nn
    if ctx.smoke:
        torch.manual_seed(0);model=nn.Sequential(nn.AdaptiveAvgPool2d(2),nn.Flatten(),nn.Linear(12,2)).eval()
        x=torch.rand(16,3,32,32);y=np.arange(16)%2;return model,x,y,[dict(path=f'synthetic_{i}',date='smoke') for i in range(16)]
    from smart_parking.brief_torch import load_occupancy_classifier,crop_rows,load_rgb
    torch.set_num_threads(4);model,_=load_occupancy_classifier(CHECKPOINT);rows=crop_rows('validation')
    return model,load_rgb(rows),np.array([int(r['label']) for r in rows]),rows


def execute(protocol,out,ctx):
    from smart_parking.brief_torch import predict_probabilities
    model,x,y,rows=evaluation_data(ctx);ctx.check()
    p=predict_probabilities(model,x,protocol['config']['batch_size'],ctx.check);pred=(p>=.5).astype(int)
    cm=confusion_matrix(y,pred);prf=per_class_prf(cm,CLASSES)
    by_date={d:per_class_prf(confusion_matrix(y[m],pred[m]),CLASSES)['accuracy'] for d in sorted({r['date'] for r in rows})
             for m in [np.array([r['date']==d for r in rows])]}
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(4.6,4));ax.imshow(cm,cmap='Blues')
    for i in range(2):
        for j in range(2):ax.text(j,i,int(cm[i,j]),ha='center',va='center',color='black',fontsize=14)
    ax.set(xticks=[0,1],yticks=[0,1],xticklabels=CLASSES,yticklabels=CLASSES,xlabel='predicted',ylabel='true',
           title=f'Occupancy confusion matrix\nVALIDATION ufpr05, n={len(y)} (reused DEV)');fig.tight_layout();fig.savefig(out/'confusion_matrix.png',dpi=130);plt.close(fig)
    st.write_json(out/'predictions.json',[dict(path=r['path'],label=int(t),p_occupied=float(q)) for r,t,q in zip(rows,y,p)])
    gate=dict(samples=len(y),macro_f1=prf['macro_f1'],accuracy=prf['accuracy'])
    return dict(gate=gate,metrics=dict(confusion_matrix=cm.tolist(),confusion_layout='rows true [empty,occupied], columns predicted',per_class=prf,accuracy_by_date=by_date))


if __name__=='__main__':st.cli(TRIAL,execute)
