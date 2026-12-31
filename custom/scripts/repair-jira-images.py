#!/usr/bin/env python3
"""
Repair zero-byte MeterSphere bug attachments that were synced from Jira Cloud.

Root cause: Jira Cloud attachment download URLs answer with a 303 redirect to
Atlassian Media Storage. The original Jira plugin followed the redirect without
handling it properly and stored 0-byte objects in MinIO. This script re-downloads
the real bytes from Jira and overwrites the existing MinIO objects and DB sizes
without changing bug descriptions or attachment IDs.

Requirements (host): boto3, pymysql, requests
Environment:
  JIRA_EMAIL, JIRA_TOKEN, JIRA_BASE_URL, JIRA_PROJECT_KEY
  MS_DB_HOST, MS_DB_PORT, MS_DB_USER, MS_DB_PASSWORD, MS_DB_NAME
  MS_MINIO_ENDPOINT, MS_MINIO_ACCESS_KEY, MS_MINIO_SECRET_KEY, MS_MINIO_BUCKET
"""
import os
import sys
import time
import mimetypes
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

import boto3
import pymysql
import requests
from botocore.exceptions import ClientError

JIRA_BASE = os.environ.get("JIRA_BASE_URL", "https://dscale.atlassian.net").rstrip("/")
JIRA_EMAIL = os.environ["JIRA_EMAIL"]
JIRA_TOKEN = os.environ["JIRA_TOKEN"]
PROJECT_KEY = os.environ.get("JIRA_PROJECT_KEY", "AVPVQ")
AUTH = (JIRA_EMAIL, JIRA_TOKEN)

DB = dict(
    host=os.environ.get("MS_DB_HOST", "127.0.0.1"),
    port=int(os.environ.get("MS_DB_PORT", "13307")),
    user=os.environ.get("MS_DB_USER", "repair"),
    password=os.environ["MS_DB_PASSWORD"],
    database=os.environ.get("MS_DB_NAME", "test"),
    charset="utf8mb4",
    autocommit=False,
)

MINIO = boto3.client(
    "s3",
    endpoint_url=os.environ.get("MS_MINIO_ENDPOINT", "http://127.0.0.1:19000"),
    aws_access_key_id=os.environ.get("MS_MINIO_ACCESS_KEY", "minioadmin"),
    aws_secret_access_key=os.environ.get("MS_MINIO_SECRET_KEY", "minioadmin"),
    region_name="us-east-1",
    config=boto3.session.Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)
BUCKET = os.environ.get("MS_MINIO_BUCKET", "metersphere")


def jira_get(path, params=None, stream=False, retries=4):
    url = path if path.startswith("http") else JIRA_BASE + path
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, auth=AUTH, params=params, stream=stream,
                             allow_redirects=True, timeout=(15, 180))
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:  # noqa: BLE001
            last = str(e)
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Jira request failed {url}: {last}")


def fetch_all_issue_attachments():
    """Return {issue_key: {filename: {'content': url, 'size': n}}} via v3 search."""
    result = {}
    token = None
    total = 0
    while True:
        params = {
            "jql": f"project = {PROJECT_KEY}",
            "fields": "key,attachment",
            "maxResults": "100",
        }
        if token:
            params["nextPageToken"] = token
        r = jira_get("/rest/api/3/search/jql", params=params)
        data = r.json()
        issues = data.get("issues", [])
        for issue in issues:
            amap = {}
            for a in (issue.get("fields") or {}).get("attachment") or []:
                fn = a.get("filename")
                if fn and a.get("content"):
                    amap[fn] = {"content": a["content"], "size": a.get("size") or 0}
            result[issue["key"]] = amap
        total += len(issues)
        if data.get("isLast", True):
            break
        token = data.get("nextPageToken")
        if not token:
            break
        print(f"  fetched attachment metadata for {total} issues...", flush=True)
    return result


def load_zero_rows(conn):
    sql = """
        SELECT a.id, a.bug_id, a.file_id, a.file_name, b.platform_bug_id
        FROM bug_local_attachment a
        JOIN bug b ON b.id = a.bug_id
        WHERE a.size = 0 AND a.source = 'RICH_TEXT' AND b.platform = 'JIRA'
          AND (
            EXISTS (SELECT 1 FROM bug_custom_field f
                    WHERE f.bug_id = a.bug_id AND f.field_id = 'description'
                      AND f.value LIKE CONCAT('%/', a.file_id, '/false%'))
            OR EXISTS (SELECT 1 FROM bug_content c
                       WHERE c.bug_id = a.bug_id
                         AND c.description LIKE CONCAT('%/', a.file_id, '/false%'))
          )
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def put_minio(key, body, filename):
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    for attempt in range(4):
        try:
            MINIO.put_object(Bucket=BUCKET, Key=key, Body=body, ContentType=ctype)
            return
        except Exception:  # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


def process_bug(rows, attachments):
    """rows: list of tuples (id, bug_id, file_id, file_name, key)."""
    updates = []
    key = rows[0][4]
    amap = attachments.get(key) or {}
    needed = {}
    for _, bug_id, file_id, file_name, _ in rows:
        if not file_name.startswith("JIRA-"):
            continue
        orig = file_name[len("JIRA-"):]
        if orig in needed:
            continue
        meta = amap.get(orig)
        if not meta:
            continue
        needed[orig] = (meta["content"], file_id)
    downloaded = {}
    for orig, (url, _) in needed.items():
        r = jira_get(url, stream=True)
        body = r.content
        if not body:
            print(f"  WARN empty download {key} {orig} from {url}", flush=True)
            continue
        downloaded[orig] = body
    for row_id, bug_id, file_id, file_name, _ in rows:
        if not file_name.startswith("JIRA-"):
            continue
        orig = file_name[len("JIRA-"):]
        body = downloaded.get(orig)
        if body is None:
            continue
        # PROJECT_DIR = project/%s; bug dir = project/{projectId}/bug/{bugId}
        object_key = f"project/100001100001/bug/{bug_id}/{file_id}/{file_name}"
        put_minio(object_key, body, file_name)
        updates.append((len(body), row_id))
    return updates


def main():
    start = time.time()
    conn = pymysql.connect(**DB, cursorclass=pymysql.cursors.DictCursor)
    rows = load_zero_rows(conn)
    # tuples for convenience
    rows = [(r["id"], r["bug_id"], r["file_id"], r["file_name"], r["platform_bug_id"]) for r in rows]
    print(f"zero-byte RICH_TEXT Jira rows: {len(rows)} across {len(set(r[1] for r in rows))} bugs", flush=True)
    if not rows:
        return

    print("Fetching Jira attachment metadata...", flush=True)
    attachments = fetch_all_issue_attachments()
    print(f"attachment metadata loaded for {len(attachments)} Jira issues ({time.time()-start:.1f}s)", flush=True)

    by_bug = {}
    for r in rows:
        by_bug.setdefault(r[1], []).append(r)

    updated = 0
    failed_bugs = []
    done = 0
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = {pool.submit(process_bug, rs, attachments): bug_id for bug_id, rs in by_bug.items()}
        for fut in as_completed(futs):
            bug_id = futs[fut]
            done += 1
            try:
                updates = fut.result()
            except Exception as e:  # noqa: BLE001
                failed_bugs.append((bug_id, str(e)[:200]))
                print(f"  ERROR bug {bug_id}: {e}", flush=True)
                continue
            if updates:
                with conn.cursor() as cur:
                    cur.executemany(
                        "UPDATE bug_local_attachment SET size=%s WHERE id=%s AND size=0",
                        updates,
                    )
                conn.commit()
                updated += len(updates)
            if done % 100 == 0 or done == len(by_bug):
                print(f"progress bugs {done}/{len(by_bug)} rows updated {updated}/{len(rows)} "
                      f"failed_bugs {len(failed_bugs)} elapsed {time.time()-start:.0f}s", flush=True)

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), SUM(size=0), SUM(size>0) FROM bug_local_attachment WHERE source='RICH_TEXT'")
        print("FINAL RICH_TEXT counts (total, zero, nonzero):", cur.fetchone(), flush=True)
        cur.execute("SELECT COUNT(*) FROM bug_local_attachment WHERE source='ATTACHMENT' AND size>0")
        print("ATTACHMENT nonzero:", cur.fetchone(), flush=True)
    print(f"done in {time.time()-start:.0f}s, failed_bugs={len(failed_bugs)}", flush=True)
    if failed_bugs:
        for bug_id, msg in failed_bugs[:20]:
            print("  failed:", bug_id, msg, flush=True)


if __name__ == "__main__":
    main()
