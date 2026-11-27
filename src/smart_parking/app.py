"""Local desktop product: real vision, layouts, historical forecasts and live data."""
import csv
import importlib.util
import io
import json
import os
import queue
import threading
import time
import traceback
import tkinter as tk
import urllib.request
from datetime import datetime,timezone
from pathlib import Path
from tkinter import filedialog,messagebox,simpledialog,ttk
from tkinter import font as tkfont
import numpy as np
import torch
from PIL import Image,ImageTk,ImageDraw
from .provenance import ROOT
from .layout import load_layout,validate_layout
from .vision import VisionEngine
from .exports import export_analysis
from . import live_history

# ---- Visual system: bright white theme. Text colours pass WCAG AA (>=4.5:1) on white/PANEL. ----
BG='#ffffff';PANEL='#f3f6fb';TEXT='#1b2433';MUTED='#4f5b6b';ACCENT='#1565d8'
CARD='#ffffff';BORDER='#d5deeb';SURFACE='#ffffff';BTN='#eef3fb';BTN_HOVER='#dce8fa'
ACCENT_HOVER='#0f52b5';ACCENT_FG='#ffffff';ACCENT_OFF='#9fbcea'
GOOD='#137a4f';WARN='#9a5b00';BAD='#c62828';ZEBRA='#f6f9fd';IMG_BG='#eef2f7'
# Cheerful decorative accents: strips, chart lines and borders only, never body text.
SUN='#ffb703';CORAL='#ff5d73';MINT='#2ec4b6';SKY='#3a86ff';GRAPE='#8338ec'
PAD=16;GAP=12;CARD_PAD=14
FONT='Segoe UI';H1=(FONT,20,'bold');H2=(FONT,12,'bold');KPI=(FONT,20,'bold');SMALL=(FONT,10)
APP_VERSION='v1.0'

LIVE_EMPTY='No car-park data loaded yet\nPress Start, or Load saved snapshot (offline).'

# ---- Project side panel: purpose, brief progress, forecast model --------------------
PURPOSE=('Smart Parking Occupancy and Vehicle Flow Predictor is a university Deep Learning PBL (Project 52). '
    'It detects vehicles in camera images and video, then segments and classifies the parking spaces. '
    'It forecasts how many spaces will be available soon, and it visualises how convolutions work.')
BRIEF_LABELS={1:'Use case and needs',2:'Data provenance',3:'Tensor sandbox',4:'MLP and backprop',5:'Optimiser ablations',
    6:'Hebbian, energy',7:'Product pipeline',8:'Model benchmark',9:'Flow model, VAE',10:'Integrated app test'}
BRIEF_DEFAULT={1:'Met',2:'Met',3:'Met',4:'Met',5:'Partial',6:'Partial',7:'Partial',8:'Partial',9:'Partial',10:'Partial'}
STATUS_SCORE={'Met':1.0,'Partial':.5,'Missing':0.0}
MATRIX_PATH=ROOT/'docs'/'BRIEF_COVERAGE_MATRIX.md'
EM_DASH='—'

def parse_brief_matrix(text):
    """Read objectives 1-10 and their Status from the matrix table; return a complete dict or None."""
    found={}
    try:
        status_col=None
        for line in str(text).splitlines():
            line=line.strip()
            if not line.startswith('|'):continue
            cells=[c.strip() for c in line.strip('|').split('|')]
            if status_col is None and cells and cells[0]=='#' and 'Status' in cells:status_col=cells.index('Status');continue
            if status_col is None or not cells[0].isdigit() or len(cells)<=status_col:continue
            number=int(cells[0]);status=cells[status_col].strip('*_ `').capitalize()
            if 1<=number<=10 and status in STATUS_SCORE and number not in found:found[number]=status
    except Exception:return None
    return found if sorted(found)==list(range(1,11)) else None

def load_brief_status(path=None):
    """Return (statuses, from_file). Falls back to the built-in list if the file is missing or unreadable."""
    try:
        parsed=parse_brief_matrix(Path(path or MATRIX_PATH).read_text(encoding='utf-8'))
    except Exception:parsed=None
    return (parsed,True) if parsed else (dict(BRIEF_DEFAULT),False)

def brief_overall(statuses):
    return sum(STATUS_SCORE.get(statuses.get(n),0.0) for n in range(1,11))/10*100

def forecast_model_status(root=None):
    """(champion, challenger status) from saved CC records, em-dash where nothing is recorded."""
    root=Path(root or ROOT);champion=challenger=EM_DASH
    try:
        protocols=sorted((root/'experiments'/'results').glob('CC-ROUND2-*/protocol.json'))
        decided=set()
        rounds=root/'models'/'champion_challenger'/'rounds.jsonl'
        if rounds.exists():
            for line in rounds.read_text(encoding='utf-8').splitlines():
                try:record=json.loads(line)
                except ValueError:continue
                if isinstance(record,dict) and record.get('decision'):decided.add(record.get('run_id'))
        if protocols:
            data=json.loads(protocols[-1].read_text(encoding='utf-8'))
            if 'persistence' in str(data.get('champion','')).lower():champion='persistence'
            challenger='Round 2 decided' if data.get('run_id') in decided else 'Round 2 collecting'
    except Exception:pass
    return champion,challenger

class WrapBar(ttk.Frame):
    """Toolbar that flows its children onto extra rows instead of clipping at narrow widths."""
    def __init__(self,parent,**options):
        super().__init__(parent,**options);self.items=[];self._layout=None
        self.bind('<Configure>',lambda _:self.reflow())

    def add(self,widget,padx=(0,6)):
        self.items.append((widget,padx));self.after_idle(self.reflow);return widget

    def reflow(self):
        # Rows are placed independently (no shared grid columns), so one wide widget never pushes another row off-screen.
        if not self.winfo_exists():return
        limit=max(self.winfo_width(),200);rows=[[]];used=0
        for widget,padx in self.items:
            need=widget.winfo_reqwidth()+sum(padx)
            if used and used+need>limit:rows.append([]);used=0
            rows[-1].append((widget,used+padx[0]));used+=need
        plan=[];y=0
        for row in rows:
            height=max((w.winfo_reqheight() for w,_ in row),default=0)+6
            plan+=[(w,x,y+(height-w.winfo_reqheight())//2) for w,x in row];y+=height
        key=([(id(w),x,yy) for w,x,yy in plan],y)
        if key==self._layout:return
        self._layout=key
        for widget,x,yy in plan:widget.place(x=x,y=yy)
        self.configure(height=y)

def wrapping(label,margin=36,floor=200):
    """Keep a label's wrap length in step with its width so text never runs off the right edge."""
    label.bind('<Configure>',lambda event:label.configure(wraplength=max(floor,event.width-margin)))
    return label

def occupancy_count_text(result):
    counts=result.get('counts')
    if result.get('occupancy_evaluated') is False or counts is None:
        return 'Parking-space counts unavailable — load a matching layout'
    return f"Spaces {counts['total']}     Occupied {counts['occupied']}     Available {counts['vacant']}     Uncertain {counts['uncertain']}"

NO_LAYOUT_BANNER=('No layout: only vehicles are counted, a LOWER BOUND on top-down/drone images (the street-view detector misses small cars; '
    'tick Small/far vehicles for a slower tiled search). For free/occupied counts use Grid layout or Draw spaces, then Analyze. No accuracy is claimed for such images.')

def parse_grid_spec(text):
    """'2x10', '2 X 10' or '2×10' -> (2, 10)."""
    parts=str(text).lower().replace('×','x').replace('*','x').split('x')
    try:rows,cols=(int(p) for p in parts)
    except ValueError:raise ValueError('Enter rows x columns as two whole numbers, for example 1x12 or 2x10.') from None
    if not (1<=rows<=50 and 1<=cols<=200):raise ValueError('Rows must be 1-50 and columns 1-200.')
    return rows,cols

def grid_slots(box,rows,cols,taken=()):
    """Split an axis-aligned rectangle (x0,y0,x1,y1) into rows x cols bay polygons in the layout.py slot format.

    shortcut: axis-aligned cells only; angled rows need Draw spaces (upgrade: drag a rotated quad)."""
    x0,x1=sorted((box[0],box[2]));y0,y1=sorted((box[1],box[3]));w=(x1-x0)/cols;h=(y1-y0)/rows
    taken=set(taken);slots=[];n=0
    for r in range(rows):
        for c in range(cols):
            n+=1
            while f'G{n}' in taken:n+=1
            left,top,right,bottom=round(x0+c*w),round(y0+r*h),round(x0+(c+1)*w),round(y0+(r+1)*h)
            slots.append(dict(id=f'G{n}',polygon=[[left,top],[right,top],[right,bottom],[left,bottom]]))
    return slots

HISTORY_PERIODS={'All time':None,'Last hour':1,'Last 24 hours':24,'Last 7 days':24*7}
LIVE_SOURCES=['Singapore car parks (official live feed)','Singapore saved history (offline replay)','Camera snapshot URL or image file',
    'Video file (needs OpenCV)','Webcam (needs OpenCV)']
SINGAPORE_MIN_SECONDS=60  # data.gov.sg asks for at most one poll per minute; live.get_live also caches for 60 s.
HAS_CV2=importlib.util.find_spec('cv2') is not None

def get_live_rows(refresh):
    from .live import get_live
    return get_live(refresh=refresh)

def replay_snapshots(folder=None):
    """Saved Singapore snapshots oldest first, skipping the consumed (sealed) final-holdout window."""
    from .champion_challenger import in_consumed
    out=[]
    for path in sorted(Path(folder or ROOT/'data/raw/singapore_live').glob('*.json')):
        try:at=datetime.strptime(path.stem,'%Y%m%dT%H%M%S%fZ').replace(tzinfo=timezone.utc)
        except ValueError:continue
        if not in_consumed(at):out.append(path)
    return out

def fetch_image(target,limit=20*1024*1024):
    """One frame from an http(s) camera snapshot URL or a local image file."""
    if target.lower().startswith(('http://','https://')):
        request=urllib.request.Request(target,headers={'User-Agent':'SmartParkingPBL/0.2'})
        with urllib.request.urlopen(request,timeout=15) as response:raw=response.read(limit+1)
        if len(raw)>limit:raise ValueError('Camera snapshot is larger than 20 MB')
        image=Image.open(io.BytesIO(raw))
    else:image=Image.open(target)
    image.load();return image.convert('RGB')

def grab_frame(source,at_seconds=0):
    """One RGB frame from a video file (at the given video time) or a webcam index; needs OpenCV."""
    import cv2
    capture=cv2.VideoCapture(source)
    try:
        if not capture.isOpened():raise ValueError('Unable to open this video/camera')
        if not isinstance(source,int):
            frames=capture.get(cv2.CAP_PROP_FRAME_COUNT);fps=capture.get(cv2.CAP_PROP_FPS) or 25
            if frames>0:capture.set(cv2.CAP_PROP_POS_FRAMES,int(at_seconds*fps)%int(frames))  # loops at the end
        ok,frame=capture.read()
        if not ok:raise ValueError('No frame could be read from this video/camera')
        return Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
    finally:capture.release()

def explain_error(error):
    """(what, why, how) in plain words for an exception from any app operation."""
    text=str(error) or type(error).__name__;low=text.lower();what=f'{type(error).__name__}: {text}'
    if 'opencv' in low or 'cv2' in low:
        return what,'Video files and webcams are read with OpenCV, which is not installed in this Python environment.','Run scripts/setup_video.py once while online, or use a camera snapshot URL / image file source instead.'
    if 'video/camera' in low:
        return what,'OpenCV could not open or read this video file or camera: the path is wrong, the codec is unsupported, no webcam is connected, or another program (Teams, Zoom, Camera app) is using it, or Windows camera privacy blocks desktop apps.','Check the file path (MP4/AVI/MOV/MKV), close other apps using the camera, and allow it under Settings > Privacy & security > Camera > "Let desktop apps access your camera". See docs/FINAL_QA_REPORT.md "How to make live video work".'
    if 'weights' in low or 'checkpoint' in low:
        return what,'A model file the app needs has not been downloaded or trained on this computer.','Run scripts/acquire_vision_assets.py once while online (see docs/INSTALLATION_READINESS.md), then try again.'
    if isinstance(error,(ConnectionError,TimeoutError)) or type(error).__name__ in ('URLError','HTTPError','RemoteDisconnected') or 'urlopen' in low:
        return what,'The network request failed: no internet connection, the address is wrong, or the server/camera did not answer in time.','Check the connection and the URL, then retry. For Singapore data choose "Singapore saved history (offline replay)" or Load saved snapshot.'
    if 'layout' in low or 'polygon' in low or 'slot' in low:
        return what,'The parking-space layout does not fit this image (different camera, size or an invalid shape).','Load the layout made for this exact camera image, or create one with Grid layout / Draw spaces.'
    if type(error).__name__=='UnidentifiedImageError':
        return what,'The file or URL did not contain an image the app can read.','Choose a JPG, PNG or BMP file, or check that the camera URL returns a still image.'
    if isinstance(error,MemoryError):
        return what,'The computer ran out of memory for this operation.','Close other programs or use a smaller image, then try again.'
    if isinstance(error,FileNotFoundError):
        return what,'A file or folder the operation needs does not exist.','Check the path in the message. Saved data and models live under the project folder (see Sources & guide).'
    if isinstance(error,PermissionError):
        return what,'Windows refused access to a file or folder (open in another program, or read-only).','Close programs using the file or choose another folder.'
    if isinstance(error,(ValueError,KeyError,TypeError)):
        return what,'An input or saved record did not pass the app\'s safety checks.','Read the message above, correct the input (file, layout, number or setting) and try again.'
    return what,'An unexpected problem occurred inside the app.','Press Copy details and keep the text; it contains the full technical trace for fixing the cause.'

class ErrorDialog(tk.Toplevel):
    """What went wrong, why, and how to fix it, plus the full traceback to copy."""
    def __init__(self,parent,title,error,details=''):
        super().__init__(parent);self.title(title);self.configure(bg=BG);self.transient(parent);self.resizable(True,True)
        what,why,how=explain_error(error)
        tk.Frame(self,bg=CORAL,height=4).pack(fill='x')
        tk.Label(self,text=title,font=H2,fg=BAD,bg=BG,anchor='w').pack(fill='x',padx=PAD,pady=(10,4))
        for heading,body in (('What went wrong',what),('Why (likely cause)',why),('How to fix it',how)):
            tk.Label(self,text=heading.upper(),font=(FONT,10,'bold'),fg=ACCENT,bg=BG,anchor='w').pack(fill='x',padx=PAD,pady=(6,0))
            tk.Label(self,text=body,font=(FONT,10),fg=TEXT,bg=BG,anchor='w',justify='left',wraplength=520).pack(fill='x',padx=PAD)
        self.details=f'{title}\n{what}\nWhy: {why}\nFix: {how}\n\n{details or "".join(traceback.format_exception(error))}'
        box=tk.Text(self,height=6,width=70,font=('Consolas',10),bg=PANEL,fg=TEXT,relief='flat',wrap='none');box.insert('1.0',self.details);box.configure(state='disabled')
        box.pack(fill='both',expand=True,padx=PAD,pady=(10,6))
        row=tk.Frame(self,bg=BG);row.pack(fill='x',padx=PAD,pady=(0,PAD))
        ttk.Button(row,text='Close',style='Accent.TButton',command=self.destroy).pack(side='right')
        ttk.Button(row,text='Copy details',command=self.copy).pack(side='right',padx=6)
        self.bind('<Escape>',lambda _:self.destroy());self.focus_set()
        try:self.grab_set()
        except tk.TclError:pass

    def copy(self):
        self.clipboard_clear();self.clipboard_append(self.details);self.title('Copied to clipboard')

FLOWS={
 'Image analysis':[('Image / frame','A photo, video frame, or live camera snapshot is loaded as RGB pixels.'),
    ('Detector','Faster R-CNN (ResNet50-FPN, COCO pretrained) or Mask R-CNN finds cars, buses, trucks and motorcycles. "Small/far vehicles" runs it on overlapping enlarged tiles and merges boxes with NMS.'),
    ('Slot layout','Polygons for each bay: loaded from JSON, drawn by hand, or created with Grid layout. Without a layout only vehicles can be counted.'),
    ('ResNet18 classifier','A project-trained ResNet18 head looks at each bay crop and gives an occupied probability.'),
    ('Fusion','Detector overlap and classifier probability are combined; disagreements stay "uncertain" instead of being guessed.'),
    ('Counts + overlay','Free / occupied / uncertain counts and a coloured overlay. Predictions, not measured accuracy for your image.')],
 'Live feed → forecast':[('Live source','Singapore open data, an offline replay of saved snapshots, or a camera snapshot/video/webcam.'),
    ('History log','Every refresh is appended to data/live_history/predictions.jsonl (time, source, counts, model, latency).'),
    ('Forecast origin','For each car park the latest count becomes a forecast issue time.'),
    ('Persistence champion','Predicts that the count stays the same. Prospective MAE about 6 spaces 20-45 min ahead.'),
    ('Ridge challenger','A residual ridge model forecasts the same origins; it is only nominated if it beats the champion under a pre-set rule.'),
    ('Safe switch','Both are scored on later real observations; a switch needs the rule to pass AND the user\'s approval.')],
 'Sealed trial':[('Protocol','Write the plan first: data window, metric, decision rule, what counts as a pass.'),
    ('Seal hashes','Hash the protocol, code and data manifests so nothing can change silently after the start.'),
    ('Run','Collect / evaluate only inside the sealed window; closed test data are never opened early.'),
    ('Record','Append the result to the registry and append-only ledgers, including failures.'),
    ('Commit','Commit the evidence so the Status tab and reports read the same numbers.')]}

ABOUT_SECTIONS=[
 ('Project credits','Student: Anuj Chouhan (SAP 590015092), Batch 22, B.Tech CSE (AIML)'),
 ('What this app does','Smart Parking counts vehicles and free/occupied bays in parking images, video and live sources, records every live prediction, shows saved availability forecasts, '
  'and explains the deep-learning parts (convolution, MLP, VAE). Everything runs locally on CPU; only the Singapore feed and camera URLs go online, and only when you press Start.'),
 ('Every tab and button','Dashboard: last analysis, cached live totals, quick actions.\nImage & video: Open image, Load real sample, Load layout, Draw spaces (click corners, right-click to finish), Grid layout '
  '(drag a rectangle over a block of bays, type rows x columns), Save layout, Analyze, Save results, detector choice, detection threshold, Small/far vehicles (tiled), Learned space mask (U-Net), Process video, Stop video.\n'
  'Live feed: choose a source, optional URL/file (Browse…), interval in seconds, Start / Stop live feed, Load saved snapshot, Filter car-park ID.\nHistory: filter by source and period, chart a value over time, Export CSV.\n'
  'Entrance / exit: open a video, draw a counting line, choose entering direction, Run count.\nAvailability forecast: saved held-out Birmingham forecasts vs persistence.\nConvolution lab: 2D/3D convolution and SVD image compression.\n'
  'Status: recorded runs, measured results with scope, datasets, Training data gallery.\nSources & guide: data sources, licences and saved progress.\nAbout: this page. The header ▶ Live feed starts the live feed in one click; Project shows brief progress.'),
 ('Step-by-step pipeline','1. Load an image or frame.  2. The detector proposes vehicle boxes (scores are not calibrated probabilities).  3. A layout defines the bays.  4. Each bay crop is classified by ResNet18.  '
  '5. Detector and classifier evidence are fused; disagreements become "uncertain".  6. Counts and overlay are shown and can be saved with a JSON record.  7. Live results are appended to History.'),
 ('How each model is used','Faster R-CNN ResNet50-FPN: main vehicle detector (COCO weights, not retrained).\nMask R-CNN: same task plus per-vehicle masks.\nResNet18 occupancy head: trained in this project on PKLot bay crops.\n'
  'U-Net region model: experimental mask of where parking surface is (pixel IoU about 0.25; display only).\nLSTM / persistence / ridge: forecasting; the LSTM was worse than persistence on Birmingham, persistence is the live champion and ridge the challenger.\n'
  'VAE: generative lesson model.\nMLP from scratch: NumPy network with manual backpropagation checked against numerical gradients.\nConvolution lab: hand-computed 2D/3D convolutions checked against PyTorch.'),
 ('How AI tools were used','AI assistants (Claude, ChatGPT/Codex) helped write code, tests and documentation and ran experiments under the student\'s direction. Passing tests do not prove the student wrote '
  'or understands every part. The dated record is docs/AI_ASSISTANCE_LOG.md.'),
 ('Datasets and licences','PKLot (CC BY 4.0) for the occupancy head and U-Net; Parking Birmingham (CC BY 4.0) for LSTM forecasting; Singapore Carpark Availability (Singapore Open Data Licence 1.0) for live data; '
  'plus development/inspection sets such as ACPDS (MIT), UVG HighwayView (CC BY 4.0), Open-Space Parking (CC BY 4.0). Full list with licences: Status tab and Sources & guide (data/source_manifest.csv).'),
 ('Limitations','Detector is trained on street-level COCO photos: on top-down/drone images it misses many small cars, so vehicle counts there are a lower bound. Occupancy accuracy (0.95) was measured on 360 crops from one '
  'camera only and does not transfer automatically to other cameras. No accuracy is claimed for your own images or live camera frames. CPU inference takes about 8-11 s per image (tiled mode much longer). Forecasts cover aggregate counts, not individual bays.')]

class ParkingApp(tk.Tk):
    def __init__(self):
        super().__init__();self.title('Smart Parking | Occupancy & Vehicle Flow Predictor')
        self._closed=False;self._poll_after=None;self.live_running=False;self._live_after=None;self.grid_mode=False;self.grid_start=None
        self.geometry('1366x768');self.minsize(1020,660);self.configure(bg=BG)
        self.events=queue.Queue();self.busy=False;self.kpi={};self.image=None;self.layout=None;self.result=None
        self.display_image=None;self.analysis_image=None;self.display_kind='input';self.engine=None;self.pending_polygon=[];self.edit_mode=False;self.scale=1;self.origin=(0,0);self.cancel_video=False
        self.action_buttons=[];self.busy_controls=[]
        self.flow_identity=None;self.flow_image=None;self.flow_points=[];self.flow_drawing=False
        for name in ('TkDefaultFont','TkTextFont','TkMenuFont'):tkfont.nametofont(name).configure(family='Segoe UI',size=10)
        style=ttk.Style(self);style.theme_use('clam');self.style=style
        for cls in ('TButton','TRadiobutton','TCheckbutton','Button'):self.bind_class(cls,'<Return>',lambda e:e.widget.invoke())
        style.configure('.',font=(FONT,10),background=BG,foreground=TEXT,focuscolor=ACCENT)
        style.configure('TFrame',background=BG);style.configure('TNotebook',background=PANEL,borderwidth=1,bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER,tabmargins=(0,4,0,0))
        style.configure('TNotebook.Tab',padding=(8,6),background=PANEL,foreground=MUTED,borderwidth=0,lightcolor=PANEL,bordercolor=PANEL,font=(FONT,10))
        style.map('TNotebook.Tab',background=[('selected',BG),('active',BTN_HOVER)],foreground=[('selected',ACCENT),('active',TEXT)],
            lightcolor=[('selected',SKY)],bordercolor=[('selected',BORDER)],expand=[('selected',(0,0,0,0))])
        style.map('TCombobox',fieldbackground=[('readonly',SURFACE)],foreground=[('readonly',TEXT)],bordercolor=[('focus',ACCENT)])
        style.configure('TCombobox',bordercolor=BORDER,lightcolor=SURFACE,darkcolor=SURFACE,arrowcolor=TEXT,padding=4)
        style.configure('TButton',padding=(12,7),background=BTN,foreground=TEXT,bordercolor=BORDER,lightcolor=BTN,darkcolor=BTN,focuscolor=ACCENT,relief='flat')
        style.map('TButton',background=[('disabled',PANEL),('pressed','#c9dbf6'),('active',BTN_HOVER)],foreground=[('disabled',MUTED),('active',TEXT)],bordercolor=[('focus',ACCENT),('active',SKY)])
        style.configure('Accent.TButton',padding=(14,7),background=ACCENT,foreground=ACCENT_FG,bordercolor=ACCENT,lightcolor=ACCENT,darkcolor=ACCENT,focuscolor=ACCENT_FG,font=(FONT,10,'bold'),relief='flat')
        style.map('Accent.TButton',background=[('disabled',PANEL),('pressed','#0d4699'),('active',ACCENT_HOVER)],foreground=[('disabled',MUTED),('active',ACCENT_FG)],bordercolor=[('active',ACCENT_HOVER)],lightcolor=[('active',ACCENT_HOVER)],darkcolor=[('active',ACCENT_HOVER)])
        style.configure('Expander.TButton',anchor='w',padding=(12,9),background=CARD,foreground=TEXT,font=(FONT,10,'bold'),bordercolor=BORDER,lightcolor=CARD,darkcolor=CARD,focuscolor=ACCENT)
        style.map('Expander.TButton',background=[('active',BTN)])
        style.configure('TCheckbutton',background=BG,foreground=TEXT,indicatorbackground=SURFACE,focuscolor=ACCENT);style.map('TCheckbutton',background=[('active',BG)])
        style.configure('TEntry',fieldbackground=SURFACE,foreground=TEXT,insertcolor=TEXT,bordercolor=BORDER,lightcolor=SURFACE,darkcolor=SURFACE,padding=4)
        style.map('TEntry',bordercolor=[('focus',ACCENT)])
        style.configure('Treeview',background=SURFACE,fieldbackground=SURFACE,foreground=TEXT,rowheight=26,borderwidth=1,bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER)
        style.map('Treeview',background=[('selected','#e3eeff')],foreground=[('selected',TEXT)])
        style.configure('Treeview.Heading',background=PANEL,foreground=TEXT,font=(FONT,10,'bold'),padding=(8,6),relief='flat',borderwidth=0)
        style.map('Treeview.Heading',background=[('active',BTN_HOVER)])
        style.configure('TLabel',background=BG,foreground=TEXT);style.configure('TSpinbox',fieldbackground=SURFACE,foreground=TEXT,arrowsize=14,bordercolor=BORDER,lightcolor=SURFACE,darkcolor=SURFACE,arrowcolor=TEXT)
        style.configure('Vertical.TScrollbar',background=BTN,troughcolor=PANEL,bordercolor=PANEL,arrowcolor=TEXT,lightcolor=BTN,darkcolor=BTN)
        style.map('Vertical.TScrollbar',background=[('active',BTN_HOVER)])
        style.configure('Horizontal.TScrollbar',background=BTN,troughcolor=PANEL,bordercolor=PANEL,arrowcolor=TEXT,lightcolor=BTN,darkcolor=BTN)
        style.configure('TProgressbar',background=MINT,troughcolor=PANEL,bordercolor=BORDER,lightcolor=MINT,darkcolor=MINT)
        style.configure('Side.Horizontal.TProgressbar',background=MINT,troughcolor=PANEL,bordercolor=CARD,lightcolor=MINT,darkcolor=MINT,thickness=6)
        style.configure('TScale',background=BG,troughcolor=PANEL)
        # Slim title bar: app name, one-click live feed, version and offline-ready chips, then a bright colour stripe.
        header=tk.Frame(self,bg=BG);header.pack(fill='x')
        tk.Label(header,text='PARK / SENSE',font=(FONT,15,'bold'),fg=ACCENT,bg=BG).pack(side='left',padx=(PAD,10),pady=5)
        self._chip(header,'offline-ready',GOOD).pack(side='right',padx=(6,PAD),pady=5)
        self._chip(header,APP_VERSION,MUTED).pack(side='right',pady=5)
        self.side_toggle=tk.Button(header,text='Project ▾',command=self.toggle_side,bg=BTN,fg=TEXT,activebackground=BTN_HOVER,activeforeground=TEXT,relief='flat',bd=0,padx=10,pady=2,font=(FONT,10,'bold'),cursor='hand2',highlightthickness=2,highlightcolor=ACCENT,highlightbackground=BG);self.side_toggle.pack(side='right',padx=(0,8),pady=5)
        live=ttk.Button(header,text='▶ Live feed',style='Accent.TButton',cursor='hand2',command=lambda:self._go(self.live,self.start_live));live.pack(side='right',padx=(0,8),pady=5)
        live.lower(self.side_toggle)  # Tab order follows the visual left-to-right order
        wrapping(tk.Label(header,text='Smart Parking Occupancy and Vehicle Flow Predictor',fg=MUTED,bg=BG,font=(FONT,10),anchor='w',justify='left'),margin=4,floor=80).pack(side='left',fill='x',expand=True,pady=(3,0))
        stripe=tk.Frame(self,bg=BG,height=4);stripe.pack(fill='x')
        for color in (SKY,MINT,SUN,CORAL,GRAPE):tk.Frame(stripe,bg=color,height=4).pack(side='left',fill='x',expand=True)
        self.status=tk.StringVar(value='Ready · local models · explicit online live-data refresh')
        self.tabs=ttk.Notebook(self);self.tabs.enable_traversal();self.tabs.pack(fill='both',expand=True,padx=PAD,pady=(8,6))
        pages=[('dashboard','Dashboard','Dashboard'),('camera','Image & video','Image'),('live','Live feed','Live'),('history','History','History'),
            ('flow_tab','Entrance / exit','Entrance'),('forecast','Availability forecast','Forecast'),('lab','Convolution lab','Lab'),
            ('status_tab','Status','Status'),('sources','Sources & guide','Sources'),('about','About','About')]
        for attr,name,_ in pages:setattr(self,attr,ttk.Frame(self.tabs));self.tabs.add(getattr(self,attr),text=name)
        self.tab_names=[p[1] for p in pages];self.tab_short=[p[2] for p in pages];self._tabs_short=False
        self.tabs.bind('<Configure>',self._fit_tabs,add='+')
        self.tabs.bind('<<NotebookTabChanged>>',self._tab_changed,add='+');self._side_image=False
        self._camera_tab();self._flow_tab();self._forecast_tab();self._live_tab();self._history_tab();self._lab_tab();self._status_tab();self._sources_tab();self._about_tab();self._dashboard_tab()
        footer=tk.Frame(self,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);footer.pack(side='bottom',before=self.tabs,fill='x',padx=PAD,pady=(0,PAD-4))
        tk.Label(footer,text='STATUS',fg=ACCENT,bg=PANEL,font=(FONT,10,'bold')).pack(side='left',padx=(12,8),pady=7)
        self.status_label=tk.Label(footer,textvariable=self.status,fg=TEXT,bg=PANEL,anchor='w',justify='left');self.status_label.pack(side='left',fill='x',expand=True,pady=7)
        wrapping(self.status_label,margin=12)
        self.progress=ttk.Progressbar(footer,mode='indeterminate',length=140)
        self.bind('<Configure>',self._auto_side,add='+');self._side_auto=False
        self._project_panel();self.side_open=True;self.side.pack(side='right',fill='y',before=self.tabs,padx=(0,PAD),pady=(8,6))
        self._poll_after=self.after(100,self._poll)

    def _fit_tabs(self,event):
        # Ten full tab names need ~ the whole row; use short names when the notebook is too narrow so none is clipped.
        measure=tkfont.Font(family=FONT,size=10).measure
        need=sum(measure(name)+18 for name in self.tab_names);short=need>event.width
        if short!=self._tabs_short:
            self._tabs_short=short
            for tab,full,brief in zip(self.tabs.tabs(),self.tab_names,self.tab_short):self.tabs.tab(tab,text=brief if short else full)

    def _tab_changed(self,_):
        selected=self.tabs.select()
        if selected==str(self.history):self.refresh_history()
        # The Image tab needs the width for its preview: hide the Project panel there, restore it on leaving.
        if selected==str(self.camera):
            if self.side_open:self._side_image=True;self.toggle_side()
        elif self._side_image:
            self._side_image=False
            if not self.side_open:self.toggle_side()

    def _auto_side(self,event):
        # Below 1200 px the tabs need the room: collapse once, and restore only what we collapsed.
        if event.widget is not self or not hasattr(self,'side'):return
        if event.width<1200 and self.side_open and not self._side_auto:self._side_auto=True;self.toggle_side()
        elif event.width>=1200 and self._side_auto:
            self._side_auto=False
            if self.tabs.select()==str(self.camera):self._side_image=True
            elif not self.side_open:self.toggle_side()

    def toggle_side(self):
        self.side_open=not self.side_open
        if self.side_open:self.side.pack(side='right',fill='y',before=self.tabs,padx=(0,PAD),pady=(8,6))
        else:self.side.pack_forget()
        self.side_toggle.configure(text='Project ▾' if self.side_open else 'Project ▸')

    def _project_panel(self):
        W=300;self.side=tk.Frame(self,bg=BG,width=W);self.side.pack_propagate(False)
        canvas=tk.Canvas(self.side,bg=BG,highlightthickness=0,width=W-14);bar=ttk.Scrollbar(self.side,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set);canvas.pack(side='left',fill='both',expand=True)
        inner=tk.Frame(canvas,bg=BG);canvas.create_window(0,0,anchor='nw',window=inner,width=W-14)
        def fit(_=None):
            canvas.configure(scrollregion=(0,0,W-14,inner.winfo_reqheight()))
            if inner.winfo_reqheight()>canvas.winfo_height():bar.pack(side='right',fill='y')
            else:bar.pack_forget()
        inner.bind('<Configure>',fit);canvas.bind('<Configure>',fit)
        def wheel(event):
            if self.side_open and inner.winfo_reqheight()>canvas.winfo_height():canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
        canvas.bind('<Enter>',lambda _:canvas.bind_all('<MouseWheel>',wheel));canvas.bind('<Leave>',lambda _:canvas.unbind_all('<MouseWheel>'))
        wrapw=W-14-2*CARD_PAD-4
        card=self._card(inner);card.pack(fill='x',pady=(0,GAP))
        tk.Label(card,text='PURPOSE',font=(FONT,10,'bold'),fg=ACCENT,bg=CARD).pack(anchor='w',padx=CARD_PAD,pady=(8,2))
        tk.Label(card,text=PURPOSE,font=(FONT,10),fg=TEXT,bg=CARD,justify='left',anchor='w',wraplength=wrapw).pack(fill='x',padx=CARD_PAD,pady=(0,CARD_PAD-4))
        statuses,from_file=load_brief_status();self.brief_status=statuses
        card=self._card(inner);card.pack(fill='x',pady=(0,GAP))
        top=tk.Frame(card,bg=CARD);top.pack(fill='x',padx=CARD_PAD,pady=(8,2))
        tk.Label(top,text='BRIEF PROGRESS',font=(FONT,10,'bold'),fg=ACCENT,bg=CARD).pack(side='left')
        overall=brief_overall(statuses);self.brief_overall_text=f'{overall:.0f}%'
        tk.Label(top,text=self.brief_overall_text,font=(FONT,12,'bold'),fg=TEXT,bg=CARD).pack(side='right')
        ttk.Progressbar(card,maximum=100,value=overall,style='Side.Horizontal.TProgressbar').pack(fill='x',padx=CARD_PAD,pady=(0,6))
        colors={'Met':GOOD,'Partial':WARN,'Missing':BAD}
        for n in range(1,11):
            status=statuses[n];row=tk.Frame(card,bg=CARD);row.pack(fill='x',padx=CARD_PAD,pady=(2,0))
            tk.Label(row,text=f'{n}',font=(FONT,10,'bold'),fg=MUTED,bg=CARD,width=2,anchor='w').pack(side='left')
            tk.Label(row,text=status,font=(FONT,10,'bold'),fg=colors[status],bg=CARD,padx=6,highlightbackground=colors[status],highlightthickness=1).pack(side='right')
            wrapping(tk.Label(row,text=BRIEF_LABELS[n],font=SMALL,fg=TEXT,bg=CARD,anchor='w',justify='left'),margin=4,floor=60).pack(side='left',fill='x',expand=True)
            ttk.Progressbar(card,maximum=1,value=STATUS_SCORE[status],style='Side.Horizontal.TProgressbar').pack(fill='x',padx=CARD_PAD,pady=(1,0))
        tk.Label(card,text='Met = 1, Partial = 0.5, Missing = 0'+('' if from_file else ' · built-in defaults (matrix file not readable)'),font=(FONT,10),fg=MUTED,bg=CARD,anchor='w',justify='left',wraplength=wrapw).pack(fill='x',padx=CARD_PAD,pady=(6,CARD_PAD-4))
        champion,challenger=forecast_model_status();self.forecast_model=(champion,challenger)
        card=self._card(inner,accent=SUN);card.pack(fill='x',pady=(0,GAP))
        tk.Label(card,text='FORECAST MODEL',font=(FONT,10,'bold'),fg=WARN,bg=CARD).pack(anchor='w',padx=CARD_PAD,pady=(8,2))
        for name,value in (('Champion',champion),('Challenger',challenger)):
            row=tk.Frame(card,bg=CARD);row.pack(fill='x',padx=CARD_PAD,pady=1)
            tk.Label(row,text=name,font=SMALL,fg=MUTED,bg=CARD).pack(side='left');tk.Label(row,text=value,font=(FONT,10,'bold'),fg=TEXT,bg=CARD).pack(side='right')
        tk.Frame(card,bg=CARD,height=CARD_PAD-6).pack()
        tk.Label(inner,text='Reused DEV results are not independent evidence',font=(FONT,10),fg=MUTED,bg=BG,wraplength=W-30,justify='left',anchor='w').pack(fill='x',pady=(0,GAP))

    def _chip(self,parent,text,color):
        return tk.Label(parent,text=text,fg=color,bg=BG,font=(FONT,10,'bold'),padx=10,pady=2,highlightbackground=color,highlightthickness=1)

    def _heading(self,parent,text,sub=None):
        row=tk.Frame(parent,bg=BG);tk.Label(row,text=text,font=H2,fg=TEXT,bg=BG).pack(side='left')
        if sub:tk.Label(row,text=sub,font=SMALL,fg=MUTED,bg=BG).pack(side='left',padx=(10,0),pady=(2,0))
        return row

    def _card(self,parent,accent=ACCENT):
        card=tk.Frame(parent,bg=CARD,highlightbackground=BORDER,highlightcolor=BORDER,highlightthickness=1)
        tk.Frame(card,bg=accent,height=3).pack(side='top',fill='x');return card

    def _button(self,parent,text,command,primary=False):
        button=ttk.Button(parent,text=text,command=command,style='Accent.TButton' if primary else 'TButton',cursor='hand2')
        if isinstance(parent,WrapBar):parent.add(button)
        else:button.pack(side='left',padx=(0,6),pady=5)
        if not text.startswith('Stop'):self.action_buttons.append(button)
        return button

    def _text(self,parent,text):
        label=tk.Label(parent,text=text,bg=BG,fg=MUTED,anchor='w',justify='left',wraplength=900);label.pack(side='bottom',fill='x',padx=14,pady=(4,8));return wrapping(label)

    def _empty_state(self,canvas,title,hint):
        canvas.delete('all');width=max(canvas.winfo_width(),200);height=max(canvas.winfo_height(),100);cx=width/2;cy=height/2
        canvas.create_rectangle(12,12,width-12,height-12,outline=BORDER,dash=(4,4))
        canvas.create_text(cx,cy-(26 if height>150 else 14),text=title,fill=TEXT,font=('Segoe UI',14,'bold'),width=max(120,width-80),justify='center')
        canvas.create_text(cx,cy+(14 if height>150 else 16),text=hint if height>150 else hint.split(chr(10))[0],fill=MUTED,font=('Segoe UI',10),width=max(120,width-80),justify='center')

    def _camera_tab(self):
        tools=WrapBar(self.camera);tools.pack(fill='x',padx=10,pady=(8,2))
        self._button(tools,'Open image',self.open_image);self._button(tools,'Load real sample',self.load_demo)
        self._button(tools,'Load layout',self.open_layout);self._button(tools,'Draw spaces',self.toggle_edit);self._button(tools,'Grid layout',self.toggle_grid);self._button(tools,'Save layout',self.save_layout)
        self._button(tools,'Analyze',self.analyze,primary=True);self._button(tools,'Save results',self.save_results)
        options=WrapBar(self.camera);options.pack(fill='x',padx=10)
        self.kind=tk.StringVar(value='fasterrcnn');self.detector_picker=ttk.Combobox(options,textvariable=self.kind,values=['fasterrcnn','maskrcnn'],state='readonly',width=14);options.add(self.detector_picker,(0,10))
        options.add(tk.Label(options,text='Detection threshold',bg=BG,fg=TEXT),(0,4))
        self.confidence=tk.DoubleVar(value=.5);self.threshold_scale=ttk.Scale(options,variable=self.confidence,from_=.1,to=.95,length=140);options.add(self.threshold_scale,(0,4))
        self.threshold_text=tk.StringVar(value='0.50');options.add(tk.Label(options,textvariable=self.threshold_text,bg=BG,fg=TEXT,width=4),(0,12))
        self.confidence.trace_add('write',self.settings_changed)
        self.detector_picker.bind('<<ComboboxSelected>>',self.settings_changed)
        self.tiled=tk.BooleanVar(value=False)
        tiled=ttk.Checkbutton(options,text='Small/far vehicles (tiled, slower)',variable=self.tiled,command=lambda:self.tiled.get() and self.confidence.set(.3));options.add(tiled,(0,12))
        self.busy_controls.extend([self.detector_picker,self.threshold_scale,tiled])
        self._button(options,'Learned space mask',self.semantic_mask)
        self._button(options,'Process video',self.open_video);self._button(options,'Stop video',lambda:setattr(self,'cancel_video',True))
        self.counts=tk.StringVar(value='Spaces —     Occupied —     Available —     Uncertain —')
        self._text(self.camera,'Green = vacant   ·   Red = occupied   ·   Yellow = uncertain   ·   Blue = detected vehicles / instance masks\nLayouts must match the camera · learned masks are shown separately · detection scores are not calibrated probabilities.')
        stats=tk.Label(self.camera,textvariable=self.counts,bg=PANEL,fg=TEXT,font=('Segoe UI',13,'bold'),pady=6,justify='center');stats.pack(fill='x',padx=12,pady=4);wrapping(stats,margin=24)
        self.banner=tk.Label(self.camera,text=NO_LAYOUT_BANNER,bg='#fff4d6',fg=TEXT,font=(FONT,10),justify='left',anchor='w',padx=12,pady=6,highlightbackground=SUN,highlightthickness=1)
        wrapping(self.banner,margin=30)
        self.canvas=tk.Canvas(self.camera,bg=IMG_BG,highlightthickness=0,width=200,height=120);self.canvas.pack(fill='both',expand=True,padx=12)
        self.canvas.bind('<Configure>',lambda event:self.show_image());self.canvas.bind('<Button-1>',self.add_vertex);self.canvas.bind('<Button-3>',self.finish_polygon)
        self.canvas.bind('<Button-1>',self.grid_press,add='+');self.canvas.bind('<B1-Motion>',self.grid_drag);self.canvas.bind('<ButtonRelease-1>',self.grid_release)

    def _forecast_tab(self):
        tools=WrapBar(self.forecast);tools.pack(fill='x',padx=12,pady=(10,4))
        from .forecast_reports import ORIGINAL
        self.forecast_view=tk.StringVar(value=ORIGINAL)
        self.forecast_view_picker=ttk.Combobox(tools,textvariable=self.forecast_view,state='readonly',width=22);tools.add(self.forecast_view_picker)
        self.forecast_view_picker.bind('<<ComboboxSelected>>',lambda _:self.load_parks())
        self.park=tk.StringVar();self.park_picker=ttk.Combobox(tools,textvariable=self.park,state='readonly',width=28);tools.add(self.park_picker,(0,10))
        self.park_picker.bind('<<ComboboxSelected>>',self.forecast_selection_changed)
        self.busy_controls.extend([self.forecast_view_picker,self.park_picker])
        self._button(tools,'Show held-out forecast',self.show_forecast)
        self._button(tools,'Save forecast results',self.save_forecast)
        self._button(tools,'Refresh model list',self.load_parks)
        self.forecast_info=tk.StringVar(value='Saved historical Birmingham forecasts · choose a report and car park')
        self._text(self.forecast,'Choose the original experiment or the later-date check. Each report shows saved historical Birmingham forecasts and its own comparison with predicting the current count again. These are different evaluation dates. Matched sensor readings can arrive earlier than the half-hour grid target. This is separate from the image camera and Singapore live feed.')
        wrapping(tk.Label(self.forecast,textvariable=self.forecast_info,bg=PANEL,fg=TEXT,font=('Segoe UI',11),justify='left',anchor='w',padx=12,pady=8),margin=30).pack(fill='x',padx=12,pady=6)
        self.forecast_plot=ttk.Frame(self.forecast);self.forecast_plot.pack(fill='both',expand=True,padx=12)
        self.load_parks()

    def _flow_tab(self):
        tools=WrapBar(self.flow_tab);tools.pack(fill='x',padx=12,pady=(8,2))
        self._button(tools,'Open local video',self.open_flow_video)
        self._button(tools,'Draw counting line',self.start_flow_line)
        self._button(tools,'Load setup',self.load_flow_setup)
        self._button(tools,'Save setup',self.save_flow_setup)
        self._button(tools,'Run count',self.run_flow)
        self._button(tools,'Stop video',lambda:setattr(self,'cancel_video',True))
        settings=WrapBar(self.flow_tab);settings.pack(fill='x',padx=12)
        settings.add(tk.Label(settings,text='Entering direction',bg=BG,fg=TEXT),(0,4))
        self.flow_direction=tk.StringVar(value='')
        picker=ttk.Combobox(settings,textvariable=self.flow_direction,values=['Along orange arrow','Against orange arrow'],state='readonly',width=23)
        settings.add(picker,(0,12));picker.bind('<<ComboboxSelected>>',lambda _:self.show_flow_image())
        settings.add(tk.Label(settings,text='Maximum sampled frames',bg=BG,fg=TEXT),(0,4))
        self.flow_limit=tk.StringVar(value='30');limit=ttk.Spinbox(settings,from_=1,to=240,textvariable=self.flow_limit,width=5);settings.add(limit)
        self.busy_controls.extend([picker,limit])
        self.flow_info=tk.StringVar(value='Open a local video you have permission to use. No camera or network stream is opened.')
        self._text(self.flow_tab,'Draw two endpoints, then explicitly choose which direction means entering. The orange arrow shows the reference direction across the line. Counts are predictions, not measured accuracy. Half-second video sampling; processing may be slower than playback. A matching parking layout is needed separately for occupancy.')
        wrapping(tk.Label(self.flow_tab,textvariable=self.flow_info,bg=PANEL,fg=TEXT,justify='left',anchor='w',padx=12,pady=8),margin=30).pack(fill='x',padx=12,pady=6)
        self.flow_canvas=tk.Canvas(self.flow_tab,bg=IMG_BG,highlightthickness=0,width=200,height=120);self.flow_canvas.pack(fill='both',expand=True,padx=12)
        self.flow_canvas.bind('<Configure>',lambda _:self.show_flow_image());self.flow_canvas.bind('<Button-1>',self.add_flow_point)

    def open_flow_video(self):
        if self.busy:return
        path=filedialog.askopenfilename(filetypes=[('Local video','*.mp4 *.avi *.mov *.mkv')])
        if not path:return
        from .flow_setup import video_preview
        def done(value):
            self.flow_image,self.flow_identity=value;self.flow_points=[];self.flow_drawing=False;self.flow_direction.set('')
            self.flow_info.set('Video loaded. Draw a counting line on this first frame; choose entering direction.');self.show_flow_image()
        self.task('Reading local video preview and verifying its file…',lambda:video_preview(path),done)

    def start_flow_line(self):
        if self.busy or self.flow_identity is None:return
        # Always draw on the actual first-frame view, never on a later overlay.
        from .flow_setup import video_preview
        def done(value):
            image,identity=value
            if identity!=self.flow_identity:raise ValueError('Video changed; open it again before drawing')
            self.flow_image=image;self.flow_points=[];self.flow_drawing=True
            self.flow_info.set('Click two different points on the image. Then choose entering direction.');self.show_flow_image()
        self.task('Restoring verified first frame…',lambda:video_preview(self.flow_identity['source_path']),done)

    def add_flow_point(self,event):
        if self.busy or not self.flow_drawing or self.flow_image is None:return
        x=(event.x-self.flow_origin[0])/self.flow_scale;y=(event.y-self.flow_origin[1])/self.flow_scale
        if not (0<=x<self.flow_image.width and 0<=y<self.flow_image.height):return
        point=[int(x),int(y)]
        if self.flow_points and point==self.flow_points[0]:return
        self.flow_points.append(point)
        if len(self.flow_points)==2:self.flow_drawing=False
        self.show_flow_image()

    def show_flow_image(self):
        if self.flow_image is None:
            self._empty_state(self.flow_canvas,'No video loaded yet','Press Open local video, click two points to draw the counting line,\nchoose the entering direction, then Run count.');return
        import math
        width=max(10,self.flow_canvas.winfo_width());height=max(10,self.flow_canvas.winfo_height())
        self.flow_scale=min(width/self.flow_image.width,height/self.flow_image.height)
        size=(max(1,int(self.flow_image.width*self.flow_scale)),max(1,int(self.flow_image.height*self.flow_scale)))
        self.flow_origin=((width-size[0])/2,(height-size[1])/2)
        self.flow_tk_image=ImageTk.PhotoImage(self.flow_image.resize(size,Image.Resampling.LANCZOS))
        self.flow_canvas.delete('all');self.flow_canvas.create_image(*self.flow_origin,image=self.flow_tk_image,anchor='nw')
        points=[(x*self.flow_scale+self.flow_origin[0],y*self.flow_scale+self.flow_origin[1]) for x,y in self.flow_points]
        for x,y in points:self.flow_canvas.create_oval(x-4,y-4,x+4,y+4,fill='cyan')
        if len(points)==2:
            a,b=points;self.flow_canvas.create_line(*a,*b,fill='cyan',width=3)
            dx=b[0]-a[0];dy=b[1]-a[1];length=math.hypot(dx,dy)
            mx=(a[0]+b[0])/2;my=(a[1]+b[1])/2;nx=-dy/length*30;ny=dx/length*30
            self.flow_canvas.create_line(mx-nx,my-ny,mx+nx,my+ny,fill='#ffad55',width=4,arrow='last')

    def current_flow_setup(self):
        from .flow_setup import make_setup
        if self.flow_identity is None or len(self.flow_points)!=2:raise ValueError('Open a video and draw two counting-line endpoints first')
        choices={'Along orange arrow':'negative_to_positive','Against orange arrow':'positive_to_negative'}
        if self.flow_direction.get() not in choices:raise ValueError('Choose which direction means entering')
        return make_setup(self.flow_identity,self.flow_points,choices[self.flow_direction.get()])

    def save_flow_setup(self):
        if self.busy:return
        try:setup=self.current_flow_setup()
        except ValueError as error:messagebox.showinfo('Counting setup',str(error));return
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='counting_setup.json')
        if path:
            try:Path(path).write_text(json.dumps(setup,indent=2)+'\n',encoding='utf-8');self.status.set('Saved video-bound counting setup')
            except OSError as error:self.show_error('Could not save setup',error)

    def load_flow_setup(self):
        if self.busy or self.flow_identity is None:return
        path=filedialog.askopenfilename(filetypes=[('Counting setup','*.json')])
        if not path:return
        try:
            from .flow_setup import validate_setup
            setup=json.loads(Path(path).read_text(encoding='utf-8'));gate=validate_setup(setup,self.flow_identity)
            from .flow_setup import make_setup
            if gate!=make_setup(self.flow_identity,gate['line'],gate['entry_direction'])['gate']:
                raise ValueError('This setup uses advanced tracker settings. Use the configured-video CLI to retain them.')
            self.flow_points=gate['line'];self.flow_direction.set('Along orange arrow' if gate['entry_direction']=='negative_to_positive' else 'Against orange arrow')
            self.flow_drawing=False;self.show_flow_image();self.flow_info.set('Saved counting line matched to this exact video and decoded first frame.')
        except (ValueError,OSError,KeyError,TypeError) as error:self.show_error('Invalid counting setup',error)

    def run_flow(self):
        if self.busy:return
        try:setup=self.current_flow_setup();limit=int(self.flow_limit.get())
        except (ValueError,TypeError) as error:messagebox.showinfo('Counting setup',str(error));return
        if not 1<=limit<=240:messagebox.showinfo('Counting limit','Choose between 1 and 240 sampled frames.');return
        from .flow_setup import run_configured_flow
        folder=ROOT/'outputs/flow'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');self.cancel_video=False
        def work():return run_configured_flow(setup,folder,self.get_engine('fasterrcnn'),max_frames=limit,
            callback=lambda image,result,at:self.events.put(('flow_frame',(image,result,at))),cancel=lambda:self.cancel_video)
        def done(result):
            if result['flow_diagnostics'] is None:
                self.flow_info.set(f'Cancelled before the first processed frame. No predictions. Setup retained: {folder}');return
            c=result['flow_diagnostics']['counts'];state='Cancelled after' if result['cancelled'] else 'Finished'
            self.flow_info.set(f"{state} {result['processed_frames']} sampled frames · Predicted entering {c['entries']}, leaving {c['exits']} · Accuracy not measured. Results: {folder}")
        self.task('Counting predicted crossings in local video; Stop video cancels…',work,done)

    def show_flow_result(self,value):
        self.flow_image,result,at=value;c=result['flow']['counts'];self.show_flow_image()
        self.flow_info.set(f"Video time {at:.1f} s · Predicted entering {c['entries']}, leaving {c['exits']} · Accuracy not measured")

    def _live_tab(self):
        tools=WrapBar(self.live);tools.pack(fill='x',padx=12,pady=(10,2))
        self.live_source=tk.StringVar(value=LIVE_SOURCES[0])
        picker=ttk.Combobox(tools,textvariable=self.live_source,values=LIVE_SOURCES,state='readonly',width=40);tools.add(picker)
        picker.bind('<<ComboboxSelected>>',lambda _:self.live_source_changed())
        self.live_target=tk.StringVar();self.live_target_entry=ttk.Entry(tools,textvariable=self.live_target,width=30);tools.add(self.live_target_entry)
        self._button(tools,'Browse…',self.browse_live_target)
        tools.add(tk.Label(tools,text='Every (s)',bg=BG,fg=TEXT),(4,4))
        self.live_interval=tk.StringVar(value='10');interval=ttk.Spinbox(tools,from_=1,to=3600,textvariable=self.live_interval,width=5);tools.add(interval,(0,10))
        self.live_start=self._button(tools,'Start',self.start_live,primary=True);self._button(tools,'Stop live feed',self.stop_live)
        self.busy_controls.extend([picker,interval])
        bar=WrapBar(self.live);bar.pack(fill='x',padx=12)
        self._button(bar,'Load saved snapshot',self.load_snapshot)
        self.query=tk.StringVar();bar.add(ttk.Entry(bar,textvariable=self.query,width=20),(8,6))
        self._button(bar,'Filter car-park ID',self.filter_live)
        self.live_info=tk.StringVar(value='Choose a source and press Start (one click). No live request has been made by this app session.')
        self._text(self.live,'Singapore data: Carpark Availability (HDB), data.gov.sg, Singapore Open Data Licence 1.0 (https://data.gov.sg/open-data-licence); no government endorsement; '
            f'polled at most once per {SINGAPORE_MIN_SECONDS} s. Camera sources run the local detector every N seconds; counts are predictions, not measured accuracy. Every refresh is added to the History tab.')
        wrapping(tk.Label(self.live,textvariable=self.live_info,bg=PANEL,fg=TEXT,justify='left',anchor='w',padx=12,pady=8),margin=30).pack(fill='x',padx=12,pady=6)
        self.live_body=ttk.Frame(self.live);self.live_body.pack(fill='both',expand=True,padx=12,pady=(0,8))
        self.live_table_frame=ttk.Frame(self.live_body);table_holder=ttk.Frame(self.live_table_frame)
        self.live_legend=tk.Label(self.live_table_frame,text='Row colour = share of spaces free:  green > 30%   ·   amber 10-30%   ·   red < 10%.   Click a column heading to sort.',bg=BG,fg=MUTED,font=SMALL,anchor='w',justify='left')
        wrapping(self.live_legend,margin=4,floor=120).pack(fill='x',padx=2,pady=(0,2));table_holder.pack(fill='both',expand=True)
        columns=['car_park_id','lot_type','capacity','occupied','available','observed_at']
        self.live_columns=columns;self.live_sort=(None,False)
        self.live_table=ttk.Treeview(table_holder,columns=columns,show='headings')
        for col in columns:
            self.live_table.heading(col,text=col.replace('_',' ').title(),command=lambda c=col:self.sort_live(c))
            self.live_table.column(col,width=110,minwidth=70,stretch=True,anchor='e' if col in ('capacity','occupied','available') else 'w')
        for tag,color in (('good',GOOD),('warn',WARN),('bad',BAD)):self.live_table.tag_configure(tag,foreground=color)
        self.live_table.tag_configure('odd',background=ZEBRA)
        self.live_table.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(table_holder,orient='vertical',command=self.live_table.yview);scrollbar.pack(side='right',fill='y');self.live_table.configure(yscrollcommand=scrollbar.set)
        self.live_empty=tk.Label(self.live_table,text=LIVE_EMPTY,bg=SURFACE,fg=MUTED,font=('Segoe UI',12),justify='center')
        self.live_empty.place(relx=.5,rely=.58,anchor='center')
        self.live_canvas=tk.Canvas(self.live_body,bg=IMG_BG,highlightthickness=0,width=200,height=120);self.live_frame_image=None
        self.live_canvas.bind('<Configure>',lambda _:self.show_live_frame())
        self.live_source_changed()

    def live_source_changed(self):
        source=self.live_source.get();camera=source not in LIVE_SOURCES[:2]
        self.live_target_entry.state(['!disabled'] if source in LIVE_SOURCES[2:4] else ['disabled'])  # video path can be typed too
        (self.live_table_frame.pack_forget if camera else self.live_canvas.pack_forget)()
        (self.live_canvas if camera else self.live_table_frame).pack(fill='both',expand=True)
        hints={LIVE_SOURCES[0]:f'Official open data, online. Interval is raised to at least {SINGAPORE_MIN_SECONDS} s.',
            LIVE_SOURCES[1]:'Steps through the Singapore snapshots already saved in data/raw/singapore_live, offline. The sealed final-holdout window is skipped.',
            LIVE_SOURCES[2]:'Type an http(s) snapshot URL of an IP camera (e.g. http://camera/snapshot.jpg) or a local image path, or press Browse…',
            LIVE_SOURCES[3]:'Reads one frame every N seconds from a video file, or type a stream URL (rtsp://… or http://…/video).'+('' if HAS_CV2 else ' Unavailable: OpenCV (cv2) is not installed.'),
            LIVE_SOURCES[4]:'Reads the default webcam every N seconds.'+('' if HAS_CV2 else ' Unavailable: OpenCV (cv2) is not installed.')}
        if not self.live_running:self.live_info.set(hints[source])
        self.show_live_frame()

    def browse_live_target(self):
        video=self.live_source.get()==LIVE_SOURCES[3]
        path=filedialog.askopenfilename(filetypes=[('Video files','*.mp4 *.avi *.mov *.mkv')] if video else [('Images','*.jpg *.jpeg *.png *.bmp')])
        if path:
            if not video:self.live_source.set(LIVE_SOURCES[2])
            self.live_target.set(path);self.live_source_changed()

    def start_live(self):
        if self.live_running:return
        source=self.live_source.get()
        if source in LIVE_SOURCES[3:] and not HAS_CV2:
            self.show_error('Live source unavailable',RuntimeError('OpenCV (cv2) is not installed, so this app cannot read video files or webcams.'));return
        if source in LIVE_SOURCES[2:4] and not self.live_target.get().strip():
            messagebox.showinfo('Choose a source','Type a snapshot URL or press Browse… to pick a file first.');return
        try:interval=int(self.live_interval.get());assert interval>=1
        except (ValueError,AssertionError):messagebox.showinfo('Interval','Enter a whole number of seconds (1 or more).');return
        if source==LIVE_SOURCES[0]:interval=max(interval,SINGAPORE_MIN_SECONDS)
        if source==LIVE_SOURCES[1]:
            self.replay_files=replay_snapshots()
            if not self.replay_files:self.show_error('Nothing to replay',FileNotFoundError('No saved Singapore snapshots in data/raw/singapore_live'));return
        self.live_running=True;self.live_tick_source=source;self.live_tick_seconds=interval;self.live_step=0
        self.live_start.configure(text='Running…');self._live_tick()

    def stop_live(self,quiet=False):
        was=self.live_running;self.live_running=False
        if self._live_after is not None:
            try:self.after_cancel(self._live_after)
            except tk.TclError:pass
            self._live_after=None
        if hasattr(self,'live_start'):self.live_start.configure(text='Start')
        if was and not quiet:self.status.set('Live feed stopped. History keeps every recorded refresh.')

    def _live_tick(self):
        self._live_after=None
        if not self.live_running or self._closed:return
        if self.busy:self._live_after=self.after(1000,self._live_tick);return
        source,step=self.live_tick_source,self.live_step;self.live_step+=1
        kind=self.kind.get();threshold=self.confidence.get();target=self.live_target.get().strip()
        layout=json.loads(json.dumps(self.layout)) if self.layout and self.layout['slots'] else None
        def work():
            start=time.perf_counter()
            if source==LIVE_SOURCES[0]:rows,meta=get_live_rows(True);return 'table',rows,meta,time.perf_counter()-start
            if source==LIVE_SOURCES[1]:
                from .live import parse_feed
                path=self.replay_files[step%len(self.replay_files)]
                rows=parse_feed(json.loads(path.read_text(encoding='utf-8')))
                return 'table',rows,dict(cached=True,path=str(path),replay=f'{step%len(self.replay_files)+1}/{len(self.replay_files)}'),time.perf_counter()-start
            image=fetch_image(target) if source==LIVE_SOURCES[2] else grab_frame(target if source==LIVE_SOURCES[3] else 0,step*self.live_tick_seconds)
            frame_layout=layout if layout and tuple(layout['image_size'])==image.size else None
            return ('camera',)+self.get_engine(kind).analyze(image,frame_layout,threshold)
        self.task(f'Live feed: {source} (refresh {step+1})…',work,self._live_done)

    def _live_done(self,value):
        if value[0]=='table':
            _,rows,meta,latency=value;self._show_live_rows(rows,meta)
            label='Singapore live' if 'replay' not in meta else 'Singapore replay'
            live_history.record(label,f"{len({r['car_park_id'] for r in rows})} car parks · {rows[0]['feed_timestamp']}",None,sum(r['capacity'] for r in rows),
                sum(r['occupied'] for r in rows),sum(r['available'] for r in rows),None,'official counts (no model)',latency)
        else:
            _,result,overlay=value;self.live_frame_image=overlay;self.show_live_frame();counts=result.get('counts') or {}
            live_history.record(self.live_tick_source.split(' (')[0],'webcam 0' if self.live_tick_source==LIVE_SOURCES[4] else self.live_target.get().strip(),len(result['detections']),counts.get('total'),counts.get('occupied'),
                counts.get('vacant'),counts.get('uncertain'),result['model'],result['latency_seconds'])
            self.live_info.set(f"{datetime.now().strftime('%H:%M:%S')} · {len(result['detections'])} vehicles · {occupancy_count_text(result)} · {result['latency_seconds']:.1f} s on CPU · predictions, accuracy not measured")
        if self.live_running:
            self.status.set(f'Live feed running · next refresh in {self.live_tick_seconds} s · Stop live feed to end')
            self._live_after=self.after(self.live_tick_seconds*1000,self._live_tick)

    def show_live_frame(self):
        if self.live_frame_image is None:
            self._empty_state(self.live_canvas,'No camera frame yet','Choose a camera source, then press Start.\nEach frame is analysed with the local detector every N seconds.');return
        width=max(10,self.live_canvas.winfo_width());height=max(10,self.live_canvas.winfo_height());image=self.live_frame_image
        scale=min(width/image.width,height/image.height);size=(max(1,int(image.width*scale)),max(1,int(image.height*scale)))
        self.live_tk_image=ImageTk.PhotoImage(image.resize(size,Image.Resampling.LANCZOS))
        self.live_canvas.delete('all');self.live_canvas.create_image(width/2,height/2,image=self.live_tk_image)

    def _lab_tab(self):
        tools=WrapBar(self.lab);tools.pack(fill='x',padx=12,pady=(10,4))
        self._button(tools,'Visualize 2D & 3D convolution',self.show_lab)
        self._button(tools,'Try image compression',self.show_svd)
        tools.add(ttk.Label(tools,text='Patterns (1-160)'),(8,4))
        self.svd_rank=tk.StringVar(value='16')
        tools.add(ttk.Spinbox(tools,from_=1,to=160,textvariable=self.svd_rank,width=5))
        self._text(self.lab,'2D uses a real image; 3D uses a labelled numeric teaching volume. Image compression rebuilds a grayscale picture from selected patterns. More patterns usually retain more detail, but may require more storage. These are numerical lessons, not trained vehicle models or detector-accuracy results.')
        self.lab_plot=ttk.Frame(self.lab);self.lab_plot.pack(fill='both',expand=True,padx=12)
        tk.Label(self.lab_plot,text='Nothing to show yet\n\nLoad an image in the Image & video tab, then press\nVisualize 2D & 3D convolution or Try image compression.',bg=BG,fg=MUTED,font=('Segoe UI',12),justify='center').pack(expand=True)

    def _sources_tab(self):
        tools=WrapBar(self.sources);tools.pack(fill='x',padx=12,pady=(10,4))
        self._button(tools,'Refresh source records',self.load_sources)
        self._button(tools,'View saved progress',self.show_progress)
        self._button(tools,'Save progress tables',self.save_progress)
        text=tk.Text(self.sources,bg=PANEL,fg=TEXT,insertbackground=TEXT,wrap='word',font=('Consolas',10),relief='flat',padx=14,pady=10,height=8)
        text.pack(fill='both',expand=True,padx=12,pady=8);self.source_text=text;self.load_sources()

    def task(self,description,function,done):
        if self.busy:messagebox.showinfo('Working','Please wait for the current operation.');return
        self.busy=True;self.set_controls_busy(True);self.progress.pack(side='right',padx=12);self.progress.start();self.status.set(description);self.configure(cursor='watch')
        def worker():
            try:self.events.put(('done',done,function()))
            except Exception as error:self.events.put(('error',error,traceback.format_exc()))
        threading.Thread(target=worker,daemon=True).start()

    def _dashboard_tab(self):
        page=self._scroller(self.dashboard);page.columnconfigure(0,weight=1)  # scrolls instead of clipping on short windows
        self.dash_live=None;self.dash_champion=self._load_champion()
        self._heading(page,'Last analysis','current session').grid(row=1,column=0,sticky='w',padx=PAD,pady=(8,4))
        row=tk.Frame(page,bg=BG);row.grid(row=2,column=0,sticky='ew',padx=PAD)
        for i,(key,caption,color) in enumerate([('free','Spaces free',MINT),('occupied','Spaces occupied',CORAL),('uncertain','Spaces uncertain',SUN),('total','Total spaces',SKY)]):
            self._kpi(row,i,key,caption,color)
        self._heading(page,'Data and models','cached data, offline - no network request is made here').grid(row=3,column=0,sticky='w',padx=PAD,pady=(6,4))
        row=tk.Frame(page,bg=BG);row.grid(row=4,column=0,sticky='ew',padx=PAD)
        for i,(key,caption,color) in enumerate([('parks','Car parks',SKY),('available','Spaces available',MINT),('snapshot','Snapshot (UTC)',GRAPE),('champion','Champion model',SUN)]):
            self._kpi(row,i,key,caption,color,KPI if i<2 else (FONT,16,'bold'))
        bar=tk.Frame(page,bg=BG);bar.grid(row=5,column=0,sticky='ew',padx=PAD,pady=(6,0))
        tk.Label(bar,text='Quick actions',font=H2,fg=TEXT,bg=BG).pack(side='left',padx=(0,10))
        for text,command,primary in [('Open image',lambda:self._go(self.camera,self.open_image),True),('Load real sample',lambda:self._go(self.camera,self.load_demo),False),('Start live feed',lambda:self._go(self.live,self.start_live),False),('Saved snapshot',lambda:self._go(self.live,self.load_snapshot),False)]:
            button=ttk.Button(bar,text=text,command=command,style='Accent.TButton' if primary else 'TButton',cursor='hand2');button.pack(side='left',padx=(0,6));self.busy_controls.append(button)
        card=self._card(page);card.grid(row=7,column=0,sticky='ew',padx=PAD,pady=(6,8))
        tk.Label(card,text='How to use',font=H2,fg=TEXT,bg=CARD,anchor='w').pack(fill='x',padx=CARD_PAD,pady=(5,0))
        steps=('1.  Open an image or the real sample in Image & video, then press Analyze to count free, occupied and uncertain spaces.\n'
            '2.  No layout? Use Grid layout (drag over a block of bays, enter rows x columns) so each bay is classified.\n'
            '3.  Live feed: pick a source (Singapore, saved replay, camera snapshot URL/file, video, webcam) and press Start.\n'
            '4.  History lists every live prediction; Status shows recorded runs and measured results; About explains everything.')
        wrapping(tk.Label(card,text=steps,bg=CARD,fg=MUTED,justify='left',anchor='w',padx=CARD_PAD,pady=2,font=(FONT,10)),margin=2*CARD_PAD+8).pack(fill='x',pady=(0,4))
        self.refresh_dashboard()

    def _kpi(self,parent,column,key,caption,color,font=KPI):
        parent.columnconfigure(column,weight=1,uniform='kpi')
        card=self._card(parent,color);card.grid(row=0,column=column,sticky='nsew',padx=(0 if column==0 else GAP//2,0 if column==3 else GAP//2))
        value=tk.StringVar(value='\u2014');self.kpi[key]=value
        big=tk.Label(card,textvariable=value,font=font,fg=TEXT,bg=CARD,anchor='w',justify='left');big.pack(fill='x',padx=CARD_PAD,pady=(6,0))
        def fit(event=None,label=big,base=font):
            # Shrink the value to the tile (never below 11 pt), then wrap, so narrow tiles never clip it.
            if not label.winfo_exists():return
            room=(event.width if event else label.winfo_width())-2
            if room<20:return
            family,size=base[0],base[1];weight=base[2] if len(base)>2 else 'normal';text=value.get()
            while size>11 and tkfont.Font(family=family,size=size,weight=weight).measure(text)>room:size-=1
            label.configure(font=(family,size,weight),wraplength=room)
        big.bind('<Configure>',fit)
        value.trace_add('write',lambda *_:big.after_idle(fit))
        wrapping(tk.Label(card,text=caption,font=SMALL,fg=MUTED,bg=CARD,anchor='w',justify='left'),margin=2,floor=60).pack(fill='x',padx=CARD_PAD,pady=(0,8))

    def _go(self,tab,action):
        self.tabs.select(tab);action()

    @staticmethod
    def _load_champion():
        try:
            last=None
            with (ROOT/'models/champion_challenger/rounds.jsonl').open(encoding='utf-8') as stream:
                for line in stream:
                    if line.strip():last=json.loads(line)
            if last:
                decision=str(last.get('decision',''))
                return 'persistence' if decision.upper().startswith('KEEP_CHAMPION') else str(last.get('champion') or last.get('champion_model') or 'persistence')
        except (OSError,ValueError):pass
        return '\u2014'

    def refresh_dashboard(self,reload_live=True):
        if 'free' not in getattr(self,'kpi',{}):return
        dash='\u2014';counts=(getattr(self,'result',None) or {}).get('counts') if isinstance(getattr(self,'result',None),dict) else None
        for key,name in (('free','vacant'),('occupied','occupied'),('uncertain','uncertain'),('total','total')):
            self.kpi[key].set(str(counts[name]) if isinstance(counts,dict) and name in counts else dash)
        if reload_live:
            try:
                from .live import get_live
                rows,_=get_live(refresh=False);stamp=rows[0]['feed_timestamp']
                self.dash_live=(len({r['car_park_id'] for r in rows}),sum(r['available'] for r in rows),datetime.fromisoformat(stamp).astimezone(timezone.utc).strftime('%d %b %H:%M'))
            except Exception:self.dash_live=None
        live=self.dash_live
        self.kpi['parks'].set(f'{live[0]:,}' if live else dash);self.kpi['available'].set(f'{live[1]:,}' if live else dash);self.kpi['snapshot'].set(live[2] if live else dash)
        self.kpi['champion'].set(self.dash_champion)

    def _poll(self):
        if self._closed:return
        self._poll_after=None
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=='frame':self._show_analysis(event[1]);continue
                if event[0]=='flow_frame':self.show_flow_result(event[1]);continue
                if event[0]=='progress':self.status.set(event[1]);continue
                self.busy=False;self.set_controls_busy(False);self.progress.stop();self.progress.pack_forget();self.configure(cursor='')
                if event[0]=='error':
                    self.stop_live(quiet=True);self.status.set('Failed: '+str(event[1]))
                    self.show_error('Background task failed',event[1],event[2])
                else:
                    self.status.set('Operation complete')
                    try:event[1](event[2])
                    except Exception as error:self.show_error('Display failed',error);self.status.set(str(error))
        except queue.Empty:pass
        if not self._closed:self._poll_after=self.after(100,self._poll)

    def destroy(self):
        if getattr(self,'_closed',False):return
        self._closed=True;self.cancel_video=True;self.live_running=False
        for name in ('_poll_after','_live_after'):  # pending poll and live-tick timers; __dict__ avoids Tk.__getattr__ on half-built apps
            pending=self.__dict__.get(name)
            if pending is not None:
                try:self.after_cancel(pending)
                except tk.TclError:pass
                setattr(self,name,None)
        super().destroy()

    def set_controls_busy(self,busy):
        for control in self.action_buttons+self.busy_controls:
            control.state(['disabled'] if busy else ['!disabled'])

    def invalidate_analysis(self):
        self.result=None;self.analysis_image=None;self.display_kind='input'
        total=len(self.layout['slots']) if self.layout else '—'
        self.counts.set(f'Spaces {total}     Occupied —     Available —     Uncertain —')
        hook=getattr(self,'refresh_dashboard',None)
        if hook:hook(False)

    def settings_changed(self,*_):
        self.threshold_text.set(f'{self.confidence.get():.2f}')
        if self.result is not None and not self.busy:
            self.invalidate_analysis();self.display_image=self.image;self.show_image()
            self.status.set('Settings changed; click Analyze to calculate new results.')

    def set_image(self,path,layout_path=None):
        if self.busy:raise ValueError('Wait for the current analysis to finish before changing input.')
        image=Image.open(path);image.load();image=image.convert('RGB')
        if image.width*image.height>25_000_000:raise ValueError('Resize image below 25 megapixels')
        self.image=image;self.input_path=str(path);self.layout=load_layout(layout_path,image.size) if layout_path else None
        self.invalidate_analysis();self.display_image=image;self.pending_polygon=[];self.edit_mode=False;self.show_image();self.status.set('Loaded '+Path(path).name)

    def open_image(self):
        path=filedialog.askopenfilename(filetypes=[('Images','*.jpg *.jpeg *.png *.bmp')])
        if path:
            try:self.set_image(path)
            except Exception as error:self.show_error('Invalid image',error)

    def load_demo(self):
        try:
            from .demo_assets import random_training_demo
            record,image,layout=random_training_demo(avoid=getattr(self,'last_demo',None))
            self.last_demo=record['image'];self.set_image(image,layout)
            self.status.set(f"Random real PKLot training frame ({record['camera_id']}, {record['capture_date']}); press Load real sample again for another. Demonstration only, not an accuracy score")
        except Exception as error:self.show_error('Sample unavailable',error)

    def show_image(self):
        if self.image is not None and not (self.layout and self.layout['slots']):
            if not self.banner.winfo_ismapped():self.banner.pack(fill='x',padx=12,pady=(0,6),before=self.canvas)
        else:self.banner.pack_forget()
        if self.display_image is None:
            self._empty_state(self.canvas,'No image loaded yet','Press Open image, or Load real sample for a labelled example.\nThen Analyze to count vacant and occupied spaces.');return
        width=max(10,self.canvas.winfo_width());height=max(10,self.canvas.winfo_height())
        self.scale=min(width/self.display_image.width,height/self.display_image.height)
        size=(max(1,int(self.display_image.width*self.scale)),max(1,int(self.display_image.height*self.scale)))
        self.origin=((width-size[0])/2,(height-size[1])/2)
        self.tk_image=ImageTk.PhotoImage(self.display_image.resize(size,Image.Resampling.LANCZOS))
        self.canvas.delete('all');self.canvas.create_image(*self.origin,image=self.tk_image,anchor='nw')
        if self.edit_mode or self.grid_mode:
            if self.layout:
                for slot in self.layout['slots']:
                    points=[(x*self.scale+self.origin[0],y*self.scale+self.origin[1]) for x,y in slot['polygon']]
                    self.canvas.create_polygon(points,outline=ACCENT,fill='',width=2)
            points=[(x*self.scale+self.origin[0],y*self.scale+self.origin[1]) for x,y in self.pending_polygon]
            for x,y in points:self.canvas.create_oval(x-3,y-3,x+3,y+3,fill='#f7c65d')
            if len(points)>1:self.canvas.create_line(points,fill='#f7c65d',width=2)

    def open_layout(self):
        if self.image is None or self.busy:return
        path=filedialog.askopenfilename(initialdir=ROOT/'configs/layouts',filetypes=[('Layout JSON','*.json')])
        if path:
            try:
                self.layout=load_layout(path,self.image.size);self.invalidate_analysis();self.display_image=self.image;self.show_image()
                self.status.set(f"Loaded {len(self.layout['slots'])} spaces; analyze to update occupancy")
            except Exception as error:self.show_error('Invalid layout',error)

    def toggle_edit(self):
        if self.image is None or self.busy:return
        self.edit_mode=not self.edit_mode;self.grid_mode=False;self.display_image=self.image
        if self.layout is None:self.layout=dict(schema_version=1,camera_id='manual_'+Path(self.input_path).stem,image_size=list(self.image.size),slots=[])
        self.invalidate_analysis()
        self.status.set('Draw: left-click vertices; right-click finishes a space. Save layout when finished.' if self.edit_mode else 'Editing finished')
        self.show_image()

    def add_vertex(self,event):
        if self.busy or not self.edit_mode or self.image is None:return
        x=(event.x-self.origin[0])/self.scale;y=(event.y-self.origin[1])/self.scale
        if 0<=x<self.image.width and 0<=y<self.image.height:self.pending_polygon.append([round(x),round(y)]);self.show_image()

    def finish_polygon(self,event=None):
        if self.busy or not self.edit_mode or len(self.pending_polygon)<3:return
        candidate=json.loads(json.dumps(self.layout));candidate['slots'].append(dict(id='S'+str(len(candidate['slots'])+1),polygon=self.pending_polygon))
        try:validate_layout(candidate,self.image.size)
        except Exception as error:self.show_error('Invalid space',error);return
        self.layout=candidate;self.invalidate_analysis();self.pending_polygon=[];self.show_image()

    def toggle_grid(self):
        if self.image is None or self.busy:return
        self.grid_mode=not self.grid_mode;self.edit_mode=False;self.pending_polygon=[];self.display_image=self.image;self.invalidate_analysis()
        self.status.set('Grid layout: drag a rectangle over one block of bays, then enter rows x columns. Press Grid layout again to finish.' if self.grid_mode else 'Grid layout finished; press Analyze for free/occupied counts')
        self.show_image()

    def _image_point(self,event):
        x=(event.x-self.origin[0])/self.scale;y=(event.y-self.origin[1])/self.scale
        return [min(max(0,round(x)),self.image.width-1),min(max(0,round(y)),self.image.height-1)]

    def grid_press(self,event):
        if self.busy or not self.grid_mode or self.image is None:return
        self.grid_start=self._image_point(event)

    def grid_drag(self,event):
        if not self.grid_mode or self.grid_start is None:return
        x,y=self.grid_start;self.canvas.delete('rubber')
        self.canvas.create_rectangle(x*self.scale+self.origin[0],y*self.scale+self.origin[1],event.x,event.y,outline=SUN,width=2,dash=(4,2),tags='rubber')

    def grid_release(self,event):
        if not self.grid_mode or self.grid_start is None or self.busy:return
        start,end=self.grid_start,self._image_point(event);self.grid_start=None;self.canvas.delete('rubber')
        if abs(end[0]-start[0])<4 or abs(end[1]-start[1])<4:return
        answer=simpledialog.askstring('Grid layout','How many rows x columns of bays are inside the rectangle?\nExamples: 1x12 (one row of 12 bays) or 2x10.',initialvalue='1x10',parent=self)
        if not answer:return
        try:
            rows,cols=parse_grid_spec(answer)
            layout=json.loads(json.dumps(self.layout)) if self.layout else dict(schema_version=1,camera_id='grid_'+Path(self.input_path).stem,image_size=list(self.image.size),slots=[])
            layout['slots']+=grid_slots(start+end,rows,cols,{slot['id'] for slot in layout['slots']})
            validate_layout(layout,self.image.size)
        except ValueError as error:self.show_error('Grid layout not created',error);return
        self.layout=layout;self.invalidate_analysis();self.show_image()
        self.status.set(f"Grid added {rows*cols} spaces ({len(layout['slots'])} in layout). Drag another block, or press Analyze.")

    def save_layout(self):
        if not self.layout:return
        try:validate_layout(self.layout,self.image.size)
        except Exception as error:self.show_error('Invalid layout',error);return
        path=filedialog.asksaveasfilename(initialdir=ROOT/'configs/layouts',defaultextension='.json',initialfile='custom_layout.json')
        if path:Path(path).write_text(json.dumps(self.layout,indent=2),encoding='utf-8');self.status.set('Saved layout '+path)

    def get_engine(self,kind):
        if self.engine is None or self.engine.kind!=kind:self.engine=VisionEngine(kind)
        return self.engine

    def analyze(self):
        if self.image is None:return
        image=self.image.copy();layout=json.loads(json.dumps(self.layout)) if self.layout else None;kind=self.kind.get();threshold=self.confidence.get()
        self.edit_mode=self.grid_mode=False
        if self.tiled.get():
            from .vision import analyze_tiled
            progress=lambda done,total:self.events.put(('progress',f'Tiled detection: tile {done}/{total} (about 2 s per tile on CPU)…'))
            self.task('Tiled small/far-vehicle detection on CPU; this can take a minute…',lambda:analyze_tiled(self.get_engine(kind),image,confidence=threshold,progress=progress),self._show_analysis);return
        self.task('Running real '+kind+' inference on CPU…',lambda:self.get_engine(kind).analyze(image,layout,threshold),self._show_analysis)

    def _show_analysis(self,value):
        self.result,self.display_image=value;self.analysis_image=self.display_image.copy();self.display_kind='analysis'
        self.counts.set(occupancy_count_text(self.result))
        hook=getattr(self,'refresh_dashboard',None)
        if hook:hook(False)
        lower=' (lower bound: no layout, detector misses many small top-down cars)' if self.result.get('counts') is None else ''
        matched={o['vehicle_id'] for o in self.result['slots'] if o['vehicle_id'] is not None}
        outside=len(self.result['detections'])-len(matched) if self.result.get('counts') is not None else 0
        extra=f' · {outside} vehicles outside every marked bay: the layout does not cover the whole lot, use Grid layout to add those rows' if outside>0 else ''
        self.status.set(f"{len(self.result['detections'])} vehicles{lower} · {self.result['model']} · {self.result['latency_seconds']:.2f} s · raw scores uncalibrated{extra}")
        self.show_image()

    def save_results(self):
        if self.result is None:return
        folder=filedialog.askdirectory(title='Choose results folder')
        if folder:
            try:
                run=export_analysis(folder,self.result,self.analysis_image,preview_image=self.display_image,preview_kind=self.display_kind)
                self.status.set('Saved analysis overlay and matching JSON: '+str(run))
            except (OSError,ValueError) as error:self.show_error('Could not save results',error)

    def semantic_mask(self):
        if self.image is None:return
        image=self.image.copy()
        def work():
            from .training import ParkingUNet
            from torchvision.transforms import functional as TF
            path=ROOT/'models/checkpoints/parking_unet.pt'
            if not path.exists():raise FileNotFoundError('Train parking segmentation before displaying a learned mask')
            bundle=torch.load(path,map_location='cpu',weights_only=True);model=ParkingUNet();model.load_state_dict(bundle['state_dict']);model.eval()
            with torch.inference_mode():mask=model(TF.to_tensor(image.resize((192,112)))[None]).sigmoid()[0,0].numpy()>=.5
            alpha=Image.fromarray((mask*110).astype('uint8')).resize(image.size,Image.Resampling.NEAREST)
            overlay=image.convert('RGBA');color=Image.new('RGBA',image.size,'#ac7bff');overlay=Image.composite(color,overlay,alpha).convert('RGB')
            return overlay
        def done(overlay):self.display_image=overlay;self.display_kind='experimental_semantic_mask';self.show_image();self.status.set('Experimental learned region mask · final IoU 0.252 · separate from configured slots; saved analysis remains unchanged')
        self.task('Running trained parking-region segmentation…',work,done)

    def open_video(self):
        if not self.layout:messagebox.showinfo('Layout required','Load a parking layout matching this video first.');return
        path=filedialog.askopenfilename(filetypes=[('Video files','*.mp4 *.avi *.mov *.mkv')])
        if not path:return
        folder=ROOT/'outputs/video'/datetime.now().strftime('%Y%m%d_%H%M%S');kind=self.kind.get();confidence=self.confidence.get();layout=json.loads(json.dumps(self.layout));self.cancel_video=False
        def work():
            from .video import process_video
            return process_video(path,self.get_engine(kind),layout,folder,every_n=15,confidence=confidence,
                callback=lambda overlay,result,at:self.events.put(('frame',(result,overlay))),cancel=lambda:self.cancel_video)
        self.task('Processing video; occupancy changes are not entrance/exit counts…',work,lambda result:self.status.set(f"Video complete: {result['processed_frames']} processed frames; saved {folder}"))

    def load_parks(self):
        from .forecast_reports import available_forecast_reports,load_forecast_report
        self.forecast_view_picker['values']=available_forecast_reports()
        self.clear_forecast()
        self.park_picker['values']=[];self.park.set('')
        try:
            report=load_forecast_report(self.forecast_view.get())
            parks=sorted({p['car_park_id'] for p in report['rows']});self.park_picker['values']=parks
            if parks:self.park.set(parks[0])
            self.forecast_info.set(report['name']+' · '+report['method_label']+' · Select a car park, then Show held-out forecast.\n'+report['horizon_note'])
        except (OSError,ValueError,KeyError) as error:self.forecast_info.set('Saved forecast report unavailable: '+str(error))

    def clear_forecast(self,placeholder=True):
        for child in self.forecast_plot.winfo_children():child.destroy()
        self.forecast_chart=None;self.forecast_result=None
        if placeholder and isinstance(self.forecast_plot,tk.Misc):tk.Label(self.forecast_plot,text='No forecast shown yet\n\nChoose a report and car park, then press Show held-out forecast.',bg=BG,fg=MUTED,font=('Segoe UI',12),justify='center').pack(expand=True)

    def forecast_selection_changed(self,event=None):
        self.clear_forecast()
        self.forecast_info.set('Car park changed. Select Show held-out forecast to display its saved results.')

    def show_forecast(self):
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from .forecast_reports import load_forecast_report,build_forecast_view
            self.clear_forecast(placeholder=False)
            report=load_forecast_report(self.forecast_view.get());view=build_forecast_view(report,self.park.get())
            fig=Figure(figsize=(10,4),dpi=100);ax=fig.add_subplot(111)
            ax.plot(view['actual_available'],label='Actual available',color='#247757');ax.plot(view['predicted_available'],label=view['forecast_legend'],color='#4578be');ax.plot(view['persistence_available'],label='Last observation',color='#c18c26',linestyle='--')
            ax.set(xlabel='Chronological held-out forecast windows (gaps omitted)',ylabel='Available spaces',title=view['plot_title']);ax.legend();fig.tight_layout()
            chart=FigureCanvasTkAgg(fig,master=self.forecast_plot);chart.draw();chart.get_tk_widget().pack(fill='both',expand=True);self.forecast_chart=chart
            self.forecast_result=view;self.forecast_info.set(view['info_text'])
        except Exception as error:self.clear_forecast();self.show_error('Forecast unavailable',error)

    def save_forecast(self):
        view=getattr(self,'forecast_result',None);chart=getattr(self,'forecast_chart',None)
        if view is None or chart is None:
            messagebox.showinfo('Forecast needed','Show an archived forecast before saving results.');return
        parent=filedialog.askdirectory(title='Choose forecast export folder')
        if not parent:return
        try:
            from .exports import export_forecast
            folder=export_forecast(parent,view,chart.figure)
            self.status.set(f"Saved {view['report']['method_label']} forecast for {view['car_park_id']}: {folder}")
        except (OSError,ValueError,KeyError) as error:self.show_error('Forecast export failed',error)

    def load_snapshot(self):
        self.live_source.set(LIVE_SOURCES[0]);self.live_source_changed()
        self.task('Loading locally saved snapshot…',lambda:get_live_rows(False),lambda value:self._show_live_rows(*value))

    def _show_live_rows(self,rows,metadata):
        self.live_rows=rows;self.filter_live();self.refresh_dashboard()
        timestamp=rows[0]['feed_timestamp'];age=(datetime.now(timezone.utc)-datetime.fromisoformat(timestamp)).total_seconds()
        state=f"Replay {metadata['replay']}" if 'replay' in metadata else ('STALE snapshot' if age>180 else ('Saved/cached snapshot' if metadata.get('cached') else 'Live snapshot'))
        self.live_info.set(f"{state} · {len({r['car_park_id'] for r in rows})} car parks · {sum(r['available'] for r in rows):,} spaces free · provider {timestamp} · age {age/60:.1f} minutes\nStored at: {metadata['path']}")

    @staticmethod
    def free_tag(row):
        try:share=float(row['available'])/float(row['capacity'])
        except (TypeError,ValueError,ZeroDivisionError,KeyError):return 'warn'
        return 'good' if share>.30 else ('warn' if share>=.10 else 'bad')

    def restripe_live(self):
        for index,item in enumerate(self.live_table.get_children()):
            tags=[t for t in self.live_table.item(item,'tags') if t!='odd']
            if index%2:tags.append('odd')
            self.live_table.item(item,tags=tags)

    def sort_live(self,column):
        previous,descending=self.live_sort;descending=(not descending) if previous==column else False;self.live_sort=(column,descending)
        def key(item):
            value=self.live_table.set(item,column)
            try:return (0,float(value),'')
            except ValueError:return (1,0.0,value.lower())
        items=sorted(self.live_table.get_children(''),key=key,reverse=descending)
        for position,item in enumerate(items):self.live_table.move(item,'',position)
        for col in self.live_columns:
            label=col.replace('_',' ').title()
            if col==column:label+=' ▼' if descending else ' ▲'
            self.live_table.heading(col,text=label)
        self.restripe_live()

    def filter_live(self):
        self.live_table.delete(*self.live_table.get_children());query=self.query.get().strip().upper()
        for row in getattr(self,'live_rows',[]):
            if query and query not in row['car_park_id'].upper():continue
            self.live_table.insert('',tk.END,values=[row[k] for k in ['car_park_id','lot_type','capacity','occupied','available','observed_at']],tags=(self.free_tag(row),))
        self.restripe_live()
        if self.live_table.get_children():self.live_empty.place_forget()
        else:
            self.live_empty.configure(text=(f"No car park ID contains '{query}'\n\nClear the filter box and press Filter car-park ID to show all rows." if getattr(self,'live_rows',[]) else LIVE_EMPTY))
            self.live_empty.place(relx=.5,rely=.58,anchor='center')

    def show_lab(self):
        if self.image is None:messagebox.showinfo('Image needed','Load a real parking image in the first tab.');return
        from .convolution import plot_convolutions
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib import pyplot as plt
        for child in self.lab_plot.winfo_children():child.destroy()
        old=getattr(self,'lab_chart',None)
        if old is not None:plt.close(old.figure)
        fig,demo=plot_convolutions(self.image);chart=FigureCanvasTkAgg(fig,master=self.lab_plot);chart.draw();chart.get_tk_widget().pack(fill='both',expand=True);self.lab_chart=chart
        self.status.set(f"Manual arithmetic verified: 2D max error {demo['max_2d_error']:.2e}; 3D {demo['max_3d_error']:.2e}")

    def show_svd(self):
        if self.busy:messagebox.showinfo('Working','Please wait for the current operation.');return
        if self.image is None:messagebox.showinfo('Image needed','Load a parking image in the first tab.');return
        try:
            rank=int(self.svd_rank.get())
            if not 1<=rank<=160:raise ValueError
        except ValueError:
            messagebox.showerror('Choose patterns','Enter a whole number from 1 to 160.');return
        from .decomposition import plot_decomposition
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib import pyplot as plt
        fig,report=plot_decomposition(self.image,rank)
        for child in self.lab_plot.winfo_children():child.destroy()
        old=getattr(self,'lab_chart',None)
        if old is not None:plt.close(old.figure)
        chart=FigureCanvasTkAgg(fig,master=self.lab_plot);chart.draw();chart.get_tk_widget().pack(fill='both',expand=True)
        self.lab_chart=chart;self.svd_report=report
        self.status.set(f"Rebuilt with {rank} patterns; numerical error {report['mse']:.6f}. Storage estimate {report['factor_to_original_float64_ratio']:.1%} of uncompressed grayscale numbers; not JPEG size or detection accuracy.")

    def show_progress(self):
        from .progress_reports import load_progress,progress_text
        try:
            report=load_progress()
            self.source_text.delete('1.0',tk.END);self.source_text.insert(tk.END,progress_text(report))
            self.status.set('Showing dated saved progress. Live data and models were not refreshed.')
        except (OSError,ValueError,KeyError) as error:self.show_error('Progress unavailable',error)

    def save_progress(self):
        from .progress_reports import load_progress,export_progress
        try:
            report=load_progress()
            parent=filedialog.askdirectory(title='Save progress tables')
            if not parent:return
            folder=export_progress(parent,report)
            self.status.set(f'Saved dated progress tables: {folder}')
        except (OSError,ValueError,KeyError) as error:self.show_error('Could not save progress',error)

    def load_sources(self):
        if not hasattr(self,'source_text'):return
        self.source_text.delete('1.0',tk.END)
        self.source_text.insert(tk.END,'HOW THE PRODUCT WORKS\n\n1. Faster R-CNN + ResNet50 detects vehicles. Mask R-CNN also predicts vehicle masks.\n2. Camera-specific polygons define identifiable parking slots.\n3. A project-trained ResNet18 head classifies slot crops; disagreements remain uncertain.\n4. A separate trained U-Net predicts the union of parking regions, not slot identities.\n5. Recorded Birmingham histories train an LSTM, compared with persistence.\n6. Singapore live readings remain a separate, timestamped data source.\n\nLOCAL STORAGE\nRaw data: data/raw/\nDerived crops/history: data/processed/\nSplit/config records: data/manifests/, data/splits/, configs/\nPretrained weights: models/pretrained/\nProject-trained checkpoints: models/checkpoints/\nReal experiment outputs: experiments/results/\nUser results: outputs/\nEvery acquired asset: data/resource_receipts.jsonl\n\nSOURCE REGISTRY\n')
        path=ROOT/'data/source_manifest.csv'
        if path.exists():
            with path.open(encoding='utf-8',newline='') as stream:
                for row in csv.DictReader(stream):self.source_text.insert(tk.END,f"\n{row['source_id']} | {row['resource']} | {row['status']}\n{row['source_url']}\nLocal: {row['local_location']}\nLicense: {row['license']}\n")

    def show_error(self,title,error,details=''):
        ErrorDialog(self,title,error,details)

    def _scroller(self,parent):
        """Vertically scrolling frame (mouse wheel while hovered); returns the inner frame."""
        canvas=tk.Canvas(parent,bg=BG,highlightthickness=0);bar=ttk.Scrollbar(parent,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        inner=tk.Frame(canvas,bg=BG);window=canvas.create_window(0,0,anchor='nw',window=inner)
        inner.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda event:canvas.itemconfigure(window,width=event.width))
        wheel=lambda event:canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
        canvas.bind('<Enter>',lambda _:canvas.bind_all('<MouseWheel>',wheel));canvas.bind('<Leave>',lambda _:canvas.unbind_all('<MouseWheel>'))
        return inner

    def _tree(self,parent,columns,widths,height=None):
        holder=ttk.Frame(parent);tree=ttk.Treeview(holder,columns=columns,show='headings',**({'height':height} if height else {}))
        for col,width in zip(columns,widths):tree.heading(col,text=col.replace('_',' ').title());tree.column(col,width=width,minwidth=width,stretch=True,anchor='w')
        bar=ttk.Scrollbar(holder,orient='vertical',command=tree.yview);across=ttk.Scrollbar(holder,orient='horizontal',command=tree.xview)
        tree.configure(yscrollcommand=bar.set,xscrollcommand=across.set)
        across.pack(side='bottom',fill='x');bar.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True);tree.tag_configure('odd',background=ZEBRA)
        return holder,tree

    def _history_tab(self):
        tools=WrapBar(self.history);tools.pack(fill='x',padx=12,pady=(10,2))
        self.history_source=tk.StringVar(value='All sources');self.history_period=tk.StringVar(value='All time');self.history_metric=tk.StringVar(value='free')
        for var,values,width in ((self.history_source,['All sources'],26),(self.history_period,list(HISTORY_PERIODS),14),(self.history_metric,['free','occupied','vehicles','total_spaces','uncertain','latency_s'],12)):
            box=ttk.Combobox(tools,textvariable=var,values=values,state='readonly',width=width);tools.add(box);box.bind('<<ComboboxSelected>>',lambda _:self.refresh_history())
            if var is self.history_source:self.history_source_picker=box
        self._button(tools,'Refresh',self.refresh_history);self._button(tools,'Export CSV',self.export_history)
        self.history_info=tk.StringVar(value='No live predictions recorded yet. Start the Live feed; every refresh appears here.')
        wrapping(tk.Label(self.history,textvariable=self.history_info,bg=PANEL,fg=TEXT,justify='left',anchor='w',padx=12,pady=6),margin=30).pack(fill='x',padx=12,pady=6)
        self.history_chart=tk.Canvas(self.history,bg=SURFACE,height=170,highlightthickness=1,highlightbackground=BORDER);self.history_chart.pack(fill='x',padx=12)
        self.history_chart.bind('<Configure>',lambda _:self.draw_history_chart())
        holder,self.history_table=self._tree(self.history,live_history.FIELDS,[170,120,200,60,80,70,60,70,170,60]);holder.pack(fill='both',expand=True,padx=12,pady=8)
        self.history_rows=[]

    def refresh_history(self):
        rows=live_history.load();sources=sorted({r.get('source','') for r in rows})
        self.history_source_picker['values']=['All sources']+sources
        source=self.history_source.get();source=None if source=='All sources' else source
        self.history_rows=live_history.filter_rows(rows,source,HISTORY_PERIODS[self.history_period.get()])
        self.history_table.delete(*self.history_table.get_children())
        for i,row in enumerate(reversed(self.history_rows[-2000:])):  # newest first; table capped, CSV export has all
            self.history_table.insert('',tk.END,values=['' if row.get(k) is None else row.get(k) for k in live_history.FIELDS],tags=('odd',) if i%2 else ())
        self.history_info.set(f"{len(self.history_rows):,} of {len(rows):,} recorded live predictions shown · file {live_history.PATH.relative_to(ROOT)}" if rows else
            'No live predictions recorded yet. Start the Live feed; every refresh appears here.')
        self.draw_history_chart()

    def draw_history_chart(self):
        canvas=self.history_chart;canvas.delete('all');metric=self.history_metric.get()
        width=max(canvas.winfo_width(),200);height=max(canvas.winfo_height(),100);left,right,top,bottom=78,16,22,26
        points=[]
        for row in getattr(self,'history_rows',[]):
            try:points.append((datetime.fromisoformat(row['timestamp']).timestamp(),float(row[metric])))
            except (TypeError,ValueError,KeyError):continue
        if not points:
            canvas.create_text(width/2,height/2,text=f'No "{metric}" values to chart for this filter yet',fill=MUTED,font=(FONT,10));return
        t0,t1=points[0][0],points[-1][0];v0=min(v for _,v in points);v1=max(v for _,v in points)
        span_t=(t1-t0) or 1;span_v=(v1-v0) or 1
        xy=[(left+(t-t0)/span_t*(width-left-right),height-bottom-(v-v0)/span_v*(height-top-bottom)) for t,v in points]
        canvas.create_line(left,top,left,height-bottom,fill=BORDER);canvas.create_line(left,height-bottom,width-right,height-bottom,fill=BORDER)
        for value,y in ((v1,top),(v0,height-bottom)):canvas.create_text(left-6,y,text=f'{value:,.0f}' if abs(value)>=100 else f'{value:.3g}',anchor='e',fill=MUTED,font=SMALL)
        for t,anchor in ((t0,'w'),(t1,'e')):canvas.create_text(left if anchor=='w' else width-right,height-bottom+12,text=datetime.fromtimestamp(t).strftime('%d %b %H:%M'),anchor=anchor,fill=MUTED,font=SMALL)
        canvas.create_text(left,10,text=f'{metric} over time ({len(points)} points)',anchor='w',fill=TEXT,font=(FONT,10,'bold'))
        if len(xy)>1:canvas.create_line(*[c for p in xy for c in p],fill=SKY,width=2)
        for x,y in xy[-300:]:canvas.create_oval(x-2,y-2,x+2,y+2,fill=ACCENT,outline='')

    def export_history(self):
        if not self.history_rows:messagebox.showinfo('Nothing to export','No recorded live predictions match the current filter.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='live_predictions.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:live_history.export_csv(self.history_rows,path);self.status.set(f'Exported {len(self.history_rows)} rows to {path}')
            except OSError as error:self.show_error('Could not export history',error)

    def _status_tab(self):
        tools=WrapBar(self.status_tab);tools.pack(fill='x',padx=12,pady=(10,4))
        self._button(tools,'Refresh status',self.refresh_status);self._button(tools,'Training data gallery',self.open_gallery)
        page=self._scroller(self.status_tab)  # scrolls instead of clipping on short windows
        row=tk.Frame(page,bg=BG);row.pack(fill='x',padx=12,pady=(2,6))
        for i,(key,caption,color) in enumerate([('runs','Recorded runs (registry rows)',SKY),('folders','Result folders',MINT),('last_run','Last recorded run (UTC)',SUN),('families','Run families',GRAPE)]):
            self._kpi(row,i,key,caption,color,KPI if i!=2 else (FONT,14,'bold'))
        self.status_families=tk.StringVar()
        wrapping(tk.Label(page,textvariable=self.status_families,bg=PANEL,fg=TEXT,font=SMALL,justify='left',anchor='w',padx=12,pady=6),margin=30).pack(fill='x',padx=12)
        tk.Label(page,text='Measured results (each with its honest scope; read from the saved files)',font=H2,fg=TEXT,bg=BG,anchor='w').pack(fill='x',padx=12,pady=(8,2))
        holder,self.metrics_table=self._tree(page,['measurement','value','scope','source'],[330,140,430,230],height=9);holder.pack(fill='x',padx=12)
        tk.Label(page,text='Admitted datasets (data/source_manifest.csv)',font=H2,fg=TEXT,bg=BG,anchor='w').pack(fill='x',padx=12,pady=(8,2))
        holder,self.datasets_table=self._tree(page,['source_id','dataset','licence','recorded_use'],[110,260,240,480],height=6);holder.pack(fill='x',padx=12,pady=(0,8))
        self.refresh_status()

    def refresh_status(self):
        from .project_status import registry_summary,training_datasets,measured_metrics
        try:summary=registry_summary()
        except (OSError,ValueError,KeyError) as error:summary=dict(total='—',result_folders='—',last_run=None,families={});self.status_families.set(f'Registry unreadable: {error}')
        else:
            top=summary['families'].most_common();rest=len(top)-14
            self.status_families.set('Runs by family: '+'   ·   '.join(f'{k} {v}' for k,v in top[:14])+(f'   ·   +{rest} smaller families' if rest>0 else ''))
        self.kpi['runs'].set(str(summary['total']));self.kpi['folders'].set(str(summary['result_folders']))
        self.kpi['last_run'].set((summary['last_run'] or '—').replace('T',' ')[:16]);self.kpi['families'].set(str(len(summary['families'])))
        for tree,rows in ((self.metrics_table,[(m['name'],m['value'],m['scope'],m['source']) for m in measured_metrics()]),
                (self.datasets_table,[(d['source_id'],d['name'],d['license'],d['used_by']) for d in self._safe(training_datasets,[])])):
            tree.delete(*tree.get_children())
            for i,values in enumerate(rows):tree.insert('',tk.END,values=values,tags=('odd',) if i%2 else ())

    @staticmethod
    def _safe(function,fallback):
        try:return function()
        except (OSError,ValueError,KeyError):return fallback

    def open_gallery(self):
        folder=ROOT/'data'/'training_gallery'
        if not folder.is_dir():
            messagebox.showinfo('Training data gallery',f'The gallery folder does not exist yet:\n{folder}\n\nIt is created by the gallery export step; nothing to show until then.');return
        try:os.startfile(folder)
        except OSError as error:self.show_error('Could not open gallery',error)

    def _about_tab(self):
        top=tk.Frame(self.about,bg=BG);top.pack(fill='x',padx=12,pady=(10,0))
        tk.Label(top,text='Flowcharts',font=H2,fg=TEXT,bg=BG).pack(side='left',padx=(0,10))
        self.flow_name=tk.StringVar(value=next(iter(FLOWS)))
        for name in FLOWS:
            ttk.Radiobutton(top,text=name,value=name,variable=self.flow_name,command=lambda:(setattr(self,'flow_index',-1),self.draw_flowchart()),style='Toolbutton').pack(side='left',padx=3)
        self.style.configure('Toolbutton',padding=(10,5),background=BTN,foreground=TEXT);self.style.map('Toolbutton',background=[('selected',ACCENT),('active',BTN_HOVER)],foreground=[('selected',ACCENT_FG)])
        self.flow_canvas_about=tk.Canvas(self.about,bg=SURFACE,height=170,highlightthickness=2,highlightbackground=BORDER,highlightcolor=ACCENT,takefocus=1);self.flow_canvas_about.pack(fill='x',padx=12,pady=6)
        self.flow_canvas_about.bind('<Configure>',lambda _:self.draw_flowchart());self.flow_index=-1
        for key,step in (('<Right>',1),('<Down>',1),('<Left>',-1),('<Up>',-1),('<Return>',0),('<space>',0)):self.flow_canvas_about.bind(key,lambda _,step=step:self._flow_key(step))
        self.flow_explain=tk.StringVar(value='Click any box in the flowchart (or Tab to it and use the arrow keys) to see what that step does.')
        wrapping(tk.Label(self.about,textvariable=self.flow_explain,bg='#e8f1ff',fg=TEXT,justify='left',anchor='w',padx=12,pady=6),margin=30).pack(fill='x',padx=12)
        inner=self._scroller(tk.Frame(self.about,bg=BG));inner.master.master.pack(fill='both',expand=True,padx=12,pady=8)
        for i,(title,body) in enumerate(ABOUT_SECTIONS):
            card=tk.Frame(inner,bg=CARD,highlightbackground=BORDER,highlightthickness=1);card.pack(fill='x',pady=(0,6),padx=(0,4))
            tk.Frame(card,bg=(SKY,MINT,SUN,CORAL,GRAPE)[i%5],width=5).pack(side='left',fill='y')
            text=wrapping(tk.Label(card,text=body,bg=CARD,fg=TEXT,justify='left',anchor='w',font=(FONT,10),padx=14,pady=8),margin=40)
            button=ttk.Button(card,text='▸  '+title,style='Expander.TButton',cursor='hand2');button.pack(fill='x')
            def toggle(button=button,text=text,title=title):
                shown=text.winfo_ismapped();(text.pack_forget() if shown else text.pack(fill='x'))
                button.configure(text=('▸  ' if shown else '▾  ')+title)
            button.configure(command=toggle)

    def draw_flowchart(self):
        canvas=self.flow_canvas_about;canvas.delete('all');steps=FLOWS[self.flow_name.get()]
        width=max(canvas.winfo_width(),300);bw,bh,gx,gy=150,58,34,30;cols=max(1,min(len(steps),(width-20+gx)//(bw+gx)))
        rows=-(-len(steps)//cols);need=rows*(bh+gy)+10
        if int(canvas.cget('height'))!=need:canvas.configure(height=need)
        x_start=max(10,(width-(cols*bw+(cols-1)*gx))/2);centres=[]
        fills=('#e3efff','#dcf7f3','#fff1cc','#ffe3e7','#ece2fd')
        for i,(label,explanation) in enumerate(steps):
            r,c=divmod(i,cols);x=x_start+c*(bw+gx);y=10+r*(bh+gy);centres.append((x,y))
            tag=f'step{i}'
            canvas.create_rectangle(x,y,x+bw,y+bh,fill=fills[i%5],outline=(SKY,MINT,SUN,CORAL,GRAPE)[i%5],width=2,tags=(tag,'box'))
            canvas.create_text(x+bw/2,y+bh/2,text=f'{i+1}. {label}',width=bw-12,fill=TEXT,font=(FONT,10,'bold'),justify='center',tags=(tag,))
            canvas.tag_bind(tag,'<Button-1>',lambda _,i=i,label=label,explanation=explanation:self._flow_pick(i,label,explanation))
            canvas.tag_bind(tag,'<Enter>',lambda _:canvas.configure(cursor='hand2'));canvas.tag_bind(tag,'<Leave>',lambda _:canvas.configure(cursor=''))
        for (x0,y0),(x1,y1) in zip(centres,centres[1:]):
            if y0==y1:canvas.create_line(x0+bw,y0+bh/2,x1,y1+bh/2,arrow='last',fill=MUTED,width=2)
            else:canvas.create_line(x0+bw/2,y0+bh,x0+bw/2,y0+bh+gy/2,x1+bw/2,y0+bh+gy/2,x1+bw/2,y1,arrow='last',fill=MUTED,width=2)

        if 0<=self.flow_index<len(steps):self._flow_pick(self.flow_index,*steps[self.flow_index])  # keep the selection across redraws

    def _flow_key(self,step):
        steps=FLOWS[self.flow_name.get()];index=max(0,min(len(steps)-1,self.flow_index+step))
        self._flow_pick(index,*steps[index])

    def _flow_pick(self,index,label,explanation):
        self.flow_index=index;self.flow_canvas_about.itemconfigure('box',width=2)
        for item in self.flow_canvas_about.find_withtag(f'step{index}'):
            if self.flow_canvas_about.type(item)=='rectangle':self.flow_canvas_about.itemconfigure(item,width=4)
        self.flow_explain.set(f'{index+1}. {label}: {explanation}')

def main():ParkingApp().mainloop()
