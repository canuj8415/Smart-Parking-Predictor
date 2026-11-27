"""Checks for the Project side panel's coverage-matrix parser and forecast-model reader (no GUI)."""
import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from smart_parking.app import parse_brief_matrix,load_brief_status,brief_overall,forecast_model_status,BRIEF_DEFAULT,EM_DASH

def table(statuses):
    head='| # | Requirement | Status | Evidence |\n|---|---|---|---|\n'
    return 'intro\n'+head+''.join(f'| {n} | req {n} | {s} | x |\n' for n,s in statuses.items())+'\n| Deliverable | Status |\n|---|---|\n| Demo | Missing |\n'

class ProjectPanelTests(unittest.TestCase):
    def test_parses_ten_rows(self):
        wanted={n:('Met' if n<4 else 'Missing' if n==10 else 'Partial') for n in range(1,11)}
        self.assertEqual(parse_brief_matrix(table(wanted)),wanted)
        self.assertAlmostEqual(brief_overall(wanted),(3+0.5*6)/10*100)

    def test_malformed_returns_none_and_falls_back(self):
        self.assertIsNone(parse_brief_matrix('no table here'))
        self.assertIsNone(parse_brief_matrix(table({1:'Met',2:'Maybe'})))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'m.md'
            self.assertEqual(load_brief_status(path),(BRIEF_DEFAULT,False))
            path.write_text(table({n:'Met' for n in range(1,11)}),encoding='utf-8')
            self.assertEqual(load_brief_status(path),({n:'Met' for n in range(1,11)},True))

    def test_real_matrix_is_readable(self):
        statuses,from_file=load_brief_status()
        self.assertEqual(sorted(statuses),list(range(1,11)))

    def test_forecast_model_dash_when_absent_and_collecting_when_present(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.assertEqual(forecast_model_status(root),(EM_DASH,EM_DASH))
            run=root/'experiments'/'results'/'CC-ROUND2-X';run.mkdir(parents=True)
            (run/'protocol.json').write_text(json.dumps({'run_id':'CC-ROUND2-X','champion':'next_snapshot_persistence_v1'}),encoding='utf-8')
            self.assertEqual(forecast_model_status(root),('persistence','Round 2 collecting'))

if __name__=='__main__':unittest.main()
