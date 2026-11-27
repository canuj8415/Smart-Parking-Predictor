import unittest,tempfile,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from smart_parking import champion_challenger as cc

SG=timezone(timedelta(hours=8))


def snapshots(start,n,parks=3,step=15,trend=1):
    rows=[]
    for k in range(n):
        feed=start+timedelta(minutes=step*k)
        for p in range(parks):
            avail=max(0,min(100,50+trend*k+p))
            rows.append(dict(source_id='SRC-LIVE-001',car_park_id=f'P{p}',lot_type='C',capacity='100',available=str(avail),
                occupied=str(100-avail),observed_at=(feed-timedelta(seconds=40)).replace(tzinfo=None).isoformat(),feed_timestamp=feed.isoformat()))
    return rows


class ChampionChallengerTests(unittest.TestCase):
    def test_pairs_are_causal(self):
        pairs=cc.build_pairs(snapshots(datetime(2026,11,1,8,tzinfo=SG),10))
        self.assertTrue(pairs)
        for p in pairs:
            issue=datetime.fromisoformat(p['issued_at'])
            self.assertLess(datetime.fromisoformat(p['previous_available_at']),issue)
            self.assertLessEqual(datetime.fromisoformat(p['origin_available_at']),issue)
            gap=(datetime.fromisoformat(p['target_observed_at'])-issue).total_seconds()/60
            self.assertTrue(20<=gap<=45)

    def test_consumed_interval_excluded(self):
        rows=snapshots(datetime(2026,10,26,9,tzinfo=timezone.utc).astimezone(SG),20)
        self.assertEqual(cc.build_pairs(rows),[])

    def test_trend_challenger_beats_persistence_but_small_sample_keeps_champion(self):
        start=datetime(2026,11,1,6,tzinfo=SG);rows=snapshots(start,60,parks=5)
        r=cc.run_round(rows,rows,train_end=start+timedelta(hours=7),eval_start=start+timedelta(hours=8),seed=1)
        self.assertLess(r['challenger_mae'],r['champion_mae'])
        self.assertEqual(r['decision'],'KEEP_CHAMPION')
        self.assertIn('pairs',r['reasons']);self.assertIn('span_hours',r['reasons'])

    def test_eval_must_follow_training(self):
        start=datetime(2026,11,1,6,tzinfo=SG)
        with self.assertRaises(ValueError):cc.run_round([],[],train_end=start,eval_start=start-timedelta(minutes=1))

    def test_identical_forecasts_never_nominate(self):
        pairs=cc.build_pairs(snapshots(datetime(2026,11,1,8,tzinfo=SG),10))
        same=[float(p['origin_available']) for p in pairs]
        r=cc.compare(pairs,same,same,rule=dict(cc.RULE,min_hours=0,min_pairs=0,min_car_parks=0,bootstrap_samples=50))
        self.assertEqual(r['decision'],'KEEP_CHAMPION');self.assertIn('relative_gain',r['reasons'])

    def test_zero_pairs_or_missing_collection_status_refused(self):
        with tempfile.TemporaryDirectory() as d:
            status=Path(d)/'status.json'
            with self.assertRaises(SystemExit):cc.require_recordable(dict(pairs=0),status)
            with self.assertRaises(SystemExit):cc.require_recordable(dict(pairs=5),status)
            status.write_text(json.dumps(dict(completed=[])),encoding='utf-8')
            with self.assertRaises(SystemExit):cc.require_recordable(dict(pairs=5),status)
            status.write_text(json.dumps(dict(completed=[{'tick':1}])),encoding='utf-8')
            cc.require_recordable(dict(pairs=5),status)
            with self.assertRaises(SystemExit):cc.require_recordable(dict(pairs=0),status)

    def test_archive_is_append_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'rounds.jsonl';cc.archive_round(p,{'round':1});cc.archive_round(p,{'round':2})
            self.assertEqual([json.loads(x)['round'] for x in p.read_text().splitlines()],[1,2])


if __name__=='__main__':unittest.main()
