"""T3 sealed trial: (A) full-batch GD vs SGD vs Momentum vs Nesterov on the from-scratch NumPy MLP (same seeds and
epoch budget); (B) data-augmentation ablation (flip + brightness on vs off) for the frozen-ResNet18 occupancy head.

  python scripts/trial_optimisers.py --smoke | --seal | --run <RUN-ID>
A: Birmingham TRAIN fit / VALIDATION report. B: pklot_crops TRAIN fit / VALIDATION (ufpr05, reused DEV) report. No TEST.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import train_numpy_mlp,confusion_matrix,per_class_prf,balanced_accuracy

SPLIT=ROOT/'data/splits/birmingham-global-days-v1'
BACKBONE=ROOT/'models/pretrained/resnet18_imagenet.pth'
OPTS=['gd','sgd','momentum','nesterov']


def inputs():
    from smart_parking.brief_torch import CROP_MANIFEST,crop_paths
    return {'birmingham_train':[SPLIT/'train.csv'],'birmingham_validation':[SPLIT/'validation.csv'],'crop_manifest':[CROP_MANIFEST],
            'train_crops':crop_paths('train'),'validation_crops':crop_paths('validation'),'resnet18_imagenet':[BACKBONE]}


TRIAL=dict(prefix='T3-OPTIMISERS',kind='training',seed=20261123,source_ids=['SRC-DS-003','SRC-DS-001','SRC-MOD-003'],
    hypothesis='(A) With the same seeds and 30-epoch budget, mini-batch methods reach lower VALIDATION log loss than full-batch GD (30 updates). (B) Flip+brightness augmentation changes VALIDATION macro-F1 of the frozen-ResNet18 linear head by more than seed noise.',
    splits='A: birmingham-global-days-v1 TRAIN/VALIDATION; B: pklot_crops.csv TRAIN (2605) / VALIDATION (360, ufpr05, reused DEV); TEST unread',
    config=dict(optimisers=dict(names=OPTS,seeds=[0,1,2],activation='tanh',hidden=16,learning_rate=.05,momentum=.9,batch_size=64,epochs=30,
                                gd='one full-batch update per epoch (30 updates); others ceil(N/64) updates per epoch'),
                augmentation=dict(seeds=[0,1,2],augmented_copies_per_crop=2,horizontal_flip_probability=.5,brightness_factor_range=[.6,1.4],
                                  sampling='each epoch every TRAIN crop uses its clean or one augmented copy with equal probability (same update count as off)',
                                  head='Linear(512,2) on frozen ImageNet ResNet18 features',optimizer='Adam',learning_rate=.003,weight_decay=.001,
                                  epochs=30,batch_size=128,loss='class-weighted cross-entropy (TRAIN counts)',selection='final epoch; no VALIDATION early stopping'),
                noise_rule='Difference is real only if |mean diff| > 2 x max(seed sd)'),
    decision_rule=dict(checks=[dict(metric='optimiser_finite_runs',op='==',value=12),dict(metric='augmentation_finite_runs',op='==',value=6),
                               dict(metric='gd_minus_best_minibatch_loss_margin',op='>',value=0)],
        pass_outcome='GD_SLOWER_THAN_MINIBATCH_AT_EQUAL_EPOCHS: report optimiser comparison; augmentation effect read from augmentation_effect_real',
        fail_outcome='NO_CLEAR_GD_GAP_OR_FAILED_RUN: report as within noise or failed; augmentation effect still read from augmentation_effect_real'),
    code=['scripts/trial_optimisers.py','src/smart_parking/brief_numpy.py','src/smart_parking/brief_torch.py','src/smart_parking/mlp_training.py','src/smart_parking/sealed_trial.py'],
    inputs=inputs,scope='Course optimiser/augmentation ablation on reused DEV validation; not deployment accuracy',
    limitations=['VALIDATION sets are reused DEV, not independent','Augmentation ablation is on a frozen-feature linear head, not end-to-end fine-tuning',
                 'Crop VALIDATION is one camera (ufpr05), 3 dates','3 seeds; augmented features drawn once with the trial seed'],
    registry=dict(run_type='Sealed brief-gap trial T3: GD/SGD/Momentum/Nesterov + augmentation ablation',architecture='NumPy MLP 8-16-1; ResNet18 frozen + linear head',
                  optimizer='gd/sgd/momentum/nesterov; Adam (head)',learning_rate='0.05; 0.003',epochs=30,batch_size='64; 128'))


def mlp_data(ctx):
    if ctx.smoke:
        rng=np.random.default_rng(0);x=rng.normal(size=(300,8));y=(x[:,0]-x[:,2]>0).astype(int);return x[:200],y[:200],x[200:],y[200:]
    from smart_parking.mlp_training import load_rows,next_observation_windows
    xtr,ytr,_=next_observation_windows(load_rows(SPLIT/'train.csv'));xva,yva,_=next_observation_windows(load_rows(SPLIT/'validation.csv'))
    return xtr,ytr,xva,yva


def crop_features(cfg,seed,ctx):
    """Returns clean TRAIN features (N,512), augmented copies (K,N,512), TRAIN labels, VALIDATION features and labels."""
    import torch
    from torch import nn
    from torchvision.transforms import functional as TF
    from smart_parking.brief_torch import NORMALIZE
    torch.manual_seed(seed);rng=np.random.default_rng(seed)
    if ctx.smoke:
        backbone=nn.Sequential(nn.AdaptiveAvgPool2d(4),nn.Flatten(),nn.Linear(48,512))
        g=torch.Generator().manual_seed(0);images={s:torch.rand(n,3,32,32,generator=g) for s,n in (('train',24),('validation',12))}
        labels={s:torch.arange(len(v))%2 for s,v in images.items()};batches=lambda s:[images[s]]
    else:
        from torchvision.models import resnet18
        from PIL import Image
        from smart_parking.brief_torch import crop_rows
        backbone=resnet18(weights=None);backbone.load_state_dict(torch.load(BACKBONE,map_location='cpu',weights_only=True));backbone.fc=nn.Identity()
        rows={s:crop_rows(s) for s in ('train','validation')};labels={s:torch.tensor([int(r['label']) for r in v]) for s,v in rows.items()}
        def batches(s):
            for i in range(0,len(rows[s]),64):yield torch.stack([TF.to_tensor(Image.open(ROOT/r['path']).convert('RGB')) for r in rows[s][i:i+64]])
    backbone.eval()
    def augment(x):
        out=[]
        for img in x:
            if rng.random()<cfg['horizontal_flip_probability']:img=TF.hflip(img)
            out.append(TF.adjust_brightness(img,float(rng.uniform(*cfg['brightness_factor_range']))))
        return torch.stack(out)
    feats={'train':[],'validation':[]};aug=[[] for _ in range(cfg['augmented_copies_per_crop'])]
    with torch.inference_mode():
        for s in feats:
            for x in batches(s):
                feats[s].append(backbone(TF.normalize(x,*NORMALIZE)))
                if s=='train':
                    for k in range(len(aug)):aug[k].append(backbone(TF.normalize(augment(x),*NORMALIZE)))
                ctx.check()
    return torch.cat(feats['train']),torch.stack([torch.cat(a) for a in aug]),labels['train'],torch.cat(feats['validation']),labels['validation']


def train_head(ftr,faug,ytr,fva,yva,cfg,seed,augmented,ctx):
    import torch
    from torch import nn
    torch.manual_seed(seed);g=torch.Generator().manual_seed(seed)
    head=nn.Linear(512,2);opt=torch.optim.Adam(head.parameters(),lr=cfg['learning_rate'],weight_decay=cfg['weight_decay'])
    counts=torch.bincount(ytr,minlength=2);loss_fn=nn.CrossEntropyLoss(weight=(counts.sum()/(2*counts.clamp(min=1))).float());curve=[]
    for epoch in range(cfg['epochs']):
        x=ftr
        if augmented:
            choice=torch.randint(0,faug.shape[0]+1,(len(ftr),),generator=g)
            x=torch.where((choice==0)[:,None],ftr,faug[(choice-1).clamp(min=0),torch.arange(len(ftr))])
        total=0.
        for idx in torch.randperm(len(x),generator=g).split(cfg['batch_size']):
            opt.zero_grad();loss=loss_fn(head(x[idx]),ytr[idx]);loss.backward();opt.step();total+=loss.item()*len(idx)
        with torch.inference_mode():vl=loss_fn(head(fva),yva).item()
        curve.append(dict(epoch=epoch+1,train_loss=total/len(x),validation_loss=vl));ctx.check()
    with torch.inference_mode():pred=head(fva).argmax(1).numpy()
    prf=per_class_prf(confusion_matrix(yva.numpy(),pred),['empty','occupied'])
    return dict(validation_accuracy=prf['accuracy'],validation_macro_f1=prf['macro_f1'],curve=curve,finite=bool(np.isfinite(vl)))


def execute(protocol,out,ctx):
    cfg=protocol['config'];oc=dict(cfg['optimisers']);ac=dict(cfg['augmentation'])
    if ctx.smoke:oc.update(epochs=3);ac.update(epochs=2)
    xtr,ytr,xva,yva=mlp_data(ctx);opt={};finite=0
    for name in oc['names']:
        runs=[train_numpy_mlp(xtr,ytr,xva,yva,activation=oc['activation'],optimizer=name,hidden=oc['hidden'],learning_rate=oc['learning_rate'],
                              momentum=oc['momentum'],batch_size=oc['batch_size'],epochs=oc['epochs'],seed=s,check=ctx.check)[1] for s in oc['seeds']]
        finite+=sum(len(h)==oc['epochs'] and np.isfinite(h[-1]['validation_loss']) for h in runs)
        loss=np.array([h[-1]['validation_loss'] for h in runs]);bacc=np.array([h[-1]['validation_balanced_accuracy'] for h in runs])
        opt[name]=dict(validation_loss_mean=float(loss.mean()),validation_loss_sd=float(loss.std()),balanced_accuracy_mean=float(bacc.mean()),
                       balanced_accuracy_sd=float(bacc.std()),curves=runs)
    best=min(('sgd','momentum','nesterov'),key=lambda n:opt[n]['validation_loss_mean'])
    margin=(opt['gd']['validation_loss_mean']-opt[best]['validation_loss_mean'])-2*max(opt['gd']['validation_loss_sd'],opt[best]['validation_loss_sd'])
    ftr,faug,ytrc,fva,yvac=crop_features(ac,protocol['seed'],ctx);aug={}
    for flag in (False,True):
        aug['on' if flag else 'off']=[train_head(ftr,faug,ytrc,fva,yvac,ac,s,flag,ctx) for s in ac['seeds']]
    summary={k:dict(macro_f1_mean=float(np.mean([r['validation_macro_f1'] for r in v])),macro_f1_sd=float(np.std([r['validation_macro_f1'] for r in v])),
                    accuracy_mean=float(np.mean([r['validation_accuracy'] for r in v]))) for k,v in aug.items()}
    diff=summary['on']['macro_f1_mean']-summary['off']['macro_f1_mean'];noise=2*max(summary['on']['macro_f1_sd'],summary['off']['macro_f1_sd'])
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    for name in oc['names']:
        e=np.arange(1,oc['epochs']+1)
        ax[0].plot(e,np.mean([[h['train_loss'] for h in c] for c in opt[name]['curves']],0),label=name)
        ax[1].plot(e,np.mean([[h['validation_loss'] for h in c] for c in opt[name]['curves']],0),label=name)
    ax[0].set(title='TRAIN log loss (mean of 3 seeds)',xlabel='epoch',yscale='log');ax[1].set(title='VALIDATION log loss',xlabel='epoch',yscale='log');ax[0].legend()
    fig.suptitle('T3 optimisers, equal epochs (GD = 1 update/epoch)');fig.tight_layout();fig.savefig(out/'optimiser_loss_curves.png',dpi=120);plt.close(fig)
    fig,ax=plt.subplots(figsize=(5,3.6));keys=['off','on']
    ax.bar(keys,[summary[k]['macro_f1_mean'] for k in keys],yerr=[summary[k]['macro_f1_sd'] for k in keys],capsize=6,color=['grey','tab:blue'])
    ax.set(title='Augmentation ablation: VALIDATION macro-F1\n(frozen ResNet18 head, ufpr05, reused DEV)',xlabel='flip+brightness',ylim=(max(0,min(summary[k]['macro_f1_mean'] for k in keys)-.1),1))
    fig.tight_layout();fig.savefig(out/'augmentation_ablation.png',dpi=120);plt.close(fig)
    st.write_json(out/'curves.json',dict(optimisers={n:r.pop('curves') for n,r in opt.items()},augmentation={k:[r.pop('curve') for r in v] for k,v in aug.items()}))
    gate=dict(optimiser_finite_runs=int(finite),augmentation_finite_runs=sum(r['finite'] for v in aug.values() for r in v),
              gd_minus_best_minibatch_loss_margin=float(margin),best_minibatch=best,augmentation_macro_f1_diff=float(diff),
              augmentation_effect_real=int(abs(diff)>max(noise,1e-12)))
    return dict(gate=gate,metrics=dict(optimisers=opt,augmentation=dict(summary=summary,runs=aug),train_windows=len(ytr),validation_windows=len(yva),
                                       train_crops=len(ytrc),validation_crops=len(yvac)))


if __name__=='__main__':st.cli(TRIAL,execute)
