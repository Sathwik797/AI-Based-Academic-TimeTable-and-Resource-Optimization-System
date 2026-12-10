import { apiClient } from './client';
import {
  BenchmarkComparisonResponse,
  DashboardAnalyticsResponse,
  GenerationRequest,
  GenerationResponse,
  OptimizationRun,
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

  getBenchmark: async (academicTerm?: string, randomSeed = 42): Promise<BenchmarkComparisonResponse> => {
    const res = await apiClient.get<BenchmarkComparisonResponse>('/timetable/benchmark', {
      params: {
        ...(academicTerm ? { academic_term: academicTerm } : {}),
        random_seed: randomSeed,
      },
    });
    return res.data;
  },

  getSectionTimetable: async (sectionId: string, academicTerm?: string): Promise<TimetableViewResponse> => {
    const res = await apiClient.get<TimetableViewResponse>(`/timetable/section/${sectionId}`, {
      params: academicTerm ? { academic_term: academicTerm } : undefined,
    });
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
};
