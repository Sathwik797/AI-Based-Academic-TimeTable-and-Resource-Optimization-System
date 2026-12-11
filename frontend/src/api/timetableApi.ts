import { apiClient } from './client';
import {
  BenchmarkComparisonResponse,
  DashboardAnalyticsResponse,
  DashboardSummaryResponse,
  GenerationRequest,
  GenerationResponse,
  OptimizationRun,
  TimetableReviewSummaryResponse,
  TimetableViewResponse,
  ManualEditResponse,
} from '../types';

export const timetableApi = {
  generateTimetable: async (req: GenerationRequest): Promise<GenerationResponse> => {
    const res = await apiClient.post<GenerationResponse>('/timetable/generate', req);
    return res.data;
  },

  getOptimizationRuns: async (academicTerm?: string): Promise<OptimizationRun[]> => {
    const res = await apiClient.get<OptimizationRun[]>('/timetable/runs', {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  getLatestAnalytics: async (academicTerm?: string): Promise<DashboardAnalyticsResponse> => {
    const res = await apiClient.get<DashboardAnalyticsResponse>('/timetable/latest/analytics', {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  getDashboardSummary: async (academicTerm?: string): Promise<DashboardSummaryResponse> => {
    const res = await apiClient.get<DashboardSummaryResponse>('/timetable/dashboard/summary', {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  getBenchmark: async (academicTerm?: string, randomSeed = 42): Promise<BenchmarkComparisonResponse> => {
    const res = await apiClient.get<BenchmarkComparisonResponse>('/timetable/benchmark', {
      params: {
        ...(academicTerm ? { academic_term: academicTerm } : {}),
        random_seed: randomSeed,
      },
    });
    return res.data;
  },

  getSectionTimetable: async (
    sectionId: string,
    academicTerm?: string,
    timetableId?: string
  ): Promise<TimetableViewResponse> => {
    const res = await apiClient.get<TimetableViewResponse>(`/timetable/section/${sectionId}`, {
      params: {
        ...(academicTerm ? { academic_term: academicTerm } : {}),
        ...(timetableId ? { timetable_id: timetableId } : {}),
      },
    });
    return res.data;
  },

  getTimetableReviewSummary: async (timetableId: string): Promise<TimetableReviewSummaryResponse> => {
    const res = await apiClient.get<TimetableReviewSummaryResponse>(
      `/timetable/${encodeURIComponent(timetableId)}/review-summary`
    );
    return res.data;
  },

  getFacultyTimetable: async (facultyId: string, academicTerm?: string): Promise<TimetableViewResponse> => {
    const res = await apiClient.get<TimetableViewResponse>(`/timetable/faculty/${facultyId}`, {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  getLaboratoryTimetable: async (labId: string, academicTerm?: string): Promise<TimetableViewResponse> => {
    const res = await apiClient.get<TimetableViewResponse>(`/timetable/laboratory/${labId}`, {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  getDepartmentTimetable: async (deptId: string, academicTerm?: string): Promise<TimetableViewResponse> => {
    const res = await apiClient.get<TimetableViewResponse>(`/timetable/department/${deptId}`, {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
    return res.data;
  },

  editTimetableEntry: async (
    entryId: string,
    update: { day: number; start_period: number; laboratory_id?: string | null }
  ): Promise<ManualEditResponse> => {
    const res = await apiClient.put<ManualEditResponse>(`/timetable/entries/${entryId}`, update);
    return res.data;
  },

  publishTimetable: async (timetableId: string, confirmRegenerate = false): Promise<{ id: string; is_published: boolean }> => {
    const res = await apiClient.post<{ id: string; is_published: boolean }>(
      `/timetable/${timetableId}/publish`,
      null,
      { params: { confirm_regenerate: confirmRegenerate } }
    );
    return res.data;
  },

  getExportUrl: (
    viewType: 'section' | 'faculty' | 'laboratory' | 'department',
    entityId: string,
    format: 'csv' | 'xlsx' | 'pdf',
    academicTerm?: string
  ): string => {
    const baseUrl = apiClient.defaults.baseURL || '/api/v1';
    const params = new URLSearchParams({ format });
    if (academicTerm) params.set('academic_term', academicTerm);
    return `${baseUrl}/timetable/${viewType}/${encodeURIComponent(entityId)}/export?${params.toString()}`;
  },
};
