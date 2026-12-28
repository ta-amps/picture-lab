import copy
import json
import unittest
from trials import ROOT, reasons, summarize


class Trials(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT/'studies.json').read_text())
        self.row = self.rows[0]

    def test_review(self):
        self.assertEqual([r['scene'] for r in self.rows if not reasons(r)], ['Switchyard','Undertow'])
        self.assertEqual(sum(not reasons(r,budget=160) for r in self.rows),4)
        self.assertEqual(sum(not reasons(r,ssim=.90,budget=160) for r in self.rows),6)

    def test_veto(self):
        for key,value,flag in [('delta',0,'freeze'),('temporal',12,'motion'),('ssim',.94,'structure')]:
            row=copy.deepcopy(self.row)
            row['after'][key]=value
            self.assertIn(flag,reasons(row))
        self.row['validation'][1]=0
        self.row['flags']=1
        self.assertEqual(reasons(self.row),['validation','flags'])

    def test_import(self):
        row=self.row
        raw=dict(scene=row['scene'],width=row['width'],frames=row['frames'],test=dict(flags=[]))
        for label,a,b in [('train','baseline','winner'),('validation','baselineValidation','winnerValidation')]:
            raw[a]=dict(mean=dict(score=row[label][0]))
            raw[b]=dict(mean=dict(score=row[label][1]))
        for part in ('before','after'):
            raw['test'][part]=dict(mean=row[part],cost=dict(native_seconds=row[part]['seconds'],count=10),files=['private'])
        self.assertEqual(summarize(raw),row)
        raw['test']['before']['cost']['count']=9
        with self.assertRaises(ValueError): summarize(raw)
        raw['test']['before']['cost']['count']=10
        raw['test']['after']['mean']['ssim']=float('nan')
        with self.assertRaises(ValueError): summarize(raw)

    def test_neighbor_overlap(self):
        self.row['frames']['validation'][0]=self.row['frames']['train'][0]+1
        with self.assertRaisesRegex(ValueError,'neighbor'): summarize(self.row)


if __name__=='__main__':
    unittest.main()
