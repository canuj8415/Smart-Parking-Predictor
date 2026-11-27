"""PyTorch pieces for the brief-gap trials: admitted crop loading, DCGAN, tiny Transformer forecaster,
occupancy-classifier inference, image perturbations and COCO-style box AP/mAP (torchvision.ops.box_iou).
"""
import csv
from collections import defaultdict
from datetime import datetime
import numpy as np
import torch
from torch import nn
from torchvision.ops import box_iou
from torchvision.transforms import functional as TF
from .provenance import ROOT

CROP_MANIFEST=ROOT/'data/manifests/pklot_crops.csv'
BIRMINGHAM=ROOT/'data/splits/birmingham-global-days-v1'


# ---------- admitted data only ----------
def crop_rows(split):
    """pklot_crops.csv TRAIN (training_exposed) or VALIDATION (development_exposed, ufpr05). TEST is consumed."""
    if split not in ('train','validation'):raise ValueError('Only TRAIN/VALIDATION crops are admitted; the test split is consumed')
    with CROP_MANIFEST.open(encoding='utf-8',newline='') as f:return [r for r in csv.DictReader(f) if r['split']==split]


def crop_paths(split):return [ROOT/r['path'] for r in crop_rows(split)]


def load_gray(rows,size=32):
    from PIL import Image
    return np.stack([np.asarray(Image.open(ROOT/r['path']).convert('L').resize((size,size)),dtype=np.float32).ravel()/255 for r in rows])


def load_rgb(rows):
    from PIL import Image
    return torch.stack([TF.to_tensor(Image.open(ROOT/r['path']).convert('RGB')) for r in rows])


def birmingham_windows(splits=('train','validation'),length=6,horizon_steps=1):
    """Same causal windows as forecasting.build_windows, read from the per-split CSVs so TEST rows are never parsed."""
    from .forecasting import windows_from_groups
    if 'test' in splits:raise ValueError('Birmingham TEST is closed')
    groups=defaultdict(list)
    for split in splits:
        with (BIRMINGHAM/f'{split}.csv').open(encoding='utf-8',newline='') as f:
            for r in csv.DictReader(f):
                if r['split']!=split:raise ValueError('Split file mixes splits')
                groups[(r['car_park_id'],r['capture_date'],split,int(r['capacity']))].append(
                    (datetime.fromisoformat(r['timestamp']),int(r['occupancy']),int(r['source_row'])))
    return windows_from_groups(groups,length=length,horizon_steps=horizon_steps,splits=splits)


# ---------- DCGAN (32x32 grayscale, 2-D latent so the latent plane can be drawn) ----------
class Generator(nn.Module):
    def __init__(self,z_dim=2):
        super().__init__()
        self.fc=nn.Sequential(nn.Linear(z_dim,128*4*4),nn.BatchNorm1d(128*4*4),nn.ReLU())
        def up(a,b):return [nn.ConvTranspose2d(a,b,4,2,1,bias=False),nn.BatchNorm2d(b),nn.ReLU()]
        self.net=nn.Sequential(*up(128,64),*up(64,32),nn.ConvTranspose2d(32,1,4,2,1),nn.Tanh())
    def forward(self,z):return self.net(self.fc(z).view(-1,128,4,4))


class Discriminator(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(1,32,4,2,1),nn.LeakyReLU(.2),nn.Conv2d(32,64,4,2,1,bias=False),nn.BatchNorm2d(64),nn.LeakyReLU(.2),
                               nn.Conv2d(64,128,4,2,1,bias=False),nn.BatchNorm2d(128),nn.LeakyReLU(.2),nn.Flatten(),nn.Linear(128*4*4,1))
    def forward(self,x):return self.net(x).squeeze(1)


def train_gan(x,*,z_dim=2,epochs=20,batch_size=128,learning_rate=2e-4,betas=(.5,.999),seed=0,check=None):
    """x: (N,1,32,32) in [-1,1]. Non-saturating BCE GAN. Returns (G,D,history)."""
    torch.manual_seed(seed);G=Generator(z_dim);D=Discriminator();bce=nn.BCEWithLogitsLoss()
    og=torch.optim.Adam(G.parameters(),lr=learning_rate,betas=betas);od=torch.optim.Adam(D.parameters(),lr=learning_rate,betas=betas)
    gen=torch.Generator().manual_seed(seed);history=[]
    for epoch in range(epochs):
        dl=gl=real=fake=0.;n=0
        for idx in torch.randperm(len(x),generator=gen).split(batch_size):
            if len(idx)<2:continue
            xb=x[idx];z=torch.randn(len(idx),z_dim,generator=gen);xf=G(z)
            od.zero_grad();sr=D(xb);sf=D(xf.detach())
            ld=bce(sr,torch.ones_like(sr))+bce(sf,torch.zeros_like(sf));ld.backward();od.step()
            og.zero_grad();sg=D(xf);lg=bce(sg,torch.ones_like(sg));lg.backward();og.step()
            k=len(idx);n+=k;dl+=ld.item()*k;gl+=lg.item()*k;real+=torch.sigmoid(sr).sum().item();fake+=torch.sigmoid(sf).sum().item()
        if check:check()
        history.append(dict(epoch=epoch+1,discriminator_loss=dl/n,generator_loss=gl/n,d_real_mean=real/n,d_fake_mean=fake/n))
    return G.eval(),D.eval(),history


# ---------- tiny Transformer encoder forecaster ----------
class TinyTransformerForecaster(nn.Module):
    def __init__(self,inputs=3,d_model=16,heads=2,layers=1,feedforward=32,length=6):
        super().__init__();self.embed=nn.Linear(inputs,d_model);self.position=nn.Parameter(torch.zeros(1,length,d_model))
        layer=nn.TransformerEncoderLayer(d_model,heads,feedforward,dropout=0.,batch_first=True)
        self.encoder=nn.TransformerEncoder(layer,layers,enable_nested_tensor=False);self.output=nn.Linear(d_model,1)
    def forward(self,x):
        h=self.encoder(self.embed(x)+self.position[:,:x.shape[1]])
        return torch.sigmoid(self.output(h[:,-1])).squeeze(-1)


def train_regressor(model,xtr,ytr,xiv,yiv,*,epochs,learning_rate,batch_size,seed,check=None):
    """Adam/MSE; keeps the epoch with the lowest INTERNAL-validation (TRAIN-derived) MSE."""
    torch.manual_seed(seed);opt=torch.optim.Adam(model.parameters(),lr=learning_rate);gen=torch.Generator().manual_seed(seed)
    best=float('inf');state=None;curves=[]
    for epoch in range(epochs):
        model.train();total=0.
        for idx in torch.randperm(len(xtr),generator=gen).split(batch_size):
            opt.zero_grad();loss=nn.functional.mse_loss(model(xtr[idx]),ytr[idx]);loss.backward();opt.step();total+=loss.item()*len(idx)
        model.eval()
        with torch.inference_mode():iv=nn.functional.mse_loss(model(xiv),yiv).item()
        curves.append(dict(epoch=epoch+1,train_mse=total/len(xtr),internal_validation_mse=iv))
        if iv<best:best=iv;state={k:v.detach().clone() for k,v in model.state_dict().items()}
        if check:check()
    model.load_state_dict(state);return model.eval(),curves


# ---------- occupancy classifier and perturbations ----------
def load_occupancy_classifier(path):
    from torchvision.models import resnet18
    bundle=torch.load(path,map_location='cpu',weights_only=True)
    model=resnet18(weights=None);model.fc=nn.Linear(512,2);model.load_state_dict(bundle['state_dict']);return model.eval(),bundle


NORMALIZE=([.485,.456,.406],[.229,.224,.225])


@torch.inference_mode()
def predict_probabilities(model,x,batch_size=64,check=None):
    """x: (N,3,H,W) in [0,1]; ImageNet-normalised here exactly as vision.normalize_crop. Returns P(occupied)."""
    out=[]
    for s in range(0,len(x),batch_size):
        out.append(model(TF.normalize(x[s:s+batch_size],*NORMALIZE)).softmax(1)[:,1])
        if check:check()
    return torch.cat(out).numpy()


PERTURBATIONS=('brightness_minus40','brightness_plus40','gaussian_blur_k5_s1.5','occlusion_25pct')


def perturb(x,kind,rng):
    """x: (C,H,W) in [0,1]. Occlusion: one mid-grey square covering 25% of the area at a seeded position."""
    if kind=='brightness_minus40':return (x*.6).clamp(0,1)
    if kind=='brightness_plus40':return (x*1.4).clamp(0,1)
    if kind=='gaussian_blur_k5_s1.5':return TF.gaussian_blur(x,[5,5],[1.5,1.5])
    if kind=='occlusion_25pct':
        h,w=x.shape[-2:];ph,pw=h//2,w//2;top=int(rng.integers(0,h-ph+1));left=int(rng.integers(0,w-pw+1))
        y=x.clone();y[:,top:top+ph,left:left+pw]=.5;return y
    raise ValueError('Unknown perturbation')


# ---------- COCO-style AP ----------
def average_precision(detections,truths,iou_threshold,ignore=None,return_curve=False):
    """101-point interpolated AP for one class (COCO convention).

    detections: [(image_id, score, [x1,y1,x2,y2])]; truths/ignore: {image_id: [[x1,y1,x2,y2], ...]}.
    Greedy by descending score: a detection is TP if its best still-unmatched truth has IoU >= threshold;
    otherwise it is skipped (neither TP nor FP) when it overlaps an ignore box at that IoU, else FP.
    Returns None when the class has no truth boxes.
    """
    npos=sum(len(v) for v in truths.values())
    if npos==0:return None
    tensor=lambda v:torch.tensor(v,dtype=torch.float32).reshape(-1,4)
    gt={k:tensor(v) for k,v in truths.items()};ig={k:tensor(v) for k,v in (ignore or {}).items()}
    used={k:np.zeros(len(v),bool) for k,v in gt.items()};flags=[]
    for image,score,box in sorted(detections,key=lambda d:-d[1]):
        b=tensor(box);g=gt.get(image)
        if g is not None and len(g):
            iou=box_iou(b,g)[0].numpy().copy();iou[used[image]]=-1;j=int(iou.argmax())
            if iou[j]>=iou_threshold:used[image][j]=True;flags.append(1);continue
        if image in ig and len(ig[image]) and box_iou(b,ig[image]).max().item()>=iou_threshold:continue
        flags.append(0)
    tp=np.cumsum(flags);fp=np.cumsum(1-np.asarray(flags))
    recall=tp/npos if len(flags) else np.zeros(0);precision=tp/np.maximum(tp+fp,1e-12) if len(flags) else np.zeros(0)
    envelope=np.maximum.accumulate(precision[::-1])[::-1] if len(flags) else precision
    ks=np.searchsorted(recall,np.linspace(0,1,101),side='left')
    ap=float(np.mean([envelope[k] if k<len(envelope) else 0. for k in ks]))
    return (ap,recall,precision) if return_curve else ap


IOU_THRESHOLDS=[round(t,2) for t in np.linspace(.5,.95,10)]


def coco_map(predictions,truths,classes,ignore=None):
    """predictions {image: [dict(label,score,box)]}, truths/ignore {image: [dict(label,box)]}.
    mAP@0.5 and mAP@[.5:.95] averaged over classes that have truth boxes."""
    per_class={}
    for c in classes:
        g={i:[t['box'] for t in ts if t['label']==c] for i,ts in truths.items()}
        if not sum(map(len,g.values())):continue
        ign={i:[t['box'] for t in ts if t['label']==c] for i,ts in (ignore or {}).items()}
        d=[(i,p['score'],p['box']) for i,ps in predictions.items() for p in ps if p['label']==c]
        per_class[c]={f'{t:.2f}':average_precision(d,g,t,ign) for t in IOU_THRESHOLDS}
    if not per_class:return dict(per_class={},map_50=None,map_50_95=None)
    return dict(per_class=per_class,map_50=float(np.mean([v['0.50'] for v in per_class.values()])),
                map_50_95=float(np.mean([np.mean(list(v.values())) for v in per_class.values()])))
