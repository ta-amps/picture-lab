"""Promotion rule for a candidate render and its held-out validation set."""
from metrics import validate

def convergence(champion,challenger,validation,prior):
 flags=validate(challenger,champion)
 flags+=['validation '+s for s in validate(validation,prior)]
 train=challenger['mean']['score']-champion['mean']['score']
 val=validation['mean']['score']-prior['mean']['score']
 if train<.12:flags.append('training gain under 0.12')
 if val<-.38:flags.append('validation loss beyond 0.38')
 if .6*train+.4*val<.13:flags.append('small combined gain')
 return dict(eligible=not flags,reasons=flags,train=round(train,5),validation=round(val,5),gain=round(.6*train+.4*val,5))
