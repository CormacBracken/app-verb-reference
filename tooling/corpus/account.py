"""Fresh, isolated GPT generation and checks using the user's existing supported Codex login."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from .common import canonical, require

DISABLED = ['shell_tool', 'apps', 'plugins', 'multi_agent', 'computer_use', 'browser_use',
            'image_generation', 'view_image', 'sleep_tool', 'goals', 'skill_search', 'hooks']


def command(job, directory):
    instructions = Path(directory) / 'instructions.md'
    instructions.write_text(job['body']['messages'][0]['content'] + '\nDo not call tools or inspect files. Return the JSON answer directly.\n')
    args = ['codex', 'exec', '--ignore-user-config', '--ephemeral', '--skip-git-repo-check',
            '--sandbox', 'read-only', '--model', job['body']['model'], '--cd', str(directory), '--json',
            '-c', 'model_reasoning_effort="medium"', '-c', 'forced_login_method="chatgpt"',
            '-c', 'project_doc_max_bytes=0', '-c', 'web_search="disabled"',
            '-c', 'model_instructions_file=' + json.dumps(str(instructions))]
    for feature in DISABLED:
        args += ['--disable', feature]
    return args + ['-']


def parse_events(stdout):
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    require(not any(e.get('type') in ['error', 'turn.failed'] for e in events), 'Account checker failed')
    all_items = [e['item'] for e in events if e.get('type') in ['item.started', 'item.updated', 'item.completed']]
    require(all(i.get('type') in ['agent_message', 'reasoning'] for i in all_items), 'Tool use invalidates blind account check')
    items = [e['item'] for e in events if e.get('type') == 'item.completed']
    messages = [i['text'] for i in items if i.get('type') == 'agent_message']
    completed = [e for e in events if e.get('type') == 'turn.completed']
    require(len(completed) == 1 and messages, 'Missing/incomplete account answer')
    return messages[-1], completed[0].get('usage', {})


def run(job):
    require(job['role'] in ['generate', 'review'] and job['body']['model'] == 'gpt-6.1-sol', 'Account route requires pinned GPT-6.1 Sol')
    # No key/token extraction or copying: Codex handles its existing supported login.
    environment = dict(os.environ)
    for name in ['OPENAI_API_KEY', 'OPENAI_BASE_URL', 'CODEX_ACCESS_TOKEN', 'UMANS_API_KEY', 'UMANS_AI_API_KEY']:
        environment.pop(name, None)
    with tempfile.TemporaryDirectory(prefix='verbref-blind-check-') as directory:
        result = subprocess.run(command(job, directory), input=job['body']['messages'][1]['content'],
                                text=True, capture_output=True, timeout=900 if job['role'] == 'generate' else 300, env=environment)
        failure = {'status': 'failed', 'transport': 'codex-cli-chatgpt', 'requestedModel': job['body']['model']}
        if result.returncode != 0:
            return {**failure, 'reason': f'Codex exited {result.returncode}; inspect local account access before a retry'}
        try:
            answer, usage = parse_events(result.stdout)
        except (ValueError, KeyError, TypeError) as error:
            return {**failure, 'reason': str(error)}
    return {'status': 'completed', 'transport': 'codex-cli-chatgpt', 'requestedModel': job['body']['model'],
            'usage': usage, 'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': answer}]}]}
