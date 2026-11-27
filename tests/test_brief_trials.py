"""Synthetic-only tests for the brief-gap trial code (T1-T8): metrics, update rules, RBM, guards and smoke paths.

No project data, no checkpoints or pretrained weights are loaded; inputs are a few KB of random/toy arrays.
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from smart_parking import sealed_trial as st
from smart_parking.brief_numpy import (optimizer_step,init_mlp,mlp_grads,mlp_loss,rbm_cd1_step,rbm_free_energy,bars_and_stripes,
                                       confusion_matrix,per_class_prf,train_numpy_mlp)
from smart_parking.brief_torch import average_precision,coco_map,perturb


class OptimizerRuleTests(unittest.TestCase):
    def step(self,kind,velocity=1.):
        p={'w':np.array([1.])};v={'w':np.array([velocity])};optimizer_step(p,{'w':np.array([2.])},v,.1,kind,momentum=.5);return p['w'][0],v['w'][0]

    def test_update_rules(self):
        for kind in ('gd','sgd'):self.assertAlmostEqual(self.step(kind)[0],1-.1*2)
        p,v=self.step('momentum');self.assertAlmostEqual(v,.5*1-.2);self.assertAlmostEqual(p,1+.3)
        p,v=self.step('nesterov');self.assertAlmostEqual(v,.3);self.assertAlmostEqual(p,1+.5*.3-.2)
        with self.assertRaises(ValueError):self.step('adam')

    def test_gd_is_one_update_per_epoch(self):
        rng=np.random.default_rng(0);x=rng.normal(size=(40,3));y=(x[:,0]>0).astype(int)
        _,h=train_numpy_mlp(x,y,x,y,optimizer='gd',epochs=2,learning_rate=.1);self.assertEqual(len(h),2)
        self.assertTrue(all(np.isfinite(e['validation_loss']) for e in h))

    def test_backprop_matches_numerical_gradient(self):
        rng=np.random.default_rng(1);x=rng.normal(size=(6,3));y=np.array([0,1,1,0,1,0])
        for act in ('sigmoid','tanh','relu'):
            P=init_mlp(3,4,0);g=mlp_grads(P,x,y,act);old=P['w1'][1,2];eps=1e-6
            P['w1'][1,2]=old+eps;plus=mlp_loss(P,x,y,act);P['w1'][1,2]=old-eps;minus=mlp_loss(P,x,y,act);P['w1'][1,2]=old
            self.assertAlmostEqual(g['w1'][1,2],(plus-minus)/(2*eps),places=6,msg=act)


class RBMTests(unittest.TestCase):
    def test_free_energy_matches_brute_force(self):
        rng=np.random.default_rng(0);W=rng.normal(size=(3,2));b=rng.normal(size=3);c=rng.normal(size=2);v=np.array([[1.,0,1]])
        hs=np.array([[0,0],[0,1],[1,0],[1,1]],float)
        energy=-(v@b)-hs@c-(v@W@hs.T).ravel()
        self.assertAlmostEqual(rbm_free_energy(v,W,b,c)[0],-np.log(np.exp(-energy).sum()))

    def test_cd1_step_shapes_and_finite(self):
        rng=np.random.default_rng(0);v=bars_and_stripes(4)[:8];W=rng.normal(0,.01,(16,5))
        W2,b2,c2,err=rbm_cd1_step(v,W,np.zeros(16),np.zeros(5),.1,rng)
        self.assertEqual((W2.shape,b2.shape,c2.shape),((16,5),(16,),(5,)));self.assertTrue(0<=err<=1)
        self.assertEqual(len(bars_and_stripes(4)),30)


class ClassificationMetricTests(unittest.TestCase):
    def test_confusion_and_prf(self):
        cm=confusion_matrix([0,0,1,1,1],[0,1,1,1,0]);self.assertEqual(cm.tolist(),[[1,1],[1,2]])
        prf=per_class_prf(cm,['empty','occupied'])
        self.assertAlmostEqual(prf['occupied']['precision'],2/3);self.assertAlmostEqual(prf['empty']['recall'],.5)
        self.assertAlmostEqual(prf['occupied']['f1'],2/3);self.assertAlmostEqual(prf['accuracy'],.6)


class DetectionMetricTests(unittest.TestCase):
    box=[0,0,10,10]

    def test_perfect_and_ranked_false_positive(self):
        self.assertEqual(average_precision([('a',.9,self.box)],{'a':[self.box]},.5),1.)
        self.assertAlmostEqual(average_precision([('a',.9,[50,50,60,60]),('a',.8,self.box)],{'a':[self.box]},.5),.5)

    def test_missed_truth_and_duplicate(self):
        truths={'a':[self.box,[20,20,30,30]]}
        self.assertAlmostEqual(average_precision([('a',.9,self.box),('a',.8,self.box)],truths,.5),51/101)
        self.assertIsNone(average_precision([],{'a':[]},.5));self.assertEqual(average_precision([],truths,.5),0.)

    def test_ignore_region_is_not_false_positive(self):
        d=[('a',.9,[50,50,60,60]),('a',.8,self.box)]
        self.assertEqual(average_precision(d,{'a':[self.box]},.5,ignore={'a':[[50,50,60,60]]}),1.)

    def test_coco_map_thresholds(self):
        truth={'a':[dict(label='car',box=self.box)]}
        r=coco_map({'a':[dict(label='car',score=.9,box=self.box)]},truth,['car','truck'])
        self.assertEqual((r['map_50'],r['map_50_95']),(1.,1.));self.assertNotIn('truck',r['per_class'])
        shifted=coco_map({'a':[dict(label='car',score=.9,box=[1,0,11,10])]},truth,['car'])  # IoU = 9/11 ~ 0.818
        self.assertEqual(shifted['map_50'],1.);self.assertAlmostEqual(shifted['map_50_95'],.7)


class PerturbationTests(unittest.TestCase):
    def test_perturbations_keep_range_and_occlude_quarter(self):
        import torch
        x=torch.rand(3,8,8,generator=torch.Generator().manual_seed(0));rng=np.random.default_rng(0)
        for kind in ('brightness_minus40','brightness_plus40','gaussian_blur_k5_s1.5','occlusion_25pct'):
            y=perturb(x,kind,rng);self.assertEqual(y.shape,x.shape);self.assertTrue(0<=y.min().item() and y.max().item()<=1)
        y=perturb(x,'occlusion_25pct',rng);self.assertEqual(int((y==.5).all(0).sum()),16)


class GuardTests(unittest.TestCase):
    def status(self,folder,planned):
        p=Path(folder)/'status.json';p.write_text(json.dumps(dict(planned=planned,completed=[dict(planned=planned[0])],failed=[])),encoding='utf-8');return p

    def test_collector_window(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.status(d,['2026-11-20T10:00:00','2026-11-21T01:28:00'])
            self.assertTrue(st.collector_running(p,now=datetime(2026,11,21,1,50))[0])
            self.assertFalse(st.collector_running(p,now=datetime(2026,11,21,2,0))[0])
            self.assertTrue(st.collector_running(Path(d)/'missing.json')[0])

    def test_decision_rule(self):
        rule=dict(checks=[dict(metric='a',op='>=',value=1),dict(metric='b',op='<',value=0)],pass_outcome='P',fail_outcome='F')
        self.assertEqual(st.decide(rule,dict(a=1,b=-1))['outcome'],'P')
        self.assertEqual(st.decide(rule,dict(a=1,b=float('nan')))['outcome'],'F');self.assertEqual(st.decide(rule,dict(a=1))['outcome'],'F')

    def test_run_refuses_unsealed_id(self):
        module=load('trial_rbm')
        with self.assertRaises(SystemExit):st.run(module.TRIAL,module.execute,'T7-RBM-NOT-SEALED')


def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py');module=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(ROOT/'scripts'));spec.loader.exec_module(module);return module


class SmokeTests(unittest.TestCase):
    def test_every_trial_smoke_runs_on_synthetic_data(self):
        for name in ('trial_rbm','trial_activations','trial_optimisers','trial_gan','trial_transformer_forecast',
                     'trial_occupancy_eval','trial_robustness','trial_detection_map'):
            with self.subTest(name),tempfile.TemporaryDirectory() as d:
                module=load(name);result,decision=st.smoke(module.TRIAL,module.execute,Path(d)/'out')
                self.assertIn(decision['outcome'],(module.TRIAL['decision_rule']['pass_outcome'],module.TRIAL['decision_rule']['fail_outcome']))
                self.assertTrue(list((Path(d)/'out').glob('*.png')),name)
                for c in module.TRIAL['decision_rule']['checks']:self.assertIn(c['metric'],result['gate'])
                self.assertTrue(set(module.TRIAL['code'])<={p for p in module.TRIAL['code'] if (ROOT/p).exists()})


if __name__=='__main__':unittest.main()
