package io.metersphere.plan.controller;

import io.metersphere.plan.mapper.XrayBoardMapper;
import io.metersphere.sdk.constants.PermissionConstants;
import jakarta.annotation.Resource;
import org.apache.commons.lang3.StringUtils;
import org.apache.shiro.authz.annotation.RequiresPermissions;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/xray-board")
public class XrayBoardController {

    @Resource
    private XrayBoardMapper xrayBoardMapper;

    @GetMapping("/overview")
    @RequiresPermissions(PermissionConstants.TEST_PLAN_READ)
    public Map<String, Object> overview(@RequestParam("projectId") String projectId,
                                        @RequestParam(value = "planId", required = false) String planId) {
        List<Map<String, Object>> plans = xrayBoardMapper.selectPlanSummaries(projectId);
        for (Map<String, Object> plan : plans) {
            long total = asLong(plan.get("total"));
            long passed = asLong(plan.get("passed"));
            long failed = asLong(plan.get("failed"));
            long blocked = asLong(plan.get("blocked"));
            long notRun = asLong(plan.get("notRun"));
            plan.put("total", total);
            plan.put("passed", passed);
            plan.put("failed", failed);
            plan.put("blocked", blocked);
            plan.put("notRun", notRun);
            plan.put("passRate", total > 0 ? Math.round(passed * 1000.0 / total) / 10.0 : 0);
            String text = (String.valueOf(plan.get("name")) + " " + String.valueOf(plan.get("description"))).toLowerCase();
            plan.put("isDemo", text.contains("demo") || text.contains("sample"));
        }

        Map<String, Object> selected = null;
        if (StringUtils.isNotBlank(planId)) {
            for (Map<String, Object> plan : plans) {
                if (StringUtils.equals(planId, String.valueOf(plan.get("id")))) {
                    selected = plan;
                    break;
                }
            }
        }
        if (selected == null && !plans.isEmpty()) {
            selected = plans.get(0);
        }

        List<Map<String, Object>> cases = new ArrayList<>();
        List<Map<String, Object>> moduleBreakdown = new ArrayList<>();
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("total", 0L);
        summary.put("passed", 0L);
        summary.put("failed", 0L);
        summary.put("blocked", 0L);
        summary.put("notRun", 0L);
        summary.put("passRate", 0.0);

        if (selected != null) {
            cases = xrayBoardMapper.selectPlanCases(String.valueOf(selected.get("id")));
            Map<String, String> moduleNames = new HashMap<>();
            for (Map<String, Object> module : xrayBoardMapper.selectModules(projectId)) {
                moduleNames.put(String.valueOf(module.get("id")), String.valueOf(module.get("name")));
            }
            Map<String, Map<String, Object>> byModule = new HashMap<>();
            long total = 0, passed = 0, failed = 0, blocked = 0, notRun = 0;
            for (Map<String, Object> item : cases) {
                String status = normalizeStatus(item.get("status"));
                item.put("status", status);
                String moduleId = String.valueOf(item.get("moduleId"));
                String moduleName = moduleNames.getOrDefault(moduleId, "Unassigned");
                item.put("moduleName", moduleName);
                Map<String, Object> bucket = byModule.computeIfAbsent(moduleId, key -> {
                    Map<String, Object> b = new LinkedHashMap<>();
                    b.put("moduleId", moduleId);
                    b.put("moduleName", moduleName);
                    b.put("total", 0L);
                    b.put("passed", 0L);
                    b.put("failed", 0L);
                    b.put("blocked", 0L);
                    b.put("notRun", 0L);
                    return b;
                });
                total++;
                bucket.put("total", asLong(bucket.get("total")) + 1);
                switch (status) {
                    case "PASSED" -> { passed++; bucket.put("passed", asLong(bucket.get("passed")) + 1); }
                    case "FAILED" -> { failed++; bucket.put("failed", asLong(bucket.get("failed")) + 1); }
                    case "BLOCKED" -> { blocked++; bucket.put("blocked", asLong(bucket.get("blocked")) + 1); }
                    default -> { notRun++; bucket.put("notRun", asLong(bucket.get("notRun")) + 1); }
                }
            }
            summary.put("total", total);
            summary.put("passed", passed);
            summary.put("failed", failed);
            summary.put("blocked", blocked);
            summary.put("notRun", notRun);
            summary.put("passRate", total > 0 ? Math.round(passed * 1000.0 / total) / 10.0 : 0.0);
            moduleBreakdown = new ArrayList<>(byModule.values());
            moduleBreakdown.sort(Comparator.comparing((Map<String, Object> m) -> -asLong(m.get("total"))).thenComparing(m -> String.valueOf(m.get("moduleName"))));
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("plans", plans);
        result.put("selectedPlan", selected);
        result.put("summary", summary);
        result.put("cases", cases);
        result.put("moduleBreakdown", moduleBreakdown);
        return result;
    }

    private String normalizeStatus(Object raw) {
        if (raw == null) {
            return "NOT_RUN";
        }
        String status = String.valueOf(raw).toUpperCase();
        if (status.equals("SUCCESS") || status.equals("PASS") || status.equals("PASSED")) {
            return "PASSED";
        }
        if (status.equals("ERROR") || status.equals("FAIL") || status.equals("FAILED") || status.equals("FAKE_ERROR")) {
            return "FAILED";
        }
        if (status.equals("BLOCKED")) {
            return "BLOCKED";
        }
        return "NOT_RUN";
    }

    private long asLong(Object value) {
        if (value instanceof Number number) {
            return number.longValue();
        }
        return value == null ? 0L : Long.parseLong(String.valueOf(value));
    }
}
