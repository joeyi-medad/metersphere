#!/usr/bin/env python3
"""Import functional test cases from production MeterSphere using API key.

Reads prod URL/access key/secret from ../../Prod/.env (never prints secrets),
pulls project functional cases and details, preserves modules, steps, text,
tags, priority, and adds them to the local custom MeterSphere project under
modules: Prod Import / <Prod project> / <original module path>.

Idempotent via exports/prod-import-state.json (prodProjectId:prodCaseId -> localCaseId).
Usage: import-prod-metersphere-cases.py [--limit N] [--project NAME]
"""
import base64, concurrent.futures, json, os, subprocess, sys, time, uuid
from pathlib import Path
import requests

ROOT = Path('/Users/joeyi/Desktop/Metersphere/metersphere-custom')
ENV = Path('/Users/joeyi/Desktop/Metersphere/Prod/.env')
LOCAL = 'http://localhost:8081'
PROJECT_ID = '100001100001'
STATE_FILE = ROOT / 'exports/prod-import-state.json'
DATA_FILE = ROOT / 'exports/prod-metersphere-cases.json'

def load_env():
    d = {}
    for line in ENV.read_text().splitlines():
        if '=' in line:
            k, v = line.split('=', 1); d[k.strip()] = v.strip()
    return d['product_url'].rstrip('/'), d['product_access_key'], d['product_secret']

PROD_BASE, ACCESS, SECRET = load_env()

def prod_headers():
    src = f'{ACCESS}|{uuid.uuid4()}|{int(time.time()*1000)}'.encode()
    p = subprocess.run(['openssl', 'enc', '-aes-128-cbc', '-K', SECRET.encode().hex(), '-iv', ACCESS.encode().hex(), '-base64', '-A'], input=src, capture_output=True, check=True)
    return {'accessKey': ACCESS, 'signature': p.stdout.decode().strip(), 'Content-Type': 'application/json'}

def prod_req(method, path, **kw):
    h = prod_headers(); h.update(kw.pop('headers', {}))
    for attempt in range(4):
        try:
            r = requests.request(method, PROD_BASE + path, headers=h, timeout=60, **kw)
            if r.status_code in (200, 400, 401, 403): return r
        except Exception as e:
            if attempt == 3: raise
        time.sleep(1 + attempt)
    return r

def local_login():
    s = requests.Session()
    r = s.post(LOCAL + '/login', json={'username': 'admin', 'password': 'metersphere'}, timeout=30)
    r.raise_for_status(); d = r.json()['data']
    s.headers.update({'X-AUTH-TOKEN': d['sessionId'], 'CSRF-TOKEN': d['csrfToken']})
    return s

def flatten_modules(nodes):
    out = []
    def walk(arr, parent_path=''):
        for n in arr or []:
            path = (parent_path.rstrip('/') + '/' + n['name']) if parent_path else n['name']
            out.append({'id': n['id'], 'name': n['name'], 'path': path, 'children': n.get('children') or []})
            walk(n.get('children') or [], path)
    walk(nodes)
    return out

def ensure_local_path(s, cache, parts):
    """Return local module id for path parts, creating modules as needed. Cache maps tuple -> id."""
    parent = 'NONE'
    for i in range(len(parts)):
        key = tuple(parts[:i+1])
        if key in cache:
            parent = cache[key]; continue
        r = s.post(LOCAL + '/functional/case/module/add', json={'projectId': PROJECT_ID, 'name': parts[i], 'parentId': parent}, timeout=30)
        j = r.json()
        if r.status_code != 200 or j.get('code') != 100200:
            raise RuntimeError(f'module add failed {key}: {r.status_code} {r.text[:200]}')
        parent = j['data']; cache[key] = parent
    return parent

def fetch_prod_cases(project_id):
    all_cases = []
    current = 1
    while True:
        r = prod_req('POST', '/functional/case/page', json={'projectId': project_id, 'current': current, 'pageSize': 500})
        j = r.json()
        if r.status_code != 200 or j.get('code') != 100200:
            raise RuntimeError(f'page failed: {r.status_code} {r.text[:300]}')
        d = j['data']; lst = d.get('list') or []
        all_cases.extend(lst)
        total = d.get('total', 0)
        if len(all_cases) >= total or not lst: break
        current += 1
    return all_cases

def fetch_detail(cid):
    r = prod_req('GET', f'/functional/case/detail/{cid}')
    j = r.json()
    if r.status_code != 200 or j.get('code') != 100200:
        raise RuntimeError(f'detail {cid} failed: {r.status_code} {r.text[:200]}')
    return j['data']

def main():
    limit = None; only_project = None
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == '--limit': limit = int(args[i+1])
        if a == '--project': only_project = args[i+1]
    s = local_login()
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    # refresh local session header for multipart posts
    tmpl = s.get(LOCAL + '/functional/case/default/template/field/' + PROJECT_ID).json()['data']
    template_id = tmpl['id']
    local_priority_field = None
    for f in tmpl.get('customFields') or []:
        if f.get('internalFieldKey') == 'functional_priority' or f.get('fieldName') == 'Case Priority':
            local_priority_field = f['fieldId']; break

    # load existing local module tree so rerun does not duplicate modules
    def local_tree():
        r = s.get(LOCAL + '/functional/case/module/tree/' + PROJECT_ID); j = r.json()
        if r.status_code != 200 or j.get('code') != 100200: raise RuntimeError('local module tree failed: ' + r.text[:300])
        return j['data']
    def flatten_local(nodes, parent_parts=()):
        m = {}
        for n in nodes or []:
            if n.get('id') == 'root' and n.get('name') == 'Unplanned case':
                continue
            parts = parent_parts + (n['name'],)
            m[parts] = n['id']
            m.update(flatten_local(n.get('children') or [], parts))
        return m
    module_cache = dict(flatten_local(local_tree()))

    org = prod_req('GET', '/system/organization/default').json()['data']['id']
    projects = prod_req('GET', f'/project/list/options/{org}').json()['data']
    projects = [p for p in projects if p['id'] != '100001100001' and p.get('name') != '示例项目']
    if only_project:
        projects = [p for p in projects if p['name'].lower() == only_project.lower()]
    all_raw = {}
    total_imported = 0; total_skipped = 0; total_failed = 0
    for proj in projects:
        pid, pname = proj['id'], proj['name']
        print(f'[{pname}] fetching cases...', flush=True)
        cases = fetch_prod_cases(pid)
        if limit is not None: cases = cases[:limit]
        print(f'[{pname}] cases: {len(cases)}', flush=True)
        mod_tree = prod_req('GET', f'/functional/case/module/tree/{pid}').json()['data']
        mod_by_id = {m['id']: m for m in flatten_modules(mod_tree)}
        root_path = ('Prod Import', pname)
        ensure_local_path(s, module_cache, root_path)

        # fetch details concurrently
        details = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            futs = {ex.submit(fetch_detail, c['id']): c['id'] for c in cases}
            for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
                cid = futs[fut]
                try: details[cid] = fut.result()
                except Exception as e: print(f'  detail error {cid}: {e}', flush=True)
                if i % 100 == 0: print(f'  details {i}/{len(cases)}', flush=True)
        all_raw[pname] = details
        DATA_FILE.write_text(json.dumps(all_raw, ensure_ascii=False, indent=1))
        print(f'[{pname}] details fetched: {len(details)}; importing...', flush=True)
        for idx, c in enumerate(cases, 1):
            cid = c['id']; key = f'{pid}:{cid}'
            if state.get(key):
                # verify local still exists
                chk = s.get(LOCAL + f'/functional/case/detail/{state[key]}')
                if chk.status_code == 200 and (chk.json().get('code') == 100200):
                    total_skipped += 1; continue
            det = details.get(cid)
            if not det:
                # Prod detail API returns 500 for a few orphan cases whose module row is missing.
                # Fall back to the list payload so the case is still imported (without steps).
                prio = 'P2'
                for cf in (c.get('customFields') or []):
                    if cf.get('defaultValue'):
                        prio = cf.get('defaultValue'); break
                det = {
                    'id': cid, 'name': c.get('name'), 'moduleId': c.get('moduleId'),
                    'caseEditType': c.get('caseEditType') or 'TEXT', 'steps': '',
                    'textDescription': '', 'expectedResult': '', 'description': '',
                    'prerequisite': '', 'tags': c.get('tags') or [],
                    'functionalPriority': prio,
                    '_detailUnavailable': True,
                }
            mod = mod_by_id.get(det.get('moduleId'))
            if mod and mod['id'] != 'root':
                parts = root_path + tuple(mod['path'].strip('/').split('/'))
            else:
                parts = root_path
            module_id = ensure_local_path(s, module_cache, parts)
            priority = det.get('functionalPriority') or 'P2'
            payload = {
                'projectId': PROJECT_ID,
                'templateId': template_id,
                'name': det.get('name') or c.get('name') or '(untitled)',
                'prerequisite': det.get('prerequisite') or '',
                'caseEditType': det.get('caseEditType') or c.get('caseEditType') or 'TEXT',
                'steps': det.get('steps') or '',
                'textDescription': det.get('textDescription') or '',
                'expectedResult': det.get('expectedResult') or '',
                'description': (f"Imported from prod MeterSphere {pname} / case {cid}" + (" (detail unavailable in prod; steps omitted)" if det.get('_detailUnavailable') else "") + "\n\n" + (det.get('description') or '')).strip(),
                'moduleId': module_id,
                'tags': det.get('tags') or [],
                'customFields': ([{'fieldId': local_priority_field, 'value': priority}] if local_priority_field else []),
                'aiCreate': False,
            }
            try:
                r = s.post(LOCAL + '/functional/case/add', files={'request': (None, json.dumps(payload), 'application/json')}, timeout=60)
                j = r.json()
                if r.status_code == 200 and j.get('code') == 100200:
                    lid = j['data']['id'] if isinstance(j['data'], dict) else j['data']
                    state[key] = lid; total_imported += 1
                    if total_imported % 50 == 0:
                        STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1))
                        print(f'[{pname}] imported {idx}/{len(cases)} (new total {total_imported})', flush=True)
                else:
                    total_failed += 1
                    if total_failed <= 10: print(f'  add failed {cid}: {r.status_code} {r.text[:300]}', flush=True)
            except Exception as e:
                total_failed += 1
                if total_failed <= 10: print(f'  add exception {cid}: {e}', flush=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    print(f'DONE imported={total_imported} skipped={total_skipped} failed={total_failed} state={len(state)}', flush=True)

if __name__ == '__main__':
    main()
