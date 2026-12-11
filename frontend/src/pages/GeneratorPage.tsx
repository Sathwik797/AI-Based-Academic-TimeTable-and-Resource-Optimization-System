import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Eye,
  Info,
  Layers,
  Loader2,
  Pencil,
  Play,
  RotateCcw,
  ShieldCheck,
  User,
  Users,
  XCircle,
} from 'lucide-react';
import { MainLayout } from '../components/layout/MainLayout';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import { useTerm } from '../context/TermContext';
import {
  AcademicTermSettings,
  AcademicYear,
  Classroom,
  CourseAssignment,
  Curriculum,
  Department,
  FacultyEligibility,
  GenerationResponse,
  Section,
  SoftWeights,
  Subject,
  TimetableReviewSummaryResponse,
} from '../types';

type WorkflowStage = 'configure' | 'results';
type GenerationMode = 'individual' | 'all';

const DEFAULT_WEIGHTS: SoftWeights = {
  w_faculty_gaps: 8,
  w_consecutive_workload: 6,
  w_daily_workload_balance: 5,
  w_weekly_workload_balance: 3,
  w_subject_distribution: 7,
  w_undesirable_slots: 2,
  w_lab_fragmentation: 4,
  w_section_gaps: 6,
};

function yearLabel(year: number): string {
  if (year === 1) return '1st Year';
  if (year === 2) return '2nd Year';
  if (year === 3) return '3rd Year';
  return `${year}th Year`;
}

export const GeneratorPage: React.FC = () => {
  const { selectedTerm, formatTermLabel } = useTerm();

  // Workflow stage
  const [stage, setStage] = useState<WorkflowStage>('configure');

  // Academic & settings data
  const [departments, setDepartments] = useState<Department[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [sections, setSections] = useState<Section[]>([]);
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [eligibilities, setEligibilities] = useState<FacultyEligibility[]>([]);
  const [assignments, setAssignments] = useState<CourseAssignment[]>([]);
  const [termSettings, setTermSettings] = useState<AcademicTermSettings | null>(null);
  const [confirmedSectionIds, setConfirmedSectionIds] = useState<Set<string>>(new Set());
  const [dataLoading, setDataLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Configuration selections (preserved across stage switches)
  const [selectedDeptId, setSelectedDeptId] = useState('');
  const [selectedYearNum, setSelectedYearNum] = useState<number>(1);
  const [selectedSemNum, setSelectedSemNum] = useState<number>(1);
  const [generationMode, setGenerationMode] = useState<GenerationMode>('all');
  const [selectedSectionId, setSelectedSectionId] = useState<string>('');

  // Advanced optimization settings (collapsed by default)
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [timeLimit, setTimeLimit] = useState<number>(15);
  const [weights, setWeights] = useState<SoftWeights>(DEFAULT_WEIGHTS);

  // Generation & Results state
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<GenerationResponse | null>(null);
  const [reviewSummary, setReviewSummary] = useState<TimetableReviewSummaryResponse | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [confirmSuccess, setConfirmSuccess] = useState<string | null>(null);
  const [replaceModalOpen, setReplaceModalOpen] = useState(false);

  // Load static academic entities
  useEffect(() => {
    let active = true;
    setDataLoading(true);
    setLoadError(null);
    Promise.all([
      academicApi.getDepartments(),
      academicApi.getAcademicYears(),
      academicApi.getSections(),
      academicApi.getClassrooms(),
      academicApi.getSubjects(),
      academicApi.getCurricula(),
      academicApi.getFacultyEligibility(),
      academicApi.getCourseAssignments(),
    ])
      .then(([depts, ays, secs, rooms, subs, curs, eligs, asgs]) => {
        if (!active) return;
        setDepartments(depts);
        setAcademicYears(ays);
        setSections(secs);
        setClassrooms(rooms);
        setSubjects(subs);
        setCurricula(curs);
        setEligibilities(eligs);
        setAssignments(asgs);
        if (depts.length > 0 && !selectedDeptId) {
          setSelectedDeptId(depts[0].id);
        }
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.response?.data?.detail || 'Failed to load academic data.');
      })
      .finally(() => {
        if (active) setDataLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Load term-specific settings & confirmed sections whenever selectedTerm changes
  useEffect(() => {
    if (!selectedTerm) return;
    let active = true;
    Promise.all([
      academicApi.getTermSettings(selectedTerm),
      timetableApi.getDashboardSummary(selectedTerm),
    ])
      .then(([ts, dash]) => {
        if (!active) return;
        setTermSettings(ts);
        setConfirmedSectionIds(new Set(dash.confirmed_section_ids || []));
      })
      .catch(() => {
        if (!active) return;
        setTermSettings(null);
      });
    return () => {
      active = false;
    };
  }, [selectedTerm]);

  const termAcademicYears = useMemo(() => {
    if (!selectedTerm) return academicYears;
    return academicYears.filter((ay) => ay.academic_term === selectedTerm);
  }, [academicYears, selectedTerm]);

  const isOddTerm = useMemo(() => {
    if (!selectedTerm) return null;
    if (/ODD/i.test(selectedTerm)) return true;
    if (/EVEN/i.test(selectedTerm)) return false;
    return null;
  }, [selectedTerm]);

  const availableYears = useMemo(() => {
    const yrs = termAcademicYears
      .filter((ay) => !selectedDeptId || ay.department_id === selectedDeptId)
      .map((ay) => ay.year_number);
    const unique = Array.from(new Set(yrs)).sort((a, b) => a - b);
    return unique.length > 0 ? unique : [1, 2, 3, 4];
  }, [termAcademicYears, selectedDeptId]);

  const availableSemesters = useMemo(() => {
    const sems = termAcademicYears
      .filter(
        (ay) =>
          (!selectedDeptId || ay.department_id === selectedDeptId) &&
          ay.year_number === selectedYearNum
      )
      .map((ay) => ay.semester);
    const validForYear = [selectedYearNum * 2 - 1, selectedYearNum * 2];
    const filtered = Array.from(new Set(sems))
      .filter((s) => validForYear.includes(s))
      .sort((a, b) => a - b);
    if (filtered.length > 0) return filtered;
    if (isOddTerm === true) return [validForYear[0]];
    if (isOddTerm === false) return [validForYear[1]];
    return validForYear;
  }, [termAcademicYears, selectedDeptId, selectedYearNum, isOddTerm]);

  useEffect(() => {
    if (!availableYears.includes(selectedYearNum)) {
      setSelectedYearNum(availableYears[0]);
    }
  }, [availableYears, selectedYearNum]);

  useEffect(() => {
    if (!availableSemesters.includes(selectedSemNum)) {
      setSelectedSemNum(availableSemesters[0]);
    }
  }, [availableSemesters, selectedSemNum]);

  const matchedAcademicYear = useMemo(
    () =>
      termAcademicYears.find(
        (ay) =>
          ay.department_id === selectedDeptId &&
          ay.year_number === selectedYearNum &&
          ay.semester === selectedSemNum
      ) || null,
    [termAcademicYears, selectedDeptId, selectedYearNum, selectedSemNum]
  );

  const scopeSections = useMemo(() => {
    if (!matchedAcademicYear) return [];
    return sections
      .filter((s) => s.academic_year_id === matchedAcademicYear.id)
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [sections, matchedAcademicYear]);

  useEffect(() => {
    if (scopeSections.length > 0) {
      if (!scopeSections.some((s) => s.id === selectedSectionId)) {
        setSelectedSectionId(scopeSections[0].id);
      }
    } else {
      setSelectedSectionId('');
    }
  }, [scopeSections, selectedSectionId]);

  const targetSections = useMemo(() => {
    if (generationMode === 'individual') {
      const sec = scopeSections.find((s) => s.id === selectedSectionId);
      return sec ? [sec] : [];
    }
    return scopeSections;
  }, [generationMode, scopeSections, selectedSectionId]);

  const targetSectionIds = useMemo(() => new Set(targetSections.map((s) => s.id)), [targetSections]);

  const targetAssignments = useMemo(
    () => assignments.filter((a) => targetSectionIds.has(a.section_id)),
    [assignments, targetSectionIds]
  );

  const totalRequiredPeriods = useMemo(
    () => targetAssignments.reduce((sum, a) => sum + a.weekly_periods, 0),
    [targetAssignments]
  );

  const matchedCurriculum = useMemo(
    () =>
      curricula.find(
        (c) =>
          c.department_id === selectedDeptId &&
          c.year_number === selectedYearNum &&
          c.semester === selectedSemNum
      ) || null,
    [curricula, selectedDeptId, selectedYearNum, selectedSemNum]
  );

  // Academic Readiness Checks
  const readiness = useMemo(() => {
    const classroomIds = new Set(classrooms.map((c) => c.id));
    const missingRooms = targetSections.filter((s) => !classroomIds.has(s.fixed_classroom_id));

    const eligSubIds = new Set(eligibilities.map((e) => e.subject_id));
    const reqSubjectIds = new Set(targetAssignments.filter((a) => a.requires_faculty !== false).map((a) => a.subject_id));
    const unstaffedSubs = Array.from(reqSubjectIds).filter((sid) => !eligSubIds.has(sid));

    const hasValidCombo = Boolean(matchedAcademicYear);
    const hasSections = targetSections.length > 0;
    const hasRequirements = targetAssignments.length > 0 && totalRequiredPeriods > 0;
    const hasCurriculum = Boolean(matchedCurriculum && matchedCurriculum.subjects.length > 0);

    const availableAcademicPerSec = termSettings?.available_academic_periods ?? null;
    const maxSecReq = targetSections.reduce((mx, s) => {
      const sum = targetAssignments
        .filter((a) => a.section_id === s.id)
        .reduce((acc, a) => acc + a.weekly_periods, 0);
      return Math.max(mx, sum);
    }, 0);
    const exceedsCapacity =
      availableAcademicPerSec !== null && maxSecReq > (termSettings?.total_weekly_periods ?? 999);

    const blockingIssues: string[] = [];
    if (!hasValidCombo) blockingIssues.push('No academic year offering matches this combination.');
    if (!hasSections) blockingIssues.push('No sections registered for the selected scope.');
    if (!hasRequirements) blockingIssues.push('No weekly course requirements assigned to selected sections.');
    if (missingRooms.length > 0) blockingIssues.push('Some sections are missing a permanent classroom.');

    const warnings: string[] = [];
    if (!hasCurriculum) warnings.push('Curriculum template not found (using existing section assignments).');
    if (unstaffedSubs.length > 0) warnings.push(`${unstaffedSubs.length} subject(s) have no eligible faculty assigned.`);
    if (exceedsCapacity) warnings.push('Section weekly periods exceed configured weekly teaching slots.');

    const items = [
      {
        label: 'Curriculum configured',
        status: hasCurriculum ? 'ready' : 'warning',
        detail: matchedCurriculum
          ? `${matchedCurriculum.subjects.length} subjects`
          : 'Not configured',
      },
      {
        label: 'Sections registered',
        status: hasSections ? 'ready' : 'error',
        detail: hasSections ? `${targetSections.length} section${targetSections.length > 1 ? 's' : ''}` : '0 sections',
      },
      {
        label: 'Classrooms assigned',
        status: hasSections && missingRooms.length === 0 ? 'ready' : hasSections ? 'error' : 'warning',
        detail:
          !hasSections
            ? 'Pending sections'
            : missingRooms.length === 0
            ? 'All required classrooms'
            : `${missingRooms.length} missing`,
      },
      {
        label: 'Faculty eligibility',
        status: !hasRequirements ? 'warning' : unstaffedSubs.length === 0 ? 'ready' : 'warning',
        detail: !hasRequirements
          ? 'No requirements yet'
          : unstaffedSubs.length === 0
          ? 'Eligible faculty available'
          : `${unstaffedSubs.length} subject(s) missing faculty`,
      },
      {
        label: 'Weekly requirements',
        status: !hasRequirements ? 'error' : exceedsCapacity ? 'warning' : 'ready',
        detail: hasRequirements ? `${totalRequiredPeriods} periods` : '0 periods scheduled',
      },
      {
        label: 'Academic settings',
        status: termSettings ? 'ready' : 'warning',
        detail: termSettings
          ? termSettings.source === 'persisted'
            ? 'Configured for this term'
            : termSettings.source === 'confirmed_timetable'
            ? 'Preserved from confirmed grid'
            : 'Using term defaults'
          : 'Loading...',
      },
    ];

    const canGenerate = blockingIssues.length === 0;
    const overallStatus: 'ready' | 'warning' | 'blocked' = !canGenerate
      ? 'blocked'
      : warnings.length > 0
      ? 'warning'
      : 'ready';

    return { items, blockingIssues, warnings, canGenerate, overallStatus };
  }, [
    classrooms,
    targetSections,
    eligibilities,
    targetAssignments,
    matchedAcademicYear,
    totalRequiredPeriods,
    matchedCurriculum,
    termSettings,
  ]);

  const conflictingConfirmedInScope = useMemo(
    () => targetSections.filter((s) => confirmedSectionIds.has(s.id)),
    [targetSections, confirmedSectionIds]
  );

  const selectedDept = useMemo(
    () => departments.find((d) => d.id === selectedDeptId) || null,
    [departments, selectedDeptId]
  );

  const handleGenerate = async () => {
    if (!readiness.canGenerate || generating) return;
    setGenerating(true);
    setResult(null);
    setReviewSummary(null);
    setConfirmError(null);
    setConfirmSuccess(null);

    try {
      const timeGrid = termSettings?.time_grid ?? {
        days: [0, 1, 2, 3, 4, 5],
        periods_per_day: 7,
        break_periods: [3],
      };

      const res = await timetableApi.generateTimetable({
        config_name: `${selectedDept?.code || 'DEPT'} Y${selectedYearNum} S${selectedSemNum} (${generationMode})`,
        academic_term: selectedTerm || undefined,
        academic_year_id: matchedAcademicYear?.id,
        section_id: generationMode === 'individual' ? selectedSectionId : undefined,
        allocate_lab_rooms: false,
        publish: false, // Draft by default
        confirm_regenerate: false,
        time_limit_seconds: timeLimit,
        random_seed: 42,
        allow_partial: true, // Best-effort generation enabled by default
        weights,
        time_grid: timeGrid,
      });

      setResult(res);
      if (res.timetable_id) {
        try {
          const summary = await timetableApi.getTimetableReviewSummary(res.timetable_id);
          setReviewSummary(summary);
        } catch {
          setReviewSummary(null);
        }
      }
      setStage('results');
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setResult({
        run_id: 'ERR_RUN',
        timetable_id: null,
        academic_term: selectedTerm || null,
        status: 'MODEL_INVALID',
        solve_time_seconds: 0,
        objective_value: null,
        is_partial: false,
        scheduled_sessions_count: 0,
        unscheduled_sessions_count: 0,
        validation_report: null,
        diagnosis_report: null,
        error_message: typeof detail === 'string' ? detail : err?.message || 'Generation failed.',
      });
      setStage('results');
    } finally {
      setGenerating(false);
    }
  };

  const executePublish = async (confirmReplace: boolean) => {
    if (!result?.timetable_id) return;
    setConfirming(true);
    setConfirmError(null);
    try {
      await timetableApi.publishTimetable(result.timetable_id, confirmReplace);
      const updated = await timetableApi.getTimetableReviewSummary(result.timetable_id);
      setReviewSummary(updated);
      setReplaceModalOpen(false);
      setConfirmSuccess('Timetables confirmed and published successfully.');
      if (selectedTerm) {
        const dash = await timetableApi.getDashboardSummary(selectedTerm);
        setConfirmedSectionIds(new Set(dash.confirmed_section_ids || []));
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setConfirmError(
        typeof detail === 'string'
          ? detail
          : detail?.message || 'Confirmation failed due to hard constraint or scope conflict.'
      );
    } finally {
      setConfirming(false);
    }
  };

  const handleConfirmClick = () => {
    if (!result?.timetable_id) return;
    if ((reviewSummary?.conflicting_confirmed_sections.length ?? 0) > 0) {
      setReplaceModalOpen(true);
    } else {
      executePublish(false);
    }
  };

  const isSuccess =
    result !== null &&
    (result.status === 'OPTIMAL' || result.status === 'FEASIBLE') &&
    result.validation_report?.is_valid === true;
  const isPartialResult = Boolean(result?.is_partial || reviewSummary?.is_partial);

  return (
    <MainLayout title="Generate Timetable">
      <div className="space-y-3.5">
        {/* Top Header + Step Indicator */}
        <section className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            {stage === 'results' && (
              <button
                type="button"
                onClick={() => setStage('configure')}
                className="h-8 inline-flex items-center gap-1.5 px-3 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12.5px] font-semibold text-[#18181B] transition-colors shrink-0"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back to Configuration</span>
              </button>
            )}
            <div className="w-9 h-9 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
              {stage === 'configure' ? <Play className="w-4 h-4" /> : <Layers className="w-4 h-4" />}
            </div>
            <div className="min-w-0">
              <h1 className="text-[20px] font-bold text-[#18181B] tracking-tight leading-tight">
                {stage === 'configure' ? 'Generate Timetable' : 'Generation Results'}
              </h1>
              <p className="text-[12.5px] text-[#52525B] truncate">
                {stage === 'configure'
                  ? 'Automatically create optimized academic timetables.'
                  : 'Review the generated timetable before confirmation.'}
              </p>
            </div>
          </div>

          {/* Compact 2-Step Indicator */}
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setStage('configure')}
              className={`h-7 inline-flex items-center gap-1.5 px-2.5 rounded-full text-[12px] font-semibold transition-colors ${
                stage === 'configure'
                  ? 'bg-[#EEF2FF] text-[#4F46E5]'
                  : 'bg-white border border-[#E2E8F0] text-[#52525B] hover:text-[#18181B]'
              }`}
            >
              <span>1. Configure</span>
            </button>
            <ChevronRight className="w-3.5 h-3.5 text-[#71717A]" />
            <button
              type="button"
              disabled={!result}
              onClick={() => result && setStage('results')}
              className={`h-7 inline-flex items-center gap-1.5 px-2.5 rounded-full text-[12px] font-semibold transition-colors disabled:opacity-50 ${
                stage === 'results'
                  ? 'bg-[#EEF2FF] text-[#4F46E5]'
                  : 'bg-white border border-[#E2E8F0] text-[#52525B]'
              }`}
            >
              <span>2. Review & Confirm</span>
            </button>
          </div>
        </section>

        {loadError && (
          <div className="p-3 rounded-xl bg-[#FEF2F2] border border-red-200 text-red-700 text-[12.5px] font-medium flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{loadError}</span>
          </div>
        )}

        {/* STAGE 1: CONFIGURATION */}
        {stage === 'configure' && (
          <div className="space-y-3">
            {/* Academic Selection + Academic Readiness */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5">
              {/* Left: Academic Selection & Generation Mode */}
              <div className="lg:col-span-7 bg-white border border-[#E2E8F0] rounded-xl p-4 space-y-3.5">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
                    <Layers className="w-4 h-4" />
                  </div>
                  <div>
                    <h2 className="text-[14.5px] font-bold text-[#18181B] leading-tight">
                      Academic Selection
                    </h2>
                    <p className="text-[12px] text-[#52525B]">
                      Choose the department, academic year and semester for timetable generation.
                    </p>
                  </div>
                </div>

                {/* 3 Academic Selectors */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                  <div>
                    <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                      Department
                    </label>
                    <select
                      value={selectedDeptId}
                      onChange={(e) => setSelectedDeptId(e.target.value)}
                      disabled={dataLoading || departments.length === 0}
                      className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
                    >
                      {departments.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.code} — {d.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                      B.Tech Year
                    </label>
                    <select
                      value={selectedYearNum}
                      onChange={(e) => setSelectedYearNum(Number(e.target.value))}
                      className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
                    >
                      {availableYears.map((y) => (
                        <option key={y} value={y}>
                          {yearLabel(y)}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                      Semester
                    </label>
                    <select
                      value={selectedSemNum}
                      onChange={(e) => setSelectedSemNum(Number(e.target.value))}
                      className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
                    >
                      {availableSemesters.map((s) => (
                        <option key={s} value={s}>
                          Semester {s}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Generation Mode */}
                <div className="space-y-2 pt-1">
                  <div className="flex items-center gap-2">
                    <Play className="w-3.5 h-3.5 text-[#4F46E5]" />
                    <span className="text-[13px] font-bold text-[#18181B]">Generation Mode</span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {/* Individual Section */}
                    <div
                      role="button"
                      tabIndex={0}
                      onClick={() => setGenerationMode('individual')}
                      onKeyDown={(e) => e.key === 'Enter' && setGenerationMode('individual')}
                      className={`rounded-xl p-3 border text-left cursor-pointer transition-colors ${
                        generationMode === 'individual'
                          ? 'bg-[#EEF2FF]/50 border-[#6366F1]'
                          : 'bg-white border-[#E2E8F0] hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <span
                          className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                            generationMode === 'individual'
                              ? 'border-[#4F46E5] bg-[#4F46E5]'
                              : 'border-[#CBD5E1]'
                          }`}
                        >
                          {generationMode === 'individual' && (
                            <span className="w-1.5 h-1.5 rounded-full bg-white" />
                          )}
                        </span>
                        <User className="w-3.5 h-3.5 text-[#4F46E5]" />
                        <span className="text-[13px] font-semibold text-[#18181B]">
                          Individual Section
                        </span>
                      </div>
                      <p className="text-[11.5px] text-[#52525B] mt-1">
                        Generate a timetable for one section at a time.
                      </p>
                      {generationMode === 'individual' && (
                        <div className="mt-2" onClick={(e) => e.stopPropagation()}>
                          <select
                            value={selectedSectionId}
                            onChange={(e) => setSelectedSectionId(e.target.value)}
                            disabled={scopeSections.length === 0}
                            aria-label="Select section"
                            className="w-full h-8 px-2 rounded-lg border border-[#E2E8F0] bg-white text-[12px] font-medium text-[#18181B]"
                          >
                            {scopeSections.length === 0 ? (
                              <option value="">No sections available</option>
                            ) : (
                              scopeSections.map((s) => (
                                <option key={s.id} value={s.id}>
                                  {s.name}
                                  {confirmedSectionIds.has(s.id) ? ' (Confirmed)' : ''}
                                </option>
                              ))
                            )}
                          </select>
                        </div>
                      )}
                    </div>

                    {/* All Sections */}
                    <div
                      role="button"
                      tabIndex={0}
                      onClick={() => setGenerationMode('all')}
                      onKeyDown={(e) => e.key === 'Enter' && setGenerationMode('all')}
                      className={`rounded-xl p-3 border text-left cursor-pointer transition-colors ${
                        generationMode === 'all'
                          ? 'bg-[#EEF2FF]/50 border-[#6366F1]'
                          : 'bg-white border-[#E2E8F0] hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <span
                          className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                            generationMode === 'all'
                              ? 'border-[#4F46E5] bg-[#4F46E5]'
                              : 'border-[#CBD5E1]'
                          }`}
                        >
                          {generationMode === 'all' && (
                            <span className="w-1.5 h-1.5 rounded-full bg-white" />
                          )}
                        </span>
                        <Users className="w-3.5 h-3.5 text-[#4F46E5]" />
                        <span className="text-[13px] font-semibold text-[#18181B]">
                          All Sections
                        </span>
                      </div>
                      <p className="text-[11.5px] text-[#52525B] mt-1">
                        Generate timetables for all sections in the selected year together.
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-1">
                        {scopeSections.length === 0 ? (
                          <span className="text-[11px] text-[#71717A]">0 sections</span>
                        ) : (
                          <>
                            {scopeSections.map((s) => (
                              <span
                                key={s.id}
                                className="px-2 py-0.5 rounded bg-[#EEF2FF] text-[#4F46E5] text-[11px] font-semibold"
                              >
                                {s.name}
                              </span>
                            ))}
                            <span className="text-[11px] text-[#52525B] ml-1">
                              {scopeSections.length} selected
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Confirmed timetable protection notice */}
                {conflictingConfirmedInScope.length > 0 && (
                  <div className="px-3 py-2 rounded-lg bg-[#FFFBEB] border border-amber-200/80 text-amber-900 text-[11.5px] flex items-start gap-2">
                    <Info className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />
                    <span>
                      Confirmed timetables exist for{' '}
                      <span className="font-semibold">
                        {conflictingConfirmedInScope.map((s) => s.name).join(', ')}
                      </span>
                      . Generating creates a draft without altering active confirmed schedules; replacement requires explicit confirmation in Review & Confirm.
                    </span>
                  </div>
                )}
              </div>

              {/* Right: Academic Readiness */}
              <div className="lg:col-span-5 bg-white border border-[#E2E8F0] rounded-xl p-4 flex flex-col justify-between space-y-3">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-2.5">
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                      <h2 className="text-[14.5px] font-bold text-[#18181B]">Academic Readiness</h2>
                    </div>
                    <Link
                      to="/academic"
                      className="text-[11.5px] font-semibold text-[#4F46E5] hover:underline"
                    >
                      Manage →
                    </Link>
                  </div>

                  <div className="space-y-1.5">
                    {readiness.items.map((item) => (
                      <div
                        key={item.label}
                        className={`px-3 py-1.5 rounded-lg flex items-center justify-between gap-2 text-[12px] ${
                          item.status === 'ready'
                            ? 'bg-[#ECFDF5]/80 text-[#18181B]'
                            : item.status === 'warning'
                            ? 'bg-[#FFFBEB] text-amber-900'
                            : 'bg-[#FEF2F2] text-red-800'
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          {item.status === 'ready' ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                          ) : item.status === 'warning' ? (
                            <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                          ) : (
                            <XCircle className="w-3.5 h-3.5 text-red-600 shrink-0" />
                          )}
                          <span className="font-semibold truncate">{item.label}</span>
                        </div>
                        <span className="text-[11.5px] font-medium text-[#52525B] shrink-0">
                          {item.detail}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {readiness.warnings.length > 0 && readiness.canGenerate && (
                  <p className="text-[11px] text-amber-800 bg-[#FFFBEB] px-2.5 py-1.5 rounded-lg border border-amber-200/70">
                    {readiness.warnings[0]} Best-effort generation remains available.
                  </p>
                )}
              </div>
            </div>

            {/* Scheduling Configuration Summary (from Academic Settings) */}
            <div className="bg-white border border-[#E2E8F0] rounded-xl p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Calendar className="w-4 h-4 text-[#4F46E5]" />
                  <div>
                    <span className="text-[13.5px] font-bold text-[#18181B]">
                      Scheduling Configuration
                    </span>
                    <span className="text-[11.5px] text-[#52525B] ml-2">
                      {termSettings?.timings_persisted
                        ? `${termSettings.college_start_time} – ${termSettings.college_end_time}`
                        : 'From Academic Settings'}
                    </span>
                  </div>
                </div>
                <Link
                  to="/academic"
                  className="h-7 inline-flex items-center gap-1 px-2.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12px] font-semibold text-[#18181B]"
                >
                  <span>Edit Settings</span>
                  <ArrowRight className="w-3 h-3 text-[#4F46E5]" />
                </Link>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <div className="rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] px-3 py-2">
                  <div className="text-[11px] text-[#52525B]">Working Days</div>
                  <div className="text-[17px] font-bold text-[#18181B]">
                    {termSettings ? termSettings.working_days.length : '—'}
                  </div>
                </div>
                <div className="rounded-lg bg-[#EEF2FF]/60 border border-[#E2E8F0] px-3 py-2">
                  <div className="text-[11px] text-[#52525B]">Periods / Day</div>
                  <div className="text-[17px] font-bold text-[#18181B]">
                    {termSettings ? termSettings.teaching_periods_per_day : '—'}
                  </div>
                </div>
                <div className="rounded-lg bg-[#ECFDF5]/70 border border-[#E2E8F0] px-3 py-2">
                  <div className="text-[11px] text-[#52525B]">Total Weekly Periods</div>
                  <div className="text-[17px] font-bold text-[#18181B]">
                    {termSettings ? termSettings.total_weekly_periods : '—'}
                  </div>
                </div>
                <div className="rounded-lg bg-[#FFFBEB]/80 border border-[#E2E8F0] px-3 py-2">
                  <div className="text-[11px] text-[#52525B]">Available Academic</div>
                  <div className="text-[17px] font-bold text-[#18181B]">
                    {termSettings ? termSettings.available_academic_periods : '—'}
                    {termSettings && (
                      <span className="text-[11px] font-normal text-[#52525B] ml-1">
                        ({termSettings.reserved_activity_periods} activity)
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Collapsible Advanced Optimization Settings */}
            <div className="bg-white border border-[#E2E8F0] rounded-xl overflow-hidden">
              <button
                type="button"
                onClick={() => setAdvancedOpen((prev) => !prev)}
                className="w-full px-4 py-2.5 flex items-center justify-between text-left hover:bg-slate-50/70 transition-colors"
              >
                <div className="flex items-center gap-2">
                  <ChevronDown
                    className={`w-4 h-4 text-[#52525B] transition-transform ${
                      advancedOpen ? 'rotate-180' : ''
                    }`}
                  />
                  <span className="text-[13px] font-bold text-[#18181B]">
                    Advanced Optimization Settings
                  </span>
                </div>
                <span className="text-[11.5px] text-[#71717A]">
                  Solver time, optimization preferences and soft constraint weights
                </span>
              </button>

              {advancedOpen && (
                <div className="px-4 pb-4 pt-2 border-t border-[#E2E8F0] space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2 text-[12px] text-[#52525B]">
                      <Cpu className="w-3.5 h-3.5 text-[#4F46E5]" />
                      <span>Engine: Google OR-Tools CP-SAT · Best-effort partial mode enabled</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setTimeLimit(15);
                        setWeights(DEFAULT_WEIGHTS);
                      }}
                      className="h-7 inline-flex items-center gap-1 px-2.5 rounded-lg border border-[#E2E8F0] text-[11.5px] font-semibold text-[#18181B] hover:bg-slate-50"
                    >
                      <RotateCcw className="w-3 h-3" />
                      <span>Reset to Recommended Defaults</span>
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Solver Time Limit (seconds)
                      </label>
                      <input
                        type="number"
                        min={5}
                        max={120}
                        value={timeLimit}
                        onChange={(e) => setTimeLimit(Math.max(5, Number(e.target.value) || 15))}
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Minimize Faculty Idle Gaps (0–10)
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={weights.w_faculty_gaps}
                        onChange={(e) =>
                          setWeights((w) => ({ ...w, w_faculty_gaps: Number(e.target.value) || 0 }))
                        }
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Avoid Consecutive Teaching (&gt;3 periods)
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={weights.w_consecutive_workload}
                        onChange={(e) =>
                          setWeights((w) => ({
                            ...w,
                            w_consecutive_workload: Number(e.target.value) || 0,
                          }))
                        }
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Daily Workload Balance (0–10)
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={weights.w_daily_workload_balance}
                        onChange={(e) =>
                          setWeights((w) => ({
                            ...w,
                            w_daily_workload_balance: Number(e.target.value) || 0,
                          }))
                        }
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Spread Subject Across Days (0–10)
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={weights.w_subject_distribution}
                        onChange={(e) =>
                          setWeights((w) => ({
                            ...w,
                            w_subject_distribution: Number(e.target.value) || 0,
                          }))
                        }
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                    <div>
                      <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                        Minimize Student Section Gaps (0–10)
                      </label>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={weights.w_section_gaps}
                        onChange={(e) =>
                          setWeights((w) => ({ ...w, w_section_gaps: Number(e.target.value) || 0 }))
                        }
                        className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Bottom Generation Summary & Main Action */}
            <div className="bg-white border border-[#E2E8F0] rounded-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                {readiness.overallStatus === 'ready' ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                ) : readiness.overallStatus === 'warning' ? (
                  <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                ) : (
                  <XCircle className="w-5 h-5 text-red-600 shrink-0" />
                )}
                <div>
                  <div
                    className={`text-[13.5px] font-bold leading-tight ${
                      readiness.overallStatus === 'ready'
                        ? 'text-emerald-700'
                        : readiness.overallStatus === 'warning'
                        ? 'text-amber-800'
                        : 'text-red-700'
                    }`}
                  >
                    {readiness.overallStatus === 'ready'
                      ? 'Ready to Generate'
                      : readiness.overallStatus === 'warning'
                      ? 'Ready with Warnings'
                      : 'Configuration Required'}
                  </div>
                  <div className="text-[12px] text-[#52525B]">
                    {selectedDept?.code || '—'} · {yearLabel(selectedYearNum)} · Semester{' '}
                    {selectedSemNum} · {targetSections.length} Section
                    {targetSections.length === 1 ? '' : 's'}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-4">
                <div className="text-[12.5px] text-[#52525B]">
                  <span className="font-bold text-[#18181B] tabular-nums">
                    {totalRequiredPeriods}
                  </span>{' '}
                  academic periods required
                </div>

                <button
                  type="button"
                  onClick={handleGenerate}
                  disabled={!readiness.canGenerate || generating}
                  className="h-9 inline-flex items-center gap-2 px-4 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[13px] font-semibold disabled:opacity-55 transition-colors shrink-0"
                >
                  {generating ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Generating...</span>
                    </>
                  ) : (
                    <>
                      <Play className="w-3.5 h-3.5" />
                      <span>Generate Timetable</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* STAGE 2: REVIEW & CONFIRM (GENERATION RESULTS) */}
        {stage === 'results' && result && (
          <div className="space-y-3.5">
            {confirmError && (
              <div className="p-3 rounded-xl bg-[#FEF2F2] border border-red-200 text-red-700 text-[12.5px] font-medium flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{confirmError}</span>
              </div>
            )}
            {confirmSuccess && (
              <div className="p-3 rounded-xl bg-[#ECFDF5] border border-emerald-200 text-emerald-800 text-[12.5px] font-medium flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
                <span>{confirmSuccess}</span>
              </div>
            )}

            {/* Result Summary Banner */}
            <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  {isSuccess && !isPartialResult ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                  ) : isSuccess && isPartialResult ? (
                    <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-600 shrink-0" />
                  )}
                  <h2 className="text-[15.5px] font-bold text-[#18181B]">
                    {isSuccess && !isPartialResult
                      ? 'Timetable Generated Successfully'
                      : isSuccess && isPartialResult
                      ? 'Partial Timetable Generated'
                      : result.status === 'UNKNOWN'
                      ? 'Solver Time Limit Reached'
                      : 'Generation Failed'}
                  </h2>
                </div>

                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-[#52525B]">
                    {result.status === 'OPTIMAL'
                      ? 'Proven Optimal'
                      : result.status === 'FEASIBLE'
                      ? 'Feasible Solution'
                      : result.status}
                  </span>
                  {reviewSummary?.is_published ? (
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#ECFDF5] text-emerald-700">
                      Confirmed
                    </span>
                  ) : result.timetable_id ? (
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#EEF2FF] text-[#4F46E5]">
                      Draft · Ready for Review
                    </span>
                  ) : null}
                </div>
              </div>

              {result.error_message && (
                <p className="text-[12.5px] text-red-700 bg-[#FEF2F2] px-3 py-2 rounded-lg border border-red-200">
                  {result.error_message}
                </p>
              )}

              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 flex-1">
                  <div className="rounded-lg bg-[#EEF2FF]/60 border border-[#E2E8F0] px-3 py-2">
                    <div className="text-[11px] text-[#52525B]">Sections</div>
                    <div className="text-[18px] font-bold text-[#18181B]">
                      {reviewSummary ? reviewSummary.sections.length : targetSections.length}
                    </div>
                  </div>
                  <div className="rounded-lg bg-[#EFF6FF]/70 border border-[#E2E8F0] px-3 py-2">
                    <div className="text-[11px] text-[#52525B]">Scheduled Periods</div>
                    <div className="text-[18px] font-bold text-[#18181B] tabular-nums">
                      {reviewSummary
                        ? `${reviewSummary.total_scheduled_periods} / ${reviewSummary.total_required_periods}`
                        : '—'}
                    </div>
                  </div>
                  <div className="rounded-lg bg-[#FFFBEB] border border-[#E2E8F0] px-3 py-2">
                    <div className="text-[11px] text-[#52525B]">Unscheduled</div>
                    <div className="text-[18px] font-bold text-[#18181B] tabular-nums">
                      {reviewSummary ? reviewSummary.unscheduled_periods : '—'}
                    </div>
                  </div>
                  <div className="rounded-lg bg-[#ECFDF5]/70 border border-[#E2E8F0] px-3 py-2">
                    <div className="text-[11px] text-[#52525B]">Verified Conflicts</div>
                    <div className="text-[18px] font-bold text-[#18181B] tabular-nums">
                      {result.validation_report
                        ? result.validation_report.hard_violations_count
                        : 'Not verified'}
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {result.timetable_id && (
                    <Link
                      to={`/timetable?section=${encodeURIComponent(
                        reviewSummary?.sections[0]?.section_id || selectedSectionId || ''
                      )}&timetable_id=${encodeURIComponent(result.timetable_id)}`}
                      className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12.5px] font-semibold text-[#18181B]"
                    >
                      <Eye className="w-3.5 h-3.5 text-[#4F46E5]" />
                      <span>View Timetables</span>
                    </Link>
                  )}

                  {result.timetable_id && isSuccess && !reviewSummary?.is_published && (
                    <button
                      type="button"
                      onClick={handleConfirmClick}
                      disabled={confirming}
                      className="h-9 inline-flex items-center gap-1.5 px-4 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-60"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>{confirming ? 'Confirming...' : 'Confirm Timetables'}</span>
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => setStage('configure')}
                    className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12.5px] font-semibold text-[#18181B]"
                  >
                    <RotateCcw className="w-3.5 h-3.5 text-[#52525B]" />
                    <span>Generate Again</span>
                  </button>
                </div>
              </div>
            </div>

            {/* Section-wise Review + Generation Details */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5">
              {/* Left: Section-wise Review */}
              <div className="lg:col-span-7 space-y-3">
                <div className="bg-white border border-[#E2E8F0] rounded-xl overflow-hidden">
                  <div className="px-4 py-2.5 border-b border-[#E2E8F0] flex items-center gap-2">
                    <Layers className="w-4 h-4 text-[#4F46E5]" />
                    <h3 className="text-[14px] font-bold text-[#18181B]">Section-wise Review</h3>
                  </div>

                  <div className="app-table-container max-h-[240px] overflow-y-auto">
                    <table className="w-full text-left border-collapse min-w-[520px]">
                      <thead>
                        <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
                          <th className="py-2 px-4">Section</th>
                          <th className="py-2 px-3">Scheduled Periods</th>
                          <th className="py-2 px-3">Faculty</th>
                          <th className="py-2 px-3">Status</th>
                          <th className="py-2 px-4 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#E2E8F0]/80 text-[12.5px] text-[#18181B]">
                        {!reviewSummary || reviewSummary.sections.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="py-6 text-center text-[#71717A]">
                              No section timetable entries were produced for this run.
                            </td>
                          </tr>
                        ) : (
                          reviewSummary.sections.map((sec) => (
                            <tr key={sec.section_id} className="h-10 hover:bg-[#F8FAFC]/70">
                              <td className="py-1.5 px-4 font-semibold">{sec.section_name}</td>
                              <td className="py-1.5 px-3 tabular-nums">
                                {sec.scheduled_periods} / {sec.required_periods} periods
                              </td>
                              <td className="py-1.5 px-3 tabular-nums text-[#52525B]">
                                {sec.assigned_faculty_count} faculty
                              </td>
                              <td className="py-1.5 px-3">
                                {sec.is_complete ? (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#ECFDF5] text-emerald-700">
                                    <CheckCircle2 className="w-3 h-3" />
                                    Complete
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#FFFBEB] text-amber-700">
                                    <AlertTriangle className="w-3 h-3" />
                                    Incomplete
                                  </span>
                                )}
                              </td>
                              <td className="py-1.5 px-4 text-right">
                                <Link
                                  to={`/timetable?section=${encodeURIComponent(
                                    sec.section_id
                                  )}&timetable_id=${encodeURIComponent(reviewSummary.timetable_id)}`}
                                  className="h-7 inline-flex items-center gap-1 px-2.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12px] font-semibold text-[#4F46E5]"
                                >
                                  <Pencil className="w-3 h-3" />
                                  <span>Review</span>
                                </Link>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Partial / Infeasible Diagnostics */}
                {result.diagnosis_report &&
                  (result.diagnosis_report.unscheduled_sessions.length > 0 ||
                    result.diagnosis_report.items.length > 0) && (
                    <div className="bg-white border border-amber-200 rounded-xl p-3.5 space-y-2">
                      <div className="flex items-center gap-2 text-[13px] font-bold text-amber-900">
                        <AlertTriangle className="w-4 h-4 text-amber-600" />
                        <span>
                          Unscheduled Requirements & Diagnostics ({result.diagnosis_report.summary})
                        </span>
                      </div>
                      <div className="space-y-1.5 max-h-40 overflow-y-auto text-[12px]">
                        {result.diagnosis_report.unscheduled_sessions.map((u) => (
                          <div
                            key={u.session_id}
                            className="p-2 rounded-lg bg-[#FFFBEB] border border-amber-200/70"
                          >
                            <div className="font-semibold text-[#18181B]">
                              {u.subject_id} · {u.section_id} — {u.duration} unscheduled period(s)
                            </div>
                            <div className="text-[#52525B]">{u.reason}</div>
                          </div>
                        ))}
                        {result.diagnosis_report.items.map((it, idx) => (
                          <div
                            key={idx}
                            className="p-2 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0]"
                          >
                            <div className="font-semibold text-[#18181B]">
                              [{it.severity === 'PROVEN' ? 'Verified Cause' : 'Possible Issue'}]{' '}
                              {it.title}
                            </div>
                            <div className="text-[#52525B]">{it.explanation}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </div>

              {/* Right: Generation Details */}
              <div className="lg:col-span-5 bg-white border border-[#E2E8F0] rounded-xl p-4 space-y-2.5">
                <div className="flex items-center gap-2 pb-2 border-b border-[#E2E8F0]">
                  <Info className="w-4 h-4 text-[#4F46E5]" />
                  <h3 className="text-[14px] font-bold text-[#18181B]">Generation Details</h3>
                </div>

                <div className="space-y-2 text-[12.5px]">
                  <div className="flex items-center justify-between">
                    <span className="text-[#52525B]">Generation Mode</span>
                    <span className="px-2 py-0.5 rounded bg-[#EEF2FF] text-[#4F46E5] font-semibold text-[11.5px]">
                      {generationMode === 'all' ? 'All Sections' : 'Individual Section'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#52525B]">Academic Term</span>
                    <span className="font-semibold text-[#18181B]">
                      {formatTermLabel(selectedTerm)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#52525B]">Scope</span>
                    <span className="font-semibold text-[#18181B]">
                      {selectedDept?.code} · {yearLabel(selectedYearNum)} · Sem {selectedSemNum}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#52525B]">Working Days / Periods</span>
                    <span className="font-semibold text-[#18181B]">
                      {termSettings
                        ? `${termSettings.working_days.length} days · ${termSettings.teaching_periods_per_day} periods/day`
                        : '—'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#52525B]">Solver Execution Time</span>
                    <span className="font-medium text-[#52525B] tabular-nums flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {(result.solve_time_seconds * 1000).toFixed(0)} ms
                    </span>
                  </div>
                </div>

                <div className="pt-2 border-t border-[#E2E8F0]">
                  {(reviewSummary?.conflicting_confirmed_sections.length ?? 0) > 0 &&
                  !reviewSummary?.is_published ? (
                    <div className="px-3 py-2 rounded-lg bg-[#FFFBEB] border border-amber-200 text-amber-900 text-[11.5px] flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                      <span>
                        Confirming will replace existing confirmed schedules for:{' '}
                        <strong>
                          {reviewSummary?.conflicting_confirmed_sections
                            .map((c) => c.section_name)
                            .join(', ')}
                        </strong>
                        .
                      </span>
                    </div>
                  ) : (
                    <div className="px-3 py-2 rounded-lg bg-[#ECFDF5] border border-emerald-200/70 text-emerald-800 text-[11.5px] flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                      <span>Previously confirmed timetables outside this scope are protected.</span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Explicit Replacement Confirmation Modal */}
        {replaceModalOpen && reviewSummary && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div
              className="fixed inset-0 bg-slate-900/35 backdrop-blur-[1px]"
              onClick={() => setReplaceModalOpen(false)}
            />
            <div className="relative z-10 w-full max-w-md bg-white border border-[#E2E8F0] rounded-xl shadow-xl p-4 space-y-3">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-[14.5px]">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Replace Existing Confirmed Timetables?</span>
              </div>
              <p className="text-[12.5px] text-[#52525B]">
                The following section(s) already have active confirmed timetables in{' '}
                <strong>{formatTermLabel(selectedTerm)}</strong>:
              </p>
              <ul className="list-disc pl-5 text-[12.5px] text-[#18181B] space-y-0.5">
                {reviewSummary.conflicting_confirmed_sections.map((c) => (
                  <li key={c.section_id}>
                    <strong>{c.section_name}</strong> ({c.existing_timetable_id})
                  </li>
                ))}
              </ul>
              <p className="text-[12px] text-[#52525B]">
                Unaffected sections will be preserved. Confirming will revalidate college-wide
                faculty conflicts and workload limits.
              </p>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setReplaceModalOpen(false)}
                  className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() => executePublish(true)}
                  disabled={confirming}
                  className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-60"
                >
                  {confirming ? 'Confirming...' : 'Confirm & Replace'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};
