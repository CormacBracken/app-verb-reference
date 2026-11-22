"""Sequential resumable execution of the authorized highest-frequency scope."""
import json,traceback
from pathlib import Path
from tooling.production import enrichment as paid,compact_review as review,enrichment_import as importer
from tooling.production.runner import atomic_write, preflight_review
from tooling.production.budget import remaining as budget_remaining
p=paid.DEST; inputs=p.parent; events=p/'continuation-events.jsonl'
class BudgetStop(Exception):pass

def event(kind,**data):
 row={'kind':kind,**data}
 with events.open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
 atomic_write(p/'continuation-status.json',row)
 print(json.dumps(row,ensure_ascii=False),flush=True)

def remaining():
 return budget_remaining(p, paid.cohort()[0])

def command(name):
 try:paid.dispatch(name)
 except ValueError as e:
  if 'Ticket cap exceeded' in str(e):raise BudgetStop(str(e))
  event('technical-call-pending',name=name,error=str(e));return False
 except Exception as e:
  event('uncertain-call-stop',name=name,error=str(e));raise
 return True

def seen():
 judged={}
 for f in (inputs/'review-evidence').glob('*.json'):
  j=json.loads(f.read_text())
  for d in j.get('decisions',[]):judged.setdefault(d.get('unit'),set()).add(d.get('inputHash'))
  if j.get('paidReview') and j.get('pending'):
   request=paid.load_job(p,j['paidReview'])
   payload=json.loads(request['body']['messages'][1]['content'])
   hashes={x['entry_id']:x['inputHash'] for x in (payload['records'] if request.get('reviewVersion',1)>=4 else payload)}
   for d in j.get('pending',[]):judged.setdefault('lexical:'+d['entry_id'],set()).add(hashes[d['entry_id']])
 return judged

def review_batch(batch,judged=None):
 snapshot=json.loads((p/(batch+'-records.json')).read_text())
 if judged is None:judged=seen()
 hashes={r['entry_id']:snapshot['inputUnits'][r['lemma']]['lexical:'+r['entry_id']] for r in snapshot['records']}
 def remember(artifact):
  for d in artifact['decisions']:judged.setdefault(d['unit'],set()).add(d['inputHash'])
  for d in artifact.get('pending',[]):judged.setdefault('lexical:'+d['entry_id'],set()).add(hashes[d['entry_id']])
 pending=[r for r in snapshot['records'] if snapshot['inputUnits'][r['lemma']]['lexical:'+r['entry_id']] not in judged.get('lexical:'+r['entry_id'],set())]
 evidence=paid.load_evidence(p,paid.load_job(p,batch),batch) if (p/(batch+'-job.json')).exists() else None
 for group in review.review_groups(pending,evidence):
  ids=[r['entry_id'] for r in group]
  name='review-run-'+batch.removeprefix('batch-')+'-'+paid.fingerprint(ids)[:10]
  if (p/(name+'.reserved')).exists():
   if (p/(name+'-decisions.json')).exists():
    try:
     artifact=preflight_review(review.review_artifact(name),inputs)
     atomic_write(inputs/'review-evidence'/(name+'.json'),artifact);remember(artifact)
    except Exception as e:event('review-import-pending',name=name,error=str(e))
   continue
  try:
   event('review-start',name=name,entries=len(ids))
   if not (p/(name+'-job.json')).exists():review.prepare(batch,name,ids)
   job=json.loads((p/(name+'-job.json')).read_text())
   if job['maxCostUSD']>remaining():raise BudgetStop('Next bounded review exceeds remaining budget')
   if not command(name):continue
   artifact=review.review_artifact(name)
   preflight_review(artifact,inputs)
   atomic_write(inputs/'review-evidence'/(name+'.json'),artifact)
   remember(artifact)
   event('review-saved',name=name,passCount=sum(d['verdict']=='pass' for d in artifact['decisions']),disputes=sum(d['verdict']=='dispute' for d in artifact['decisions']),pending=len(artifact['pending']),remainingUSD=remaining())
  except BudgetStop:raise
  except Exception as e:event('review-local-pending',name=name,error=str(e))

def main():
 try:
  # Recover successful generation whose local import had not run.
  for job in sorted(p.glob('batch-*-decisions.json')):
   batch=job.name.removesuffix('-decisions.json')
   if not (p/(batch+'-records.json')).exists():
    try:importer.integrate(batch);event('saved-generation-imported',name=batch)
    except Exception as e:event('import-pending',name=batch,error=str(e))
  judged=seen()
  for f in sorted(p.glob('batch-*-records.json')):review_batch(f.name.removesuffix('-records.json'),judged)
  event('saved-review-backlog-processed',remainingUSD=remaining())
  queue=json.loads((p/'routine-selection.json').read_text())['entries']
  for number in range(86,1000):
   name=f'batch-{number:03}'
   if (p/(name+'.reserved')).exists():continue
   attempted=set()
   for reservation in p.glob('*.reserved'):
    job=paid.load_job(p,reservation.stem)
    if job.get('purpose')=='independent-compact-review':continue
    attempted.update(r['entry_id'] for r in json.loads(job['body']['messages'][1]['content']))
   batch=[r for r in queue if r['id'] not in attempted][:3]
   if not batch:event('routine-eligible-scope-exhausted');break
   if not (p/(name+'-job.json')).exists():paid.prepare([r['lemma'] for r in batch],name)
   if not command(name):continue
   try:importer.integrate(name)
   except Exception as e:event('import-pending',name=name,error=str(e));continue
   event('generated-imported',name=name,remainingUSD=remaining())
   review_batch(name,judged)
  event('routine-execution-ended',remainingUSD=remaining())
 except BudgetStop as e:event('budget-block',reason=str(e),remainingUSD=remaining())
 except Exception as e:
  event('execution-error',error=str(e));traceback.print_exc();raise

if __name__ == '__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--cohort',choices=paid.COHORTS,default='highest-frequency')
 args=parser.parse_args()
 paid.configure_cohort(args.cohort)
 p=paid.DEST; inputs=p.parent; events=p/'continuation-events.jsonl'
 importer.DEST=p
 main()
