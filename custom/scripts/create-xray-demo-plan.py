#!/usr/bin/env python3
"""Create a clearly-labelled demo test plan for the custom Xray-like board.

Associates the previously imported AVPVQ functional cases with a new test plan and
assigns deterministic SAMPLE execution statuses (about 70% pass / 12% fail /
7% blocked / 11% not run). It does not modify existing test plans or cases.
Safe to re-run: it replaces only the demo plan with DEMO_PLAN_ID.
"""
import subprocess, hashlib, time, sys

DEMO_PLAN_ID = "1807000000000000001"
ROOT_COLLECTION_ID = "1807000000000000002"
FUNC_COLLECTION_ID = "1807000000000000003"
PROJECT_ID = "100001100001"
PLAN_NAME = "AVPVQ Xray Demo Board (sample data)"
PLAN_DESC = "Demo plan generated for Xray-like board demonstration using imported AVPVQ tests. Sample execution statuses are NOT real test results."

def q(sql):
    p = subprocess.run(["docker", "exec", "metersphere", "mysql", "-h127.0.0.1", "-uroot", "-p111111", "-N", "-B", "test", "-e", sql], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(p.stderr)
    return p.stdout

def esc(s):
    return s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "")

rows = q(f"SELECT id,name FROM functional_case WHERE project_id='{PROJECT_ID}' AND deleted=0 AND name LIKE '[AVPVQ-%' ORDER BY id;").strip().splitlines()
cases = [line.split("\t", 1) for line in rows if "\t" in line]
print("AVPVQ cases:", len(cases))
if not cases:
    raise SystemExit("No imported AVPVQ cases found")

now = int(time.time() * 1000)
lines = ["SET sql_mode='NO_AUTO_VALUE_ON_ZERO';", "START TRANSACTION;"]
# remove previous demo plan only
lines.append(f"DELETE FROM test_plan_functional_case WHERE test_plan_id='{DEMO_PLAN_ID}';")
lines.append(f"DELETE FROM test_plan_collection WHERE test_plan_id='{DEMO_PLAN_ID}';")
lines.append(f"DELETE FROM test_plan WHERE id='{DEMO_PLAN_ID}';")
lines.append(f"INSERT INTO test_plan (id,num,project_id,group_id,module_id,name,status,type,tags,create_time,create_user,update_time,update_user,description,pos) VALUES ('{DEMO_PLAN_ID}',2,'{PROJECT_ID}','NONE','root','{esc(PLAN_NAME)}','NOT_ARCHIVED','TEST_PLAN','[]',{now},'admin',{now},'admin','{esc(PLAN_DESC)}',8192);")
for cid, cname, name, pos in [(ROOT_COLLECTION_ID, "test_case", "test_case", 4096), (FUNC_COLLECTION_ID, "test_plan_default_functional_collection_name", "test_plan_default_functional_collection_name", 4096)]:
    parent = "NONE" if cid == ROOT_COLLECTION_ID else ROOT_COLLECTION_ID
    lines.append(f"INSERT INTO test_plan_collection (id,test_plan_id,parent_id,name,type,execute_method,extended,grouped,environment_id,test_resource_pool_id,retry_on_fail,create_user,create_time,pos) VALUES ('{cid}','{DEMO_PLAN_ID}','{parent}','{name}','FUNCTIONAL','SERIAL',b'0',b'0','NONE','{PROJECT_ID}',b'0','admin',{now},{pos});")

counts = {"SUCCESS": 0, "ERROR": 0, "BLOCKED": 0, "PENDING": 0}
for idx, (cid, cname) in enumerate(cases, 1):
    h = int(hashlib.sha256(cid.encode()).hexdigest()[:8], 16) % 100
    if h < 70:
        status = "SUCCESS"
    elif h < 82:
        status = "ERROR"
    elif h < 89:
        status = "BLOCKED"
    else:
        status = "PENDING"
    counts[status] += 1
    row_id = str(1807001000000000000 + idx)
    last_exec = "NULL" if status == "PENDING" else str(now - (idx % 30) * 86400000 - (idx % 12) * 3600000)
    exec_user = "NULL" if status == "PENDING" else "'admin'"
    lines.append(f"INSERT INTO test_plan_functional_case (id,test_plan_id,functional_case_id,create_time,create_user,execute_user,last_exec_time,last_exec_result,pos,test_plan_collection_id) VALUES ('{row_id}','{DEMO_PLAN_ID}','{cid}',{now},'admin',{exec_user},{last_exec},'{status}',{idx*4096},'{FUNC_COLLECTION_ID}');")
lines.append("COMMIT;")
sql = "\n".join(lines) + "\n"
path = "/tmp/ms-xray-demo-plan.sql"
open(path, "w").write(sql)
p = subprocess.run(["docker", "exec", "-i", "metersphere", "mysql", "-h127.0.0.1", "-uroot", "-p111111", "test"], input=sql, text=True, capture_output=True)
if p.returncode != 0:
    raise SystemExit(p.stderr)
print("Demo plan created:", DEMO_PLAN_ID)
print("Status counts:", counts)
print(q(f"SELECT name,num,description FROM test_plan WHERE id='{DEMO_PLAN_ID}';"))
print(q(f"SELECT last_exec_result,COUNT(*) FROM test_plan_functional_case WHERE test_plan_id='{DEMO_PLAN_ID}' GROUP BY last_exec_result;"))
