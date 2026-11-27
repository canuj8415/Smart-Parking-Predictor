"""Step vs sigmoid vs tanh: function/derivative table, MLP training and per-layer gradient evidence.
Illustrative learning module (synthetic data, not a counted trial). Reuses the from-scratch MLP API."""
import numpy as np
from .mlp import MLP
NOTE='Illustrative synthetic study, not a counted trial.'
ACT={'sigmoid':(lambda z:1/(1+np.exp(-np.clip(z,-40,40))),lambda a:a*(1-a)),
     'tanh':(np.tanh,lambda a:1-a**2)}

def step(z):return (np.asarray(z)>=0).astype(float)

def activation_table(points=(-4,-2,-1,0,1,2,4)):
    """f(x) and f'(x); the step derivative is 0 everywhere except an undefined jump at 0 (no gradient signal)."""
    rows=[]
    for x in points:
        s=float(ACT['sigmoid'][0](x));t=float(np.tanh(x))
        rows.append(dict(x=float(x),step=float(step(x)),step_d=None if x==0 else 0.0,sigmoid=s,sigmoid_d=s*(1-s),tanh=t,tanh_d=1-t*t))
    return rows

def depth_gradient_factor(layers=10):
    """Upper bound on the product of activation derivatives through L layers: sigmoid max 1/4 per layer, tanh max 1."""
    return {n:[float(m**k) for k in range(1,layers+1)] for n,m in (('sigmoid',.25),('tanh',1.0))}

class ActMLP(MLP):
    """Same MLP, hidden activation selectable (sigmoid/tanh); output stays sigmoid + cross-entropy."""
    def __init__(self,inputs=2,hidden=8,seed=42,activation='tanh'):
        super().__init__(inputs,hidden,seed);self.f,self.df=ACT[activation]
    def forward(self,x):
        x=np.asarray(x,float);h=self.f(x@self.parameters['w1']+self.parameters['b1'])
        return 1/(1+np.exp(-np.clip(h@self.parameters['w2']+self.parameters['b2'],-40,40))),h
    def loss_and_gradients(self,x,y):
        x=np.asarray(x,float);y=np.asarray(y,float).reshape(-1,1);p,h=self.forward(x);s=np.clip(p,1e-12,1-1e-12)
        dz=(p-y)/len(x);dh=(dz@self.parameters['w2'].T)*self.df(h)
        return float(-np.mean(y*np.log(s)+(1-y)*np.log(1-s))),{'w2':h.T@dz,'b2':dz.sum(0),'w1':x.T@dh,'b1':dh.sum(0)}

def blobs(n=60,seed=0):
    r=np.random.default_rng(seed);x=np.vstack([r.normal(-1,.6,(n,2)),r.normal(1,.6,(n,2))]);return x,np.r_[np.zeros(n),np.ones(n)]
def xor(n=25,seed=0):
    r=np.random.default_rng(seed);c=np.array([[0,0],[0,1],[1,0],[1,1]],float);x=np.repeat(c,n,0)+r.normal(0,.08,(4*n,2));return x,np.repeat([0,1,1,0],n).astype(float)

def train(act,x,y,seed,epochs=800,lr=.5,momentum=.9,tol=.1):
    m=ActMLP(2,8,seed,act);g1=[];g2=[];conv=None
    for e in range(epochs):
        loss,g=m.loss_and_gradients(x,y);g1.append(np.abs(g['w1']).mean());g2.append(np.abs(g['w2']).mean())
        if conv is None and loss<tol:conv=e
        m.step(g,lr,momentum)
    loss=m.loss_and_gradients(x,y)[0];acc=float(((m.forward(x)[0].ravel()>.5)==y).mean())
    return dict(final_loss=loss,accuracy=acc,epochs_to_converge=conv,grad_w1_mean_abs_epoch0=float(g1[0]),grad_w2_mean_abs_epoch0=float(g2[0]),
                grad_w1_mean_abs_avg=float(np.mean(g1)),grad_w2_mean_abs_avg=float(np.mean(g2)))

def perceptron(x,y,epochs=100,lr=.1,seed=0):
    """Step activation: no usable gradient, so use the perceptron error-correction rule w <- w + lr*(y-yhat)*x."""
    w=np.random.default_rng(seed).normal(0,.1,x.shape[1]);b=0.;hist=[]
    for e in range(epochs):
        err=0
        for xi,yi in zip(x,y):
            d=yi-float(step(xi@w+b));w=w+lr*d*xi;b+=lr*d;err+=abs(d)
        hist.append(err/len(x))
        if err==0:break
    return dict(accuracy=float((step(x@w+b)==y).mean()),epochs_run=len(hist),epochs_to_converge=len(hist) if hist[-1]==0 else None)

def run(seeds=(0,1,2)):
    out=dict(note=NOTE,seeds=list(seeds),table=activation_table(),depth_derivative_bound=depth_gradient_factor(),tasks={})
    for name,make in (('blobs',blobs),('xor',xor)):
        x,y=make(seed=0);res={}
        for act in ACT:
            runs=[train(act,x,y,s) for s in seeds];res[act]=dict(runs=runs,mean_final_loss=float(np.mean([r['final_loss'] for r in runs])),mean_accuracy=float(np.mean([r['accuracy'] for r in runs])))
        pr=[perceptron(x,y,seed=s) for s in seeds];res['step_perceptron']=dict(runs=pr,mean_accuracy=float(np.mean([r['accuracy'] for r in pr])),
            limitation='step has zero derivative a.e., so backprop cannot train hidden layers; the single-layer perceptron rule cannot solve XOR (not linearly separable).')
        out['tasks'][name]=res
    return out
