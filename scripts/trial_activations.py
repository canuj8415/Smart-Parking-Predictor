"""T2 sealed trial: step vs sigmoid vs tanh vs ReLU hidden activations in the from-scratch NumPy MLP.

  python scripts/trial_activations.py --smoke | --seal | --run <RUN-ID>
Same data as mlp_training.py / MLP-CONTROLLED: Birmingham TRAIN fit, VALIDATION report (reused DEV); TEST unread.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import ACTIVATIONS,train_numpy_mlp,balanced_accuracy

SPLIT=ROOT/'data/splits/birmingham-global-days-v1'
NAMES=['step','sigmoid','tanh','relu']
TRIAL=dict(prefix='T2-ACTIVATIONS',kind='training',seed=20261122,source_ids=['SRC-DS-003'],
    hypothesis='With everything else fixed, smooth activations (sigmoid/tanh/ReLU) reach lower VALIDATION log loss than the step activation (trained with a straight-through surrogate gradient).',
    splits='birmingham-global-days-v1 TRAIN fit / VALIDATION report (reused DEV, not independent); TEST unread',
    config=dict(activations=NAMES,seeds=[0,1,2],hidden=16,learning_rate=.05,optimizer='momentum',momentum=.9,batch_size=64,epochs=30,standardize='TRAIN mean/sd',
                step_gradient='straight-through hard-tanh surrogate 1[|z|<=1]',task='mlp_training.next_observation_windows (rate>=0.85 next obs)',
                noise_rule='Activation A differs from B only if |mean diff| > 2 x max(seed sd) for final VALIDATION log loss'),
    decision_rule=dict(checks=[dict(metric='finite_runs',op='==',value=12),dict(metric='step_minus_best_smooth_loss_margin',op='>',value=0)],
        pass_outcome='STEP_WORSE_THAN_SMOOTH: report activation comparison; smooth activations preferred for backprop',
        fail_outcome='NO_CLEAR_ACTIVATION_EFFECT_OR_FAILED_RUN: report as within-noise or failed; no ranking claimed'),
    code=['scripts/trial_activations.py','src/smart_parking/brief_numpy.py','src/smart_parking/mlp_training.py','src/smart_parking/sealed_trial.py'],
    inputs=lambda:{'train':[SPLIT/'train.csv'],'validation':[SPLIT/'validation.csv']},
    scope='Course activation comparison on reused DEV validation days; not deployment accuracy',
    limitations=['VALIDATION days were used in earlier MLP studies (reused DEV, not independent)','Step uses a surrogate gradient, not true backprop','Glorot-style init for all activations (not He for ReLU)','3 seeds'],
    registry=dict(run_type='Sealed brief-gap trial T2: activation comparison (step/sigmoid/tanh/ReLU)',architecture='NumPy MLP 8-16-1',
                  optimizer='momentum 0.9',learning_rate=.05,epochs=30,batch_size=64))


def load(ctx):
    if ctx.smoke:
        rng=np.random.default_rng(0);x=rng.normal(size=(300,8));y=(x[:,0]+.5*x[:,1]>0).astype(int);return x[:200],y[:200],x[200:],y[200:],None
    from smart_parking.mlp_training import load_rows,next_observation_windows,FULL_THRESHOLD
    xtr,ytr,_=next_observation_windows(load_rows(SPLIT/'train.csv'));xva,yva,_=next_observation_windows(load_rows(SPLIT/'validation.csv'))
    return xtr,ytr,xva,yva,balanced_accuracy(yva,(xva[:,0]>=FULL_THRESHOLD).astype(float))


def execute(protocol,out,ctx):
    cfg=dict(protocol['config'])
    if ctx.smoke:cfg.update(epochs=3)
    xtr,ytr,xva,yva,persistence=load(ctx);results={};finite=0
    for name in cfg['activations']:
        runs=[]
        for seed in cfg['seeds']:
            _,hist=train_numpy_mlp(xtr,ytr,xva,yva,activation=name,optimizer=cfg['optimizer'],hidden=cfg['hidden'],learning_rate=cfg['learning_rate'],
                                   momentum=cfg['momentum'],batch_size=cfg['batch_size'],epochs=cfg['epochs'],seed=seed,check=ctx.check)
            finite+=int(len(hist)==cfg['epochs'] and np.isfinite(hist[-1]['validation_loss']));runs.append(hist)
        loss=np.array([h[-1]['validation_loss'] for h in runs]);bacc=np.array([h[-1]['validation_balanced_accuracy'] for h in runs])
        results[name]=dict(validation_loss_mean=float(loss.mean()),validation_loss_sd=float(loss.std()),balanced_accuracy_mean=float(bacc.mean()),
                           balanced_accuracy_sd=float(bacc.std()),curves=runs)
    smooth=min(('sigmoid','tanh','relu'),key=lambda n:results[n]['validation_loss_mean']);s=results['step'];b=results[smooth]
    margin=(s['validation_loss_mean']-b['validation_loss_mean'])-2*max(s['validation_loss_sd'],b['validation_loss_sd'])
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    z=np.linspace(-4,4,401);fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    for name in NAMES:
        f,df=ACTIVATIONS[name];a=f(z);ax[0].plot(z,a,label=name);ax[1].plot(z,df(z,a),label=name+(' (surrogate)' if name=='step' else ''))
    ax[0].set(title='Activation f(z)',xlabel='z');ax[1].set(title="Derivative used in backprop f'(z)",xlabel='z');ax[0].legend();ax[1].legend()
    fig.tight_layout();fig.savefig(out/'activation_curves.png',dpi=120);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    for name in cfg['activations']:
        curves=results[name]['curves'];e=np.arange(1,len(curves[0])+1)
        ax[0].plot(e,np.mean([[h['validation_loss'] for h in c] for c in curves],0),label=name)
        ax[1].plot(e,np.mean([[h['validation_balanced_accuracy'] for h in c] for c in curves],0),label=name)
    if persistence is not None:ax[1].axhline(persistence,color='grey',ls='--',label='persistence')
    ax[0].set(title='VALIDATION log loss (mean of seeds)',xlabel='epoch');ax[1].set(title='VALIDATION balanced accuracy',xlabel='epoch');ax[1].legend()
    fig.suptitle('T2 activations, reused DEV validation days');fig.tight_layout();fig.savefig(out/'validation_curves.png',dpi=120);plt.close(fig)
    st.write_json(out/'curves.json',{n:r.pop('curves') for n,r in results.items()})
    gate=dict(finite_runs=finite,step_minus_best_smooth_loss_margin=float(margin),best_smooth=smooth)
    return dict(gate=gate,metrics=dict(results=results,persistence_balanced_accuracy=persistence,train_windows=len(ytr),validation_windows=len(yva)))


if __name__=='__main__':st.cli(TRIAL,execute)
