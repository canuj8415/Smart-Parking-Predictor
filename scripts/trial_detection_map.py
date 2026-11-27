"""T8 sealed trial: COCO-style mAP@0.5 and mAP@[.5:.95] (own implementation on torchvision.ops.box_iou) for Faster R-CNN
ResNet50-FPN v2 and RetinaNet ResNet50-FPN on the 11 admitted UVG HighwayView DEVELOPMENT frames (car/truck boxes).

  python scripts/trial_detection_map.py --smoke | --seal | --run <RUN-ID>
Inputs are the frozen input_*.png / truth_*.json of UVG-DETECTORS-20261026T131820602234Z (960x540). Reused DEV, not
independent. Refuses to seal until RetinaNet weights exist (python scripts/acquire_retinanet_weights.py, online, once).
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st

SOURCE=ROOT/'experiments/results/UVG-DETECTORS-20261026T131820602234Z'
FRAMES=[1,61,121,181,241,300,361,421,481,541,600]
FASTER=ROOT/'models/pretrained/fasterrcnn_resnet50_fpn_v2.pth'
COCO={3:'car',8:'truck'}
CLASSES=['car','truck']


def retinanet_weights():
    found=sorted((ROOT/'models/pretrained').glob('retinanet_resnet50_fpn*.pth'))
    return found[0] if found else None


def preflight():
    if retinanet_weights() is None:
        raise SystemExit('RetinaNet weights missing in models/pretrained/retinanet_resnet50_fpn*.pth; run scripts/acquire_retinanet_weights.py (online) first')


def inputs():
    return {'frames':[SOURCE/f'input_{f:04d}.png' for f in FRAMES],'truth':[SOURCE/f'truth_{f:04d}.json' for f in FRAMES],
            'source_protocol':[SOURCE/'protocol.json'],'fasterrcnn_weights':[FASTER],'retinanet_weights':[p for p in [retinanet_weights()] if p]}


TRIAL=dict(prefix='T8-DETECTION-MAP',kind='validation',seed=20261128,source_ids=['SRC-DS-019','SRC-MOD-001','SRC-MOD-004'],
    hypothesis='On the 11 admitted UVG DEV frames, unchanged COCO Faster R-CNN v2 and RetinaNet differ in car/truck mAP@0.5 by more than 0.05 (direction not assumed).',
    splits='UVG-VCM HighwayView DEVELOPMENT, 11 frozen frames from UVG-DETECTORS-20261026T131820602234Z (reused DEV, not independent); HighwayDrive reserved unopened',
    config=dict(frames=FRAMES,input_size=[960,540],min_size=960,max_size=960,score_threshold=.05,detections_per_image=150,
                classes=dict(car='COCO 3',truck='COCO 8'),other_predicted_classes='dropped (train excluded from truth; motorcycle/bus unassigned)',
                truth='supplied car/truck boxes with both sides >= 4 px; smaller supplied boxes are ignore regions (match -> neither TP nor FP)',
                ap='101-point interpolated, greedy by score per class, IoU thresholds 0.50:0.05:0.95, mean over classes with truth',
                comparison_rule='|RetinaNet - Faster mAP@0.5| > 0.05 counts as a difference on this clip; otherwise no difference claimed'),
    decision_rule=dict(checks=[dict(metric='frames_evaluated',op='==',value=11),dict(metric='abs_map50_difference',op='>',value=.05)],
        pass_outcome='ARCHITECTURES_DIFFER_ON_DEV: report both mAPs with direction; reused DEV, no deployment claim',
        fail_outcome='NO_DIFFERENCE_CLAIMED_OR_INCOMPLETE: report both mAPs as measured; no ranking claimed'),
    code=['scripts/trial_detection_map.py','src/smart_parking/brief_torch.py','src/smart_parking/sealed_trial.py'],
    inputs=inputs,preflight=preflight,
    scope='11 frames of one highway clip, reused DEV; supplied boxes are not exhaustive, so unlabelled vehicles count as false positives; not parking-lot mAP',
    limitations=['Ground truth not established as exhaustive (precision pessimistic)','One clip, 11 frames, reused DEV','COCO-pretrained weights unchanged; pretraining overlap not audited',
                 'Highway traffic, not parking occupancy'],
    registry=dict(run_type='Sealed brief-gap trial T8: detection mAP Faster R-CNN v2 vs RetinaNet (reused DEV)',architecture='Faster R-CNN R50-FPN v2; RetinaNet R50-FPN'))


def detector(kind,path):
    import torch
    from torchvision.models.detection import fasterrcnn_resnet50_fpn_v2,retinanet_resnet50_fpn,retinanet_resnet50_fpn_v2
    if kind=='fasterrcnn':
        model=fasterrcnn_resnet50_fpn_v2(weights=None,weights_backbone=None,min_size=960,max_size=960,box_score_thresh=.05,box_detections_per_img=150)
    else:
        build=retinanet_resnet50_fpn_v2 if '_v2' in Path(path).name else retinanet_resnet50_fpn
        model=build(weights=None,weights_backbone=None,min_size=960,max_size=960,score_thresh=.05,detections_per_img=150)
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True));return model.eval()


def load_truth(ctx):
    if ctx.smoke:
        rng=np.random.default_rng(0);truth={}
        for f in FRAMES[:3]:
            boxes=[[x,y,x+30,y+20] for x,y in rng.uniform(0,400,(4,2))];truth[f]=[dict(label='car',box=b,eligible=True) for b in boxes]+[dict(label='truck',box=[500,50,560,90],eligible=True),dict(label='car',box=[1,1,3,3],eligible=False)]
        return truth
    return {f:st.read_json(SOURCE/f'truth_{f:04d}.json')['objects'] for f in FRAMES}


def predict(kind,path,ctx,truth):
    if ctx.smoke:
        rng=np.random.default_rng(1)
        return {f:[dict(label=t['label'],score=float(rng.uniform(.3,1)),box=(np.array(t['box'])+rng.normal(0,2,4)).tolist()) for t in ts]+
                [dict(label='car',score=.2,box=[700,300,730,320])] for f,ts in truth.items()}
    import torch
    from PIL import Image
    from torchvision.transforms import functional as TF
    model=detector(kind,path);out={}
    for f in FRAMES:
        with torch.inference_mode():p=model([TF.to_tensor(Image.open(SOURCE/f'input_{f:04d}.png').convert('RGB'))])[0]
        out[f]=[dict(label=COCO[int(l)],score=float(s),box=b.tolist()) for b,l,s in zip(p['boxes'],p['labels'],p['scores']) if int(l) in COCO];ctx.check()
    del model;return out


def execute(protocol,out,ctx):
    import torch
    from smart_parking.brief_torch import coco_map,average_precision
    torch.set_num_threads(4);truth=load_truth(ctx)
    gt={f:[t for t in ts if t['eligible']] for f,ts in truth.items()};ignore={f:[t for t in ts if not t['eligible']] for f,ts in truth.items()}
    models={'fasterrcnn':FASTER,'retinanet':retinanet_weights()};results={};preds={}
    for kind,path in models.items():
        preds[kind]=predict(kind,path,ctx,truth);results[kind]=coco_map(preds[kind],gt,CLASSES,ignore)
        st.write_json(out/f'{kind}_predictions.json',{str(f):v for f,v in preds[kind].items()})
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(5.5,4))
    for kind in models:
        d=[(f,p['score'],p['box']) for f,ps in preds[kind].items() for p in ps if p['label']=='car']
        ap,r,p=average_precision(d,{f:[t['box'] for t in ts if t['label']=='car'] for f,ts in gt.items()},.5,
                                 {f:[t['box'] for t in ts if t['label']=='car'] for f,ts in ignore.items()},return_curve=True)
        ax.plot(r,p,label=f'{kind} car AP50={ap:.3f}')
    ax.set(title='Car precision-recall @IoU 0.5\nUVG DEV 11 frames (reused DEV, non-exhaustive truth)',xlabel='recall',ylabel='precision',xlim=(0,1),ylim=(0,1.02));ax.legend()
    fig.tight_layout();fig.savefig(out/'pr_curves.png',dpi=120);plt.close(fig)
    if not ctx.smoke:
        from PIL import Image,ImageDraw
        f=FRAMES[5];image=Image.open(SOURCE/f'input_{f:04d}.png').convert('RGB');draw=ImageDraw.Draw(image)
        for t in gt[f]:draw.rectangle(t['box'],outline='lime',width=2)
        for kind,colour in (('fasterrcnn','cyan'),('retinanet','magenta')):
            for p in preds[kind][f]:
                if p['score']>=.5:draw.rectangle(p['box'],outline=colour,width=1)
        draw.text((6,5),f'frame {f}: truth lime, Faster cyan, RetinaNet magenta (score>=0.5); DEV',fill='white');image.save(out/'detections_frame.png')
    a=results['fasterrcnn']['map_50'];b=results['retinanet']['map_50']
    gate=dict(frames_evaluated=len(truth),fasterrcnn_map_50=a,retinanet_map_50=b,fasterrcnn_map_50_95=results['fasterrcnn']['map_50_95'],
              retinanet_map_50_95=results['retinanet']['map_50_95'],abs_map50_difference=None if a is None or b is None else abs(b-a))
    return dict(gate=gate,metrics=dict(results=results,truth_boxes=sum(map(len,gt.values())),ignored_boxes=sum(map(len,ignore.values())),
                                       weights={k:st.rel(v) if v else None for k,v in models.items()}))


if __name__=='__main__':st.cli(TRIAL,execute)
