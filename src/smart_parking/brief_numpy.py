"""From-scratch NumPy pieces for the brief-gap trials: activations, optimisers, RBM, classification metrics.

Teaching code with explicit formulas (T2 activations, T3 optimisers/noise augmentation, T7 RBM, T4 metrics).
"""
import numpy as np


def sigmoid(z):return 1/(1+np.exp(-np.clip(z,-40,40)))


# name -> (f(z), f'(z) given z and a=f(z)). Step has zero gradient almost everywhere, so it is trained with the
# straight-through hard-tanh surrogate 1[|z|<=1]; this is stated in every T2 record.
ACTIVATIONS={
    'step':(lambda z:(z>=0).astype(float),lambda z,a:(np.abs(z)<=1).astype(float)),
    'sigmoid':(sigmoid,lambda z,a:a*(1-a)),
    'tanh':(np.tanh,lambda z,a:1-a**2),
    'relu':(lambda z:np.maximum(z,0.),lambda z,a:(z>0).astype(float)),
}
OPTIMIZERS=('gd','sgd','momentum','nesterov')


def optimizer_step(params,grads,velocity,learning_rate,kind,momentum=.9):
    """gd/sgd: p <- p - lr g (gd = one full-batch step per epoch). momentum: v <- mu v - lr g; p <- p + v.
    nesterov: v <- mu v - lr g; p <- p + mu v - lr g (same convention as mlp.MLP.step)."""
    if kind not in OPTIMIZERS or learning_rate<=0 or not 0<=momentum<1:raise ValueError('Invalid optimizer settings')
    mu=0. if kind in ('gd','sgd') else momentum
    for k in params:
        velocity[k]=mu*velocity[k]-learning_rate*grads[k]
        params[k]+=mu*velocity[k]-learning_rate*grads[k] if kind=='nesterov' else velocity[k]


def init_mlp(inputs,hidden,seed):
    rng=np.random.default_rng(seed)
    return {'w1':rng.normal(0,np.sqrt(2/(inputs+hidden)),(inputs,hidden)),'b1':np.zeros(hidden),
            'w2':rng.normal(0,np.sqrt(2/(hidden+1)),(hidden,1)),'b2':np.zeros(1)}


def mlp_forward(P,x,activation):
    z=x@P['w1']+P['b1'];a=ACTIVATIONS[activation][0](z)
    return sigmoid(a@P['w2']+P['b2']).ravel(),z,a


def mlp_loss(P,x,y,activation):
    p=np.clip(mlp_forward(P,x,activation)[0],1e-12,1-1e-12)
    return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))


def mlp_grads(P,x,y,activation):
    p,z,a=mlp_forward(P,x,activation);dz=((p-y)/len(x)).reshape(-1,1)
    dh=(dz@P['w2'].T)*ACTIVATIONS[activation][1](z,a)
    return {'w2':a.T@dz,'b2':dz.sum(0),'w1':x.T@dh,'b1':dh.sum(0)}


def balanced_accuracy(y,p):
    y=np.asarray(y);pred=(np.asarray(p)>=.5).astype(int)
    return float(((pred[y==1]==1).mean()+(pred[y==0]==0).mean())/2)


def train_numpy_mlp(xtr,ytr,xva,yva,*,activation='tanh',optimizer='momentum',hidden=16,learning_rate=.05,momentum=.9,
                    batch_size=64,epochs=30,noise_std=0.,seed=0,check=None):
    """Standardise on TRAIN, train, report VALIDATION each epoch. noise_std adds Gaussian input noise to TRAIN batches."""
    mu,sd=xtr.mean(0),xtr.std(0)+1e-8;a=(xtr-mu)/sd;b=(xva-mu)/sd
    P=init_mlp(a.shape[1],hidden,seed);V={k:np.zeros_like(v) for k,v in P.items()}
    rng=np.random.default_rng(seed+1000);bs=len(a) if optimizer=='gd' else batch_size;history=[]
    for epoch in range(epochs):
        order=rng.permutation(len(a))
        for s in range(0,len(a),bs):
            idx=order[s:s+bs];xb=a[idx]
            if noise_std>0:xb=xb+rng.normal(0,noise_std,xb.shape)
            optimizer_step(P,mlp_grads(P,xb,ytr[idx],activation),V,learning_rate,optimizer,momentum)
        if check:check()
        pva=mlp_forward(P,b,activation)[0]
        history.append(dict(epoch=epoch+1,train_loss=mlp_loss(P,a,ytr,activation),validation_loss=mlp_loss(P,b,yva,activation),
                            validation_balanced_accuracy=balanced_accuracy(yva,pva)))
        if not np.isfinite(history[-1]['train_loss']):break
    return P,history


# ---------- Bernoulli RBM trained by contrastive divergence (CD-1) ----------
def rbm_free_energy(v,W,b,c):
    """F(v) = -b.v - sum_j softplus(c_j + v.W_j); p(v) is proportional to exp(-F(v))."""
    return -(v@b)-np.logaddexp(0,v@W+c).sum(1)


def rbm_cd1_step(v,W,b,c,learning_rate,rng):
    """One CD-1 update on a batch. Returns new (W,b,c) and the mean squared reconstruction error of p(v|h0)."""
    ph0=sigmoid(v@W+c);h0=(rng.random(ph0.shape)<ph0).astype(float)
    pv1=sigmoid(h0@W.T+b);v1=(rng.random(pv1.shape)<pv1).astype(float);ph1=sigmoid(v1@W+c)
    n=len(v)
    W=W+learning_rate*(v.T@ph0-v1.T@ph1)/n;b=b+learning_rate*(v-v1).mean(0);c=c+learning_rate*(ph0-ph1).mean(0)
    return W,b,c,float(((v-pv1)**2).mean())


def bars_and_stripes(side=4):
    """All distinct side x side binary images with only full rows on, or only full columns on."""
    patterns=set()
    for mask in range(2**side):
        line=np.array([(mask>>i)&1 for i in range(side)],dtype=float)
        patterns.add(tuple(np.repeat(line[:,None],side,1).ravel()));patterns.add(tuple(np.repeat(line[None,:],side,0).ravel()))
    return np.array(sorted(patterns))


def noisy_patterns(patterns,n,flip,rng):
    x=patterns[rng.integers(len(patterns),size=n)]
    return np.abs(x-(rng.random(x.shape)<flip))


def train_rbm(train,heldout,hidden,learning_rate,epochs,batch_size,seed,check=None):
    rng=np.random.default_rng(seed);W=rng.normal(0,.01,(train.shape[1],hidden));b=np.zeros(train.shape[1]);c=np.zeros(hidden)
    history=[]
    for epoch in range(epochs):
        errors=[];order=rng.permutation(len(train))
        for s in range(0,len(train),batch_size):
            W,b,c,e=rbm_cd1_step(train[order[s:s+batch_size]],W,b,c,learning_rate,rng);errors.append(e)
        if check:check()
        history.append(dict(epoch=epoch+1,reconstruction_error=float(np.mean(errors)),
                            train_free_energy=float(rbm_free_energy(train,W,b,c).mean()),heldout_free_energy=float(rbm_free_energy(heldout,W,b,c).mean())))
    return W,b,c,history


# ---------- classification metrics ----------
def confusion_matrix(y,pred,classes=2):
    """Rows = true class, columns = predicted class (binary: [[tn,fp],[fn,tp]])."""
    cm=np.zeros((classes,classes),dtype=int);np.add.at(cm,(np.asarray(y,int),np.asarray(pred,int)),1);return cm


def per_class_prf(cm,names):
    cm=np.asarray(cm);out={}
    for i,name in enumerate(names):
        tp=int(cm[i,i]);fp=int(cm[:,i].sum()-tp);fn=int(cm[i].sum()-tp)
        p=tp/max(1,tp+fp);r=tp/max(1,tp+fn)
        out[name]=dict(precision=p,recall=r,f1=2*tp/max(1,2*tp+fp+fn),support=int(cm[i].sum()))
    out['macro_f1']=float(np.mean([out[n]['f1'] for n in names]));out['accuracy']=float(np.trace(cm)/max(1,cm.sum()))
    return out
