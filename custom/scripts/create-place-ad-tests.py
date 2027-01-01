#!/usr/bin/env python3
"""Create MeterSphere functional test cases + test plan from web-auto-test Place Ad specs.

Sources:
  /Users/joeyi/Desktop/git/auto-test/ayshei-auto-test/web-auto-test/tests/listing/place-ad*.spec.ts
  /Users/joeyi/Desktop/git/auto-test/ayshei-auto-test/web-auto-test/tests/place-ad.spec.ts

Creates cases under module Web Auto Test / Place Ad and a test plan named
"Place Ad E2E — Web Auto Test" with all cases associated.
Idempotent: existing cases/plan with the same names are reused.
"""
import json, subprocess, time, uuid
from pathlib import Path
import requests

LOCAL = 'http://localhost:8081'
PROJECT_ID = '100001100001'
PLAN_NAME = 'Place Ad E2E — Web Auto Test'
ROOT_MODULE = ('Web Auto Test', 'Place Ad')

CATEGORIES = [
    ('Jobs & Services', ['Jobs & Services', 'Jobs'], 'job'),
    ('Business & Industrial', ['Business & Industrial', 'Investment', 'Others in Investment'], 'standard'),
    ('Art & Collectibles', ['Art & Collectibles', 'Others in Art & Collectibles'], 'standard'),
    ('Entertainment', ['Entertainment', 'Others in Entertainment'], 'standard'),
    ('Lifestyle', ['Lifestyle', 'Books', 'Fiction'], 'standard'),
    ('Home & Garden', ['Home & Garden', 'Decorations', 'Photo Albums & Frames'], 'standard'),
    ('Properties', ['Properties', 'For Sale', 'Residential Units for Sale'], 'property'),
    ('Electronics', ['Electronics', 'Accessories', 'Cases & Covers'], 'standard'),
]
CAR_CATEGORIES = [('Motors — Cars > Used', 'Used'), ('Motors — Cars > New', 'New')]
DEALER_VERTICALS = [('Motors — Cars > Used', 'Used'), ('Motors — Cars > Export', 'Export')]

def steps(items):
    return json.dumps([
        {'id': str(uuid.uuid4()), 'num': i, 'desc': d, 'result': r, 'actualResult': None, 'executeResult': None}
        for i, (d, r) in enumerate(items, 1)
    ], ensure_ascii=False)

def case(name, submodule, pre, steps_items, priority='P1', tags=None, source='', description=''):
    return {
        'name': name, 'submodule': submodule, 'prerequisite': pre, 'steps': steps(steps_items),
        'priority': priority, 'tags': tags or ['web-auto-test', 'place-ad'],
        'description': f'Auto-generated from {source}\n\n{description}'.strip(),
    }

def build_cases():
    out = []
    # tests/listing/place-ad.spec.ts
    out.append(case(
        'Place Ad E2E — publish Buy & Sell listing and verify under My Listings',
        ('Buy & Sell',),
        'Signed in to SIT marketplace as a valid seller account. SIT frontend is reachable. Each run publishes one real SIT ad.',
        [
            ('Open /place-ad/new and wait for the composer.', 'Heading "Choose the type on your ad" and button-next are visible.'),
            ('Enter a unique title (autoTestAdTitle("QA AUTO AD")) and click Choose manually.', 'All Categories dialog is visible.'),
            ('Select Art & Collectibles > NFTs > Others in NFTs and click Confirm.', 'Category dialog closes.'),
            ('Click Next.', 'URL contains ?step=2 and heading "Media Upload" is visible.'),
            ('Upload generated listing image; enter price 1234, tag qa-automation, description, and location "ayse" (select first option).', 'Image upload completes and all fields accept values.'),
            ('Click Post ad.', 'Success screen with button-go-to-my-listings is visible.'),
            ('Click Go to my listings, select Inactive filter, and search for the created title.', 'Listing title appears under My Listings (inactive / pending review).'),
        ],
        source='tests/listing/place-ad.spec.ts — "publishes an ad and finds it under My Listings"',
        description='Mirrors the main Buy & Sell E2E Playwright test. Title format: AUTO Test QA AUTO AD <YYYY-MM-DD HH:mm:ss> <NNN>.',
    ))
    out.append(case(
        'Place Ad validation — cannot advance without a title',
        ('Validation',),
        'Signed in to SIT marketplace. Composer is reachable.',
        [
            ('Open /place-ad/new and wait for the "Choose the type on your ad" heading.', 'Composer step 1 is visible.'),
            ('If button-next is enabled, click it and wait 2 seconds.', 'Page remains on step=1 / place-ad/new and the title input is still visible.'),
        ],
        priority='P2', source='tests/listing/place-ad.spec.ts — "cannot advance without a title"',
    ))
    out.append(case(
        'Place Ad category picker — can be dismissed without choosing a category',
        ('Validation',),
        'Signed in to SIT marketplace. Composer is reachable.',
        [
            ('Open /place-ad/new and wait for the title input.', 'Title input is visible.'),
            ('Fill a unique title and click button-choose-manually.', 'Category picker dialog opens.'),
            ('Click button-cancel.', 'Dialog closes and the composer remains usable.'),
        ],
        priority='P2', source='tests/listing/place-ad.spec.ts — "category picker can be dismissed without choosing anything"',
    ))
    # tests/place-ad.spec.ts legacy
    out.append(case(
        'Place Ad legacy flow — login, publish ad and verify in My Listings',
        ('Legacy',),
        'SIT frontend account available (jonna.yang@medadholding.com). Test publishes one real SIT ad and pauses at the end for visual inspection.',
        [
            ('Open SIT /login?redirect=%2Fuae%2Fads and sign in with the SIT account.', 'User is logged in and redirected to the marketplace.'),
            ('Open header Place Your Ad -> Add New.', 'Listing composer opens.'),
            ('Fill Listing Name (AUTO TEST - <datetime>), choose Art & Collectibles > NFTs > Others in NFTs, click Next.', 'Step 1 is accepted and step 2 loads.'),
            ('On step 2 upload test-image.jpg, enter Price 2344, Tag "test", and description.', 'Image uploads and fields are populated.'),
            ('Click Post ad; if validation blocks, enter a longer description and click Post ad again.', 'Confirmation screen shows Go to My Listings.'),
            ('Navigate to My Listings (button or direct /uae/ads/my-listings), open Inactive/Pending tab, verify the created title is present.', 'Ad title or listing card is visible under My Listings / Under Review.'),
        ],
        priority='P2', tags=['web-auto-test', 'place-ad', 'legacy'], source='tests/place-ad.spec.ts — "place ad → verify it appears in My Listings"',
        description='Legacy single-file flow kept for reference; newer suite uses tests/listing/place-ad.spec.ts.',
    ))
    # tests/listing/place-ad-categories.spec.ts read-only selection
    for name, path, kind in CATEGORIES:
        out.append(case(
            f'Place Ad category selection — {name} branch accepts its leaf',
            ('Categories', 'Selection'),
            'Signed in to SIT marketplace. Read-only category coverage; no ad is published.',
            [
                ('Open /place-ad/new and wait for heading "Choose the type on your ad".', 'Composer step 1 is visible.'),
                (f'Fill unique title (AUTO Test QA CAT {name} <datetime> <NNN>), click Choose manually and walk {" > ".join(path)}.', 'Each category level is visible and selectable; leaf Confirm is enabled.'),
                ('Confirm the leaf category.', f'Selected category card for "{path[-1]}" is visible under Select category and button-next is enabled.'),
            ],
            priority='P2', tags=['web-auto-test', 'place-ad', 'categories'], source='tests/listing/place-ad-categories.spec.ts',
        ))
    # tests/listing/place-ad-categories-publish.spec.ts
    for name, path, kind in CATEGORIES:
        price_note = 'Jobs ads have no price field; do not fill it.' if kind == 'job' else 'Fill price 1234.'
        if kind == 'property':
            specific = 'Fill category-specific fields: Condition, Warranty No, Property Type, Bedrooms, Bathrooms, Area 1200, Building Name.'
        elif kind == 'job':
            specific = 'Fill category-specific fields: Condition, Warranty No, Job Type, and employment type Full Time.'
        else:
            specific = 'Fill category-specific fields: Condition and Warranty No.'
        out.append(case(
            f'Place Ad publish category — {name}',
            ('Categories', 'Publish'),
            'Signed in to SIT marketplace. Each run publishes one real SIT ad.',
            [
                ('Open /place-ad/new, wait for the heading, fill unique title (AUTO Test QA CAT <category> ...), choose category manually and confirm the leaf.', f'Category {" > ".join(path)} is selected and button-next is enabled.'),
                ('Click Next.', 'URL contains ?step=2 and Media Upload is visible.'),
                (f'Upload generated listing image. {price_note} Set location to "ayse" and select the first option. {specific} Fill rich-text description if present.', 'All required fields are populated and Post ad is enabled.'),
                ('Click Post ad (retry up to 4 times if autosave re-render drops the click).', 'Success screen with button-go-to-my-listings becomes visible.'),
            ],
            priority='P1' if kind != 'standard' else 'P2', tags=['web-auto-test', 'place-ad', 'categories'], source='tests/listing/place-ad-categories-publish.spec.ts',
        ))
    # tests/listing/place-ad-cars.spec.ts
    for label, leaf in CAR_CATEGORIES:
        out.append(case(
            f'Place Ad Motors customer — publish car ad under {label}',
            ('Motors', 'Customer'),
            'Signed in to SIT marketplace as a normal account. Creates a Motors draft then publishes one real SIT car ad.',
            [
                (f'Open /uae/ads and create a Motors draft for category "{label}" (POST /v3/catalogs/drafts) with title AUTO Test QA CAR {leaf} <datetime> <NNN>.', 'Draft id is returned.'),
                ('Open /place-ad/{draftId}.', 'URL contains ?step=2; Media Upload and Vehicle Identification Number (VIN) are visible.'),
                ('Upload generated car image; choose Make & Model Toyota Camry, Year 2021, first available Trim, Gasoline, GCC, Automatic, Sedan; select Warranty No.', 'Dependent trim/cylinders fields resolve and required radios are selected.'),
                ('Fill Kilometers 45000 if the field is shown, Price 75000, description, and location "ayse" (first option).', 'All car form fields are populated.'),
                ('Click Post ad.', 'Car ad is posted successfully and confirmation screen is shown.'),
            ],
            source='tests/listing/place-ad-cars.spec.ts',
        ))
    # tests/listing/place-ad-cars-dealer.spec.ts
    for label, leaf in DEALER_VERTICALS:
        out.append(case(
            f'Place Ad Motors dealer — publish car ad under {label}',
            ('Motors', 'Dealer'),
            'Signed in as configured car-dealer account (CAR_DEALER_EMAIL / CAR_DEALER_PASSWORD). Phone must be verified; showroom address is added/reused by the test. Publishes one real SIT car ad.',
            [
                ('Open /uae/ads and ensure the dealer account phone is verified.', 'Dealer can access the Motors composer.'),
                (f'Open /place-ad/new?step=1, enter title AUTO Test QA DEALER CAR {leaf} <datetime> <NNN>, select vertical "{leaf}", select first staff member phone, click Next.', 'Step 2 loads with Media Upload and VIN head ing visible.'),
                ('Upload 3 distinct generated photos.', 'Main Image appears 3 times and "Minimum 3 images required" is hidden.'),
                ('Fill Toyota Camry, Year 2021, first available Trim, GCC, Sedan, Gasoline, Automatic, Warranty No, Exterior Color, Car Condition, Insured?, description and price.', 'All dealer car required fields are filled.'),
                ('Advance to dealer location step, ensure showroom location exists, and submit the car ad.', 'Dealer car ad is posted successfully.'),
            ],
            source='tests/listing/place-ad-cars-dealer.spec.ts',
        ))
    return out

def db(sql):
    p = subprocess.run(['docker', 'exec', 'metersphere', 'mysql', '-h127.0.0.1', '-uroot', '-p111111', '-N', '-B', 'test', '-e', sql], capture_output=True, text=True)
    if p.returncode != 0: raise RuntimeError(p.stderr)
    return p.stdout.strip()

def login():
    s = requests.Session(); r = s.post(LOCAL + '/login', json={'username': 'admin', 'password': 'metersphere'}, timeout=30); r.raise_for_status()
    d = r.json()['data']; s.headers.update({'X-AUTH-TOKEN': d['sessionId'], 'CSRF-TOKEN': d['csrfToken']}); return s

def flatten_local(nodes, parent=()):
    m = {}
    for n in nodes or []:
        if n.get('id') == 'root' and n.get('name') == 'Unplanned case': continue
        parts = parent + (n['name'],); m[parts] = n['id']; m.update(flatten_local(n.get('children') or [], parts))
    return m

def ensure_module(s, cache, parts):
    parent = 'NONE'
    for i in range(len(parts)):
        key = tuple(parts[:i+1])
        if key in cache: parent = cache[key]; continue
        r = s.post(LOCAL + '/functional/case/module/add', json={'projectId': PROJECT_ID, 'name': parts[i], 'parentId': parent}, timeout=30).json()
        if r.get('code') != 100200: raise RuntimeError(f'module add failed {key}: {r}')
        parent = r['data']; cache[key] = parent
    return parent

def main():
    s = login()
    tmpl = s.get(LOCAL + '/functional/case/default/template/field/' + PROJECT_ID).json()['data']
    template_id = tmpl['id']
    prio_field = next((f['fieldId'] for f in tmpl.get('customFields') or [] if f.get('internalFieldKey') == 'functional_priority' or f.get('fieldName') == 'Case Priority'), None)
    cache = flatten_local(s.get(LOCAL + '/functional/case/module/tree/' + PROJECT_ID).json()['data'])
    root_id = ensure_module(s, cache, ROOT_MODULE)
    # existing cases under this module subtree
    def subtree_ids(nodes, target):
        for n in nodes:
            if n['id'] == target:
                ids = [n['id']]
                for c in n.get('children') or []: ids += subtree_ids([c], c['id'])
                return ids
            x = subtree_ids(n.get('children') or [], target)
            if x: return x
        return []
    tree = s.get(LOCAL + '/functional/case/module/tree/' + PROJECT_ID).json()['data']
    sub_ids = subtree_ids(tree, root_id)
    existing = {}
    cur = 1
    while True:
        r = s.post(LOCAL + '/functional/case/page', json={'projectId': PROJECT_ID, 'moduleIds': sub_ids, 'current': cur, 'pageSize': 500}).json()['data']
        for item in r.get('list') or []: existing[item['name']] = item['id']
        if len(existing) >= r.get('total', 0) or not r.get('list'): break
        cur += 1
    print('existing Place Ad cases:', len(existing))
    cases = build_cases()
    created = 0; case_ids = []
    for c in cases:
        if c['name'] in existing:
            case_ids.append(existing[c['name']]); print('skip existing:', c['name']); continue
        mod_id = ensure_module(s, cache, ROOT_MODULE + c['submodule'])
        payload = {
            'projectId': PROJECT_ID, 'templateId': template_id, 'name': c['name'],
            'prerequisite': c['prerequisite'], 'caseEditType': 'STEP', 'steps': c['steps'],
            'textDescription': '', 'expectedResult': '', 'description': c['description'],
            'moduleId': mod_id, 'tags': c['tags'],
            'customFields': ([{'fieldId': prio_field, 'value': c['priority']}] if prio_field else []),
            'aiCreate': False,
        }
        r = s.post(LOCAL + '/functional/case/add', files={'request': (None, json.dumps(payload), 'application/json')}, timeout=60).json()
        if r.get('code') != 100200: raise RuntimeError(f"add failed {c['name']}: {r}")
        lid = r['data']['id'] if isinstance(r['data'], dict) else r['data']
        case_ids.append(lid); existing[c['name']] = lid; created += 1
        print('created:', c['name'], '->', lid)
    print('new cases created:', created, 'total mapped:', len(case_ids))
    # Find or create plan
    plans = s.post(LOCAL + '/test-plan/page', json={'projectId': PROJECT_ID, 'current': 1, 'pageSize': 100, 'type': 'TEST_PLAN'}).json()['data']['list']
    plan = next((p for p in plans if p['name'] == PLAN_NAME), None)
    if plan:
        plan_id = plan['id']; print('reuse plan:', plan_id)
    else:
        req = {
            'projectId': PROJECT_ID, 'groupId': 'NONE', 'moduleId': 'root', 'name': PLAN_NAME,
            'description': 'E2E place-ad test cases generated from ayshei-auto-test/web-auto-test Playwright specs. Covers Buy & Sell publish, composer validation, 8 marketplace categories, Motors customer and dealer car ads, and legacy flow.',
            'automaticStatusUpdate': False, 'repeatCase': False, 'passThreshold': 100, 'type': 'TEST_PLAN',
        }
        r = s.post(LOCAL + '/test-plan/add', json=req, timeout=30).json()
        print('plan add resp code:', r.get('code'))
        if r.get('code') != 100200: raise RuntimeError(f"plan add failed: {r}")
        plan_id = r['data']['id'] if isinstance(r['data'], dict) else r['data']
        print('created plan:', plan_id)
    # Find default functional collection
    coll = db(f"SELECT id FROM test_plan_collection WHERE test_plan_id='{plan_id}' AND type='FUNCTIONAL' AND parent_id<>'NONE' LIMIT 1;")
    if not coll:
        # create default functional collection via DB if plan add did not
        root_coll = db(f"SELECT id FROM test_plan_collection WHERE test_plan_id='{plan_id}' AND type='FUNCTIONAL' AND parent_id='NONE' LIMIT 1;")
        if not root_coll: raise RuntimeError('no functional collection root')
        coll = str(int(time.time()*1000)*1000 + 1)
        now = int(time.time()*1000)
        db(f"INSERT INTO test_plan_collection (id,test_plan_id,parent_id,name,type,execute_method,extended,grouped,environment_id,test_resource_pool_id,retry_on_fail,create_user,create_time,pos) VALUES ('{coll}','{plan_id}','{root_coll}','test_plan_default_functional_collection_name','FUNCTIONAL','SERIAL',b'0',b'0','NONE','{PROJECT_ID}',b'0','admin',{now},4096);")
    print('functional collection:', coll)
    # Replace associations only for this plan (safe; plan owned by this script)
    db(f"DELETE FROM test_plan_functional_case WHERE test_plan_id='{plan_id}';")
    now = int(time.time()*1000)
    for idx, lid in enumerate(case_ids, 1):
        row_id = str(int(time.time()*1000)*1000 + idx)
        db(f"INSERT INTO test_plan_functional_case (id,test_plan_id,functional_case_id,create_time,create_user,last_exec_result,pos,test_plan_collection_id) VALUES ('{row_id}','{plan_id}','{lid}',{now},'admin','PENDING',{idx*4096},'{coll}');")
    print('DONE plan_id=', plan_id, 'cases=', len(case_ids), 'module_id=', root_id)

if __name__ == '__main__':
    main()
