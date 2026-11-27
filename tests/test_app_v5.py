"""Live history, project status, grid-layout slots, tiled-detection merge and error explanations (no weights, no network)."""
import sys,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
import torch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from smart_parking import live_history
from smart_parking.project_status import run_family,registry_summary,measured_metrics
from smart_parking.layout import validate_layout
from smart_parking.vision import analyze_tiled,merge_tile_detections,tile_starts
from smart_parking.app import grid_slots,parse_grid_spec,explain_error,replay_snapshots

TMP=Path(__file__).resolve().parents[1]/'.cache/test_tmp'


class LiveHistoryTests(unittest.TestCase):
    def test_record_load_filter_and_export_round_trip(self):
        TMP.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TMP) as folder:
            path=Path(folder)/'predictions.jsonl'
            live_history.record('Singapore live','2 parks',None,100,40,60,None,'official counts',0.5,path=path)
            live_history.record('Camera snapshot URL or image file','x.jpg',7,None,None,None,None,'fasterrcnn',9.1,path=path)
            with path.open('a',encoding='utf-8') as stream:stream.write('not json\n')
            rows=live_history.load(path)
            self.assertEqual(len(rows),2);self.assertEqual(rows[0]['free'],60);self.assertEqual(rows[1]['vehicles'],7)
            self.assertEqual(len(live_history.filter_rows(rows,source='Singapore live')),1)
            later=datetime.now(timezone.utc)+timedelta(hours=3)
            self.assertEqual(live_history.filter_rows(rows,hours=1,now=later),[])
            out=live_history.export_csv(rows,Path(folder)/'out.csv')
            lines=out.read_text(encoding='utf-8').splitlines()
            self.assertEqual(lines[0].split(','),live_history.FIELDS);self.assertEqual(len(lines),3)

    def test_missing_file_is_empty(self):
        self.assertEqual(live_history.load(TMP/'does-not-exist.jsonl'),[])


class ProjectStatusTests(unittest.TestCase):
    def test_run_family_strips_timestamps_and_keeps_short_prefixes(self):
        self.assertEqual(run_family('OCCUPANCY-HEAD-20261024T093740679027Z'),'OCCUPANCY')
        self.assertEqual(run_family('MLP-20261024T093510029017Z'),'MLP')
        self.assertEqual(run_family('CC-ROUND1-20261117T064118Z'),'CC-ROUND')
        self.assertEqual(run_family('RUN-DATA-001'),'RUN')

    def test_summary_and_metrics_are_read_from_project_files(self):
        summary=registry_summary()
        self.assertGreater(summary['total'],0);self.assertEqual(sum(summary['families'].values()),summary['total'])
        names={m['name']:m for m in measured_metrics()}
        self.assertEqual(names['Faster R-CNN eligible recall at 640 px']['value'],'88/153')
        self.assertTrue(all(m['scope'] or 'not available' in m['value'] for m in names.values()))


class GridLayoutTests(unittest.TestCase):
    def test_grid_slots_form_a_valid_layout_with_unique_ids(self):
        slots=grid_slots([100,40,10,20],2,3,taken={'G2'})
        self.assertEqual(len(slots),6);self.assertNotIn('G2',[s['id'] for s in slots])
        self.assertEqual(slots[0]['polygon'],[[10,20],[40,20],[40,30],[10,30]])
        validate_layout(dict(schema_version=1,camera_id='grid_test',image_size=[120,60],slots=slots),(120,60))

    def test_grid_spec_parsing(self):
        self.assertEqual(parse_grid_spec('2 X 10'),(2,10));self.assertEqual(parse_grid_spec('1×12'),(1,12))
        for bad in ('ten','0x5','2x3x4'):
            with self.assertRaises(ValueError):parse_grid_spec(bad)


class TiledTests(unittest.TestCase):
    def test_tile_starts_cover_the_far_edge(self):
        self.assertEqual(tile_starts(100,160,120),[0])
        self.assertEqual(tile_starts(400,160,120),[0,120,240])

    def test_merge_removes_overlapping_duplicates_across_tiles(self):
        keep=merge_tile_detections([[0,0,10,10],[1,1,11,11],[50,50,60,60]],[.9,.8,.7],[3,3,3])
        self.assertEqual(sorted(keep),[0,2]);self.assertEqual(merge_tile_detections([],[],[]),[])

    def test_analyze_tiled_maps_boxes_to_image_and_merges(self):
        # Every tile reports a car at local (5,5)-(25,25); overlapping copies only merge where they coincide globally.
        calls=[]
        def model(images):
            calls.append(images[0].shape)
            return [dict(boxes=torch.tensor([[5.,5.,25.,25.],[0.,0.,4.,4.]]),labels=torch.tensor([3,1]),scores=torch.tensor([.9,.95]))]
        engine=SimpleNamespace(model=model,model_name='stub')
        seen=[];result,overlay=analyze_tiled(engine,Image.new('RGB',(280,160)),tile=160,overlap=.25,progress=lambda d,t:seen.append((d,t)))
        self.assertEqual(len(calls),2);self.assertEqual(seen[-1],(2,2))
        self.assertEqual(sorted(d['box'][0] for d in result['detections']),[5.0,125.0])  # person label ignored
        self.assertIsNone(result['counts']);self.assertEqual(overlay.size,(280,160))


class ErrorAndReplayTests(unittest.TestCase):
    def test_errors_explain_why_and_how(self):
        for error,needle in ((ConnectionError('down'),'connection'),(RuntimeError('OpenCV (cv2) is not installed'),'setup_video'),
                (FileNotFoundError('Missing detection weights'),'acquire_vision_assets'),(ValueError('Layout/image dimensions differ'),'Grid layout'),(KeyError('x'),'input'),
                (ValueError('Unable to open this video/camera'),'privacy')):
            what,why,how=explain_error(error)
            self.assertIn(type(error).__name__,what);self.assertTrue(why);self.assertIn(needle.lower(),(why+how).lower())

    def test_replay_skips_the_consumed_final_holdout_window(self):
        TMP.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TMP) as folder:
            for name in ('20261024T090000000000Z','20261027T000000000000Z','20261101T000000000000Z','junk'):(Path(folder)/f'{name}.json').write_text('{}')
            self.assertEqual([p.stem for p in replay_snapshots(folder)],['20261024T090000000000Z','20261101T000000000000Z'])


if __name__=='__main__':unittest.main()
