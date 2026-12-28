"""Turn paired scene studies into an offline review with explicit thresholds."""
import argparse
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
METRICS = ('score', 'ssim', 'temporal', 'clip', 'delta', 'expected')


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError('Missing or non-finite measurement')
    return x


def sample(side, count):
    if side['cost']['count'] != 2 * count:
        raise ValueError('Expected two images per test frame')
    out = {k: number(side['mean'][k]) for k in METRICS}
    out['seconds'] = number(side['cost']['native_seconds'])
    if (out['seconds'] <= 0 or not -1 <= out['ssim'] <= 1 or
            not 0 <= out['clip'] <= 1 or min(out[k] for k in ('delta','expected','temporal')) < 0):
        raise ValueError('Measurement outside physical range')
    return out


def summarize(report):
    """Select only the measurements required by the review. Omit paths and renderer logs."""
    scene, width = report['scene'], report['width']
    if not re.fullmatch(r'[a-zA-Z0-9 _-]{1,42}', scene) or type(width) is not int or width<1:
        raise ValueError('Expected a short scene name and a positive integer width')
    frames = {k:report['frames'][k] for k in ('train','validation','test')}
    ids = [i for group in frames.values() for i in group]
    if not all(type(v) is list and v for v in frames.values()) or any(type(i) is not int or i < 0 for i in ids):
        raise ValueError('Each split needs non-negative integer frame indices')
    if len(set(ids))!=len(ids) or any(i+1 in ids for i in ids):
        raise ValueError('A frame or its motion neighbor appears twice')
    result = report['test']
    if not isinstance(result['flags'],list):
        raise ValueError('Missing quality check result')
    row = dict(scene=scene,width=width,frames=frames,flags=len(result['flags']))
    for key in ('before','after'):
        row[key] = sample(result[key],len(frames['test']))
    for label, a, b in [('train','baseline','winner'),('validation','baselineValidation','winnerValidation')]:
        row[label] = [number(report[k]['mean']['score']) for k in (a,b)]
    return row


def reasons(row, gain=5, ssim=.96, budget=15):
    a,b = row['before'],row['after']
    failures = []
    if b['score']-a['score'] < gain: failures.append('gain')
    if b['ssim'] < ssim: failures.append('structure')
    if b['seconds'] > a['seconds']*(1+budget/100): failures.append('time')
    if b['temporal']>a['temporal']: failures.append('motion')
    if b['delta']<.3 and b['expected']>1: failures.append('freeze')
    if row['validation'][1]<row['validation'][0]: failures.append('validation')
    if row['flags']: failures.append('flags')
    return failures


def build(rows, output):
    if not rows:
        raise ValueError('At least one study is required')
    raw = json.dumps(rows, allow_nan=False, separators=(',',':')).replace('<',r'\u003c')
    page = (ROOT/'template.html').read_text().replace('/*DATA*/',raw)
    output.write_text(page)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reports',nargs='*',type=Path)
    parser.add_argument('--output',type=Path,default=Path('index.html'))
    parser.add_argument('--export',type=Path,help='Write a compact JSON snapshot')
    args=parser.parse_args()
    rows=([summarize(json.loads(p.read_text())) for p in args.reports] if args.reports
          else json.loads((ROOT/'studies.json').read_text()))
    for r in rows:
        print(r['scene'],r['width'],r['frames']['test'][0],', '.join(reasons(r)) or 'review')
    if args.export:
        args.export.write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
    build(rows,args.output)
