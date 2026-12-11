import { apiClient } from './client';
import {
  AcademicTermSettings,
  AcademicTermSettingsUpdate,
  AcademicYear,
  Classroom,
  CourseAssignment,
  Curriculum,
  CurriculumApplyResponse,
  CurriculumSubject,
  Department,
  Faculty,
  FacultyAvailability,
  FacultyEligibility,
  Laboratory,
  Section,
  SectionPeriodSummary,
  Subject,
} from '../types';

export const academicApi = {
  getDepartments: async (): Promise<Department[]> => {
    const res = await apiClient.get<Department[]>('/academic/departments');
    return res.data;
  },
  createDepartment: async (payload: Department): Promise<Department> => {
    const res = await apiClient.post<Department>('/academic/departments', payload);
    return res.data;
  },
  updateDepartment: async (departmentId: string, payload: Partial<Department>): Promise<Department> => {
    const res = await apiClient.put<Department>(`/academic/departments/${encodeURIComponent(departmentId)}`, payload);
    return res.data;
  },
  deleteDepartment: async (departmentId: string): Promise<void> => {
    await apiClient.delete(`/academic/departments/${encodeURIComponent(departmentId)}`);
  },
  getAcademicYears: async (): Promise<AcademicYear[]> => {
    const res = await apiClient.get<AcademicYear[]>('/academic/academic-years');
    return res.data;
  },
  createAcademicYear: async (payload: AcademicYear): Promise<AcademicYear> => {
    const res = await apiClient.post<AcademicYear>('/academic/academic-years', payload);
    return res.data;
  },
  getClassrooms: async (): Promise<Classroom[]> => {
    const res = await apiClient.get<Classroom[]>('/academic/classrooms');
    return res.data;
  },
  createClassroom: async (payload: Classroom): Promise<Classroom> => {
    const res = await apiClient.post<Classroom>('/academic/classrooms', payload);
    return res.data;
  },
  updateClassroom: async (classroomId: string, payload: Partial<Classroom>): Promise<Classroom> => {
    const res = await apiClient.put<Classroom>(`/academic/classrooms/${encodeURIComponent(classroomId)}`, payload);
    return res.data;
  },
  deleteClassroom: async (classroomId: string): Promise<void> => {
    await apiClient.delete(`/academic/classrooms/${encodeURIComponent(classroomId)}`);
  },
  getSections: async (): Promise<Section[]> => {
    const res = await apiClient.get<Section[]>('/academic/sections');
    return res.data;
  },
  createSection: async (payload: Section): Promise<Section> => {
    const res = await apiClient.post<Section>('/academic/sections', payload);
    return res.data;
  },
  updateSection: async (sectionId: string, payload: Partial<Section>): Promise<Section> => {
    const res = await apiClient.put<Section>(`/academic/sections/${encodeURIComponent(sectionId)}`, payload);
    return res.data;
  },
  deleteSection: async (sectionId: string): Promise<void> => {
    await apiClient.delete(`/academic/sections/${encodeURIComponent(sectionId)}`);
  },
  getLaboratories: async (): Promise<Laboratory[]> => {
    const res = await apiClient.get<Laboratory[]>('/academic/laboratories');
    return res.data;
  },
  createLaboratory: async (payload: Laboratory): Promise<Laboratory> => {
    const res = await apiClient.post<Laboratory>('/academic/laboratories', payload);
    return res.data;
  },
  deleteLaboratory: async (laboratoryId: string): Promise<void> => {
    await apiClient.delete(`/academic/laboratories/${encodeURIComponent(laboratoryId)}`);
  },
  getSubjects: async (): Promise<Subject[]> => {
    const res = await apiClient.get<Subject[]>('/academic/subjects');
    return res.data;
  },
  createSubject: async (payload: Subject): Promise<Subject> => {
    const res = await apiClient.post<Subject>('/academic/subjects', payload);
    return res.data;
  },
  updateSubject: async (subjectId: string, payload: Partial<Subject>): Promise<Subject> => {
    const res = await apiClient.put<Subject>(`/academic/subjects/${encodeURIComponent(subjectId)}`, payload);
    return res.data;
  },
  deleteSubject: async (subjectId: string): Promise<void> => {
    await apiClient.delete(`/academic/subjects/${encodeURIComponent(subjectId)}`);
  },
  getFaculty: async (): Promise<Faculty[]> => {
    const res = await apiClient.get<Faculty[]>('/academic/faculty');
    return res.data;
  },
  createFaculty: async (payload: Faculty): Promise<Faculty> => {
    const res = await apiClient.post<Faculty>('/academic/faculty', payload);
    return res.data;
  },
  updateFaculty: async (facultyId: string, payload: Partial<Faculty>): Promise<Faculty> => {
    const res = await apiClient.put<Faculty>(`/academic/faculty/${encodeURIComponent(facultyId)}`, payload);
    return res.data;
  },
  deleteFaculty: async (facultyId: string): Promise<void> => {
    await apiClient.delete(`/academic/faculty/${encodeURIComponent(facultyId)}`);
  },
  getFacultyEligibility: async (): Promise<FacultyEligibility[]> => {
    const res = await apiClient.get<FacultyEligibility[]>('/academic/faculty-eligibility');
    return res.data;
  },
  createFacultyEligibility: async (payload: FacultyEligibility): Promise<FacultyEligibility> => {
    const res = await apiClient.post<FacultyEligibility>('/academic/faculty-eligibility', payload);
    return res.data;
  },
  deleteFacultyEligibility: async (eligibilityId: string): Promise<void> => {
    await apiClient.delete(`/academic/faculty-eligibility/${encodeURIComponent(eligibilityId)}`);
  },
  getFacultyAvailability: async (): Promise<FacultyAvailability[]> => {
    const res = await apiClient.get<FacultyAvailability[]>('/academic/faculty-availability');
    return res.data;
  },
  createFacultyAvailability: async (payload: FacultyAvailability): Promise<FacultyAvailability> => {
    const res = await apiClient.post<FacultyAvailability>('/academic/faculty-availability', payload);
    return res.data;
  },
  deleteFacultyAvailability: async (availabilityId: string): Promise<void> => {
    await apiClient.delete(`/academic/faculty-availability/${encodeURIComponent(availabilityId)}`);
  },
  getCourseAssignments: async (): Promise<CourseAssignment[]> => {
    const res = await apiClient.get<CourseAssignment[]>('/academic/course-assignments');
    return res.data;
  },
  createCourseAssignment: async (payload: CourseAssignment): Promise<CourseAssignment> => {
    const res = await apiClient.post<CourseAssignment>('/academic/course-assignments', payload);
    return res.data;
  },
  updateCourseAssignment: async (assignmentId: string, payload: Partial<CourseAssignment>): Promise<CourseAssignment> => {
    const res = await apiClient.put<CourseAssignment>(`/academic/course-assignments/${encodeURIComponent(assignmentId)}`, payload);
    return res.data;
  },
  deleteCourseAssignment: async (assignmentId: string): Promise<void> => {
    await apiClient.delete(`/academic/course-assignments/${encodeURIComponent(assignmentId)}`);
  },
  resetAssignmentToCurriculum: async (assignmentId: string, fields: string[] = ['weekly_periods', 'block_size']): Promise<CourseAssignment> => {
    const res = await apiClient.post<CourseAssignment>(
      `/academic/course-assignments/${encodeURIComponent(assignmentId)}/reset-to-curriculum`,
      { fields }
    );
    return res.data;
  },
  getSectionPeriodSummary: async (sectionId: string): Promise<SectionPeriodSummary> => {
    const res = await apiClient.get<SectionPeriodSummary>(`/academic/sections/${encodeURIComponent(sectionId)}/period-summary`);
    return res.data;
  },
  getCurricula: async (params?: { department_id?: string; regulation?: string; year_number?: number; semester?: number }): Promise<Curriculum[]> => {
    const res = await apiClient.get<Curriculum[]>('/academic/curricula', { params });
    return res.data;
  },
  createCurriculum: async (payload: Omit<Curriculum, 'revision' | 'is_active' | 'subjects'>): Promise<Curriculum> => {
    const res = await apiClient.post<Curriculum>('/academic/curricula', payload);
    return res.data;
  },
  archiveCurriculum: async (curriculumId: string): Promise<{ action: string; id: string }> => {
    const res = await apiClient.delete<{ action: string; id: string }>(`/academic/curricula/${encodeURIComponent(curriculumId)}`);
    return res.data;
  },
  addCurriculumSubject: async (
    curriculumId: string,
    payload: Omit<CurriculumSubject, 'curriculum_id'>
  ): Promise<CurriculumSubject> => {
    const res = await apiClient.post<CurriculumSubject>(`/academic/curricula/${encodeURIComponent(curriculumId)}/subjects`, payload);
    return res.data;
  },
  updateCurriculumSubject: async (
    curriculumId: string,
    itemId: string,
    payload: Partial<CurriculumSubject>
  ): Promise<CurriculumSubject> => {
    const res = await apiClient.put<CurriculumSubject>(
      `/academic/curricula/${encodeURIComponent(curriculumId)}/subjects/${encodeURIComponent(itemId)}`,
      payload
    );
    return res.data;
  },
  removeCurriculumSubject: async (curriculumId: string, itemId: string): Promise<void> => {
    await apiClient.delete(`/academic/curricula/${encodeURIComponent(curriculumId)}/subjects/${encodeURIComponent(itemId)}`);
  },
  applyCurriculum: async (
    curriculumId: string,
    payload: { section_ids: string[]; dry_run: boolean; expected_curriculum_revision?: number; assignment_state_hash?: string }
  ): Promise<CurriculumApplyResponse> => {
    const res = await apiClient.post<CurriculumApplyResponse>(
      `/academic/curricula/${encodeURIComponent(curriculumId)}/apply`,
      payload
    );
    return res.data;
  },
  getTermSettings: async (academicTerm: string): Promise<AcademicTermSettings> => {
    const res = await apiClient.get<AcademicTermSettings>('/academic/term-settings', {
      params: { academic_term: academicTerm },
    });
    return res.data;
  },
  updateTermSettings: async (
    academicTerm: string,
    payload: AcademicTermSettingsUpdate
  ): Promise<AcademicTermSettings> => {
    const res = await apiClient.put<AcademicTermSettings>('/academic/term-settings', payload, {
      params: { academic_term: academicTerm },
    });
    return res.data;
  },
};
