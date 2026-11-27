"""Explicit online setup for T8: torchvision's official COCO RetinaNet ResNet50-FPN (v1) weights.

  python scripts/acquire_retinanet_weights.py      # run once, online, only when approved

Writes models/pretrained/retinanet_resnet50_fpn.pth (checksum prefix from the publisher filename) and a
receipt in data/resource_receipts.jsonl. SRC-MOD-004 still needs a row in the source/licensing records.
"""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from smart_parking.provenance import download
from torchvision.models.detection import RetinaNet_ResNet50_FPN_Weights

if __name__=='__main__':
    weights=RetinaNet_ResNet50_FPN_Weights.COCO_V1
    prefix=weights.url.rsplit('-',1)[-1].split('.')[0]
    path=download('SRC-MOD-004',weights.url,'models/pretrained/retinanet_resnet50_fpn.pth',
                  'Local academic research; externally pretrained COCO detector, not trained by student',prefix)
    print('SRC-MOD-004',path.name,path.stat().st_size,flush=True)
