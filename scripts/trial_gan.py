"""T1 sealed trial: small DCGAN (2-D latent) on the same PKLot TRAIN crops the VAE used, plus a VAE latent-space
scatter of TRAIN crops coloured by occupied/empty from the existing models/checkpoints/crop_vae.pt.

  python scripts/trial_gan.py --smoke | --seal | --run <RUN-ID>
TRAIN crops only (32x32 grayscale as generative.py); VALIDATION/TEST crops are not read. Samples are synthetic.
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st

VAE=ROOT/'models/checkpoints/crop_vae.pt'


def inputs():
    from smart_parking.brief_torch import CROP_MANIFEST,crop_paths
    return {'crop_manifest':[CROP_MANIFEST],'train_crops':crop_paths('train'),'vae_checkpoint':[VAE]}


TRIAL=dict(prefix='T1-GAN',kind='training',seed=20261121,source_ids=['SRC-DS-001'],
    hypothesis='A small DCGAN with a 2-D latent trains to completion on PKLot TRAIN crops with finite discriminator/generator losses; the existing VAE 2-D latent means of TRAIN crops are drawn coloured by label (descriptive).',
    splits='pklot_crops.csv TRAIN only (pucpr + ufpr04, training_exposed); VALIDATION/TEST unread',
    config=dict(image_size=32,grayscale=True,pixel_range='[-1,1] for GAN, [0,1] for VAE',z_dim=2,epochs=20,batch_size=128,learning_rate=2e-4,betas=[.5,.999],
                loss='non-saturating BCE-with-logits',generator='Linear(2,2048)+BN+ReLU, 3x ConvTranspose(4,2,1) 128-64-32-1, Tanh',
                discriminator='3x Conv(4,2,1) 32-64-128 + LeakyReLU(0.2) + BN, Linear(2048,1)',latent_grid='8x8 over [-2.5,2.5]^2',
                vae='generative.CropVAE from models/checkpoints/crop_vae.pt, posterior means, no retraining'),
    decision_rule=dict(checks=[dict(metric='all_epochs_completed',op='==',value=1),dict(metric='losses_finite',op='==',value=1),dict(metric='figures_saved',op='>=',value=4)],
        pass_outcome='GAN_TRAINED: cite as completed generative lab with latent plots (samples synthetic; no quality or augmentation-benefit claim)',
        fail_outcome='GAN_FAILED: record negative result; any rerun needs a new seal'),
    code=['scripts/trial_gan.py','src/smart_parking/brief_torch.py','src/smart_parking/generative.py','src/smart_parking/sealed_trial.py'],
    inputs=inputs,scope='Educational generative lab on TRAIN crops; synthetic images; no accuracy claim',
    limitations=['No sample-quality metric (FID etc.) computed','2-D latent limits sample quality by design','VAE scatter is in-sample (TRAIN crops)','One seed'],
    registry=dict(run_type='Sealed brief-gap trial T1: DCGAN + VAE latent visualisation',architecture='DCGAN 32x32, z=2; VAE 1024-128-2',optimizer='Adam',
                  learning_rate=2e-4,epochs=20,batch_size=128))


def execute(protocol,out,ctx):
    import torch
    from smart_parking.brief_torch import train_gan,crop_rows,load_gray
    from smart_parking.generative import CropVAE
    torch.set_num_threads(4);cfg=dict(protocol['config'])
    if ctx.smoke:
        cfg.update(epochs=2,batch_size=16);x=torch.rand(48,1024);labels=np.arange(48)%2;vae=CropVAE().eval()
    else:
        rows=crop_rows('train');x=torch.tensor(load_gray(rows,cfg['image_size']));labels=np.array([int(r['label']) for r in rows])
        vae=CropVAE();vae.load_state_dict(torch.load(VAE,map_location='cpu',weights_only=True)['state_dict']);vae.eval()
    ctx.check()
    G,D,history=train_gan(x.view(-1,1,32,32)*2-1,z_dim=cfg['z_dim'],epochs=cfg['epochs'],batch_size=cfg['batch_size'],learning_rate=cfg['learning_rate'],
                          betas=tuple(cfg['betas']),seed=protocol['seed'],check=ctx.check)
    with torch.inference_mode():
        ticks=torch.linspace(-2.5,2.5,8);grid=torch.stack(torch.meshgrid(ticks,ticks,indexing='xy'),-1).reshape(-1,2)
        latent_grid=(G(grid)+1)/2;samples=(G(torch.randn(64,cfg['z_dim'],generator=torch.Generator().manual_seed(protocol['seed'])))+1)/2
        mu=vae(x,False)[1].numpy()
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    def tile(images,path,title):
        fig,axes=plt.subplots(8,8,figsize=(7,7.4))
        for a,img in zip(axes.ravel(),images):a.imshow(img[0].numpy(),cmap='gray',vmin=0,vmax=1);a.axis('off')
        fig.suptitle(title);fig.tight_layout();fig.savefig(path,dpi=110);plt.close(fig)
    tile(latent_grid,out/'gan_latent_grid.png','DCGAN generator over the 2-D latent plane z in [-2.5,2.5]^2 (synthetic)')
    tile(samples,out/'gan_samples.png','DCGAN samples z~N(0,I) (explicitly synthetic)')
    e=[h['epoch'] for h in history];fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    ax[0].plot(e,[h['discriminator_loss'] for h in history],label='discriminator');ax[0].plot(e,[h['generator_loss'] for h in history],label='generator')
    ax[0].set(title='GAN losses (TRAIN)',xlabel='epoch');ax[0].legend()
    ax[1].plot(e,[h['d_real_mean'] for h in history],label='D(real)');ax[1].plot(e,[h['d_fake_mean'] for h in history],label='D(fake)')
    ax[1].set(title='Mean discriminator output',xlabel='epoch',ylim=(0,1));ax[1].legend();fig.tight_layout();fig.savefig(out/'gan_losses.png',dpi=120);plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4.6))
    for value,name,colour in ((0,'empty','tab:green'),(1,'occupied','tab:red')):
        m=labels==value;ax.scatter(mu[m,0],mu[m,1],s=6,alpha=.5,c=colour,label=f'{name} (n={int(m.sum())})')
    ax.set(title='VAE latent means, PKLot TRAIN crops (in-sample)',xlabel='latent 1',ylabel='latent 2');ax.legend()
    fig.tight_layout();fig.savefig(out/'vae_latent_scatter.png',dpi=120);plt.close(fig)
    st.write_json(out/'curves.json',history);torch.save(dict(generator=G.state_dict(),z_dim=cfg['z_dim']),out/'gan_generator.pt')
    pooled=np.sqrt((mu[labels==0].var(0)+mu[labels==1].var(0))/2)
    separation=float(np.linalg.norm((mu[labels==1].mean(0)-mu[labels==0].mean(0))/np.maximum(pooled,1e-8)))
    values=[v for h in history for v in h.values()]
    gate=dict(all_epochs_completed=int(len(history)==cfg['epochs']),losses_finite=int(bool(np.isfinite(values).all())),
              figures_saved=len(list(out.glob('*.png'))),vae_latent_standardised_class_separation=separation)
    return dict(gate=gate,metrics=dict(final=history[-1],train_crops=len(x),labels=dict(empty=int((labels==0).sum()),occupied=int((labels==1).sum()))))


if __name__=='__main__':st.cli(TRIAL,execute)
