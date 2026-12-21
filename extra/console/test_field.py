import json,unittest
from pathlib import Path
import check_field as check

data=Path(__file__).resolve().parents[1]/'engineering/results'
class FieldCheck(unittest.TestCase):
    def test_ref(self):
        d=check.compare([21.36,14.67,14.67,21.36],36.09)
        self.assertFalse(d['flags'])
        self.assertAlmostEqual(d['predicted_mT'],36.09,2)
    def test_restrained(self):
        source=json.loads((data/'polarity.json').read_text())
        isolated=[s['isolated_signed_mT']for s in source['stages']]
        self.assertEqual(len(source['all_combinations']),16)
        for c in source['all_combinations']:
            b=c['at_centre_mT'][0]
            if b<=0:
                with self.assertRaises(ValueError):check.compare(isolated,b)
            else:
                self.assertEqual(bool(check.compare(isolated,b)['flags']),bool(c['backwards']))
    def test_graded(self):
        for c in json.loads((data/'grade.json').read_text())['graded']:
            d=check.compare(c['isolated_mT'],c['field_mT'])
            self.assertFalse(d['flags'])
            self.assertLess(abs(d['residual_pct']),.015)
    def test_traps(self):
        for v in (-21.,0.,float('nan'),float('inf'),21360.):
            with self.assertRaises(ValueError):check.compare([v,14.67,14.67,21.36],36.)
            with self.assertRaises(ValueError):check.compare(check.ALONE,v)
        self.assertTrue(check.compare([14,21,14,21],36.)['flags'])
        self.assertTrue(check.compare([x*.5 for x in check.ALONE],18.)['flags'])
        self.assertTrue(check.compare(check.ALONE,25.69)['flags'])
if __name__=='__main__':unittest.main()
