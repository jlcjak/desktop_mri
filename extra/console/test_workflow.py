"""Host-only checks. The emulated link never talks to a real device."""
from contextlib import redirect_stdout,redirect_stderr
from dataclasses import asdict
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import io,json,unittest,csv
import numpy as np
from test_instrument import FakeUSB
from instrument import Device
from imaging import reconstruct
from presets import PRESETS
import leaf,sort_cubes,verify_capture
ROOT=Path(__file__).resolve().parents[1]
class HostTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.log=io.StringIO()
    def tearDown(self):
        self.tmp.cleanup()
    def args(self,*args):
        return leaf.parse(list(map(str,args)))
    def fake(self,task,name,*args):
        dest=self.base/name
        u=FakeUSB()
        a=self.args('--port','mock','--covered',task,'--out',dest,*args)
        with patch.object(leaf,'Device',side_effect=lambda p,covered:Device(p,covered=covered,link=u)),patch('leaf.time.sleep'),redirect_stdout(self.log):
            leaf.main(a)
        return dest,u.commands
    def test_examples(self):
        models=['linear','nominal','pack','sampled']
        for k,p in PRESETS.items():
            a=self.args('plan','--preset',k)
            self.assertEqual(p.grid,leaf.get_grid(a))
            with redirect_stdout(self.log):self.assertAlmostEqual(p.duration(),leaf.describe(a,p.grid)*a.tr)
            with np.load(ROOT/'engineering/results/virtual'/f'{k}.npz',allow_pickle=False) as d:
                self.assertIn('Synthetic',str(d['origin']))
                self.assertEqual(asdict(p.grid),json.loads(str(d['geometry'])))
                self.assertEqual(int(d['tau']),p.tau)
                meta=json.loads(str(d['info']))
                for s in ('pairs','span','tr'):self.assertEqual(meta[s],getattr(p,s))
                self.assertAlmostEqual(p.duration()/60,meta['min_minutes'])
                for model in models:
                    obs=reconstruct(d[model],p.grid,p.tau,window=a.window)
                    self.assertTrue(np.allclose(obs,d['recon_'+model],atol=1e-10))
    def test_no_live_preview(self):
        for cmd in [['preview','volume','--out',self.base/'test'],['presets'],['plan','--preset','profile']]:
            with patch.object(leaf,'Device',side_effect=AssertionError('USB should not open')),redirect_stdout(self.log):
                leaf.main(self.args(*cmd))
        with np.load(self.base/'test/volume-sampled.npz') as v:
            self.assertIn('synthetic',str(v['origin']))
            self.assertEqual(v['volume'].shape,(7,7,7))
        self.assertIn('1.68',self.log.getvalue())
    def test_preset_arguments(self):
        x=self.args('plan','--tr=.82','--preset','volume','--window',.55,'--pairs',4)
        self.assertEqual((x.tr,x.window,x.pairs,x.axial,x.radial),(.82,.55,4,7,7))
        self.assertEqual(self.args('plan').window,.35)
        with redirect_stderr(self.log):
            self.assertRaises(SystemExit,self.args,'plan','--window','nan')
    def test_controlled_scan(self):
        d,commands=self.fake('scan','raw','--angles',3,'--radial',5,'--axial',3,'--pairs',2,'--window',.66)
        self.assertEqual(sum(cmd.startswith('SHOT ')for cmd in commands),180)
        self.assertEqual(commands[-1],'OFF')
        self.assertEqual(verify_capture.check(d)['verified_shape'],[3,5,5])
        with np.load(d/'shots.npz',allow_pickle=False) as q:
            self.assertAlmostEqual(float(q['window']),.66)
        leaf.main(self.args('reconstruct',d/'shots.npz','--out',d/'repeat'))
        with np.load(d/'repeat.npz') as a,np.load(d/'reconstruction.npz') as b:
            self.assertTrue(np.array_equal(a['volume'],b['volume']))
        self.assertRaises(ValueError,leaf.main,self.args('reconstruct',d/'shots.npz','--out',d/'shots'))
        raw=d/'traces.u8'
        with raw.open('r+b')as fp:
            fp.seek(127);v=ord(fp.read(1));fp.seek(127);fp.write(bytes([v^2]))
        with self.assertRaisesRegex(ValueError,'Corrupt stored'):verify_capture.check(d)
    def test_blank(self):
        water,_=self.fake('echo','tube','--pairs',4)
        empty,_=self.fake('echo','empty','--pairs',4)
        faster,_=self.fake('echo','faster','--tau',1650)
        self.assertAlmostEqual(verify_capture.check(water,empty)['difference_counts'],0.)
        with self.assertRaisesRegex(ValueError,'tau'):verify_capture.check(water,faster)
    def test_raw_noise(self):
        d,commands=self.fake('noise','raw')
        self.assertFalse(any(c.startswith('ARM')for c in commands))
        self.assertAlmostEqual(verify_capture.check(d)['mean_pickup_counts'],10,delta=.1)
    def test_interference(self):
        import baseline
        d,_=self.fake('noise','rf_off_A','--pairs',4)
        e,_=self.fake('noise','rf_off_B','--pairs',4)
        f=self.base/'spectrum.csv'
        stats=baseline.compare(d,e,f)
        self.assertAlmostEqual(stats['B_minus_A_dB'],0.,delta=.01)
        self.assertLess(abs(stats['A']['peak_bin_Hz']-1536509),1800.)
        self.assertEqual(stats['A']['traces'],8)
        self.assertTrue('narrow peak' in stats['A']['warnings'][0])
        self.assertGreater(f.stat().st_size,30000)
        self.assertRaises(FileExistsError,baseline.compare,d,None,f)
        changed,_=self.fake('noise','rf_off_C','--pairs',4,'--span',82)
        self.assertRaises(ValueError,baseline.compare,e,changed)
    def test_bounds_no_board(self):
        with patch.object(leaf,'Device',side_effect=AssertionError('Unsafe request')):
            for cmd in [('scan','--tau',600),('sweep','--end',2100000),('nutation','--step',0),('tune','--pulse',91),
                        ('plan','--tr',.09),('scan','--preset','cross','--span',240)]:
                self.assertRaises(ValueError,leaf.main,self.args('--port','invalid','--covered',*cmd))
    def test_trays(self):
        pts,ang=sort_cubes.locations()
        pl=json.loads((ROOT/'design/placements.json').read_text())
        for i in range(64):
            r=next(item for item in pl if item['ref']=='M'+str(i+1))
            R=np.array(r['scanner']).reshape(3,4)
            self.assertTrue(np.allclose(R[:,3],pts[i],atol=1.e-5))
            self.assertTrue(np.allclose(R[:,0],[np.cos(ang[i]),np.sin(ang[i]),0],atol=1.e-5))
        strengths=310.*(1+np.random.default_rng(77).normal(size=80)*.007)
        src=self.base/'pole.csv'
        def write(a):
            src.write_text('id,north_mT,south_mT\n'+''.join(f'C{n},{v},{-v}\n'for n,v in enumerate(a)))
        write(strengths)
        tags,scores=sort_cubes.read(src)
        order,hz=sort_cubes.choose(scores)
        self.assertEqual(len(set(order)),64)
        self.assertLess(hz[1],hz[0])
        sort_cubes.save(self.base/'order.csv',tags,scores,order)
        with (self.base/'order.csv').open()as f:
            used=list(csv.DictReader(f))
        self.assertEqual(sum(int(v['north_deg'])==0 for v in used),8)
        import six_faces
        six_faces.write(self.base/'order6.csv',tags,scores[:,None],order,np.arange(64)%4)
        with (self.base/'order6.csv').open() as f:
            rolled=list(csv.DictReader(f))
        with (ROOT/'engineering/results/pole-map.csv').open() as f:
            template=list(csv.DictReader(f))
        for generated in (used,rolled):
            self.assertEqual(len(generated),64)
            for expected,record in zip(template,generated,strict=True):
                self.assertEqual(record['ring_from_motor'],expected['tray'])
                self.assertEqual(record['slot'],expected['slot'])
                self.assertEqual(int(record['north_deg']),float(expected['N_deg_CCW_from_right']))
                for axis in 'xyz':
                    self.assertAlmostEqual(float(record[axis+'_mm']),float(expected[axis]),places=3)
        write(strengths[:63])
        self.assertRaises(ValueError,sort_cubes.read,src)
        write(-strengths)
        self.assertRaises(ValueError,sort_cubes.read,src)
if __name__=='__main__':unittest.main()
