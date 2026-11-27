import unittest
import numpy as np
from smart_parking import activation_study as a,boltzmann as b,augmentation_ablation as g

class LightDemoTests(unittest.TestCase):
    def test_table_and_gradient_bound(self):
        t=a.activation_table();self.assertEqual(len(t),7);self.assertAlmostEqual(t[3]['sigmoid_d'],.25);self.assertAlmostEqual(t[3]['tanh_d'],1)
        self.assertLess(a.depth_gradient_factor(10)['sigmoid'][-1],1e-5)
    def test_actmlp_gradient_check_and_shapes(self):
        x,y=a.blobs(5)
        for act in a.ACT:
            m=a.ActMLP(2,4,1,act);self.assertEqual(m.forward(x)[0].shape,(10,1));self.assertLess(m.gradient_check(x,y),1e-6)
    def test_determinism_and_xor_limit(self):
        x,y=a.xor(5);self.assertEqual(a.train('tanh',x,y,0,epochs=50),a.train('tanh',x,y,0,epochs=50))
        self.assertLess(a.perceptron(x,y)['accuracy'],1)
    def test_rbm_energy_decreases_and_deterministic(self):
        r=b.run(0,epochs=100);self.assertLess(r['after']['free_energy_train'],r['before']['free_energy_train'])
        self.assertLess(r['after']['free_energy_train'],r['after']['free_energy_random']);self.assertLess(r['after']['reconstruction_error'],r['before']['reconstruction_error'])
        self.assertEqual(r['after'],b.run(0,epochs=100)['after'])
        m=b.RBM(8,4,0);self.assertEqual(m.energy(np.ones((3,8)),np.ones((3,4))).shape,(3,))
    def test_ablation_shapes_and_seed(self):
        x,y=g.make_images(10,0);self.assertEqual(x.shape,(10,64));self.assertEqual(g.augment(x,np.random.default_rng(0)).shape,x.shape)
        xv,yv=g.make_images(20,1);r1=g.train_eval(x,y,xv,yv,0,aug=True,l2=.05,epochs=5);self.assertEqual(r1,g.train_eval(x,y,xv,yv,0,aug=True,l2=.05,epochs=5))
