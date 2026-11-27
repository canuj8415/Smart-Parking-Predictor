"""Rebuild data/training_gallery/: up to 40 small TRAIN-split sample images per training dataset.

Run:  python scripts/build_training_gallery.py
Reads only TRAIN-role files. It never opens ACPDS TEST, Birmingham test rows, consumed PKLot groups
(those are filtered with the role ledger) or Singapore final data. Images are resized (max 320 px) to JPEG q85.
"""
import csv, io, json, shutil, sys, tarfile
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/training_gallery'
MAXN, MAXPX, Q = 40, 320, 85
LEDGER = next((ROOT / 'experiments/results').glob('PKLOT-ALL-ROLES-*/current_group_roles.csv'))
OPEN_SPACE = ROOT / 'data/raw/open_space_official/d4ea8d0afed823665c70102190641f2de28b6603/publisher.tar.gz'


def rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def source(sid):
    return next(r for r in rows(ROOT / 'data/source_manifest.csv') if r['source_id'] == sid)


def spread(items, n=MAXN):
    """n evenly spaced items (deterministic, no outcome-based choice)."""
    if len(items) <= n:
        return list(items)
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def save(img, dest):
    img = img.convert('RGB')
    img.thumbnail((MAXPX, MAXPX))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, 'JPEG', quality=Q)


def pklot_train():
    ok = {(r['camera_id'], r['capture_date']) for r in rows(LEDGER) if r['status'] == 'training_exposed'}
    seen, items = set(), []
    exp = json.loads((ROOT / 'data/manifests/occupancy_expansion_v1.json').read_text(encoding='utf-8'))['frames']
    cand = [(r['camera_id'], r['date'], r['image'], r['image_sha256']) for r in rows(ROOT / 'data/manifests/pklot_frames.csv') if r['split'] == 'train']
    cand += [(f['camera_id'], f['date'], f['image'], f['image_sha256']) for f in exp if f['role'] == 'train']
    for cam, date, image, sha in cand:
        if (cam, date) in ok and sha not in seen:
            seen.add(sha)
            items.append((cam, date, ROOT / image.replace('\\', '/')))
    items.sort(key=lambda t: (t[0], t[1], t[2].name))
    crops = Counter(r['split'] for r in rows(ROOT / 'data/manifests/pklot_crops.csv'))
    return items, crops


def build():
    if OUT.exists():
        shutil.rmtree(OUT)  # only our own generated folder
    OUT.mkdir(parents=True)
    index = []

    # 1. PKLot
    items, crops = pklot_train()
    pick = [t for t in spread(items) if t[2].exists()]
    for cam, date, p in pick:
        save(Image.open(p), OUT / 'pklot' / f'{cam}_{p.stem}.jpg')
    s = source('SRC-DS-001')
    index.append(dict(dataset='PKLot (UFPR/PUCPR)', folder='pklot', split='train', total_train_count=len(items), samples_copied=len(pick),
                      licence=s['license'], source=s['source_url'], unit='full frames (1280x720)',
                      extra=f"{crops['train']} train slot crops in data/manifests/pklot_crops.csv; labels: occupied/vacant per slot polygon; only camera/dates marked training_exposed in the role ledger"))

    # 2. ACPDS (TRAIN frames only; TEST is never touched)
    dev = json.loads((ROOT / 'data/processed/acpds_development_v1/development_images.json').read_text(encoding='utf-8'))
    tr = sorted((f for f in dev['frames'] if f['role'] == 'train'), key=lambda f: f['name'])
    pick = [f for f in spread(tr) if (ROOT / f['image']).exists()]
    for f in pick:
        save(Image.open(ROOT / f['image']), OUT / 'acpds' / (Path(f['name']).stem + '.jpg'))
    s = source('SRC-DS-021')
    index.append(dict(dataset='ACPDS (action-camera parking)', folder='acpds', split='train', total_train_count=len(tr), samples_copied=len(pick),
                      licence=s['license'], source=s['source_url'], unit='full frames',
                      extra=f"{dev.get('training_spaces', '?')} labelled training spaces; labels: occupied/vacant per space; the dataset TEST part was never opened"))

    # 3. Open-Space (train images inside the publisher tarball)
    audit = next((ROOT / 'data/splits/open-space-train-audit-v1').glob('*/frames.json'))
    frames = sorted(f['image'] for f in json.loads(audit.read_text(encoding='utf-8')) if f['publisher_split'] == 'train')
    wanted = {n: None for n in spread(frames)}
    copied = 0
    if OPEN_SPACE.exists():
        with tarfile.open(OPEN_SPACE) as t:
            for m in t:
                key = m.name.split('/', 1)[-1]
                if key in wanted and m.isfile():
                    save(Image.open(io.BytesIO(t.extractfile(m).read())), OUT / 'open_space' / Path(key).name)
                    copied += 1
    s = source('SRC-DS-018')
    index.append(dict(dataset='Open-Space Parking Occupancy', folder='open_space', split='train', total_train_count=len(frames), samples_copied=copied,
                      licence=s['license'], source=s['source_url'], unit='full photos',
                      extra='16448 qualified slot crops used in head studies; labels: space-occupied / space-vacant polygons'))

    # 4. Tabular sets (no images)
    bhm = sum(1 for _ in rows(ROOT / 'data/splits/birmingham-global-days-v1/train.csv'))
    s = source('SRC-DS-003')
    index.append(dict(dataset='UCI Parking Birmingham', folder='birmingham', split='train', total_train_count=bhm, samples_copied=0,
                      licence=s['license'], source=s['source_url'], unit='timestamped occupancy rows (tabular, no images)',
                      extra='used for the occupancy forecasting experiments; label = occupancy count per car park'))
    sg = next((ROOT / 'data/processed/singapore_history').glob('*/examples.csv'))
    sgn = sum(1 for r in rows(sg) if r['role'] == 'train')
    s = source('SRC-LIVE-001')
    index.append(dict(dataset='Singapore Carpark Availability', folder='singapore', split='train', total_train_count=sgn, samples_copied=0,
                      licence=s['license'], source=s['source_url'], unit='forecast training examples (tabular, no images)',
                      extra='used for the ridge forecast fit; label = available lots ~30 min later'))

    for d in index:
        folder = OUT / d['folder']
        folder.mkdir(exist_ok=True)
        note = '' if d['samples_copied'] else '\nNo sample images: this dataset is tabular, or its images are not available locally.\n'
        (folder / 'README.md').write_text(
            f"# {d['dataset']}\n\n- Source: {d['source']}\n- Licence: {d['licence']}\n- Split shown: {d['split']} only\n"
            f"- Training items used in total: {d['total_train_count']} ({d['unit']})\n- Sample images here: {d['samples_copied']} (max {MAXN}, longest side {MAXPX}px, JPEG q{Q})\n"
            f"- Labels / notes: {d['extra']}\n{note}", encoding='utf-8')

    cols = ['dataset', 'split', 'total_train_count', 'samples_copied', 'licence', 'source']
    with (OUT / 'index.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(index)
    lines = ['# Training data gallery', '', 'Regenerate with `python scripts/build_training_gallery.py`. TRAIN split only; images resized to 320 px max. '
             'Test, consumed and quarantined groups are never read.', '', '| Dataset | Split | Total train items | Samples copied | Licence | Source |', '|---|---|---:|---:|---|---|']
    lines += [f"| [{d['dataset']}]({d['folder']}/README.md) | {d['split']} | {d['total_train_count']} | {d['samples_copied']} | {d['licence'][:90]} | {d['source']} |" for d in index]
    lines += ['', 'Datasets without images here: Birmingham and Singapore are tabular. CNRPark+EXT images were deferred (metadata only, never trained). '
              'DAVIS, UVG, NDISPark, MetaPKLot and Drive-Thru were used for evaluation or inspection, not training. '
              'The ResNet18 backbone was pretrained externally on ImageNet; that data is not stored here.']
    (OUT / 'INDEX.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return index


if __name__ == '__main__':
    for d in build():
        print(d['dataset'], d['total_train_count'], d['samples_copied'])
    sys.exit(0)
