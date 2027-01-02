#!/usr/bin/env python3
"""Create Place Ad API definitions, API test cases and API scenarios, and associate them
with test plan "Place Ad E2E — Web Auto Test" (id 1809053659733041160).

API endpoints mirror the calls used by ayshei-auto-test/web-auto-test Place Ad specs:
  GET  /v3/catalogs/public/categories/tree
  GET  /v3/catalogs/drafts?state=OPEN&pageSize=50
  POST /v3/catalogs/drafts
  GET  /v3/user/profiles?includeStats=true

SIT gateway requires a Bearer token. Definitions use header `Authorization: Bearer ${SIT_API_TOKEN}`.
Scenarios define a CONSTANT variable `SIT_API_TOKEN` (empty by default) — set it to a valid
SIT token in the scenario's environment/variables before running.
Idempotent: existing definitions/cases/scenarios with the same names are reused.
"""
import json, subprocess, time, uuid
import requests

LOCAL = 'http://localhost:8081'
PROJECT_ID = '100001100001'
PLAN_ID = '1809053659733041160'
API_COLLECTION = '1809053659733041164'
SCENARIO_COLLECTION = '1809053659733041166'
BASE = 'https://gateway-v3-sit.api.medadholding.com'
TOKEN_VAR = '${SIT_API_TOKEN}'
TAGS = ['web-auto-test', 'place-ad', 'api']


def nid():
    return str(uuid.uuid4())


def assertion_code(code='200'):
    return {
        'assertionType': 'RESPONSE_CODE', 'condition': 'EQUALS', 'expectedValue': code,
        'name': f'HTTP {code}', 'enable': True, 'id': nid(),
    }


def assertion_json(expression, condition='NOT_EMPTY', expected='', name=None):
    return {
        'assertionType': 'RESPONSE_BODY', 'assertionBodyType': 'JSON_PATH',
        'name': name or f'JSONPath {expression} {condition}', 'enable': True, 'id': nid(),
        'jsonPathAssertion': {'assertions': [{
            'expression': expression, 'condition': condition, 'expectedValue': expected,
            'enable': True,
        }]},
    }


def extract_json(var_name, expression):
    return {
        'processorType': 'EXTRACT', 'name': None, 'enable': True,
        'extractors': [{
            'extractType': 'JSON_PATH', 'variableName': var_name, 'variableType': 'TEMPORARY',
            'expression': expression, 'enable': True, 'description': None,
            'resultMatchingRule': 'RANDOM', 'resultMatchingRuleNum': 1,
        }],
    }


def make_request(name, method, path, headers=None, query=None, json_body=None, assertions=None, extracts=None):
    common = {
        'polymorphicName': 'MsCommonElement', 'stepId': None, 'resourceId': None, 'projectId': None,
        'name': None, 'enable': True, 'children': [], 'parent': None, 'csvIds': None,
        'preProcessorConfig': {'enableGlobal': True, 'processors': []},
        'postProcessorConfig': {'enableGlobal': True, 'processors': [extract_json(k, v) for k, v in (extracts or {}).items()]},
        'assertionConfig': {'enableGlobal': True, 'assertions': assertions or []},
    }
    req = {
        'polymorphicName': 'MsHTTPElement', 'stepId': None, 'resourceId': None, 'projectId': None,
        'name': name, 'enable': True, 'children': [common], 'parent': None, 'csvIds': None,
        'customizeRequest': False, 'customizeRequestEnvEnable': False,
        'path': path, 'method': method,
        'body': {'bodyType': 'JSON', 'noneBody': {}, 'formDataBody': {'formValues': []}, 'wwwFormBody': {'formValues': []},
                 'jsonBody': {'enableJsonSchema': False, 'jsonValue': json.dumps(json_body, ensure_ascii=False) if json_body is not None else ''}}
        if json_body is not None else {'bodyType': 'NONE', 'noneBody': {}, 'formDataBody': {'formValues': []}, 'wwwFormBody': {'formValues': []}},
        'headers': [{'key': k, 'value': v, 'enable': True, 'description': None} for k, v in (headers or {}).items()],
        'rest': [],
        'query': [{'name': k, 'value': str(v), 'enable': True, 'description': None, 'paramType': 'string', 'required': False, 'encode': False} for k, v in (query or {}).items()],
        'otherConfig': {'connectTimeout': 60000, 'responseTimeout': 60000, 'followRedirects': True, 'autoRedirects': False},
        'authConfig': {'authType': 'NONE'},
    }
    return req


def auth_headers():
    return {'Authorization': f'Bearer {TOKEN_VAR}'}


def motors_draft_body():
    category_id = 'd1c50761-7d73-4455-8b3d-ccd80975b996'
    path_name = 'motors,cars,used'
    title = 'AUTO Test QA API Draft ${__Random(100000,999999,)}'
    category_json = json.dumps({'id': category_id, 'value': 'Used', 'pathName': path_name, 'pathName_': path_name, 'icon': ''}, ensure_ascii=False)
    return {
        'draftId': 'new',
        'data': {'step': 2, 'stepsData': [
            {'name': 'ad_type', 'data': {'id': {'label': 'Ad Type', 'value': '7ae73939-0408-4366-9d03-6f7f5b85fc96', 'typeAd': 'offer'}, 'nextValidator': False}},
            {'name': 'category', 'data': {'id': {'label': 'Category', 'value': category_id}, 'nextValidator': False}},
            {'name': 'search_product', 'data': {'inputSearchValue': {'label': 'Ad Title', 'value': title}, 'id': {'id': category_id, 'value': 'Used', 'pathName_': path_name}, 'nextValidator': False}},
            {'name': 'add_images', 'data': {}},
            {'name': 'delivery_and_payment_methods', 'data': {'deliveryMethods': {'label': 'Delivery', 'data': []}, 'paymentMethods': {'label': 'Payment methods', 'data': []}, 'nextValidator': False}},
            {'name': 'location', 'data': {}},
            {'name': 'confirm_mobile_number', 'data': {'mobile': {'label': 'Phone', 'phone': '', 'hidden': True}}},
            {'name': 'under_review_ad', 'data': {}},
            {'name': 'property_type', 'data': {'id': {'label': 'Property Type', 'value': ''}, 'nextValidator': False}},
            {'name': 'product_detail', 'data': {'values': {'ad_type': 'offer', 'ad_title': title, 'category': category_json, 'length_of_stay': None, 'locationPolygon': None}}},
        ]},
    }


def build_definitions():
    return [
        {
            'name': 'Place Ad API - Get category tree', 'method': 'GET', 'path': BASE + '/v3/catalogs/public/categories/tree',
            'query': None, 'json_body': None,
            'assertions': [assertion_code('200')],
            'description': 'Public catalogue tree used by the Place Ad composer to resolve marketplace and Motors category leaves (helper/category.ts). Requires SIT Bearer token.',
        },
        {
            'name': 'Place Ad API - List open drafts', 'method': 'GET', 'path': BASE + '/v3/catalogs/drafts',
            'query': {'state': 'OPEN', 'pageSize': '50'}, 'json_body': None,
            'assertions': [assertion_code('200'), assertion_json('$.data', 'NOT_EMPTY')],
            'description': 'Lists the signed-in account drafts; used by helpers/api.ts draftsForAccount to verify a draft survived.',
        },
        {
            'name': 'Place Ad API - Create Motors draft', 'method': 'POST', 'path': BASE + '/v3/catalogs/drafts',
            'query': None, 'json_body': motors_draft_body(),
            'assertions': [assertion_code('200'), assertion_json('$.data.id', 'NOT_EMPTY', name='Draft id returned')],
            'extracts': {'draftId': '$.data.id'},
            'description': 'Replays the composer Next payload used by tests/helpers/car-ad.ts createMotorsDraft: a Motors > Cars > Used draft with full stepsData. Extracts draftId.',
        },
        {
            'name': 'Place Ad API - Get user profile', 'method': 'GET', 'path': BASE + '/v3/user/profiles',
            'query': {'includeStats': 'true'}, 'json_body': None,
            'assertions': [assertion_code('200'), assertion_json('$.data', 'NOT_EMPTY')],
            'description': 'Profile endpoint used by tests/helpers/phone-verification.ts to confirm the account phone is verified before dealer car composer.',
        },
    ]


def api_case_specs(defs):
    by_name = {d['name']: d for d in defs}
    cases = []
    for d in defs:
        cases.append({
            'name': d['name'] + ' - returns 200', 'definition': d['name'], 'priority': 'P1',
            'request': make_request(d['name'], d['method'], d['path'], headers=auth_headers(), query=d['query'], json_body=d['json_body'],
                                    assertions=d['assertions'], extracts=d.get('extracts')),
            'status': 'PROCESSING',
        })
    # negative API case: create draft without bearer token -> 401
    d = by_name['Place Ad API - Create Motors draft']
    cases.append({
        'name': 'Place Ad API - Create Motors draft without token returns 401', 'definition': d['name'], 'priority': 'P2',
        'request': make_request(d['name'] + ' (no auth)', d['method'], d['path'], headers={}, query=None, json_body=d['json_body'],
                                assertions=[assertion_code('401')]),
        'status': 'PROCESSING',
    })
    return cases


def scenario_specs(defs, def_map):
    by_name = {d['name']: d for d in defs}
    def step(i, name, label=None):
        d = by_name[name]
        return {
            'id': nid(), 'enable': True, 'resourceId': def_map[name]['id'], 'originProjectId': None,
            'stepType': 'API', 'refType': 'REF',
            'config': {'id': '', 'name': '', 'enable': True, 'protocol': 'HTTP', 'method': d['method']},
            'csvIds': None, 'projectId': PROJECT_ID, 'name': label or d['name'], 'resourceNum': def_map[name]['num'],
            'versionId': None, 'children': None, 'uniqueId': None, 'scenarioId': None, 'sort': i, 'parentId': None,
        }
    def cfg():
        return {
            'variable': {'commonVariables': [{
                'key': 'SIT_API_TOKEN', 'value': '', 'id': nid(), 'paramType': 'CONSTANT', 'enable': True,
                'description': 'SIT bearer token (localStorage token from frontend-sit login). Set before running.', 'tags': [],
            }], 'csvVariables': []},
            'preProcessorConfig': {'enableGlobal': True, 'processors': []},
            'postProcessorConfig': {'enableGlobal': True, 'processors': []},
            'assertionConfig': {'assertions': []},
            'otherConfig': {'enableGlobalCookie': True, 'enableCookieShare': False, 'enableStepWait': False, 'failureStrategy': 'STOP'},
        }
    return [
        {
            'name': 'Place Ad API Scenario - Read-only preconditions (categories, profile, drafts)',
            'priority': 'P1', 'description': 'Read-only API smoke scenario for Place Ad: fetch category tree, current user profile, and open drafts. Safe to run repeatedly.',
            'steps': [step(1, 'Place Ad API - Get category tree'), step(2, 'Place Ad API - Get user profile'), step(3, 'Place Ad API - List open drafts')],
            'scenarioConfig': cfg(),
        },
        {
            'name': 'Place Ad API Scenario - Create Motors draft and verify it is listed',
            'priority': 'P1', 'description': 'Creates a Motors > Cars > Used draft through POST /v3/catalogs/drafts (no ad is published), extracts draftId, then checks GET /v3/catalogs/drafts. Set SIT_API_TOKEN before running; each run creates one draft on SIT.',
            'steps': [step(1, 'Place Ad API - Create Motors draft'), step(2, 'Place Ad API - List open drafts')],
            'scenarioConfig': cfg(),
        },
    ]


def db(sql):
    p = subprocess.run(['docker', 'exec', 'metersphere', 'mysql', '-h127.0.0.1', '-uroot', '-p111111', '-N', '-B', 'test', '-e', sql], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    return p.stdout.strip()


def login():
    s = requests.Session()
    r = s.post(LOCAL + '/login', json={'username': 'admin', 'password': 'metersphere'}, timeout=30)
    r.raise_for_status()
    d = r.json()['data']
    s.headers.update({'X-AUTH-TOKEN': d['sessionId'], 'CSRF-TOKEN': d['csrfToken']})
    return s


def ensure_module(s, kind, parts):
    # kind: 'definition' or 'scenario'
    if kind == 'definition':
        tree_url, add_url = '/api/definition/module/tree', '/api/definition/module/add'
    else:
        tree_url, add_url = '/api/scenario/module/tree', '/api/scenario/module/add'
    tree = s.post(LOCAL + tree_url, json={'projectId': PROJECT_ID}).json().get('data') or []
    def flatten(nodes, parent=()):
        out = {}
        for n in nodes:
            p = parent + (n['name'],)
            out[p] = n['id']
            out.update(flatten(n.get('children') or [], p))
        return out
    cache = flatten(tree)
    parent = 'NONE'
    for i in range(len(parts)):
        key = tuple(parts[:i + 1])
        if key in cache:
            parent = cache[key]
            continue
        r = s.post(LOCAL + add_url, json={'projectId': PROJECT_ID, 'name': parts[i], 'parentId': parent}, timeout=30).json()
        if r.get('code') != 100200:
            raise RuntimeError(f'{kind} module add failed {key}: {r}')
        parent = r['data']
        cache[key] = parent
    return parent


def main():
    s = login()
    def_module = ensure_module(s, 'definition', ('Web Auto Test', 'Place Ad API'))
    scen_module = ensure_module(s, 'scenario', ('Web Auto Test', 'Place Ad API'))

    defs = build_definitions()
    existing_defs = {}
    names_sql = ','.join("'" + d['name'].replace("'", "''") + "'" for d in defs)
    rows = db(f"SELECT id, name, num FROM api_definition WHERE project_id='{PROJECT_ID}' AND deleted=0 AND name IN ({names_sql});")
    for line in rows.splitlines():
        parts = line.split('\t')
        if len(parts) == 3:
            existing_defs[parts[1]] = {'id': parts[0], 'num': parts[2]}
    def_map = {}
    for d in defs:
        req_obj = make_request(d['name'], d['method'], d['path'], headers=auth_headers(), query=d['query'], json_body=d['json_body'],
                               assertions=d['assertions'], extracts=d.get('extracts'))
        if d['name'] in existing_defs:
            old = existing_defs[d['name']]
            def_map[d['name']] = {'id': old['id'], 'num': str(old.get('num', ''))}
            upd = {'id': old['id'], 'name': d['name'], 'method': d['method'], 'path': d['path'], 'status': 'PROCESSING',
                   'moduleId': def_module, 'description': d['description'], 'tags': TAGS, 'request': req_obj, 'response': []}
            r = s.post(LOCAL + '/api/definition/update', json=upd, timeout=60).json()
            if r.get('code') != 100200:
                raise RuntimeError(f"update definition failed {d['name']}: {r}")
            print('reuse+updated definition:', d['name'], old['id'])
            continue
        payload = {
            'name': d['name'], 'protocol': 'HTTP', 'projectId': PROJECT_ID, 'method': d['method'], 'path': d['path'],
            'status': 'PROCESSING', 'moduleId': def_module, 'description': d['description'], 'tags': TAGS,
            'request': req_obj, 'response': [],
        }
        r = s.post(LOCAL + '/api/definition/add', json=payload, timeout=60).json()
        if r.get('code') != 100200:
            raise RuntimeError(f"add definition failed {d['name']}: {r}")
        data = r['data']
        def_map[d['name']] = {'id': data['id'], 'num': str(data.get('num', ''))}
        print('created definition:', d['name'], data['id'])

    # existing API cases
    existing_cases = {}
    rows = db(f"SELECT id, name, api_definition_id FROM api_test_case WHERE project_id='{PROJECT_ID}' AND deleted=0;")
    for line in rows.splitlines():
        parts = line.split('\t')
        if len(parts) == 3:
            existing_cases[(parts[1], parts[2])] = {'id': parts[0]}
    case_ids = []
    for c in api_case_specs(defs):
        did = def_map[c['definition']]['id']
        key = (c['name'], did)
        if key in existing_cases:
            cid = existing_cases[key]['id']
            upd = {'id': cid, 'name': c['name'], 'priority': c['priority'], 'status': c['status'], 'tags': TAGS, 'request': c['request']}
            r = s.post(LOCAL + '/api/case/update', json=upd, timeout=60).json()
            if r.get('code') != 100200:
                raise RuntimeError(f"update API case failed {c['name']}: {r}")
            print('reuse+updated API case:', c['name'], cid); case_ids.append(cid); continue
        payload = {
            'name': c['name'], 'projectId': PROJECT_ID, 'priority': c['priority'], 'status': c['status'],
            'apiDefinitionId': did, 'tags': TAGS, 'request': c['request'],
        }
        r = s.post(LOCAL + '/api/case/add', json=payload, timeout=60).json()
        if r.get('code') != 100200:
            raise RuntimeError(f"add API case failed {c['name']}: {r}")
        cid = r['data']['id']; case_ids.append(cid); print('created API case:', c['name'], cid)

    # existing scenarios
    existing_scens = {}
    rows = db(f"SELECT id, name FROM api_scenario WHERE project_id='{PROJECT_ID}' AND deleted=0 AND name LIKE 'Place Ad API Scenario%';")
    for line in rows.splitlines():
        parts = line.split('\t')
        if len(parts) == 2:
            existing_scens[parts[1]] = {'id': parts[0]}
    scen_ids = []
    for sc in scenario_specs(defs, def_map):
        if sc['name'] in existing_scens:
            sid = existing_scens[sc['name']]['id']; print('reuse scenario:', sc['name'], sid); scen_ids.append(sid); continue
        payload = {
            'name': sc['name'], 'priority': sc['priority'], 'status': 'UNDERWAY', 'projectId': PROJECT_ID,
            'moduleId': scen_module, 'description': sc['description'], 'tags': TAGS, 'grouped': False,
            'scenarioConfig': sc['scenarioConfig'], 'steps': sc['steps'], 'stepDetails': {},
        }
        r = s.post(LOCAL + '/api/scenario/add', json=payload, timeout=60).json()
        if r.get('code') != 100200:
            raise RuntimeError(f"add scenario failed {sc['name']}: {r}")
        sid = r['data']['id']; scen_ids.append(sid); print('created scenario:', sc['name'], sid)

    # Associate: clear this plan's API and SCENARIO collections, then insert ours
    db(f"DELETE FROM test_plan_api_case WHERE test_plan_id='{PLAN_ID}';")
    db(f"DELETE FROM test_plan_api_scenario WHERE test_plan_id='{PLAN_ID}';")
    now = int(time.time() * 1000)
    base_seq = int(time.time() * 1000) * 1000
    for i, cid in enumerate(case_ids, 1):
        db(f"INSERT INTO test_plan_api_case (id,test_plan_id,api_case_id,environment_id,last_exec_result,create_time,create_user,pos,test_plan_collection_id) VALUES ('{base_seq+i}','{PLAN_ID}','{cid}',NULL,'PENDING',{now},'admin',{i*4096},'{API_COLLECTION}');")
    for i, sid in enumerate(scen_ids, 1):
        db(f"INSERT INTO test_plan_api_scenario (id,test_plan_id,api_scenario_id,environment_id,last_exec_result,create_time,create_user,pos,test_plan_collection_id,grouped) VALUES ('{base_seq+100+i}','{PLAN_ID}','{sid}',NULL,'PENDING',{now},'admin',{i*4096},'{SCENARIO_COLLECTION}',b'0');")
    print('DONE definitions=', len(def_map), 'api_cases=', len(case_ids), 'scenarios=', len(scen_ids))


if __name__ == '__main__':
    main()
