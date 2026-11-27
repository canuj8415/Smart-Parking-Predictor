"""T7 sealed trial: Bernoulli RBM trained with CD-1 on code-generated bars-and-stripes patterns (Boltzmann learning).

  python scripts/trial_rbm.py --smoke | --seal | --run <RUN-ID>
Toy data generated in code from the seed; no project data is read.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import bars_and_stripes,noisy_patterns,train_rbm,rbm_free_energy

TRIAL=dict(prefix='T7-RBM',kind='training',seed=20261127,source_ids=['SYNTHETIC-IN-CODE'],
    hypothesis='CD-1 training lowers reconstruction error and assigns lower free energy to held-out bars-and-stripes patterns than to uniform random binary vectors.',
    splits='Generated in code: 600 TRAIN + 200 HELD-OUT noisy patterns + 200 uniform random vectors (seeded); no project data',
    config=dict(side=4,visible=16,hidden=16,learning_rate=.1,epochs=300,batch_size=16,train_samples=600,heldout_samples=200,random_samples=200,flip_probability=.05,
                algorithm='CD-1, sampled hidden and visible states, reconstruction error from p(v|h0)'),
    decision_rule=dict(checks=[dict(metric='reconstruction_ratio_last_over_first',op='<=',value=.75),
                               dict(metric='free_energy_gap_random_minus_heldout',op='>',value=0),
                               dict(metric='all_values_finite',op='==',value=1)],
        pass_outcome='RBM_LEARNS_TOY_DISTRIBUTION: cite as Boltzmann/energy-based learning lab (toy data, not a parking model)',
        fail_outcome='RBM_NOT_SHOWN: record negative result; any rerun needs a new seal and changed config'),
    code=['scripts/trial_rbm.py','src/smart_parking/brief_numpy.py','src/smart_parking/sealed_trial.py'],
    scope='Code-generated toy patterns only; energy-based learning demonstration, not parking accuracy',
    limitations=['Toy bars-and-stripes data, not occupancy','CD-1 is a biased gradient estimate; log-likelihood not computed','One seed'],
    registry=dict(run_type='Sealed brief-gap trial T7: Bernoulli RBM CD-1 (Boltzmann learning)',architecture='RBM 16 visible x 16 hidden',
                  optimizer='CD-1 SGD',learning_rate=.1,epochs=300,batch_size=16))


def execute(protocol,out,ctx):
    cfg=dict(protocol['config'])
    if ctx.smoke:cfg.update(epochs=5,train_samples=64,heldout_samples=32,random_samples=32)
    rng=np.random.default_rng(protocol['seed']);patterns=bars_and_stripes(cfg['side'])
    train=noisy_patterns(patterns,cfg['train_samples'],cfg['flip_probability'],rng)
    heldout=noisy_patterns(patterns,cfg['heldout_samples'],cfg['flip_probability'],rng)
    random=(rng.random((cfg['random_samples'],cfg['visible']))<.5).astype(float)
    W,b,c,history=train_rbm(train,heldout,cfg['hidden'],cfg['learning_rate'],cfg['epochs'],cfg['batch_size'],protocol['seed'],ctx.check)
    fe_heldout=float(rbm_free_energy(heldout,W,b,c).mean());fe_random=float(rbm_free_energy(random,W,b,c).mean())
    values=[fe_heldout,fe_random,*(v for h in history for v in h.values())]
    gate=dict(reconstruction_ratio_last_over_first=history[-1]['reconstruction_error']/history[0]['reconstruction_error'],
              free_energy_gap_random_minus_heldout=fe_random-fe_heldout,all_values_finite=int(bool(np.isfinite(values).all())),epochs_completed=len(history))
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    e=[h['epoch'] for h in history];fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    ax[0].plot(e,[h['train_free_energy'] for h in history],label='TRAIN');ax[0].plot(e,[h['heldout_free_energy'] for h in history],label='held-out')
    ax[0].axhline(fe_random,color='grey',ls='--',label='uniform random (final)');ax[0].set(title='Mean free energy F(v)',xlabel='epoch');ax[0].legend()
    ax[1].plot(e,[h['reconstruction_error'] for h in history]);ax[1].set(title='CD-1 reconstruction error',xlabel='epoch')
    fig.suptitle('T7 RBM on code-generated bars-and-stripes (toy data)');fig.tight_layout();fig.savefig(out/'rbm_free_energy.png',dpi=120);plt.close(fig)
    fig,axes=plt.subplots(2,8,figsize=(10,2.8))
    for j,a in enumerate(axes.ravel()):
        if j<W.shape[1]:a.imshow(W[:,j].reshape(cfg['side'],cfg['side']),cmap='coolwarm')
        a.axis('off')
    fig.suptitle('RBM hidden-unit weights');fig.savefig(out/'rbm_filters.png',dpi=120);plt.close(fig)
    st.write_json(out/'curves.json',history);np.savez(out/'rbm_weights.npz',W=W,b=b,c=c)
    return dict(gate=gate,metrics=dict(final=history[-1],heldout_free_energy=fe_heldout,random_free_energy=fe_random,distinct_patterns=len(patterns)))


if __name__=='__main__':st.cli(TRIAL,execute)
