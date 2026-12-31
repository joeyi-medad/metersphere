# MeterSphere Customization Bundle

This folder in the fork stores the reproducible customization materials:
root `README.md` in the local `metersphere-custom` folder documents the full build,
scripts, Jira plugin source patch, frontend overlay, and Docker image recipe.
Production exports and `.env` secrets are intentionally NOT committed.

# MeterSphere Custom Enterprise Build (v3.6.11-lts)

This folder contains the custom MeterSphere build based on the fork
`joeyi-medad/metersphere`.

- Source branch pushed: `custom/v3.6.11-lts` (based on upstream tag `v3.6.11-lts`, commit `8b83108f`)
- Backend: CE source built from the fork with Maven (`-Drevision=3.6.11-lts`)
- Patched license jar: `general-xpack-impl-3.6.11-lts.jar` for unlimited enterprise behavior
- Frontend: built from the forked Vue/Vite source (`npm install`/`npm ci` + `npm run build`) and overlaid as a complete `static` bundle
- Plugins: patched Jira plugin (Jira Cloud search/JQL + Jira wiki markup to HTML renderer) + protocol/other plugins baked into the image
- Data: reuses the existing external MeterSphere volumes

## What changed from v3.6.10-lts to v3.6.11-lts

Upstream `v3.6.10-lts..v3.6.11-lts` is **58 commits / 564 changed files**. The release
contains mostly security and authorization fixes:

- Interface signature verification bypass fix
- Stronger login RSA keys and CSRF tokens bound to sessions
- Privilege escalation fixes: project admin → system admin, org admin → system
  permissions/RCE, cross-project/org resource ownership checks
- File download/preview authorization and local file read fixes
- Resource pool SSRF/authorization and cluster token signing fixes
- API document/report share access checks, SQL injection fixes, mock-server path parsing
- Async export worker thread leak fix
- Defect fixes: Python 3 script environment parameter update, test plan bug-count filter
  batch operations
- Dependency upgrades: Spring Boot 3.5.16, Shiro 3.0.2, Redisson 4.8.0, Commons,
  XStream, and frontend i18n tooling

The custom build applies the upstream `v3.6.11-lts` code directly instead of
cherry-picking individual security patches, so the fixes ship together.

## Folder layout

| Path | Purpose |
| --- | --- |
| `source/` | Forked CE source; branch `custom/v3.6.11-lts` |
| `customizations/custom-source-3.6.11.patch` | Custom CE/frontend diff against `v3.6.11-lts` |
| `customizations/ce/` | Snapshot of custom `CustomBuildController.java` |
| `customizations/frontend/index.html` | Snapshot of custom frontend entry |
| `customizations/plugins/jira-plugin/` | Patched Jira Cloud plugin source and jar |
| `plugins/protocol-plugins/` | Downloaded protocol plugin jars |
| `plugins/other-plugins/` | Downloaded platform/JDBC plugin jars |
| `image-3.6.11/` | Docker build context for v3.6.11: overlay, libs, patched xpack jar, plugins, metadata, built frontend `static/` |
| `image/` | Previous v3.6.10 Docker build context (kept) |
| `upgrade/v3.6.11/` | v3.6.11 xpack jar patch inputs/outputs |
| `backup/metersphere-db-before-3.6.11.sql.gz` | DB backup taken before upgrading local instance |
| `docker-compose.yml` | Runs `metersphere-ce-allinone:custom-3.6.11-lts` with existing volumes |
| `dist/` | Exported arm64 and amd64 image tars + SHA-256 |
| `VERIFICATION-3.6.11.md` | Local upgrade verification record |

## Images

| Architecture | Local tag | Exported tar |
| --- | --- | --- |
| `linux/arm64` | `metersphere-ce-allinone:custom-3.6.11-lts` | `dist/metersphere-ce-allinone-custom-3.6.11-lts-arm64.tar` |
| `linux/amd64` | `metersphere-ce-allinone:custom-3.6.11-lts-amd64` | `dist/metersphere-ce-allinone-custom-3.6.11-lts-amd64.tar` |

SHA-256 files are next to each tar. The amd64 image is for standard x86 servers.
On the target server:

```bash
docker load -i metersphere-ce-allinone-custom-3.6.11-lts-amd64.tar
docker image inspect metersphere-ce-allinone:custom-3.6.11-lts-amd64 --format '{{.Architecture}}'
# expected: amd64

# tag it as the compose image name, or set the image in your compose file
docker tag metersphere-ce-allinone:custom-3.6.11-lts-amd64 metersphere-ce-allinone:custom-3.6.11-lts
docker compose up -d
```

If your compose file starts `metersphere-ce-allinone:custom-3.6.11-lts`, either keep the
tag above or replace the image name with `...:custom-3.6.11-lts-amd64`.

## Local run

The current local container is already running on `http://localhost:8081`:

```bash
cd /Users/joeyi/Desktop/Metersphere/metersphere-custom
docker compose ps
```

## Rebuild

```bash
cd /Users/joeyi/Desktop/Metersphere/metersphere-custom
./scripts/build.sh
./scripts/start-custom.sh
```

`scripts/build.sh` defaults to `MS_VERSION=3.6.11-lts` and
`MS_IMAGE_DIR=$ROOT/image-3.6.11`. For the amd64 image:

```bash
MS_VERSION=3.6.11-lts MS_BASE_IMAGE=metersphere/metersphere-ce-allinone:v3.6.11-lts-amd64 \
  ./scripts/build.sh
docker buildx build --platform linux/amd64 \
  --build-arg BASE_IMAGE=metersphere/metersphere-ce-allinone:v3.6.11-lts-amd64 \
  -t metersphere-ce-allinone:custom-3.6.11-lts-amd64 --load image-3.6.11
```

## Notes

- The frontend is built from the fork's `frontend/` Vue/Vite source. `scripts/build.sh`
  installs dependencies when `node_modules` is absent, runs `npm run build`, copies
  `frontend/dist` into `image-3.6.11/static/`, and the image replaces `/metersphere/static`
  with that complete bundle. Set `MS_SKIP_FRONTEND=1` to reuse the existing built static files.
- Jira bug detail: enable the Jira default bug template with
  `./scripts/enable-jira-bug-template.sh` (defaults to `localhost:8081`, project `100001100001`),
  then run a full bug sync. Existing Jira bugs are migrated to the Jira template on the next
  sync, and Jira wiki markup in descriptions/custom fields is converted to HTML for MeterSphere's
  rich-text viewer.
- The image keeps the all-in-one MariaDB, Redis, Kafka and MinIO layout inside one
  container; data remains under the reused external volumes.
- The Jira plugin jar is the patched `jira@3.6.10-lts` build (Jira Cloud search/JQL fix +
  `JiraWikiRenderer`); it loads and starts on v3.6.11 (platform SDK unchanged). Existing
  Jira integration, bugs and Story links remain intact. Jira Stories are still link-only
  summaries in MeterSphere; full Jira-style Story detail would require a separate feature.
- Jira Cloud attachment fix (2026-12-31): `JiraDefaultClient.getAttachmentContent` now follows
  Jira's 303 redirect to Atlassian Media Storage without leaking the Jira Authorization header,
  and `JiraPlatform` converts REST v3 ADF descriptions/media nodes into MeterSphere HTML.
  `BugAttachmentService` refreshes zero-byte local attachments on sync.
- Bug list default sort is `create_time desc` (backend `BugController.page`, frontend
  `useTable` default sorter).
- `scripts/repair-jira-images.py` repairs already-synced zero-byte rich-text images directly
  against Jira, MinIO and MySQL (use only if an existing instance still has 0-byte previews).

## Custom Xray-like Testing Board

- Route: `http://localhost:8081/xray-board/index` (left menu: **Xray Board**).
- Backend endpoint: `GET /xray-board/overview?projectId=<id>&planId=<optional plan id>` in
  `backend/services/test-plan/.../XrayBoardController.java` + `XrayBoardMapper.java`.
- Frontend: `frontend/src/views/xray-board/index.vue`, API `frontend/src/api/modules/xrayBoard.ts`,
  route `frontend/src/router/routes/modules/xrayBoard.ts`.
- Shows per-plan pass/fail/blocked/not-run counts, pass-rate donut, stacked progress bar, status by
  module, searchable/filterable test-case table, and a plan selector.
- Demo data: `scripts/create-xray-demo-plan.py` creates plan
  **“AVPVQ Xray Demo Board (sample data)”** (id `1807000000000000001`) with the 1628 already-imported
  AVPVQ cases and deterministic **sample** statuses (1136 passed, 192 failed, 122 blocked, 178 not run).
  The page displays a yellow `DEMO DATA` banner and these statuses are not real test results.
  Existing plans/cases (including `v1.0版本发布计划`) are untouched.
- Real execution data: run tests in a MeterSphere test plan or import Xray executions with an Xray API
  key; the board reads `test_plan_functional_case.last_exec_result` directly.
