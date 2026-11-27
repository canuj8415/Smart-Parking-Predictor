"""Tiny binary restricted Boltzmann machine trained with CD-1, explicit energy. Illustrative, not a counted trial."""
import numpy as np
NOTE='Illustrative synthetic study, not a counted trial.'
sig=lambda z:1/(1+np.exp(-np.clip(z,-40,40)))

class RBM:
    def __init__(self,visible=8,hidden=4,seed=0):
        self.rng=np.random.default_rng(seed);self.w=self.rng.normal(0,.1,(visible,hidden));self.b=np.zeros(visible);self.c=np.zeros(hidden)
    def energy(self,v,h):
        """E(v,h) = -b.v - c.h - v^T W h  (rows = samples)."""
        v=np.atleast_2d(v);h=np.atleast_2d(h);return -(v@self.b)-(h@self.c)-np.einsum('ij,jk,ik->i',v,self.w,h)
    def free_energy(self,v):
        """F(v) = -b.v - sum_j log(1+exp(c_j + v.W_j)); hidden units marginalised exactly."""
        v=np.atleast_2d(v);return -(v@self.b)-np.logaddexp(0,v@self.w+self.c).sum(1)
    def sample_h(self,v):p=sig(v@self.w+self.c);return p,(self.rng.random(p.shape)<p).astype(float)
    def sample_v(self,h):p=sig(h@self.w.T+self.b);return p,(self.rng.random(p.shape)<p).astype(float)
    def cd1(self,v0,lr=.1):
        ph0,h0=self.sample_h(v0);pv1,v1=self.sample_v(h0);ph1,_=self.sample_h(pv1);n=len(v0)
        self.w+=lr*(v0.T@ph0-pv1.T@ph1)/n;self.b+=lr*(v0-pv1).mean(0);self.c+=lr*(ph0-ph1).mean(0)
    def reconstruction_error(self,v):
        ph,_=self.sample_h(v);return float(np.mean((v-sig(ph@self.w.T+self.b))**2))

def patterns(n=120,visible=8,flip=.05,seed=0):
    r=np.random.default_rng(seed);proto=np.array([[1,1,1,1,0,0,0,0],[0,0,0,0,1,1,1,1],[1,0,1,0,1,0,1,0]],float)[:,:visible]
    v=proto[r.integers(0,len(proto),n)];return np.abs(v-(r.random(v.shape)<flip))

def run(seed=0,epochs=300,lr=.1):
    data=patterns(seed=seed);rand=np.random.default_rng(seed+1).integers(0,2,(200,8)).astype(float);m=RBM(8,4,seed)
    def stats():
        _,h=m.sample_h(data);return dict(free_energy_train=float(m.free_energy(data).mean()),free_energy_random=float(m.free_energy(rand).mean()),
            joint_energy_train=float(m.energy(data,h).mean()),reconstruction_error=m.reconstruction_error(data))
    before=stats();curve=[]
    for e in range(epochs):
        m.cd1(data,lr);curve.append(m.reconstruction_error(data))
    after=stats()
    return dict(note=NOTE,seed=seed,epochs=epochs,lr=lr,before=before,after=after,reconstruction_curve=curve,
        comparison='Boltzmann (CD) learning: dW ~ <v h>_data - <v h>_model, a Hebbian positive phase (data correlation) minus an anti-Hebbian negative phase (model reconstruction); '
        'it is unsupervised and lowers energy of data, unlike error-correction/delta rule dW ~ (target-output)*input which needs labels and an output error; '
        'pure Hebbian dW ~ <v h> alone grows without bound and has no negative phase to stop it.')
