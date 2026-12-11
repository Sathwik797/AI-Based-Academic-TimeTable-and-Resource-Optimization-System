export interface Department {
  id: string;
  code: string;
  name: string;
}

export interface AcademicYear {
  id: string;
  department_id: string;
  year_number: number;
  semester: number;
  academic_term: string;
  regulation?: string;
}

export interface Classroom {
  id: string;
  name: string;
  capacity: number;
}

export interface Section {
  id: string;
  department_id: string;
  academic_year_id: string;
  name: string;
  student_count: number;
  fixed_classroom_id: string;
}

export interface Laboratory {
  id: string;
  name: string;
  lab_type: string;
  capacity: number;
}

export interface Subject {
  id: string;
  code: string;
  name: string;
  subject_type: 'THEORY' | 'PRACTICAL';
  required_lab_type?: string | null;
}

export interface Faculty {
  id: string;
  name: string;
  email: string;
  department_id: string;
  max_daily_periods?: number | null;
  max_weekly_periods?: number | null;
  min_daily_free_periods?: number;
}

export interface FacultyEligibility {
  id: string;
  faculty_id: string;
  subject_id: string;
}

export interface FacultyAvailability {
  id: string;
  faculty_id: string;
  day: number;
  period: number;
  is_available: boolean;
}

export interface CourseAssignment {
  id: string;
  subject_id: string;
  section_id: string;
  batch_id?: string | null;
  faculty_id?: string | null;
  weekly_periods: number;
  block_size: number;
  requires_faculty?: boolean;
  co_faculty_ids?: string[];
  co_faculty_ids_json?: string;
  curriculum_subject_id?: string | null;
  overridden_fields_json?: string;
  applied_curriculum_revision?: number | null;
}

export interface CurriculumSubject {
  id: string;
  curriculum_id: string;
  subject_id: string;
  default_weekly_periods: number;
  default_block_size: number;
  applies_to_all_batches: boolean;
  default_requires_faculty: boolean;
}

export interface Curriculum {
  id: string;
  department_id: string;
  regulation: string;
  year_number: number;
  semester: number;
  name: string;
  revision: number;
  is_active: boolean;
  subjects: CurriculumSubject[];
}

export interface CurriculumApplySectionReport {
  section_id: string;
  section_name: string;
  to_create: string[];
  to_update_default: string[];
  skipped_overridden: string[];
  skipped_published_locked: string[];
  missing_batches: string[];
  warnings: string[];
}

export interface CurriculumApplyResponse {
  curriculum_id: string;
  dry_run: boolean;
  curriculum_revision: number;
  assignment_state_hash: string;
  created_count: number;
  updated_count: number;
  sections: CurriculumApplySectionReport[];
}

export interface SectionPeriodSummary {
  section_id: string;
  teachable_capacity: number;
  whole_section_periods: number;
  per_batch_periods: Record<string, number>;
  lower_bound_student_periods: number;
  remaining_lower_bound: number;
  is_lower_bound_exceeded: boolean;
  feasibility_warnings: string[];
}

export interface SoftWeights {
  w_faculty_gaps: number;
  w_consecutive_workload: number;
  w_daily_workload_balance: number;
  w_weekly_workload_balance: number;
  w_subject_distribution: number;
  w_undesirable_slots: number;
  w_lab_fragmentation: number;
  w_section_gaps: number;
}

export interface TimeGridConfig {
  days: number[];
  periods_per_day: number;
  break_periods: number[];
}

export interface GenerationRequest {
  config_name: string;
  academic_term?: string;
  academic_year_id?: string;
  section_id?: string;
  allocate_lab_rooms?: boolean;
  publish?: boolean;
  confirm_regenerate?: boolean;
  time_limit_seconds: number;
  random_seed?: number;
  allow_partial?: boolean;
  weights: SoftWeights;
  time_grid: TimeGridConfig;
}

export interface DiagnosticItem {
  category: string;
  severity: 'PROVEN' | 'CONTRIBUTING_FACTOR' | string;
  title: string;
  explanation: string;
  affected_entities: Record<string, string[]>;
  evidence: Record<string, any>;
  suggested_actions: string[];
}

export interface UnscheduledSessionInfo {
  session_id: string;
  assignment_id: string;
  subject_id: string;
  section_id: string;
  batch_id?: string | null;
  duration: number;
  reason: string;
  affected_entities: Record<string, string[]>;
}

export interface DiagnosisReport {
  summary: string;
  is_proven_infeasible: boolean;
  items: DiagnosticItem[];
  unscheduled_sessions: UnscheduledSessionInfo[];
}

export interface ValidationReport {
  academic_term?: string;
  is_valid: boolean;
  is_partial?: boolean;
  hard_violations_count: number;
  violation_details: string[];
  total_slots_scheduled: number;
  lab_utilization: Record<string, number>;
  faculty_workload: Record<string, number>;
}

export interface GenerationResponse {
  run_id: string;
  timetable_id: string | null;
  academic_term?: string | null;
  status: 'OPTIMAL' | 'FEASIBLE' | 'INFEASIBLE' | 'MODEL_INVALID' | 'UNKNOWN';
  solve_time_seconds: number;
  objective_value: number | null;
  is_partial?: boolean;
  scheduled_sessions_count?: number;
  unscheduled_sessions_count?: number;
  validation_report: ValidationReport | null;
  diagnosis_report?: DiagnosisReport | null;
  error_message: string | null;
}

export interface TimetableGridCell {
  entry_id: string;
  session_id: string;
  assignment_id: string;
  subject_code: string;
  subject_name: string;
  subject_type: 'THEORY' | 'PRACTICAL';
  faculty_id: string;
  faculty_name: string;
  faculty_ids?: string[];
  faculty_names?: string[];
  section_id: string;
  section_name: string;
  batch_id?: string | null;
  classroom_id: string;
  classroom_name: string;
  laboratory_id?: string | null;
  laboratory_name?: string | null;
  day: number;
  start_period: number;
  duration: number;
  periods: number[];
}

export interface TimetableViewResponse {
  view_type: 'section' | 'faculty' | 'laboratory' | 'department';
  entity_id: string;
  entity_name: string;
  academic_term: string;
  cells: TimetableGridCell[];
}

export interface OptimizationRun {
  id: string;
  config_id: string;
  status: string;
  solve_time_seconds: number;
  objective_value: number | null;
  validation_report_json?: string | null;
  created_at: string;
}

export interface ManualEditResponse {
  success: boolean;
  message: string;
  updated_entry: {
    id: string;
    day: number;
    start_period: number;
    duration: number;
    classroom_id: string;
    laboratory_id?: string | null;
  } | null;
  conflict_details?: string[] | null;
}

export interface AnalyticsItem {
  id: string;
  name: string;
  periods: number;
  capacity?: number | null;
}

export interface DashboardAnalyticsResponse {
  has_timetable: boolean;
  academic_term?: string | null;
  timetable_id?: string | null;
  latest_run_id?: string | null;
  latest_status?: string | null;
  is_valid?: boolean | null;
  hard_violations_count?: number | null;
  solve_time_seconds?: number | null;
  objective_value?: number | null;
  total_slots_scheduled: number;
  expected_slots: number;
  lab_utilization: AnalyticsItem[];
  faculty_workload: AnalyticsItem[];
}

export interface BenchmarkComponentMetric {
  constraint_id: string;
  name: string;
  weight: number;
  cpsat_raw: number;
  cpsat_weighted: number;
  greedy_raw: number;
  greedy_weighted: number;
}

export interface BenchmarkAlgorithmSummary {
  status: string;
  hard_violations: number;
  scheduled_sessions: number;
  total_sessions: number;
  execution_time_ms: number;
  total_weighted_penalty: number;
}

export interface BenchmarkComparisonResponse {
  academic_term: string;
  random_seed?: number | null;
  cpsat: BenchmarkAlgorithmSummary;
  greedy: BenchmarkAlgorithmSummary;
  penalty_reduction_percent?: number | null;
  components: BenchmarkComponentMetric[];
}

export interface PeriodTimingSlot {
  kind: 'TEACHING' | 'LUNCH' | string;
  period_number?: number | null;
  grid_index: number;
  label: string;
  start_time: string;
  end_time: string;
}

export interface AcademicTermSettingsUpdate {
  working_days: number[];
  teaching_periods_per_day: number;
  period_duration_minutes: number;
  college_start_time: string;
  college_end_time: string;
  lunch_after_period: number;
  lunch_duration_minutes: number;
  reserved_activity_periods: number;
}

export interface AcademicTermSettings extends AcademicTermSettingsUpdate {
  academic_term: string;
  total_weekly_periods: number;
  available_academic_periods: number;
  required_minutes: number;
  available_operating_minutes: number;
  remaining_operating_minutes: number;
  schedule_slots: PeriodTimingSlot[];
  time_grid: TimeGridConfig;
  has_confirmed_timetables: boolean;
  source: 'persisted' | 'confirmed_timetable' | 'default' | string;
  timings_persisted: boolean;
  updated_at?: string | null;
}

export interface DepartmentProgressItem {
  department_id: string;
  code: string;
  name: string;
  confirmed_sections: number;
  total_sections: number;
  progress_percent: number;
}

export interface WorkloadBucketItem {
  label: string;
  count: number;
}

export interface RecentGenerationItem {
  run_id: string;
  timetable_id?: string | null;
  timetable_name: string;
  generation_mode: 'Sequential' | 'Combined' | 'Unavailable' | string;
  scheduled_periods?: number | null;
  required_periods?: number | null;
  completion_percent?: number | null;
  status: 'Confirmed' | 'Draft' | 'Superseded' | 'Failed' | string;
  is_partial: boolean;
  generated_at: string;
  primary_section_id?: string | null;
}

export interface DashboardSummaryResponse {
  academic_term?: string | null;
  departments_count: number;
  sections_count: number;
  faculty_count: number;
  confirmed_sections_count: number;
  pending_sections_count: number;
  confirmed_section_ids?: string[];
  department_progress: DepartmentProgressItem[];
  workload_buckets: WorkloadBucketItem[];
  average_workload: number;
  approaching_limit_count: number;
  within_limit_count: number;
  exceeding_limit_count: number;
  total_faculty_evaluated: number;
  recent_generations: RecentGenerationItem[];
}

export interface ConflictingConfirmedSectionItem {
  section_id: string;
  section_name: string;
  existing_timetable_id: string;
}

export interface SectionReviewItem {
  section_id: string;
  section_name: string;
  scheduled_periods: number;
  required_periods: number;
  assigned_faculty_count: number;
  is_complete: boolean;
  has_existing_confirmed: boolean;
}

export interface TimetableReviewSummaryResponse {
  timetable_id: string;
  run_id: string;
  academic_term: string;
  is_published: boolean;
  solver_status: string;
  solve_time_seconds: number;
  is_partial: boolean;
  total_scheduled_periods: number;
  total_required_periods: number;
  unscheduled_periods: number;
  hard_violations_count: number;
  conflicting_confirmed_sections: ConflictingConfirmedSectionItem[];
  sections: SectionReviewItem[];
}
