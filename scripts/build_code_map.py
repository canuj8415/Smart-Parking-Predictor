"""Build CODE_MAP/: feature-named folders that say which code file does what (no code is moved).

  python scripts/build_code_map.py

Each folder has a README listing its real files (path, the file's own docstring, main functions). Membership of
"used by the app" is computed by following imports from app.py, so it stays true when code changes.
"""
import ast,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'src/smart_parking';OUT=ROOT/'CODE_MAP'
MODS={p.stem for p in SRC.glob('*.py') if p.stem!='__init__'}

def tree(m):return ast.parse((SRC/f'{m}.py').read_text(encoding='utf-8'))
def deps(m):
    out=set()
    for n in ast.walk(tree(m)):
        if isinstance(n,ast.ImportFrom):
            if n.level==1:out|={n.module.split('.')[0]} if n.module else {a.name for a in n.names}
            elif n.module and n.module.startswith('smart_parking.'):out.add(n.module.split('.')[1])
    return out&MODS
used=set();todo=['app']
while todo:
    m=todo.pop()
    if m not in used:used.add(m);todo+=list(deps(m))

GROUPS=[  # (folder name, one-line description, modules)
 ('1_App_Window_All_Tabs_and_Startup','The desktop window itself: tabs, buttons, Status tab, Project panel, saving results. Start with app.py.',
  ['app','project_status','progress_reports','exports','events','provenance']),
 ('2_Image_and_Video_Tab__Vehicle_Detector_and_Bay_Classifier','The core model code: Faster R-CNN finds vehicles, ResNet18 head classifies each bay, both are fused, overlay drawn.',
  ['vision','occupancy_patches','layout','training','video','demo_assets','analysis_identity']),
 ('3_Live_Feed_and_History_Tabs__Singapore_and_Cameras','Live sources (official Singapore counts, saved replay) and the saved history of every live prediction.',
  ['live','live_history','prospective','singapore_history']),
 ('4_Entrance_Exit_Tab__Vehicle_Counting_Line','Counts vehicles crossing a line drawn on a video.',['flow','flow_setup']),
 ('5_Availability_Forecast_Tab__Persistence_vs_Ridge','Forecasting shown in the app: persistence champion vs ridge challenger, forecast exports.',
  ['champion_challenger','singapore_ridge','forecast_reports']),
 ('6_Convolution_Lab_Tab__2D_3D_Convolution_and_SVD','Hand-written convolution checked against PyTorch, and SVD image compression.',['convolution','decomposition']),
 ('7_Model_Training_and_Sealed_Trials__not_loaded_by_app','Code that TRAINS or EVALUATES models (run from scripts/): LSTM, VAE, GAN, Transformer, RBM, optimiser study, sealed-trial rules.',
  ['forecasting','generative','mlp_training','brief_torch','brief_numpy','sealed_trial']),
 ('8_Neural_Network_Basics_From_Scratch__not_loaded_by_app','Neurons, MLP with backpropagation written in NumPy, learning rules (Hebbian, Oja, Hopfield).',
  ['mlp','neural_basics','learning_rules']),
]
placed={m for _,_,ms in GROUPS for m in ms}
GROUPS.append(('9_Experiments_Data_Audits_and_Lessons__not_used_by_app','Research history: dataset checks, region/segmentation experiments, Singapore studies, lesson packages. Kept as evidence; the app never loads them.',
  sorted(MODS-placed)))

def info(m):
    t=tree(m);doc=(ast.get_docstring(t) or '').strip().split('\n')[0] or '(no description)'
    names=[n.name for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and not n.name.startswith('_')]
    return doc,', '.join(names[:8])+(' …' if len(names)>8 else '')

if OUT.exists():shutil.rmtree(OUT)
OUT.mkdir()
index=['# CODE_MAP — which code file does what','',
 'These folders are a **labelled map**: each README lists the real files (they stay in `src/smart_parking/`, so nothing breaks).',
 f'**Main code = folders 1–6** ({len(used)} files the app actually loads). Folders 7–9 are training, foundations and experiments.','',
 '| Folder | What it is for | Files | Used by the app |','|---|---|---|---|']
for name,desc,ms in GROUPS:
    ms=[m for m in ms if m in MODS]
    if not ms:continue
    d=OUT/name;d.mkdir()
    rows=[f'| `src/smart_parking/{m}.py` | {"Yes" if m in used else "No"} | {info(m)[0]} | {info(m)[1]} |' for m in ms]
    extra='\n\nAlso part of this feature: `run_app.py` (project root) starts the app.' if name.startswith('1_') else ''
    (d/'README.md').write_text(f'# {name.replace("__"," — ").replace("_"," ")}\n\n{desc}{extra}\n\n| File | Used by app | What it does (its own description) | Main functions / classes |\n|---|---|---|---|\n'+'\n'.join(rows)+'\n',encoding='utf-8')
    n_used=sum(m in used for m in ms)
    index.append(f'| [`{name}`]({name}/README.md) | {desc} | {len(ms)} | {n_used} of {len(ms)} |')
missing=used-placed-{'app'}
if missing:index+=['',f'Note: app also loads {sorted(missing)} (listed in folder 9).']
index+=['','Regenerate after code changes: `python scripts/build_code_map.py`. Full explanation: `FINAL/6_Code_Guide.pdf`.']
(OUT/'README.md').write_text('\n'.join(index)+'\n',encoding='utf-8')
print('wrote',OUT,'| app modules',len(used),'| total',len(MODS))
