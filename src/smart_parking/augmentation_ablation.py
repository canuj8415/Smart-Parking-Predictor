"""Augmentation / L2 ablation on SYNTHETIC TOY 8x8 images (NOT parking data), from-scratch MLP. Not a counted trial."""
import numpy as np
from .mlp import MLP
NOTE='Synthetic toy data, not parking data. Illustrative ablation, not a counted trial.'

def make_images(n,seed,noise=.6):
    """Class 0: horizontal bar, class 1: vertical bar, random position, gaussian pixel noise."""
    r=np.random.default_rng(seed);x=np.zeros((n,8,8));y=r.integers(0,2,n)
    for i in range(n):
        k=r.integers(1,7)
        if y[i]==0:x[i,k,:]=1
        else:x[i,:,k]=1
    return (x+r.normal(0,noise,x.shape)).reshape(n,64),y.astype(float)

def augment(x,rng):
    """Random flip + 1-pixel shift (label-preserving for bars) + extra noise."""
    im=x.reshape(-1,8,8).copy()
    for i in range(len(im)):
        if rng.random()<.5:im[i]=im[i][:,::-1]
        if rng.random()<.5:im[i]=im[i][::-1]
        im[i]=np.roll(im[i],(rng.integers(-1,2),rng.integers(-1,2)),(0,1))
    return (im+rng.normal(0,.2,im.shape)).reshape(len(x),64)

def train_eval(xtr,ytr,xva,yva,seed,aug=False,l2=0.,epochs=200,lr=.05,momentum=.9,hidden=32):
    m=MLP(64,hidden,seed);rng=np.random.default_rng(seed+100)
    for _ in range(epochs):
        x,y=(np.vstack([xtr,augment(xtr,rng)]),np.r_[ytr,ytr]) if aug else (xtr,ytr)
        _,g=m.loss_and_gradients(x,y)
        if l2:g['w1']=g['w1']+l2*m.parameters['w1'];g['w2']=g['w2']+l2*m.parameters['w2']
        m.step(g,lr,momentum)
    acc=lambda a,b:float(((m.forward(a)[0].ravel()>.5)==b).mean())
    t,v=acc(xtr,ytr),acc(xva,yva);return dict(train_acc=t,val_acc=v,gap=t-v)

CONDITIONS={'none':dict(),'augmentation':dict(aug=True),'l2':dict(l2=.05),'augmentation+l2':dict(aug=True,l2=.05)}

def run(seeds=(0,1,2),n_train=40,n_val=400):
    out=dict(note=NOTE,seeds=list(seeds),n_train=n_train,n_val=n_val,dropout='not supported by mlp.py; L2 weight decay used as the regulariser',conditions={})
    for name,kw in CONDITIONS.items():
        runs=[]
        for s in seeds:
            xtr,ytr=make_images(n_train,s);xva,yva=make_images(n_val,1000+s);runs.append(train_eval(xtr,ytr,xva,yva,s,**kw))
        out['conditions'][name]=dict(runs=runs,**{f'mean_{k}':float(np.mean([r[k] for r in runs])) for k in ('train_acc','val_acc','gap')})
    return out
