"""Run the light NumPy-only learning demos (activations, RBM, augmentation ablation). Not counted trials."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from smart_parking import activation_study,boltzmann,augmentation_ablation
OUT=ROOT/'experiments/light_demos'

def main():
    OUT.mkdir(parents=True,exist_ok=True);start=time.perf_counter();seeds=[0,1,2]
    act=activation_study.run(seeds);rbm=boltzmann.run(0);aug=augmentation_ablation.run(seeds)
    result=dict(label='NOT a counted trial; illustrative synthetic demos (not parking data)',seeds=seeds,activation_study=act,boltzmann=rbm,augmentation_ablation=aug)
    result['runtime_seconds']=round(time.perf_counter()-start,2)
    (OUT/'light_demos_results.json').write_text(json.dumps(result,indent=1),encoding='utf-8')
    x=np.linspace(-5,5,200);fig,ax=plt.subplots(1,2,figsize=(8,3))
    s=1/(1+np.exp(-x));ax[0].plot(x,(x>=0)*1.,label='step');ax[0].plot(x,s,label='sigmoid');ax[0].plot(x,np.tanh(x),label='tanh');ax[0].set_title('activation');ax[0].legend()
    ax[1].plot(x,s*(1-s),label="sigmoid'");ax[1].plot(x,1-np.tanh(x)**2,label="tanh'");ax[1].set_title("derivative (step' = 0)");ax[1].legend()
    fig.suptitle('Illustrative, not a counted trial');fig.tight_layout();fig.savefig(OUT/'activations.png',dpi=80);plt.close(fig)
    fig,ax=plt.subplots(figsize=(4,3));ax.plot(rbm['reconstruction_curve']);ax.set_xlabel('CD-1 epoch');ax.set_ylabel('recon. MSE');ax.set_title('RBM (synthetic, not a counted trial)',fontsize=8);fig.tight_layout();fig.savefig(OUT/'rbm_reconstruction.png',dpi=80);plt.close(fig)
    names=list(aug['conditions']);fig,ax=plt.subplots(figsize=(6,3));w=.35;i=np.arange(len(names))
    ax.bar(i-w/2,[aug['conditions'][n]['mean_train_acc'] for n in names],w,label='train');ax.bar(i+w/2,[aug['conditions'][n]['mean_val_acc'] for n in names],w,label='val')
    ax.set_xticks(i);ax.set_xticklabels(names,fontsize=7);ax.set_ylim(.4,1.02);ax.legend();ax.set_title('Synthetic toy data, not parking data; not a counted trial',fontsize=8);fig.tight_layout();fig.savefig(OUT/'augmentation_ablation.png',dpi=80);plt.close(fig)
    print(json.dumps(dict(runtime=result['runtime_seconds'])))

if __name__=='__main__':main()
