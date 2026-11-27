"""Build FINAL/6_Code_Guide.pdf: where the code is, what the main code is, what each part does, and every model.

  python scripts/build_code_guide.py

Curated explanations for the main path; the module appendix is generated from the source (docstrings + public names),
so every file and function named here exists.
"""
import ast,html,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'src/smart_parking';OUT=ROOT/'FINAL';OUT.mkdir(exist_ok=True)

def mod(name):
    tree=ast.parse((SRC/f'{name}.py').read_text(encoding='utf-8'))
    doc=(ast.get_docstring(tree) or '').strip().split('\n')[0]
    names=[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and not n.name.startswith('_')]
    return doc,names

def code(t):return f'<code>{html.escape(t)}</code>'

MAIN=[  # (step, file, function, what it does)
 ('1 Start','run_app.py','launch()','Checks Python packages and model files (environment.py), then opens the window ParkingApp.'),
 ('2 Window','src/smart_parking/app.py','class ParkingApp','The whole desktop app: 10 tabs, buttons, background threads (task), error dialogs. Each button calls one method, e.g. analyze(), start_live(), toggle_grid().'),
 ('3 Bays','src/smart_parking/layout.py','load_layout(), validate_layout(), crop_slot()','Reads the bay polygons (JSON or PKLot XML), checks they are valid, and cuts each bay out of the photo as a 96x96 crop.'),
 ('4 Detect','src/smart_parking/vision.py','VisionEngine.analyze()','Runs Faster R-CNN ResNet50-FPN (or Mask R-CNN) on the photo and keeps vehicle classes (car, motorcycle, bus, truck) above the threshold.'),
 ('5 Classify','src/smart_parking/vision.py','VisionEngine.analyze() + normalize_crop()','Each bay crop goes through the ResNet18 classifier (frozen ImageNet backbone + our trained 2-class head) and gets P(occupied).'),
 ('6 Fuse','src/smart_parking/occupancy_patches.py','assign_occupancy_patches()','Combines classifier probability and detector overlap: P>=0.75 occupied, P<=0.25 and no car vacant, otherwise uncertain. One car supports at most one bay.'),
 ('7 Show','src/smart_parking/vision.py','render_overlay()','Draws green/red/yellow bays and blue vehicle boxes; app shows counts.'),
 ('8 Small cars','src/smart_parking/vision.py','analyze_tiled(), merge_tile_detections()','Optional: runs the detector on overlapping tiles and merges boxes with NMS so small/far cars are found.'),
 ('9 Live feed','src/smart_parking/live.py, live_history.py','get_live(), parse_feed(); record()','Fetches official Singapore car-park counts (max once/min), or frames from URL/video/webcam; every refresh is saved to data/live_history/predictions.jsonl.'),
 ('10 Forecast','src/smart_parking/forecasting.py, champion_challenger.py','load_forecast(); compare(), run_round()','Persistence is the live forecaster; a ridge challenger is compared under a locked rule and only replaces it if clearly better (it was not).'),
]

MODELS=[  # (model, code, trained by us?, result)
 ('Faster R-CNN ResNet50-FPN v2','vision.py: VisionEngine','No, COCO pretrained','mAP@0.5 0.870 on reused DEV clip (T8)'),
 ('Mask R-CNN ResNet50-FPN','vision.py: VisionEngine("maskrcnn")','No, COCO pretrained','recall 67/153 and 87/153'),
 ('RetinaNet ResNet50-FPN','scripts/trial_detection_map.py','No, COCO pretrained','mAP@0.5 0.389: lost to Faster R-CNN'),
 ('ResNet18 occupancy classifier','training.py: train_vision(); vision.py loads models/checkpoints/occupancy_resnet18.pt','Head trained (1,026 params)','0.9528 on unseen camera; baseline 0.711'),
 ('U-Net bay segmenter','training.py: ParkingUNet','Yes','IoU 0.2518 (weak, research frozen)'),
 ('From-scratch MLP','mlp.py: MLP (forward, loss_and_gradients, step, gradient_check)','Yes, pure NumPy','grad check 1.72e-11; Momentum 0.975 vs GD 0.638'),
 ('LSTM forecaster','forecasting.py: OccupancyLSTM, train_forecast()','Yes','MAE 121.2 vs persistence 61.1 (worse)'),
 ('Tiny Transformer','brief_torch.py: TinyTransformerForecaster','Yes','MAE 50.8 vs persistence 40.2 (worse)'),
 ('Persistence / ridge','champion_challenger.py; singapore_ridge.py','Ridge yes','Round 2: 4.49 vs 4.81 MAE, persistence kept'),
 ('VAE','generative.py: CropVAE, train_vae()','Yes','recon MSE 0.0267, 2-D latent'),
 ('GAN','brief_torch.py: Generator, Discriminator, train_gan()','Yes','trained 20 epochs (no quality claim)'),
 ('RBM','brief_numpy.py: rbm_cd1_step(), train_rbm()','Yes','learns toy patterns (concept lab)'),
 ('Manual convolution','convolution.py: manual_conv2d(), convolution_demo()','n/a','matches PyTorch, error ~1e-7'),
]

TALK=[  # what to say when the teacher opens a file
 ('Open app.py','"This is the user interface only. When I press Analyze it calls analyze(), which starts VisionEngine.analyze in a background thread so the window never freezes, then _show_analysis() shows the counts."'),
 ('Open vision.py','"VisionEngine loads two networks: the COCO Faster R-CNN detector and my trained ResNet18 head. analyze() detects vehicles, classifies every bay crop with softmax, and assign_occupancy fuses both into vacant / occupied / uncertain."'),
 ('Open training.py','"train_vision() trains only the last linear layer of ResNet18 (512 to 2) with cross-entropy and Adam; the backbone is frozen, which suits our small dataset of 2,605 crops."'),
 ('Open mlp.py','"This is my neural network without PyTorch: forward is tanh then sigmoid, loss_and_gradients is backprop by the chain rule, step does SGD / Momentum / Nesterov, and gradient_check compares with numerical gradients (error 1.7e-11)."'),
 ('Open forecasting.py','"OccupancyLSTM takes 6 half-hour steps and predicts occupancy 30 minutes ahead. It lost to persistence, so the app uses persistence and I report the LSTM honestly."'),
]

groups={'App and UI':['app','live_history','project_status','environment','exports'],
 'Vision and occupancy':['vision','layout','occupancy_patches','training','demo_assets','analysis_identity'],
 'Forecasting and live data':['forecasting','live','champion_challenger','singapore_ridge','prospective'],
 'Neural-network foundations':['mlp','mlp_training','neural_basics','learning_rules','convolution','brief_numpy','brief_torch','generative']}
rows=[]
for g,ms in groups.items():
    for m in ms:
        if (SRC/f'{m}.py').exists():
            d,n=mod(m);rows.append(f'<tr><td>{html.escape(g)}</td><td>{code(m+".py")}</td><td>{html.escape(d)}</td><td>{html.escape(", ".join(n[:8]))}</td></tr>')
core={m for ms in groups.values() for m in ms}
others=sorted(p.stem for p in SRC.glob('*.py') if p.stem not in core and p.stem!='__init__')
other_rows=''.join(f'<tr><td>{code(m+".py")}</td><td>{html.escape(mod(m)[0])}</td></tr>' for m in others)

doc=f'''<!doctype html><html><head><meta charset="utf-8"><title>Code Guide</title><style>
body{{font-family:Segoe UI,Arial;font-size:11pt;color:#1f2937;margin:28px}} h1{{color:#1a73e8;margin:0}} h2{{color:#1a73e8;border-bottom:2px solid #19b394;padding-bottom:3px;margin-top:22px}}
table{{border-collapse:collapse;width:100%;font-size:9.5pt;margin:6px 0}} td,th{{border:1px solid #cbd5e1;padding:4px 6px;vertical-align:top}} th{{background:#e8f0fe;text-align:left}}
code{{background:#f1f5f9;padding:0 3px;font-size:9pt}} .box{{background:#f0fdf4;border-left:4px solid #19b394;padding:8px 12px;margin:8px 0}} .small{{font-size:9pt;color:#475569}}
</style></head><body>
<h1>PARK / SENSE — Code Guide</h1><p><b>Anuj Chouhan · SAP 590015092 · Batch 22 · B.Tech CSE (AIML)</b> · Deep Learning PBL Project 52 · Python / PyTorch, CPU</p>

<h2>1. Where the code is</h2>
<table><tr><th>Folder / file</th><th>What it holds</th></tr>
<tr><td>{code("run_app.py")}</td><td><b>Entry point.</b> Run this (or launch_parking.cmd) to start the app.</td></tr>
<tr><td>{code("src/smart_parking/")}</td><td><b>All main code</b> ({len(list(SRC.glob("*.py")))} modules). The app, models, training, forecasting.</td></tr>
<tr><td>{code("scripts/")}</td><td>Command-line tools: training trials ({code("trial_*.py")}), benchmarks, report/video builders.</td></tr>
<tr><td>{code("tests/")}</td><td>565 automatic tests: {code("python scripts\\run_project_tests.py")}</td></tr>
<tr><td>{code("notebooks/")}</td><td>Jupyter notebooks; {code("15_end_to_end_editable_pipeline.ipynb")} walks the whole pipeline step by step.</td></tr>
<tr><td>{code("models/")}</td><td>Model cards, trained weights ({code("checkpoints/")}), downloaded pretrained weights ({code("pretrained/")}).</td></tr>
<tr><td>{code("experiments/")}</td><td>Proof of every run: registry CSV + one folder per run (rules, results, figures).</td></tr>
<tr><td>{code("data/")}</td><td>Datasets (raw), prepared crops (processed), train/val/test lists (splits), training image samples (training_gallery).</td></tr></table>

<h2>2. The main code (what runs when you press Analyze)</h2>
<div class="box"><b>One sentence:</b> run_app.py opens <b>app.py</b>; pressing Analyze calls <b>vision.py</b>, which detects vehicles with Faster R-CNN, classifies every bay with our ResNet18 head, fuses both in <b>occupancy_patches.py</b>, and draws the result.</div>
<table><tr><th>Step</th><th>File</th><th>Function</th><th>What it does</th></tr>
{"".join(f"<tr><td>{s}</td><td>{code(f)}</td><td>{code(fn)}</td><td>{html.escape(w)}</td></tr>" for s,f,fn,w in MAIN)}</table>

<h2>3. What to say when the teacher opens a file</h2>
<table><tr><th>File</th><th>Say</th></tr>{"".join(f"<tr><td>{html.escape(a)}</td><td>{html.escape(b)}</td></tr>" for a,b in TALK)}</table>

<h2>4. Every model: where it is and what it scored</h2>
<table><tr><th>Model</th><th>Code</th><th>Trained by us?</th><th>Result (scope in docs/MODEL_CARD.md)</th></tr>
{"".join(f"<tr><td>{html.escape(a)}</td><td>{code(b)}</td><td>{html.escape(c)}</td><td>{html.escape(d)}</td></tr>" for a,b,c,d in MODELS)}</table>
<p class="small">Training rule: every counted training run was sealed first (protocol.json with hashes and a pass/fail rule), run once, and recorded in experiments/EXPERIMENT_REGISTRY.csv. Nothing is re-run to get a better number.</p>

<h2>5. Core modules, grouped (generated from the source)</h2>
<table><tr><th>Group</th><th>File</th><th>Purpose (its own docstring)</th><th>Main functions / classes</th></tr>{"".join(rows)}</table>

<h2>6. All other modules (experiments, data audits, lessons)</h2>
<p class="small">These support the recorded experiments and data preparation; the app does not need them to run.</p>
<table><tr><th>File</th><th>Purpose</th></tr>{other_rows}</table>
</body></html>'''
page=ROOT/'.cache'/'6_Code_Guide.html';page.parent.mkdir(exist_ok=True);page.write_text(doc,encoding='utf-8');pdf=OUT/'6_Code_Guide.pdf'
edge=next((p for p in (r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',r'C:\Program Files\Microsoft\Edge\Application\msedge.exe') if os.path.exists(p)),None)
if not edge:raise SystemExit('Microsoft Edge not found; open FINAL/6_Code_Guide.html and print to PDF')
import time
pdf.unlink(missing_ok=True)
subprocess.run([edge,'--headless','--disable-gpu','--no-pdf-header-footer',f'--user-data-dir={ROOT/".cache/edge_code_guide"}',f'--print-to-pdf={pdf}',page.as_uri()],check=True,timeout=180)
for _ in range(60):  # Edge can return before the PDF is flushed to disk
    if pdf.exists() and pdf.stat().st_size>0:break
    time.sleep(1)
if not pdf.exists():raise SystemExit('PDF not written; open FINAL/6_Code_Guide.html in a browser and print to PDF')
print('wrote',pdf,pdf.stat().st_size,'bytes')
