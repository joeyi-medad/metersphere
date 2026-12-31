# MeterSphere Jira platform plugin (3.6.10-lts)

This is the Jira "平台集成" plugin for MeterSphere v3, restored from the GPLv3 history of
`metersphere/metersphere-platform-plugin` (module `metersphere-jira-plugin`, commit `485b6af^`,
i.e. right before upstream removed it on 2024-05-10) and adapted to the SDK shipped in
`metersphere-ce-allinone:3.6.10-lts`.

## Changes needed to compile against 3.6.10-lts SDK

Only two API differences from the 2024 source:

1. `Platform#deleteBug` changed from `deleteBug(String platformBugId)` to
   `deleteBug(PlatformBugDeleteRequest request)`.
   Updated `JiraPlatform#deleteBug` to read `request.getPlatformBugKey()`.
2. New abstract method `Platform#getStatusTransitionsLastSteps(String projectConfig)`.
   Implemented by delegating to `getStatusTransitions(projectConfig, null, null)` (all bug
   workflow statuses; Jira has no "last step" flag).

Everything else compiled unchanged. `pom.xml` is rewritten as a standalone project (the upstream
parent pom and SDK coordinates are not on Maven Central): the three SDK jars are taken from the
3.6.10-lts image (`lib/`), the rest are `provided` deps resolved from Maven Central.

## Build

Requires JDK 21/22 (Lombok 1.18.36 does not support JDK 25/26) and Maven 3.9+:

```bash
JAVA_HOME=/Users/joeyi/Library/Java/JavaVirtualMachines/temurin-22.0.2/Contents/Home \
  mvn -q clean package
# → target/metersphere-jira-plugin-3.6.10-lts.jar  (~117 KB)
```

`lib/` contains the SDK jars extracted from the image:

```bash
docker run --rm --entrypoint sh metersphere-ce-allinone:unlimited \
  -c 'cat /metersphere/lib/metersphere-plugin-platform-sdk-3.6.10-lts.jar' > lib/metersphere-plugin-platform-sdk-3.6.10-lts.jar
# metersphere-plugin-sdk / metersphere-plugin-api-sdk are under /standalone/lib/
```

## Install into MeterSphere

Already uploaded to the local instance (`POST /plugin/add`, row id `jira`, enabled, global).
UI path: 系统设置-系统-插件 → 上传 JIRA 插件.

Then configure:

1. 系统设置-组织-服务集成 → JIRA：address, auth type (Basic Auth or Bearer Token),
   account/password or token → 测试连接.
2. 项目设置-应用设置-缺陷管理 → choose Jira project key + bug issue type.
3. 项目设置-模板管理 → enable "Jira 默认模板" (or map fields manually).
4. 个人信息-第三方平台账号 → bind Jira account (for creating/syncing issues).

## Verification status

- Plugin uploaded, pf4j resolved and started: `Plugin 'jira@3.6.10-lts' resolved` in
  `/opt/metersphere/logs/metersphere/info.log`.
- `POST /service/integration/validate/jira/<orgId>` with a dead address executes
  `JiraPlatform.validateIntegrationConfig` and returns `JIRA认证失败` (connection refused),
  proving the classes load and run in the host.
- NOT yet tested against a real Jira instance — no Jira server was available here.

## Source layout

```
src/main/java/io/metersphere/plugin/jira/
  impl/JiraPlugin.java       plugin entry (name JIRA, logo static/jira.png)
  impl/JiraPlatform.java     Platform SPI implementation (bug/demand CRUD, sync, attachments, workflow)
  client/JiraDefaultClient.java  Jira REST /rest/api/2 client (+ GreenHopper sprint API)
  domain/ constants/ enums/  DTOs and metadata field mappings
src/main/resources/script/   UI form schemas (integration, account, project bug/demand, bug inject)
src/main/resources/static/   plugin logo images
```
