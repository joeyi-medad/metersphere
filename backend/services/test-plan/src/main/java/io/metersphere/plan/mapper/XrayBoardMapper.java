package io.metersphere.plan.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

@Mapper
public interface XrayBoardMapper {

    @Select("""
            SELECT tp.id AS id,
                   tp.name AS name,
                   tp.num AS num,
                   tp.description AS description,
                   tp.create_time AS createTime,
                   COALESCE(s.total, 0) AS total,
                   COALESCE(s.passed, 0) AS passed,
                   COALESCE(s.failed, 0) AS failed,
                   COALESCE(s.blocked, 0) AS blocked,
                   COALESCE(s.notRun, 0) AS notRun
            FROM test_plan tp
            LEFT JOIN (
                SELECT test_plan_id,
                       COUNT(*) AS total,
                       SUM(CASE WHEN last_exec_result IN ('SUCCESS', 'PASS', 'PASSED') THEN 1 ELSE 0 END) AS passed,
                       SUM(CASE WHEN last_exec_result IN ('ERROR', 'FAIL', 'FAILED', 'FAKE_ERROR') THEN 1 ELSE 0 END) AS failed,
                       SUM(CASE WHEN last_exec_result = 'BLOCKED' THEN 1 ELSE 0 END) AS blocked,
                       SUM(CASE WHEN last_exec_result IS NULL OR last_exec_result = 'PENDING' THEN 1 ELSE 0 END) AS notRun
                FROM test_plan_functional_case
                GROUP BY test_plan_id
            ) s ON s.test_plan_id = tp.id
            WHERE tp.project_id = #{projectId}
              AND tp.type = 'TEST_PLAN'
            ORDER BY tp.create_time DESC
            """)
    List<Map<String, Object>> selectPlanSummaries(@Param("projectId") String projectId);

    @Select("""
            SELECT tpfc.id AS planCaseId,
                   fc.id AS caseId,
                   fc.name AS name,
                   fc.num AS num,
                   fc.module_id AS moduleId,
                   tpfc.last_exec_result AS status,
                   tpfc.last_exec_time AS lastExecTime,
                   tpfc.execute_user AS executeUser
            FROM test_plan_functional_case tpfc
            INNER JOIN functional_case fc ON fc.id = tpfc.functional_case_id
            WHERE tpfc.test_plan_id = #{planId}
              AND fc.deleted = 0
            ORDER BY fc.name ASC
            """)
    List<Map<String, Object>> selectPlanCases(@Param("planId") String planId);

    @Select("""
            SELECT id AS id, name AS name, parent_id AS parentId
            FROM functional_case_module
            WHERE project_id = #{projectId}
            """)
    List<Map<String, Object>> selectModules(@Param("projectId") String projectId);
}
