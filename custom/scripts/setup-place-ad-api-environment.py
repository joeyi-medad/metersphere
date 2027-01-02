#!/usr/bin/env python3
"""Create SIT Place Ad API environment and reusable common scripts (idempotent)."""
import json, uuid, requests, subprocess

LOCAL = 'http://localhost:8081'
PROJECT_ID = '100001100001'
ENV_NAME = 'SIT Place Ad API'
GATEWAY = 'https://gateway-v3-sit.api.medadholding.com'

SCRIPTS = [
    {
        'name': 'SIT Bearer Token Normalizer',
        'description': 'Place Ad API pre-script: normalizes SIT_API_TOKEN (trims whitespace, strips an optional Bearer prefix) and exposes SIT_AUTH_HEADER. Set SIT_API_TOKEN in the environment or scenario variables before running.',
        'script': '''def raw = vars.get("SIT_API_TOKEN")
if (raw == null || raw.trim().isEmpty()) {
    log.warn("SIT_API_TOKEN is empty - set it in the SIT Place Ad API environment or scenario variables")
} else {
    def token = raw.trim()
    if (token.toLowerCase().startsWith("bearer ")) {
        token = token.substring(7).trim()
    }
    vars.put("SIT_API_TOKEN", token)
    vars.put("SIT_AUTH_HEADER", "Bearer " + token)
}'''
    },
    {
        'name': 'Place Ad Unique Title Generator',
        'description': 'Place Ad API pre-script: generates AD_TITLE in the same format as the Playwright helpers (AUTO Test <kind> <timestamp> <NNN>) and stores it in variables for create-draft requests.',
        'script': '''def kind = vars.get("AD_TITLE_KIND")
if (kind == null || kind.trim().isEmpty()) {
    kind = "QA API AD"
}
def ts = new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss").format(new java.util.Date())
def nnn = String.format("%03d", new java.util.Random().nextInt(1000))
vars.put("AD_TITLE", "AUTO Test " + kind + " " + ts + " " + nnn)'''
    }
]

def db(sql):
    p = subprocess.run(['docker', 'exec', 'metersphere', 'mysql', '-h127.0.0.1', '-uroot', '-p111111', '-N', '-B', 'test', '-e', sql], capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError(p.stderr)
    return p.stdout.strip()

def login():
    s = requests.Session(); r = s.post(LOCAL + '/login', json={'username': 'admin', 'password': 'metersphere'}, timeout=30); r.raise_for_status()
    d = r.json()['data']; s.headers.update({'X-AUTH-TOKEN': d['sessionId'], 'CSRF-TOKEN': d['csrfToken']}); return s

def empty_processors():
    empty = {'processors': []}
    return {'apiProcessorConfig': {'planProcessorConfig': empty, 'scenarioProcessorConfig': empty, 'requestProcessorConfig': empty}}

def main():
    s = login()
    # environment
    existing = db(f"SELECT id FROM environment WHERE project_id='{PROJECT_ID}' AND name='{ENV_NAME}' LIMIT 1;")
    if existing:
        env_id = existing
        print('reuse environment:', env_id)
    else:
        vid = lambda: str(uuid.uuid4())
        config = {
            'commonParams': {'requestTimeout': 60000, 'responseTimeout': 60000},
            'commonVariables': [
                {'key': 'SIT_API_TOKEN', 'value': '', 'id': vid(), 'paramType': 'CONSTANT', 'enable': True,
                 'description': 'SIT Bearer token (from frontend-sit login). Required by Place Ad API cases/scenarios.', 'tags': []},
                {'key': 'SIT_GATEWAY', 'value': GATEWAY, 'id': vid(), 'paramType': 'CONSTANT', 'enable': True,
                 'description': 'SIT API gateway base URL.', 'tags': []},
            ],
            'httpConfig': [{
                'id': vid(), 'protocol': 'https', 'hostname': 'gateway-v3-sit.api.medadholding.com', 'url': GATEWAY,
                'type': 'NONE', 'pathMatchRule': {'condition': 'CONTAINS', 'path': ''}, 'moduleMatchRule': {'modules': []},
                'headers': [], 'description': 'Place Ad SIT gateway', 'order': 0,
                'authConfig': {'authType': 'NONE', 'basicAuth': {'userName': None, 'password': None, 'valid': False},
                               'digestAuth': {'userName': None, 'password': None, 'valid': False}, 'httpauthValid': False},
                'moduleMatchRuleOrder': 2,
            }],
            'dataSources': [], 'hostConfig': {'enable': False, 'hosts': []},
            'preProcessorConfig': empty_processors(), 'postProcessorConfig': empty_processors(),
            'assertionConfig': {'assertions': []}, 'pluginConfigMap': {},
        }
        payload = {'projectId': PROJECT_ID, 'name': ENV_NAME,
                   'description': 'SIT API environment for Place Ad API test cases/scenarios. Add SIT_API_TOKEN to run.',
                   'config': config}
        r = s.post(LOCAL + '/project/environment/add', files={'request': (None, json.dumps(payload), 'application/json')}, timeout=60).json()
        if r.get('code') != 100200: raise RuntimeError(f'env add failed: {r}')
        env_id = r['data']['id']
        print('created environment:', env_id, ENV_NAME)
    # scripts
    existing_scripts = {}
    rows = db(f"SELECT id, name FROM custom_function WHERE project_id='{PROJECT_ID}';")
    for line in rows.splitlines():
        parts = line.split('\t')
        if len(parts) == 2: existing_scripts[parts[1]] = parts[0]
    for sc in SCRIPTS:
        if sc['name'] in existing_scripts:
            print('reuse script:', sc['name'], existing_scripts[sc['name']]); continue
        payload = {'projectId': PROJECT_ID, 'name': sc['name'], 'type': 'GROOVY', 'status': 'PASSED',
                   'tags': ['place-ad', 'api'], 'description': sc['description'], 'params': '[]', 'script': sc['script']}
        r = s.post(LOCAL + '/project/custom/func/add', json=payload, timeout=60).json()
        if r.get('code') != 100200: raise RuntimeError(f"script add failed {sc['name']}: {r}")
        print('created script:', sc['name'], r['data']['id'])

    # Bind the environment to the Place Ad test plan API/scenario collections and scenarios.
    db(f"UPDATE test_plan_collection SET environment_id='{env_id}' WHERE test_plan_id='1809053659733041160' AND type IN ('API','SCENARIO');")
    db(f"UPDATE test_plan_api_case SET environment_id='{env_id}' WHERE test_plan_id='1809053659733041160';")
    db(f"UPDATE test_plan_api_scenario SET environment_id='{env_id}' WHERE test_plan_id='1809053659733041160';")
    db(f"UPDATE api_scenario SET environment_id='{env_id}' WHERE id IN ('1809697166093066240','1809697166093066241');")
    print('bound environment to Place Ad plan API/SCENARIO collections and scenarios:', env_id)

if __name__ == '__main__':
    main()
