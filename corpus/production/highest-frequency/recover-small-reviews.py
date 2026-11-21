import json
from tooling.production import enrichment as paid, compact_review as review
from tooling.production.runner import atomic_write
p=paid.DEST; inputs=p.parent
ledger=json.loads((p/'paid-usage.json').read_text());known={c['name'] for c in ledger['calls']}
def remaining():
 l=json.loads((p/'paid-usage.json').read_text());names={x['name'] for x in l['calls']}
 return 2-l['priorTicketSpendUSD']-sum(x.get('actualCostUSD',x['reservedMaxCostUSD']) for x in l['calls'])-sum(float(x.read_text()) for x in p.glob('*.reserved') if x.stem not in names)
seen=set()
for f in (inputs/'review-evidence').glob('*.json'):
 j=json.loads(f.read_text());seen.update((d['unit'],d['inputHash']) for d in j.get('decisions',[]))
 if j.get('paidReview'):
  job=json.loads((p/(j['paidReview']+'-job.json')).read_text()); hashes={x['entry_id']:x['inputHash'] for x in json.loads(job['body']['messages'][1]['content'])}
  seen.update(('lexical:'+d['entry_id'],hashes[d['entry_id']]) for d in j.get('pending',[]))
attempts=0
for f in sorted(p.glob('batch-*-records.json'),reverse=True):
 s=json.loads(f.read_text());batch=f.name.removesuffix('-records.json')
 for r in s['records']:
  key=('lexical:'+r['entry_id'],s['inputUnits'][r['lemma']]['lexical:'+r['entry_id']])
  if key in seen:continue
  name='review-budget-single-'+r['entry_id'].replace(':','-')
  if (p/(name+'.reserved')).exists():continue
  if remaining()<0.0049152:print('No bounded singleton fits; remaining',remaining(),flush=True);raise SystemExit
  try:
   review.prepare(batch,name,[r['entry_id']]);job=json.loads((p/(name+'-job.json')).read_text())
   if job['maxCostUSD']>remaining():print('singleton exceeds remainder',job['maxCostUSD'],remaining(),flush=True);continue
   paid.dispatch(name);a=review.review_artifact(name);atomic_write(inputs/'review-evidence'/(name+'.json'),a);print('singleton saved',name,'remaining',remaining(),flush=True)
  except Exception as e:print('singleton pending',name,str(e),flush=True)
  attempts+=1
  if attempts>=5:raise SystemExit
print('Remaining',remaining())
