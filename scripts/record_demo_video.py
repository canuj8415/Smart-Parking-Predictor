"""Record a silent, captioned walkthrough video of the real app (no network; Singapore part uses saved replay).

  python scripts/record_demo_video.py   # -> FINAL/3_Demo_Video.mp4 + FINAL/3_Demo_Screenshots/

Drives ParkingApp through its own button functions, grabs the window ~6 times a second and saves one PNG per step.
This is an automatic screen recording, not a narrated student demo; the student still records the narrated video.
"""
import ctypes,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)  # keep display and system awake while recording (a sleeping screen grabs black frames)
except (AttributeError,OSError):pass
import cv2,numpy as np
from PIL import ImageDraw,ImageFont,ImageGrab
from smart_parking import app as appmod

DEMO=ROOT/'FINAL';SHOTS=DEMO/'3_Demo_Screenshots';SHOTS.mkdir(parents=True,exist_ok=True)
OUT=DEMO/'3_Demo_Video.mp4';DRONE=Path.home()/'Downloads/images.jpg'
FPS,SIZE=6,(1366,768)
for name in ('showinfo','showerror','showwarning'):setattr(appmod.messagebox,name,lambda *a,**k:None)
appmod.simpledialog.askstring=lambda *a,**k:'2x22'  # one real block of bays in images.jpg (checked visually: one car per cell)
app=appmod.ParkingApp();app.geometry('1366x768+0+0');app.attributes('-topmost',True);app.update()
writer=cv2.VideoWriter(str(OUT),cv2.VideoWriter_fourcc(*'mp4v'),FPS,SIZE)
try:font=ImageFont.truetype('segoeui.ttf',26)
except OSError:font=ImageFont.load_default()
caption=[''];step=[0]

def grab():
    app.update();x,y=app.winfo_rootx(),app.winfo_rooty()
    img=ImageGrab.grab((x,y,x+app.winfo_width(),y+app.winfo_height()),all_screens=True).convert('RGB').resize(SIZE)
    if caption[0]:
        d=ImageDraw.Draw(img);d.rectangle((0,SIZE[1]-54,SIZE[0],SIZE[1]),fill=(26,115,232));d.text((20,SIZE[1]-46),caption[0],fill='white',font=font)
    return img

def hold(seconds,text=None,shot=None):
    if text is not None:caption[0]=text
    for i in range(int(seconds*FPS)):
        img=grab();writer.write(cv2.cvtColor(np.asarray(img),cv2.COLOR_RGB2BGR))
        if shot and i==int(seconds*FPS)-1:step[0]+=1;img.save(SHOTS/f'{step[0]:02d}_{shot}.png')
        time.sleep(1/FPS)

def busy_wait(text,limit=300):
    caption[0]=text;t=time.time()
    while (app.busy or not app.events.empty()) and time.time()-t<limit:
        writer.write(cv2.cvtColor(np.asarray(grab()),cv2.COLOR_RGB2BGR));time.sleep(1/FPS)

try:
    app.tabs.select(app.dashboard);hold(6,'PARK / SENSE - Smart Parking Occupancy and Vehicle Flow Predictor | Anuj Chouhan, SAP 590015092',shot='dashboard')
    app.tabs.select(app.camera);app.load_demo();hold(5,'1. Load real sample: a random PKLot training frame with the bays the dataset marked',shot='sample')
    app.analyze();busy_wait('2. Faster R-CNN (ResNet50) finds vehicles; frozen ResNet18 + trained head classifies every bay')
    hold(7,'Result: free / occupied / uncertain per bay (classifier 0.9528 on an unseen camera)',shot='sample_result')
    app.load_demo();app.analyze();busy_wait('3. Another random frame: press Load real sample again')
    hold(8,'If cars sit outside every marked bay, the status line says so - counts are never silently partial',shot='outside_bays')
    if DRONE.exists():
        app.set_image(DRONE);hold(4,'4. Any parking photo: a top-down drone image the detector was never trained on',shot='drone')
        app.toggle_grid();app.update()
        ev=lambda x,y:type('E',(),dict(x=x*app.scale+app.origin[0],y=y*app.scale+app.origin[1]))()
        app.grid_press(ev(3,45));app.grid_drag(ev(180,70));app.grid_release(ev(355,93));app.toggle_grid()
        hold(5,'Grid layout: drag over one block of bays, enter rows x columns (here 2 x 22, one bay per cell)',shot='drone_grid')
        app.analyze();busy_wait('The bay classifier judges each gridded bay')
        hold(7,'Operator-confirmed bays + measured classifier = counts you can defend',shot='drone_result')
    app.tabs.select(app.live);app.live_source.set(appmod.LIVE_SOURCES[1]);app.live_source_changed();app.live_interval.set('2')
    hold(4,'5. Live feed: one click, five sources - Singapore, saved replay, snapshot URL, video/stream, webcam',shot='live')
    app.start_live();hold(10,'Saved Singapore replay steps through official car-park snapshots (no network needed)',shot='live_replay');app.stop_live()
    app.tabs.select(app.history);app.refresh_history();hold(6,'6. History: every live prediction kept with a chart and CSV export',shot='history')
    app.tabs.select(app.flow_tab);hold(4,'7. Entrance / exit: draw a counting line on a video to count vehicles crossing',shot='entrance')
    app.tabs.select(app.forecast);app.load_parks();app.show_forecast();hold(7,'8. Forecast: persistence is champion (Round 2 MAE 4.49 vs ridge 4.81; LSTM/Transformer worse)',shot='forecast')
    app.tabs.select(app.lab);app.show_lab();hold(7,'9. Convolution lab: manual 2D/3D convolution matches PyTorch (error ~1e-7)',shot='lab')
    app.tabs.select(app.status_tab);app.refresh_status();hold(8,'10. Status: recorded runs and every measured result with its honest scope',shot='status')
    app.tabs.select(app.sources);app.load_sources();hold(5,'11. Sources & guide: datasets, licences, brief progress',shot='sources')
    app.tabs.select(app.about);hold(7,'12. About: clickable flowcharts, every tab explained, AI-assistance disclosure',shot='about')
    app.tabs.select(app.dashboard);hold(6,'Limits: one test camera, reused DEV for detection mAP, CPU ~0.09 FPS - see docs/MODEL_CARD.md',shot='limits')
finally:
    writer.release();app.destroy()
from PIL import Image
black=[p.name for p in sorted(SHOTS.glob('*.png')) if Image.open(p).convert('L').crop((0,0,SIZE[0],SIZE[1]-60)).getextrema()[1]<10]
print(OUT,OUT.stat().st_size,'screenshots',len(list(SHOTS.glob('*.png'))))
if black:print('WARNING: black frames (screen locked or asleep during recording) - keep the PC unlocked and re-run:',black)
