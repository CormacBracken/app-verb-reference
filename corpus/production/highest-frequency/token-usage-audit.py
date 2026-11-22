from tooling.production import enrichment as paid
import json,sqlite3,collections,datetime
from pathlib import Path
rootid='01a1f94f-ff9b-7f12-ac5b-d9e22f9cafce'
c=sqlite3.connect('file:/home/cormac/.codex/state_5.sqlite?mode=ro',uri=True);c.row_factory=sqlite3.Row
rows=c.execute('WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL SELECT e.child_thread_id FROM thread_spawn_edges e JOIN tree t ON e.parent_thread_id=t.id) SELECT threads.* FROM threads JOIN tree USING(id)',(rootid,)).fetchall()
keys=['input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens','total_tokens']
models=collections.defaultdict(collections.Counter);threads=[]
for r in rows:
 model=r['model'] or 'unknown';prev={};by=collections.defaultdict(collections.Counter)
 for line in open(r['rollout_path']):
  j=json.loads(line);p=j.get('payload',{})
  if j['type']=='turn_context':model=p.get('model',model)
  if j['type']!='event_msg' or p.get('type')!='token_count' or not p.get('info'):continue
  usage=p['info'].get('total_token_usage')
  if not usage:continue
  if usage.get('total_tokens',0)<prev.get('total_tokens',0):prev={}
  delta={k:usage.get(k,0)-prev.get(k,0) for k in keys};prev=usage
  by[model].update(delta);models[model].update(delta)
 threads.append({'id':r['id'],'agent':r['agent_path'] or '/root','models':dict(by),'runtimeTokensUsed':r['tokens_used']})
p=Path('corpus/production/highest-frequency');ledger=json.loads((p/'paid-usage.json').read_text());api=collections.Counter();attempted=set();successful=set();failures=[];api_by_purpose=collections.defaultdict(collections.Counter)
for call in ledger['calls']:
 u=call.get('usage',{});api.update({k:u.get(k,0) for k in ['prompt_tokens','completion_tokens','total_tokens']});api['cached_input_tokens']+=u.get('prompt_tokens_details',{}).get('cached_tokens',0);api['reasoning_tokens']+=u.get('completion_tokens_details',{}).get('reasoning_tokens',0);api['costUSD']+=call.get('actualCostUSD',0)
 job=paid.load_job(p,call['name']);kind='independent-review' if job.get('purpose')=='independent-compact-review' else 'generation';a=api_by_purpose[kind];a['calls']+=1;a['knownActualCostUSD']+=call.get('actualCostUSD',0);a['totalTokens']+=u.get('total_tokens',0);a['inputTokens']+=u.get('prompt_tokens',0);a['outputTokens']+=u.get('completion_tokens',0);a['reasoningTokens']+=u.get('completion_tokens_details',{}).get('reasoning_tokens',0);ids={v['entry_id'] for v in paid.request_records(job)};attempted.update(ids)
 if (p/(call['name']+'-decisions.json')).exists():successful.update(ids)
 else:failures.append({'name':call['name'],'usage':u,'status':call['status']})
lex=json.loads((p.parent/'lexicon.json').read_text())
result={'scope':'This implementation root thread and all recorded descendants; external API ticket ledger snapshot. Cumulative runtime token deltas attributed by turn model; cached input is included within input; reasoning is included within output. Not subscription quota units.','capturedAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'snapshotNote':'Account runtime snapshot before final verification/commit; external API ledger is final for this budget.','externalAPIByPurpose':dict(api_by_purpose),'models':dict(models),'threads':threads,'externalAPI':dict(api),'apiCalls':len(ledger['calls']),'uniqueAttemptedVerbs':len(attempted),'successfulResponseVerbs':len(successful),'lexicalRecords':len(lex['records']),'failedOrPendingCalls':failures}
(p/'token-usage-audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['threads','failedOrPendingCalls']},indent=2));print('thread count',len(threads));print('top threads',[(t['agent'],sum(v['total_tokens'] for v in t['models'].values())) for t in sorted(threads,key=lambda t:sum(v['total_tokens'] for v in t['models'].values()),reverse=True)[:8]])
