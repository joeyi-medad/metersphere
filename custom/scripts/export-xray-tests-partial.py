#!/usr/bin/env python3
"""
Partial export of Xray Cloud Test issues (Jira issue type Test, id 10191)
from Jira project AVPVQ into a MeterSphere functional-case Excel workbook.

This uses only the Jira REST API token. Xray test steps, parameters, test sets,
test plans and execution history are NOT available through Jira issue fields;
they require Xray Cloud API keys.
"""
import json
import os
import sys
import time
from pathlib import Path

import openpyxl
import requests

JIRA_BASE = os.environ.get("JIRA_BASE_URL", "https://dscale.atlassian.net").rstrip("/")
JIRA_EMAIL = os.environ["JIRA_EMAIL"]
JIRA_TOKEN = os.environ["JIRA_TOKEN"]
JIRA_PROJECT = os.environ.get("JIRA_PROJECT_KEY", "AVPVQ")
ISSUE_TYPE_ID = os.environ.get("XRAY_TEST_ISSUE_TYPE_ID", "10191")
AUTH = (JIRA_EMAIL, JIRA_TOKEN)
OUT_DIR = Path(os.environ.get("OUT_DIR", Path(__file__).resolve().parent.parent / "exports"))
TEMPLATE = Path(os.environ.get("TEMPLATE_PATH", "/tmp/ms-case-template.xlsx"))


def adf_to_text(node):
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(adf_to_text(x) for x in node)
    if not isinstance(node, dict):
        return str(node)
    t = node.get("type")
    if t == "text":
        return node.get("text", "")
    if t == "hardBreak":
        return "\n"
    if t in ("paragraph", "heading", "listItem", "blockquote", "codeBlock", "panel"):
        inner = adf_to_text(node.get("content"))
        if t == "listItem":
            return "- " + inner + "\n"
        return inner + "\n"
    if t in ("bulletList", "orderedList"):
        return adf_to_text(node.get("content"))
    if t == "mediaSingle" or t == "media":
        attrs = node.get("attrs") or {}
        inner = node.get("content") or []
        if inner and isinstance(inner[0], dict):
            attrs = inner[0].get("attrs") or attrs
        name = attrs.get("alt") or attrs.get("title") or attrs.get("name") or "attachment"
        return f"[attachment: {name}]\n"
    if t == "table":
        return adf_to_text(node.get("content"))
    if t in ("tableRow", "tableHeader", "tableCell"):
        return adf_to_text(node.get("content")) + " "
    if t in ("inlineCard", "blockCard"):
        return (node.get("attrs") or {}).get("url", "")
    return adf_to_text(node.get("content"))


def jira_get(path, params=None, retries=4):
    url = path if path.startswith("http") else JIRA_BASE + path
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, auth=AUTH, params=params, timeout=(15, 120))
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:  # noqa: BLE001
            last = str(e)
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Jira request failed {url}: {last}")


def fetch_tests():
    jql = f"project = {JIRA_PROJECT} AND issuetype in ({ISSUE_TYPE_ID})"
    fields = ",".join([
        "key", "summary", "description", "labels", "priority", "components",
        "status", "created", "updated", "reporter", "assignee", "resolution",
        "parent", "issuelinks",
    ])
    tests = []
    token = None
    while True:
        params = {"jql": jql, "fields": fields, "maxResults": "100"}
        if token:
            params["nextPageToken"] = token
        data = jira_get("/rest/api/3/search/jql", params=params).json()
        for issue in data.get("issues", []):
            f = issue.get("fields") or {}
            desc = adf_to_text(f.get("description")).strip()
            tests.append({
                "key": issue["key"],
                "summary": f.get("summary") or "",
                "description": desc,
                "labels": f.get("labels") or [],
                "priority": (f.get("priority") or {}).get("name"),
                "components": [c.get("name") for c in (f.get("components") or []) if c.get("name")],
                "status": (f.get("status") or {}).get("name"),
                "created": f.get("created"),
                "updated": f.get("updated"),
                "reporter": (f.get("reporter") or {}).get("displayName"),
                "assignee": (f.get("assignee") or {}).get("displayName"),
                "resolution": (f.get("resolution") or {}).get("name"),
                "parent": (f.get("parent") or {}).get("key"),
                "issuelinks": [
                    {
                        "type": (l.get("type") or {}).get("name"),
                        "key": ((l.get("outwardIssue") or l.get("inwardIssue") or {}).get("key")),
                    }
                    for l in (f.get("issuelinks") or [])
                ],
            })
        if data.get("isLast", True):
            break
        token = data.get("nextPageToken")
        if not token:
            break
        print(f"  fetched {len(tests)} tests...", flush=True)
    return tests


def build_workbook(tests, template_path, out_path):
    wb = openpyxl.load_workbook(template_path)
    ws = wb.active
    # Keep header, remove sample rows
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)
    for t in tests:
        meta = []
        meta.append(f"Jira Key: {t['key']}")
        meta.append(f"URL: {JIRA_BASE}/browse/{t['key']}")
        if t.get("status"):
            meta.append(f"Status: {t['status']}")
        if t.get("priority"):
            meta.append(f"Priority: {t['priority']}")
        if t.get("labels"):
            meta.append("Labels: " + ", ".join(t["labels"]))
        if t.get("components"):
            meta.append("Components: " + ", ".join(t["components"]))
        if t.get("parent"):
            meta.append(f"Parent: {t['parent']}")
        links = [f"{x['type']}:{x['key']}" for x in t.get("issuelinks", []) if x.get("key")]
        if links:
            meta.append("Links: " + ", ".join(links))
        description_remark = "\n".join(meta)
        if t.get("description"):
            description_remark += "\n\nJira description:\n" + t["description"]
        ws.append([
            f"[{t['key']}] {t['summary']}",
            f"/{JIRA_PROJECT}",
            "Xray,AVPVQ",
            "",
            t.get("description") or "",
            "",
            "TEXT",
            description_remark,
            "",
        ])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Fetching Jira Test issues...", flush=True)
    tests = fetch_tests()
    print(f"fetched {len(tests)} tests", flush=True)
    json_path = OUT_DIR / f"xray-{JIRA_PROJECT.lower()}-tests-partial.json"
    json_path.write_text(json.dumps(tests, ensure_ascii=False, indent=2))
    xlsx_path = OUT_DIR / f"xray-{JIRA_PROJECT.lower()}-tests-partial.xlsx"
    build_workbook(tests, TEMPLATE, xlsx_path)
    print(f"wrote {json_path} ({len(tests)} tests)")
    print(f"wrote {xlsx_path} ({xlsx_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
