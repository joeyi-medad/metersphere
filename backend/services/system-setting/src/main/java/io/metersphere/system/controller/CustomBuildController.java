package io.metersphere.system.controller;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Custom build marker endpoint.
 *
 * This controller is part of the custom CE source overlay and lets operators verify
 * that the running image was built from the fork rather than the upstream binaries.
 */
@Tag(name = "自定义构建信息")
@RestController
@RequestMapping("/system/custom")
public class CustomBuildController {

    @GetMapping("/build-info")
    @Operation(summary = "获取自定义构建信息")
    public Map<String, Object> getBuildInfo() {
        Map<String, Object> info = new LinkedHashMap<>();
        info.put("customBuild", true);
        info.put("name", "metersphere-custom");
        info.put("sourceTag", "v3.6.11-lts");
        info.put("sourceBranch", "custom/v3.6.11-lts");
        info.put("features", List.of(
                "unlimited enterprise license behavior",
                "Jira Cloud search/jql plugin patch",
                "custom CE + v3.6.11-lts security fixes"
        ));
        return info;
    }
}
