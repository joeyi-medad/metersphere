<template>
  <div class="xray-board-page">
    <div class="board-header">
      <div>
        <div class="board-title">Xray-like Testing Board</div>
        <div class="board-subtitle">Test plan execution status at a glance — pass, fail, blocked and not run.</div>
      </div>
      <div class="header-actions">
        <label class="field-label">Test plan</label>
        <select v-model="selectedPlanId" class="ms-select" @change="loadOverview">
          <option v-for="plan in overview.plans" :key="plan.id" :value="plan.id">
            {{ plan.name }} ({{ plan.num }})
          </option>
        </select>
        <button class="refresh-btn" :disabled="loading" @click="loadOverview">
          {{ loading ? 'Loading...' : 'Refresh' }}
        </button>
      </div>
    </div>

    <div v-if="errorMessage" class="error-banner">{{ errorMessage }}</div>

    <div v-if="overview.selectedPlan?.isDemo" class="demo-banner">
      <span class="demo-tag">DEMO DATA</span>
      <span>
        This plan uses the imported AVPVQ test cases with sample execution statuses to demonstrate the board. Replace
        them with real executions (or import Xray executions with an Xray API key) for production reporting.
      </span>
    </div>

    <div class="stats-grid">
      <div class="stat-card total-card">
        <div class="stat-label">Total tests</div>
        <div class="stat-value">{{ summary.total }}</div>
        <div class="stat-foot">{{ overview.selectedPlan?.name || 'No plan selected' }}</div>
      </div>
      <div class="stat-card passed-card">
        <div class="stat-label"><span class="dot passed-dot"></span>Passed</div>
        <div class="stat-value">{{ summary.passed }}</div>
        <div class="stat-foot">{{ summary.passRate }}% pass rate</div>
      </div>
      <div class="stat-card failed-card">
        <div class="stat-label"><span class="dot failed-dot"></span>Failed</div>
        <div class="stat-value">{{ summary.failed }}</div>
        <div class="stat-foot">{{ percent(summary.failed) }}% of tests</div>
      </div>
      <div class="stat-card blocked-card">
        <div class="stat-label"><span class="dot blocked-dot"></span>Blocked</div>
        <div class="stat-value">{{ summary.blocked }}</div>
        <div class="stat-foot">{{ percent(summary.blocked) }}% of tests</div>
      </div>
      <div class="stat-card notrun-card">
        <div class="stat-label"><span class="dot notrun-dot"></span>Not run</div>
        <div class="stat-value">{{ summary.notRun }}</div>
        <div class="stat-foot">{{ percent(summary.notRun) }}% of tests</div>
      </div>
    </div>

    <div class="visual-grid">
      <div class="panel chart-panel">
        <div class="panel-title">Execution summary</div>
        <div class="donut-wrap">
          <div class="donut" :style="{ background: donutBackground }">
            <div class="donut-hole">
              <div class="donut-value">{{ summary.passRate }}%</div>
              <div class="donut-label">passed</div>
            </div>
          </div>
          <div class="legend">
            <div v-for="item in statusCards" :key="item.key" class="legend-row">
              <span class="dot" :class="item.dotClass"></span>
              <span class="legend-name">{{ item.label }}</span>
              <span class="legend-value">{{ item.value }}</span>
              <span class="legend-percent">{{ percent(item.value) }}%</span>
            </div>
          </div>
        </div>
        <div class="stacked-bar">
          <div
            v-for="item in statusCards"
            :key="item.key"
            class="stacked-segment"
            :class="item.segmentClass"
            :style="{ width: `${percent(item.value)}%` }"
            :title="`${item.label}: ${item.value}`"
          ></div>
        </div>
      </div>

      <div class="panel plans-panel">
        <div class="panel-title">Test plans</div>
        <div class="plan-list">
          <button
            v-for="plan in overview.plans"
            :key="plan.id"
            class="plan-row"
            :class="{ active: plan.id === selectedPlanId }"
            @click="selectPlan(plan.id)"
          >
            <div class="plan-row-main">
              <div class="plan-name">{{ plan.name }}</div>
              <div class="plan-meta">{{ plan.total }} tests · {{ plan.passRate }}% passed</div>
            </div>
            <div class="plan-bar">
              <div
                class="plan-bar-passed"
                :style="{ width: `${plan.total ? (plan.passed / plan.total) * 100 : 0}%` }"
              ></div>
            </div>
          </button>
          <div v-if="!overview.plans.length && !loading" class="empty-state">No test plans found in this project.</div>
        </div>
      </div>
    </div>

    <div class="panel module-panel">
      <div class="panel-title">Status by module</div>
      <table class="data-table">
        <thead>
          <tr>
            <th>Module</th>
            <th>Total</th>
            <th>Passed</th>
            <th>Failed</th>
            <th>Blocked</th>
            <th>Not run</th>
            <th>Pass rate</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="mod in overview.moduleBreakdown"
            :key="mod.moduleId"
            class="clickable-row"
            @click="filterModule(mod.moduleId)"
          >
            <td class="module-name">{{ mod.moduleName }}</td>
            <td>{{ mod.total }}</td>
            <td class="text-passed">{{ mod.passed }}</td>
            <td class="text-failed">{{ mod.failed }}</td>
            <td class="text-blocked">{{ mod.blocked }}</td>
            <td class="text-notrun">{{ mod.notRun }}</td>
            <td>
              <div class="mini-progress">
                <div
                  class="mini-progress-fill"
                  :style="{ width: `${mod.total ? (mod.passed / mod.total) * 100 : 0}%` }"
                ></div>
              </div>
              <span class="mini-progress-label"
                >{{ mod.total ? Math.round((mod.passed / mod.total) * 1000) / 10 : 0 }}%</span
              >
            </td>
          </tr>
          <tr v-if="!overview.moduleBreakdown.length">
            <td colspan="7" class="empty-cell">No module data for this plan.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="panel cases-panel">
      <div class="cases-toolbar">
        <div class="panel-title">Test cases</div>
        <div class="filters">
          <input v-model.trim="keyword" class="ms-input" placeholder="Search by case name or ID..." />
          <select v-model="statusFilter" class="ms-select small">
            <option value="">All statuses</option>
            <option value="PASSED">Passed</option>
            <option value="FAILED">Failed</option>
            <option value="BLOCKED">Blocked</option>
            <option value="NOT_RUN">Not run</option>
          </select>
          <select v-model="moduleFilter" class="ms-select small">
            <option value="">All modules</option>
            <option v-for="mod in overview.moduleBreakdown" :key="mod.moduleId" :value="mod.moduleId">{{
              mod.moduleName
            }}</option>
          </select>
          <button v-if="keyword || statusFilter || moduleFilter" class="clear-btn" @click="clearFilters">Clear</button>
        </div>
      </div>
      <div class="table-scroll">
        <table class="data-table cases-table">
          <thead>
            <tr>
              <th>Test case</th>
              <th>Module</th>
              <th>Status</th>
              <th>Last execution</th>
              <th>Executor</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in pagedCases" :key="item.planCaseId">
              <td class="case-name">{{ item.name }}</td>
              <td>{{ item.moduleName }}</td>
              <td>
                <span class="status-pill" :class="`status-${item.status.toLowerCase()}`">{{
                  statusLabel(item.status)
                }}</span>
              </td>
              <td>{{ formatTime(item.lastExecTime) }}</td>
              <td>{{ item.executeUser || '-' }}</td>
            </tr>
            <tr v-if="!pagedCases.length">
              <td colspan="5" class="empty-cell">No test cases match the current filters.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span
          >Showing {{ pagedCases.length ? pageStart + 1 : 0 }}–{{
            Math.min(pageStart + pageSize, filteredCases.length)
          }}
          of {{ filteredCases.length }}</span
        >
        <div class="pager-buttons">
          <button class="page-btn" :disabled="page <= 1" @click="page--">Previous</button>
          <span class="page-info">Page {{ page }} / {{ totalPages }}</span>
          <button class="page-btn" :disabled="page >= totalPages" @click="page++">Next</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref, watch } from 'vue';

  import type { XrayBoardCase, XrayBoardOverview } from '@/api/modules/xrayBoard';
  import { getXrayBoardOverview } from '@/api/modules/xrayBoard';
  import { useAppStore } from '@/store';

  const appStore = useAppStore();
  const loading = ref(false);
  const errorMessage = ref('');
  const selectedPlanId = ref('');
  const keyword = ref('');
  const statusFilter = ref('');
  const moduleFilter = ref('');
  const page = ref(1);
  const pageSize = 50;
  const overview = ref<XrayBoardOverview>({
    plans: [],
    selectedPlan: null,
    summary: { total: 0, passed: 0, failed: 0, blocked: 0, notRun: 0, passRate: 0 },
    cases: [],
    moduleBreakdown: [],
  });

  const summary = computed(() => overview.value.summary);

  const statusCards = computed(() => [
    { key: 'PASSED', label: 'Passed', value: summary.value.passed, dotClass: 'passed-dot', segmentClass: 'passed-seg' },
    { key: 'FAILED', label: 'Failed', value: summary.value.failed, dotClass: 'failed-dot', segmentClass: 'failed-seg' },
    {
      key: 'BLOCKED',
      label: 'Blocked',
      value: summary.value.blocked,
      dotClass: 'blocked-dot',
      segmentClass: 'blocked-seg',
    },
    {
      key: 'NOT_RUN',
      label: 'Not run',
      value: summary.value.notRun,
      dotClass: 'notrun-dot',
      segmentClass: 'notrun-seg',
    },
  ]);

  const donutBackground = computed(() => {
    const total = summary.value.total || 1;
    const passedEnd = (summary.value.passed / total) * 100;
    const failedEnd = passedEnd + (summary.value.failed / total) * 100;
    const blockedEnd = failedEnd + (summary.value.blocked / total) * 100;
    return `conic-gradient(#16a34a 0 ${passedEnd}%, #dc2626 ${passedEnd}% ${failedEnd}%, #d97706 ${failedEnd}% ${blockedEnd}%, #94a3b8 ${blockedEnd}% 100%)`;
  });

  const filteredCases = computed(() => {
    const kw = keyword.value.toLowerCase();
    return overview.value.cases.filter((item) => {
      if (statusFilter.value && item.status !== statusFilter.value) return false;
      if (moduleFilter.value && item.moduleId !== moduleFilter.value) return false;
      if (kw && !`${item.name} ${item.caseId} ${item.num}`.toLowerCase().includes(kw)) return false;
      return true;
    });
  });

  const totalPages = computed(() => Math.max(1, Math.ceil(filteredCases.value.length / pageSize)));
  const pageStart = computed(() => (page.value - 1) * pageSize);
  const pagedCases = computed(() => filteredCases.value.slice(pageStart.value, pageStart.value + pageSize));

  watch([keyword, statusFilter, moduleFilter], () => {
    page.value = 1;
  });

  function percent(value: number) {
    const total = summary.value.total || 1;
    return Math.round((value / total) * 1000) / 10;
  }

  function statusLabel(status: XrayBoardCase['status']) {
    return { PASSED: 'Passed', FAILED: 'Failed', BLOCKED: 'Blocked', NOT_RUN: 'Not run' }[status] || status;
  }

  function formatTime(value?: number) {
    if (!value) return '-';
    const date = new Date(Number(value));
    if (Number.isNaN(date.getTime())) return '-';
    return date.toLocaleString();
  }

  async function loadOverview() {
    loading.value = true;
    errorMessage.value = '';
    try {
      const projectId = appStore.currentProjectId || '100001100001';
      const res: any = await getXrayBoardOverview({ projectId, planId: selectedPlanId.value || undefined });
      const data = res?.data ?? res;
      overview.value = data;
      if (data?.selectedPlan?.id) {
        selectedPlanId.value = data.selectedPlan.id;
      }
      if (moduleFilter.value && !data?.moduleBreakdown?.some((m: any) => m.moduleId === moduleFilter.value)) {
        moduleFilter.value = '';
      }
      page.value = 1;
    } catch (error: any) {
      errorMessage.value = error?.message || 'Failed to load Xray board data.';
    } finally {
      loading.value = false;
    }
  }

  function selectPlan(planId: string) {
    if (selectedPlanId.value === planId) return;
    selectedPlanId.value = planId;
    loadOverview();
  }

  function filterModule(moduleId: string) {
    moduleFilter.value = moduleFilter.value === moduleId ? '' : moduleId;
    page.value = 1;
  }

  function clearFilters() {
    keyword.value = '';
    statusFilter.value = '';
    moduleFilter.value = '';
  }

  onMounted(loadOverview);
</script>

<style scoped>
  .xray-board-page {
    padding: 24px;
    min-height: 100%;
    font-size: 14px;
    color: #1e293b;
    background: #f5f7fb;
  }
  .board-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
    margin-bottom: 20px;
    flex-wrap: wrap;
  }
  .board-title {
    font-size: 24px;
    font-weight: 700;
    color: #0f172a;
  }
  .board-subtitle {
    margin-top: 4px;
    color: #64748b;
  }
  .header-actions {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .field-label {
    font-size: 12px;
    color: #64748b;
  }
  .ms-select,
  .ms-input {
    padding: 0 10px;
    min-width: 180px;
    height: 34px;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    color: #1e293b;
    background: #ffffff;
    outline: none;
  }
  .ms-select.small,
  .ms-input {
    min-width: 150px;
  }
  .ms-input:focus,
  .ms-select:focus {
    border-color: #2563eb;
  }
  .refresh-btn,
  .clear-btn,
  .page-btn {
    padding: 0 14px;
    height: 34px;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    color: #334155;
    background: #ffffff;
    cursor: pointer;
  }
  .refresh-btn:hover,
  .page-btn:hover:not(:disabled),
  .clear-btn:hover {
    border-color: #2563eb;
    color: #2563eb;
  }
  .refresh-btn:disabled,
  .page-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .error-banner {
    margin-bottom: 16px;
    padding: 12px 16px;
    border: 1px solid #fecaca;
    border-radius: 8px;
    color: #b91c1c;
    background: #fef2f2;
  }
  .demo-banner {
    display: flex;
    align-items: center;
    margin-bottom: 16px;
    padding: 12px 16px;
    border: 1px solid #fde68a;
    border-radius: 8px;
    color: #92400e;
    background: #fffbeb;
    gap: 10px;
    line-height: 1.5;
  }
  .demo-tag {
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 700;
    border-radius: 4px;
    color: #ffffff;
    background: #f59e0b;
    flex: none;
    letter-spacing: 0.04em;
  }
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 16px;
  }
  .stat-card {
    padding: 16px 18px;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    background: #ffffff;
    box-shadow: 0 1px 2px rgb(15 23 42 / 4%);
  }
  .stat-label {
    display: flex;
    align-items: center;
    font-size: 13px;
    color: #475569;
    gap: 6px;
  }
  .stat-value {
    margin: 6px 0 2px;
    font-size: 30px;
    font-weight: 700;
    color: #0f172a;
  }
  .stat-foot {
    overflow: hidden;
    font-size: 12px;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: #94a3b8;
  }
  .passed-card {
    border-top: 3px solid #16a34a;
  }
  .failed-card {
    border-top: 3px solid #dc2626;
  }
  .blocked-card {
    border-top: 3px solid #d97706;
  }
  .notrun-card {
    border-top: 3px solid #64748b;
  }
  .dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .passed-dot {
    background: #16a34a;
  }
  .failed-dot {
    background: #dc2626;
  }
  .blocked-dot {
    background: #d97706;
  }
  .notrun-dot {
    background: #94a3b8;
  }
  .visual-grid {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 16px;
    margin-bottom: 16px;
  }
  .panel {
    padding: 18px 20px;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    background: #ffffff;
    box-shadow: 0 1px 2px rgb(15 23 42 / 4%);
  }
  .panel-title {
    margin-bottom: 14px;
    font-size: 15px;
    font-weight: 600;
    color: #0f172a;
  }
  .donut-wrap {
    display: flex;
    align-items: center;
    gap: 28px;
  }
  .donut {
    display: flex;
    justify-content: center;
    align-items: center;
    width: 150px;
    height: 150px;
    border-radius: 50%;
    flex: none;
  }
  .donut-hole {
    display: flex;
    justify-content: center;
    align-items: center;
    width: 104px;
    height: 104px;
    border-radius: 50%;
    background: #ffffff;
    flex-direction: column;
  }
  .donut-value {
    font-size: 26px;
    font-weight: 700;
    color: #0f172a;
  }
  .donut-label {
    font-size: 12px;
    color: #64748b;
  }
  .legend {
    flex: 1;
    min-width: 0;
  }
  .legend-row {
    display: grid;
    grid-template-columns: 10px 1fr 44px 52px;
    align-items: center;
    gap: 8px;
    padding: 5px 0;
    font-size: 13px;
  }
  .legend-name {
    color: #475569;
  }
  .legend-value {
    font-weight: 600;
    text-align: right;
  }
  .legend-percent {
    font-size: 12px;
    text-align: right;
    color: #94a3b8;
  }
  .stacked-bar {
    display: flex;
    overflow: hidden;
    margin-top: 18px;
    height: 10px;
    border-radius: 6px;
    background: #e2e8f0;
  }
  .stacked-segment {
    height: 100%;
    transition: width 0.3s ease;
  }
  .passed-seg {
    background: #16a34a;
  }
  .failed-seg {
    background: #dc2626;
  }
  .blocked-seg {
    background: #d97706;
  }
  .notrun-seg {
    background: #94a3b8;
  }
  .plan-list {
    display: flex;
    overflow-y: auto;
    max-height: 226px;
    flex-direction: column;
    gap: 8px;
  }
  .plan-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 10px 12px;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    text-align: left;
    background: #ffffff;
    gap: 14px;
    cursor: pointer;
  }
  .plan-row:hover {
    border-color: #93c5fd;
  }
  .plan-row.active {
    border-color: #2563eb;
    background: #eff6ff;
  }
  .plan-row-main {
    min-width: 0;
  }
  .plan-name {
    overflow: hidden;
    font-weight: 600;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: #0f172a;
  }
  .plan-meta {
    margin-top: 3px;
    font-size: 12px;
    color: #64748b;
  }
  .plan-bar {
    overflow: hidden;
    width: 88px;
    height: 7px;
    border-radius: 4px;
    background: #e2e8f0;
    flex: none;
  }
  .plan-bar-passed {
    height: 100%;
    background: #16a34a;
  }
  .module-panel,
  .cases-panel {
    margin-bottom: 16px;
  }
  .data-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  .data-table th {
    padding: 8px 10px;
    font-weight: 500;
    border-bottom: 1px solid #e2e8f0;
    text-align: left;
    white-space: nowrap;
    color: #64748b;
  }
  .data-table td {
    padding: 10px;
    border-bottom: 1px solid #f1f5f9;
    vertical-align: middle;
  }
  .clickable-row {
    cursor: pointer;
  }
  .clickable-row:hover td {
    background: #f8fafc;
  }
  .module-name {
    font-weight: 500;
  }
  .text-passed {
    font-weight: 600;
    color: #15803d;
  }
  .text-failed {
    font-weight: 600;
    color: #b91c1c;
  }
  .text-blocked {
    font-weight: 600;
    color: #b45309;
  }
  .text-notrun {
    font-weight: 600;
    color: #64748b;
  }
  .mini-progress {
    display: inline-block;
    overflow: hidden;
    width: 90px;
    height: 6px;
    border-radius: 4px;
    background: #e2e8f0;
    vertical-align: middle;
  }
  .mini-progress-fill {
    height: 100%;
    background: #16a34a;
  }
  .mini-progress-label {
    margin-left: 8px;
    font-size: 12px;
    color: #64748b;
  }
  .cases-toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    gap: 12px;
    flex-wrap: wrap;
  }
  .cases-toolbar .panel-title {
    margin-bottom: 0;
  }
  .filters {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
  .table-scroll {
    overflow-x: auto;
  }
  .cases-table {
    min-width: 760px;
  }
  .case-name {
    max-width: 520px;
    color: #0f172a;
  }
  .status-pill {
    display: inline-block;
    padding: 2px 9px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 999px;
    white-space: nowrap;
  }
  .status-passed {
    color: #15803d;
    background: #dcfce7;
  }
  .status-failed {
    color: #b91c1c;
    background: #fee2e2;
  }
  .status-blocked {
    color: #b45309;
    background: #fef3c7;
  }
  .status-not_run {
    color: #475569;
    background: #e2e8f0;
  }
  .empty-cell,
  .empty-state {
    padding: 20px;
    text-align: center;
    color: #94a3b8;
  }
  .pagination {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 14px;
    font-size: 13px;
    color: #64748b;
    gap: 12px;
    flex-wrap: wrap;
  }
  .pager-buttons {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .page-info {
    white-space: nowrap;
  }
  @media (max-width: 1100px) {
    .stats-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .visual-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
