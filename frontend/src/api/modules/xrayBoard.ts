import MSR from '@/api/http/index';

export interface XrayBoardPlan {
  id: string;
  name: string;
  num: number;
  description?: string;
  createTime?: number;
  total: number;
  passed: number;
  failed: number;
  blocked: number;
  notRun: number;
  passRate: number;
  isDemo?: boolean;
}

export interface XrayBoardCase {
  planCaseId: string;
  caseId: string;
  name: string;
  num: number;
  moduleId: string;
  moduleName: string;
  status: 'PASSED' | 'FAILED' | 'BLOCKED' | 'NOT_RUN';
  lastExecTime?: number;
  executeUser?: string;
}

export interface XrayBoardModule {
  moduleId: string;
  moduleName: string;
  total: number;
  passed: number;
  failed: number;
  blocked: number;
  notRun: number;
}

export interface XrayBoardOverview {
  plans: XrayBoardPlan[];
  selectedPlan: XrayBoardPlan | null;
  summary: {
    total: number;
    passed: number;
    failed: number;
    blocked: number;
    notRun: number;
    passRate: number;
  };
  cases: XrayBoardCase[];
  moduleBreakdown: XrayBoardModule[];
}

export function getXrayBoardOverview(params: { projectId: string; planId?: string }) {
  return MSR.get<XrayBoardOverview>({ url: '/xray-board/overview', params });
}
