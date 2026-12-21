import csv, io, unittest, tempfile, contextlib, math
from pathlib import Path
import trim
import check_ties as tie

class Calibrators(unittest.TestCase):
    def test_nominal(self):
        opt=trim.choose(1536509)
        self.assertEqual(opt[0][1:3],(1690.,(3,4)))
        self.assertAlmostEqual(opt[0][3],1539158,delta=2)
        self.assertEqual(len(opt),len({x[1] for x in opt}))
        self.assertAlmostEqual(trim.GAMMA*36.087,1536509,delta=30)
        with self.assertRaises(ValueError):trim.choose(trim.GAMMA*25.594)
    def test_all_64(self):
        for i in range(64):
            rows=[r+1 for r in range(6)if i&(1<<r)]
            c=trim.caps(rows)
            f=1e9/(2*math.pi*math.sqrt(6.23*(c+35.5)))
            if 1100000<=f<=2000000:
                self.assertAlmostEqual(trim.infer(f,rows,35.5),6.23,places=7)
                self.assertEqual(trim.choose(f,6.23,35.5)[0][1],c)
            else:
                with self.assertRaises(ValueError):trim.infer(f,rows)
    def test_traps(self):
        for rows in ([0],[2,2],[5,7],[1.5],[-2]):
            with self.assertRaises(ValueError):trim.caps(rows)
        for f in (1.54,0,-1.54e6,math.nan,3.8e6):
            with self.assertRaises(ValueError):trim.choose(f)
        for u in (-8,math.nan,0,.12,10):
            with self.assertRaises(ValueError):trim.choose(1500000,u)
    def test_peak(self):
        with tempfile.TemporaryDirectory()as d:
            fn=Path(d)/'sweep.csv'
            def write(amp):
                fn.write_text('setting,peak_counts,common_counts,sem\n'+''.join(f'{1500000+i*10000},{s},0.,0.\n'for i,s in enumerate(amp)))
            write([50,66,100,202,265,233,178,132,100])
            self.assertEqual(trim.sweep(fn),1540000)
            for a in ([0]*9,[20]*9,[45,78,99,3900,65,21,22],[500,51,43,32,31,20,19],[15,11,45,75,66,20,13,11,22,74,55,18]):
                write(a)
                with self.assertRaises(ValueError):trim.sweep(fn)
    def test_all_ties(self):
        with tempfile.TemporaryDirectory() as d:
            fn=Path(d)/'ties.csv'
            def write(lengths):
                with fn.open('w',newline='')as f:
                    c=csv.writer(f);c.writerow(tie.FIELDS)
                    c.writerows(([k,L,191,.5,.5,3.2,3.2]for k,L in zip(['UL','UR','LL','LR'],lengths)))
            with contextlib.redirect_stdout(io.StringIO()):
                write([200]*4);self.assertTrue(tie.run(fn))
                write([200,205,202,199.9]);self.assertFalse(tie.run(fn))
                for err in ([200]*3,[200,200,math.nan,200],[200,200,'',200]):
                    write(err)
                    with self.assertRaises(ValueError):tie.run(fn)
if __name__=='__main__':unittest.main()
