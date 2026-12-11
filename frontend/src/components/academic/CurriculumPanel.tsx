import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  Calendar,
  Check,
  CheckCircle2,
  Eye,
  Layers,
  Pencil,
  Plus,
  Save,
  Trash2,
  Zap,
} from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import {
  AcademicTermSettings,
  AcademicYear,
  Curriculum,
  CurriculumApplyResponse,
  CurriculumSubject,
  Department,
  Section,
  SectionPeriodSummary,
  Subject,
} from '../../types';
import { useTerm } from '../../context/TermContext';
import { Modal } from './Modal';

interface Props {
  departments: Department[];
  academicYears: AcademicYear[];
  sections: Section[];
  subjects: Subject[];
  onRefresh: () => Promise<void>;
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

function yearLabel(year: number): string {
  if (year === 1) return '1st Year';
  if (year === 2) return '2nd Year';
  if (year === 3) return '3rd Year';
  return `${year}th Year`;
}

const DEFAULT_TOTAL_WEEKLY = 36;
const DEFAULT_RESERVED_ACTIVITY = 6;

export const CurriculumPanel: React.FC<Props> = ({
  departments,
  academicYears,
  sections,
  subjects,
  onRefresh,
  onBanner,
}) => {
  const { selectedTerm } = useTerm();
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [loadingCur, setLoadingCur] = useState(true);

  const [filterDept, setFilterDept] = useState('');
  const [filterYear, setFilterYear] = useState<number>(1);
  const [filterSem, setFilterSem] = useState<number>(1);
  const [periodSummary, setPeriodSummary] = useState<SectionPeriodSummary | null>(null);
  const [termSettings, setTermSettings] = useState<AcademicTermSettings | null>(null);

  // Add subject modal
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [createNewSub, setCreateNewSub] = useState(false);
  const [selectedSubId, setSelectedSubId] = useState('');
  const [newSubCode, setNewSubCode] = useState('');
  const [newSubName, setNewSubName] = useState('');
  const [newSubType, setNewSubType] = useState<'THEORY' | 'PRACTICAL'>('THEORY');
  const [newSubLabType, setNewSubLabType] = useState('');
  const [addWeekly, setAddWeekly] = useState(4);
  const [addBlock, setAddBlock] = useState(1);
  const [addError, setAddError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Edit curriculum subject modal
  const [editingItem, setEditingItem] = useState<CurriculumSubject | null>(null);
  const [editWeekly, setEditWeekly] = useState(4);
  const [editBlock, setEditBlock] = useState(1);
  const [editError, setEditError] = useState<string | null>(null);

  // Preview & Apply modal
  const [applyModalOpen, setApplyModalOpen] = useState(false);
  const [selectedSecIds, setSelectedSecIds] = useState<string[]>([]);
  const [previewResult, setPreviewResult] = useState<CurriculumApplyResponse | null>(null);

  const loadCurricula = async () => {
    setLoadingCur(true);
    try {
      const list = await academicApi.getCurricula();
      setCurricula(list);
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to load curricula.' });
    } finally {
      setLoadingCur(false);
    }
  };

  useEffect(() => {
    loadCurricula();
  }, []);

  useEffect(() => {
    if (departments.length > 0 && !filterDept) {
      setFilterDept(departments[0].id);
    }
  }, [departments, filterDept]);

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

  const deptYears = useMemo(() => {
    const yrs = new Set<number>([
      ...termAcademicYears
        .filter((ay) => !filterDept || ay.department_id === filterDept)
        .map((ay) => ay.year_number),
      ...curricula
        .filter((c) => !filterDept || c.department_id === filterDept)
        .map((c) => c.year_number),
    ]);
    const list = Array.from(yrs).sort((a, b) => a - b);
    return list.length > 0 ? list : [1, 2, 3, 4];
  }, [termAcademicYears, curricula, filterDept]);

  const deptSemesters = useMemo(() => {
    const sems = new Set<number>([
      ...termAcademicYears
        .filter(
          (ay) => (!filterDept || ay.department_id === filterDept) && ay.year_number === filterYear
        )
        .map((ay) => ay.semester),
      ...curricula
        .filter(
          (c) => (!filterDept || c.department_id === filterDept) && c.year_number === filterYear
        )
        .map((c) => c.semester),
    ]);
    if (sems.size === 0) {
      const oddSem = filterYear * 2 - 1;
      const evenSem = filterYear * 2;
      if (isOddTerm === true) return [oddSem];
      if (isOddTerm === false) return [evenSem];
      return [oddSem, evenSem];
    }
    return Array.from(sems).sort((a, b) => a - b);
  }, [termAcademicYears, curricula, filterDept, filterYear, isOddTerm]);

  useEffect(() => {
    if (!deptYears.includes(filterYear)) {
      setFilterYear(deptYears[0]);
    }
  }, [deptYears, filterYear]);

  useEffect(() => {
    if (!deptSemesters.includes(filterSem)) {
      setFilterSem(deptSemesters[0]);
    }
  }, [deptSemesters, filterSem]);

  const activeRegulation = useMemo(() => {
    const matchingAy = termAcademicYears.find(
      (ay) =>
        ay.department_id === filterDept &&
        ay.year_number === filterYear &&
        ay.semester === filterSem &&
        ay.regulation
    );
    return matchingAy?.regulation || 'R23';
  }, [termAcademicYears, filterDept, filterYear, filterSem]);

  const activeCurriculum = useMemo(() => {
    return curricula.find(
      (c) =>
        c.department_id === filterDept &&
        c.year_number === filterYear &&
        c.semester === filterSem
    );
  }, [curricula, filterDept, filterYear, filterSem]);

  const subjectById = useMemo(() => {
    const map = new Map<string, Subject>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  const compatibleSections = useMemo(() => {
    return sections.filter((sec) => {
      const ay = academicYears.find((a) => a.id === sec.academic_year_id);
      return (
        sec.department_id === filterDept &&
        ay &&
        (!selectedTerm || ay.academic_term === selectedTerm) &&
        ay.year_number === filterYear &&
        ay.semester === filterSem
      );
    });
  }, [sections, academicYears, filterDept, selectedTerm, filterYear, filterSem]);

  useEffect(() => {
    if (!selectedTerm) {
      setTermSettings(null);
      return;
    }
    academicApi
      .getTermSettings(selectedTerm)
      .then(setTermSettings)
      .catch(() => setTermSettings(null));
  }, [selectedTerm]);

  useEffect(() => {
    const firstSec = compatibleSections[0];
    if (!firstSec) {
      setPeriodSummary(null);
      return;
    }
    academicApi
      .getSectionPeriodSummary(firstSec.id)
      .then(setPeriodSummary)
      .catch(() => setPeriodSummary(null));
  }, [compatibleSections]);

  // Weekly Period Summary calculations (authoritative term settings -> section summary -> fallback)
  const totalWeeklyPeriods =
    periodSummary?.teachable_capacity ??
    termSettings?.total_weekly_periods ??
    DEFAULT_TOTAL_WEEKLY;
  const reservedActivityPeriods =
    termSettings?.reserved_activity_periods ?? DEFAULT_RESERVED_ACTIVITY;
  const availableAcademicPeriods = Math.max(0, totalWeeklyPeriods - reservedActivityPeriods);
  const isDefaultGrid = periodSummary == null && termSettings?.source !== 'persisted';

  const allocatedPeriods = useMemo(() => {
    if (!activeCurriculum) return 0;
    return activeCurriculum.subjects.reduce((sum, item) => sum + item.default_weekly_periods, 0);
  }, [activeCurriculum]);

  const remainingAcademicPeriods = availableAcademicPeriods - allocatedPeriods;

  const availableSubjectsToAdd = useMemo(() => {
    const usedIds = new Set((activeCurriculum?.subjects || []).map((s) => s.subject_id));
    return subjects.filter((s) => !usedIds.has(s.id));
  }, [subjects, activeCurriculum]);

  const openAddSubject = () => {
    const firstUnused = availableSubjectsToAdd[0];
    setCreateNewSub(!firstUnused);
    setSelectedSubId(firstUnused?.id || '');
    setNewSubCode('');
    setNewSubName('');
    setNewSubType('THEORY');
    setNewSubLabType('');
    setAddWeekly(firstUnused?.subject_type === 'PRACTICAL' ? 2 : 4);
    setAddBlock(firstUnused?.subject_type === 'PRACTICAL' ? 2 : 1);
    setAddError(null);
    setAddModalOpen(true);
  };

  const validateSubjectPeriods = (
    subType: 'THEORY' | 'PRACTICAL',
    weekly: number,
    block: number
  ): string | null => {
    if (!Number.isInteger(weekly) || weekly < 1 || weekly > 15) {
      return 'Weekly periods must be between 1 and 15.';
    }
    if (subType === 'THEORY' && block !== 1) {
      return 'Theory subjects must have a block duration of 1 period.';
    }
    if (!Number.isInteger(block) || block < 1 || block > 4) {
      return 'Block duration must be between 1 and 4 periods.';
    }
    if (weekly < block || weekly % block !== 0) {
      return `Weekly periods (${weekly}) must be a multiple of block duration (${block}).`;
    }
    return null;
  };

  const handleAddSubject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!filterDept) return;
    setAddError(null);

    let effectiveType: 'THEORY' | 'PRACTICAL' = newSubType;
    let targetSubId = selectedSubId;

    if (!createNewSub) {
      const existing = subjectById.get(selectedSubId);
      if (!existing) {
        setAddError('Please select a subject.');
        return;
      }
      effectiveType = existing.subject_type;
      if ((activeCurriculum?.subjects || []).some((s) => s.subject_id === existing.id)) {
        setAddError('This subject is already in the selected curriculum.');
        return;
      }
    } else {
      const cleanCode = newSubCode.trim().toUpperCase();
      const cleanName = newSubName.trim();
      if (!cleanCode || !cleanName) {
        setAddError('Subject code and name are required.');
        return;
      }
      if (subjects.some((s) => s.code.toUpperCase() === cleanCode)) {
        setAddError(`Subject code "${cleanCode}" already exists. Select it from Existing Subject.`);
        return;
      }
    }

    const effectiveBlock = effectiveType === 'THEORY' ? 1 : Number(addBlock);
    const valErr = validateSubjectPeriods(effectiveType, Number(addWeekly), effectiveBlock);
    if (valErr) {
      setAddError(valErr);
      return;
    }

    setSaving(true);
    try {
      // Automatically create underlying curriculum record if none exists yet
      let targetCurriculum = activeCurriculum;
      if (!targetCurriculum) {
        const deptCode = departments.find((d) => d.id === filterDept)?.code || filterDept;
        targetCurriculum = await academicApi.createCurriculum({
          id: `CUR_${deptCode}_${activeRegulation}_Y${filterYear}_S${filterSem}_${Date.now().toString().slice(-3)}`,
          department_id: filterDept,
          regulation: activeRegulation,
          year_number: filterYear,
          semester: filterSem,
          name: `${deptCode} ${activeRegulation} Year ${filterYear} Sem ${filterSem}`,
        });
      }

      if (createNewSub) {
        const cleanCode = newSubCode.trim().toUpperCase();
        const createdSub = await academicApi.createSubject({
          id: `SUB_${cleanCode.replace(/[^A-Z0-9]+/g, '_')}_${Date.now().toString().slice(-3)}`,
          code: cleanCode,
          name: newSubName.trim(),
          subject_type: newSubType,
          required_lab_type: newSubType === 'PRACTICAL' ? newSubLabType.trim() || null : null,
        });
        targetSubId = createdSub.id;
        await onRefresh();
      }

      await academicApi.addCurriculumSubject(targetCurriculum.id, {
        id: `CS_${targetCurriculum.id}_${targetSubId}_${Date.now().toString().slice(-4)}`,
        subject_id: targetSubId,
        default_weekly_periods: Number(addWeekly),
        default_block_size: effectiveBlock,
        applies_to_all_batches: false,
        default_requires_faculty: true,
      });

      setAddModalOpen(false);
      onBanner({ type: 'success', msg: 'Added subject to curriculum.' });
      await loadCurricula();
    } catch (err: any) {
      setAddError(err?.response?.data?.detail || 'Failed to add subject.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveEditItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCurriculum || !editingItem) return;
    const sub = subjectById.get(editingItem.subject_id);
    const subType = sub?.subject_type || 'THEORY';
    const effectiveBlock = subType === 'THEORY' ? 1 : Number(editBlock);

    const valErr = validateSubjectPeriods(subType, Number(editWeekly), effectiveBlock);
    if (valErr) {
      setEditError(valErr);
      return;
    }

    setSaving(true);
    setEditError(null);
    try {
      await academicApi.updateCurriculumSubject(activeCurriculum.id, editingItem.id, {
        default_weekly_periods: Number(editWeekly),
        default_block_size: effectiveBlock,
      });
      setEditingItem(null);
      onBanner({
        type: 'success',
        msg: 'Updated curriculum requirement. Use Save Requirements to sync sections.',
      });
      await loadCurricula();
    } catch (err: any) {
      setEditError(err?.response?.data?.detail || 'Failed to update subject.');
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveItem = async (item: CurriculumSubject) => {
    if (!activeCurriculum) return;
    const sub = subjectById.get(item.subject_id);
    if (!window.confirm(`Remove "${sub?.name || item.subject_id}" from this curriculum?`)) return;
    try {
      await academicApi.removeCurriculumSubject(activeCurriculum.id, item.id);
      onBanner({ type: 'success', msg: 'Removed subject from curriculum.' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to remove subject.' });
    }
  };

  const openApplyModal = async () => {
    if (!activeCurriculum) return;
    if (compatibleSections.length === 0) {
      onBanner({
        type: 'success',
        msg: 'Curriculum requirements are saved (no sections exist in this combination yet to sync).',
      });
      return;
    }
    setSelectedSecIds(compatibleSections.map((s) => s.id));
    setPreviewResult(null);
    setApplyModalOpen(true);
    setSaving(true);
    try {
      const res = await academicApi.applyCurriculum(activeCurriculum.id, {
        section_ids: compatibleSections.map((s) => s.id),
        dry_run: true,
      });
      setPreviewResult(res);
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Preview failed.' });
      setApplyModalOpen(false);
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmApply = async () => {
    if (!activeCurriculum || !previewResult) return;
    setSaving(true);
    try {
      const res = await academicApi.applyCurriculum(activeCurriculum.id, {
        section_ids: selectedSecIds,
        dry_run: false,
        expected_curriculum_revision: previewResult.curriculum_revision,
        assignment_state_hash: previewResult.assignment_state_hash,
      });
      setApplyModalOpen(false);
      onBanner({
        type: 'success',
        msg: `Saved & synced curriculum to ${selectedSecIds.length} section(s): ${res.created_count} created, ${res.updated_count} updated.`,
      });
      await onRefresh();
    } catch (err: any) {
      onBanner({
        type: 'error',
        msg: err?.response?.data?.detail || 'Apply failed (stale preview or confirmed schedule lock).',
      });
    } finally {
      setSaving(false);
    }
  };

  const editingSubType = editingItem
    ? subjectById.get(editingItem.subject_id)?.subject_type || 'THEORY'
    : 'THEORY';
  const addSelectedSubType = createNewSub
    ? newSubType
    : subjectById.get(selectedSubId)?.subject_type || 'THEORY';

  return (
    <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-3.5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <BookOpen className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">
              Curriculum & Subjects
            </h2>
            <p className="text-[12.5px] text-[#52525B]">
              Define shared subjects and weekly period requirements for each branch, year, and semester.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={openAddSubject}
          disabled={!filterDept}
          className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-50 transition-colors shrink-0"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Subject</span>
        </button>
      </div>

      {/* Academic Selectors */}
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={filterDept}
          onChange={(e) => setFilterDept(e.target.value)}
          aria-label="Select Department"
          className="w-40 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
        >
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.code} — {d.name}
            </option>
          ))}
        </select>

        <select
          value={filterYear}
          onChange={(e) => setFilterYear(Number(e.target.value))}
          aria-label="Select B.Tech Year"
          className="w-32 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
        >
          {deptYears.map((y) => (
            <option key={y} value={y}>
              {yearLabel(y)}
            </option>
          ))}
        </select>

        <select
          value={filterSem}
          onChange={(e) => setFilterSem(Number(e.target.value))}
          aria-label="Select Semester"
          className="w-36 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
        >
          {deptSemesters.map((s) => (
            <option key={s} value={s}>
              Semester {s}
            </option>
          ))}
        </select>
      </div>

      {/* Three Compact Pastel Weekly Period Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-3.5 py-2.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <Calendar className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[11.5px] font-medium text-[#52525B]">Total Weekly Periods</div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-[20px] font-bold text-[#18181B] leading-tight">
                {totalWeeklyPeriods}
              </span>
              <span className="text-[11px] text-[#71717A] truncate">
                {isDefaultGrid ? 'Intended default' : 'Configured grid'}
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-xl bg-[#FFFBEB]/70 border border-[#E2E8F0] px-3.5 py-2.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#FFFBEB] text-amber-600 flex items-center justify-center shrink-0">
            <Zap className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[11.5px] font-medium text-[#52525B]">Reserved Activity Periods</div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-[20px] font-bold text-[#18181B] leading-tight">
                {reservedActivityPeriods}
              </span>
              <span className="text-[11px] text-[#71717A] truncate">Intended default</span>
            </div>
          </div>
        </div>

        <div className="rounded-xl bg-[#ECFDF5]/70 border border-[#E2E8F0] px-3.5 py-2.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#ECFDF5] text-emerald-600 flex items-center justify-center shrink-0">
            <Layers className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[11.5px] font-medium text-[#52525B]">Available Academic Periods</div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-[20px] font-bold text-[#18181B] leading-tight">
                {availableAcademicPeriods}
              </span>
              <span className="text-[11px] text-[#71717A] truncate">Academic budget</span>
            </div>
          </div>
        </div>
      </div>

      {/* Curriculum Table or Simplified Empty State */}
      {loadingCur ? (
        <div className="py-8 text-center text-[12px] text-[#71717A]">Loading curriculum...</div>
      ) : !activeCurriculum || activeCurriculum.subjects.length === 0 ? (
        <div className="border border-dashed border-[#E2E8F0] rounded-xl py-8 px-4 text-center space-y-3">
          <p className="text-[13px] text-[#27272A] font-medium">
            No subjects added yet. Add subjects for the selected department, year and semester.
          </p>
          <button
            type="button"
            onClick={openAddSubject}
            disabled={!filterDept}
            className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Subject</span>
          </button>
        </div>
      ) : (
        <>
          <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden max-h-[300px] overflow-y-auto">
            <table className="w-full text-left border-collapse min-w-[640px]">
              <thead className="sticky top-0 z-10">
                <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
                  <th className="py-2 px-4">Subject Code</th>
                  <th className="py-2 px-3">Subject Name</th>
                  <th className="py-2 px-3">Type</th>
                  <th className="py-2 px-3">Weekly Periods</th>
                  <th className="py-2 px-3">Practical Duration</th>
                  <th className="py-2 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]/80 text-[13px] text-[#18181B]">
                {activeCurriculum.subjects.map((item) => {
                  const sub = subjectById.get(item.subject_id);
                  const isPractical = sub?.subject_type === 'PRACTICAL';
                  return (
                    <tr key={item.id} className="h-10 hover:bg-[#F8FAFC]/70 transition-colors">
                      <td className="py-1.5 px-4 font-mono text-[12px] text-[#52525B]">
                        {sub?.code || item.subject_id}
                      </td>
                      <td className="py-1.5 px-3 font-medium text-[#18181B]">
                        {sub?.name || item.subject_id}
                      </td>
                      <td className="py-1.5 px-3">
                        {isPractical ? (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#ECFDF5] text-emerald-700">
                            Practical
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#EEF2FF] text-[#4F46E5]">
                            Theory
                          </span>
                        )}
                      </td>
                      <td className="py-1.5 px-3 tabular-nums font-semibold">
                        {item.default_weekly_periods}
                      </td>
                      <td className="py-1.5 px-3 tabular-nums text-[#52525B]">
                        {isPractical ? `${item.default_block_size} periods` : '1 period'}
                      </td>
                      <td className="py-1.5 px-4 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingItem(item);
                              setEditWeekly(item.default_weekly_periods);
                              setEditBlock(item.default_block_size);
                              setEditError(null);
                            }}
                            title="Edit subject"
                            aria-label={`Edit ${sub?.name || item.subject_id}`}
                            className="p-1.5 rounded-md bg-[#EEF2FF]/70 text-[#4F46E5] hover:bg-[#EEF2FF] transition-colors"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemoveItem(item)}
                            title="Remove subject"
                            aria-label={`Remove ${sub?.name || item.subject_id}`}
                            className="p-1.5 rounded-md text-[#52525B] hover:text-red-600 hover:bg-[#FEF2F2] transition-colors"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Dynamic Allocation Summary & Save Requirements Footer */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0]">
            <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
              {remainingAcademicPeriods < 0 ? (
                <AlertTriangle className="w-4 h-4 text-red-600 shrink-0" />
              ) : (
                <CheckCircle2
                  className={`w-4 h-4 shrink-0 ${
                    remainingAcademicPeriods === 0 ? 'text-emerald-600' : 'text-[#4F46E5]'
                  }`}
                />
              )}
              <span className="font-semibold text-[#18181B]">
                Allocated Academic Periods:{' '}
                <span className="tabular-nums">
                  {allocatedPeriods} / {availableAcademicPeriods}
                </span>
              </span>
              <span
                className={`text-[12px] font-medium ${
                  remainingAcademicPeriods < 0
                    ? 'text-red-600'
                    : remainingAcademicPeriods === 0
                    ? 'text-emerald-700'
                    : 'text-[#52525B]'
                }`}
              >
                {remainingAcademicPeriods < 0
                  ? `· Exceeds budget by ${Math.abs(remainingAcademicPeriods)} periods`
                  : remainingAcademicPeriods === 0
                  ? '· Within academic budget'
                  : `· ${remainingAcademicPeriods} periods remaining`}
              </span>
            </div>

            <button
              type="button"
              onClick={openApplyModal}
              className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors shrink-0"
            >
              <Save className="w-3.5 h-3.5" />
              <span>Save Requirements</span>
            </button>
          </div>
        </>
      )}

      {/* Add Subject Modal */}
      <Modal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        title="Add Subject to Curriculum"
        subtitle="Select an existing subject or create a new one for this academic combination."
      >
        <form onSubmit={handleAddSubject} className="space-y-3">
          {addError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {addError}
            </div>
          )}

          <div className="flex items-center gap-2 text-[12px]">
            <button
              type="button"
              onClick={() => setCreateNewSub(false)}
              disabled={availableSubjectsToAdd.length === 0}
              className={`px-2.5 py-1 rounded-md font-medium disabled:opacity-40 ${
                !createNewSub ? 'bg-[#EEF2FF] text-[#4F46E5]' : 'text-[#52525B] hover:bg-slate-100'
              }`}
            >
              Existing Subject
            </button>
            <button
              type="button"
              onClick={() => setCreateNewSub(true)}
              className={`px-2.5 py-1 rounded-md font-medium ${
                createNewSub ? 'bg-[#EEF2FF] text-[#4F46E5]' : 'text-[#52525B] hover:bg-slate-100'
              }`}
            >
              Create New Subject
            </button>
          </div>

          {!createNewSub ? (
            <div>
              <label className="block text-[12px] font-medium text-[#18181B] mb-1">Subject</label>
              <select
                value={selectedSubId}
                onChange={(e) => {
                  setSelectedSubId(e.target.value);
                  const sub = subjectById.get(e.target.value);
                  if (sub?.subject_type === 'PRACTICAL') {
                    setAddBlock(2);
                    setAddWeekly(2);
                  } else {
                    setAddBlock(1);
                    setAddWeekly(4);
                  }
                }}
                className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
              >
                {availableSubjectsToAdd.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} — {s.name} ({s.subject_type})
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                  Subject Code
                </label>
                <input
                  type="text"
                  value={newSubCode}
                  onChange={(e) => setNewSubCode(e.target.value)}
                  placeholder="e.g. CS501"
                  className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                  Subject Type
                </label>
                <select
                  value={newSubType}
                  onChange={(e) => {
                    const t = e.target.value as 'THEORY' | 'PRACTICAL';
                    setNewSubType(t);
                    setAddBlock(t === 'PRACTICAL' ? 2 : 1);
                    setAddWeekly(t === 'PRACTICAL' ? 2 : 4);
                  }}
                  className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
                >
                  <option value="THEORY">Theory</option>
                  <option value="PRACTICAL">Practical</option>
                </select>
              </div>
              <div className="col-span-2">
                <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                  Subject Name
                </label>
                <input
                  type="text"
                  value={newSubName}
                  onChange={(e) => setNewSubName(e.target.value)}
                  placeholder="e.g. Operating Systems"
                  className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
                />
              </div>
              {newSubType === 'PRACTICAL' && (
                <div className="col-span-2">
                  <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                    Required Lab Type (optional)
                  </label>
                  <input
                    type="text"
                    value={newSubLabType}
                    onChange={(e) => setNewSubLabType(e.target.value)}
                    placeholder="e.g. SYSTEMS_LAB"
                    className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
                  />
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                Weekly Periods
              </label>
              <input
                type="number"
                min={1}
                max={15}
                value={addWeekly}
                onChange={(e) => setAddWeekly(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            {addSelectedSubType === 'PRACTICAL' && (
              <div>
                <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                  Practical Duration
                </label>
                <input
                  type="number"
                  min={1}
                  max={4}
                  value={addBlock}
                  onChange={(e) => setAddBlock(Number(e.target.value))}
                  className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
                />
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setAddModalOpen(false)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-60"
            >
              {saving ? 'Adding...' : 'Add Subject'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit Curriculum Subject Modal */}
      <Modal
        open={Boolean(editingItem)}
        onClose={() => setEditingItem(null)}
        title="Edit Subject Requirement"
        subtitle={editingItem ? subjectById.get(editingItem.subject_id)?.name : undefined}
        maxWidthClass="max-w-sm"
      >
        <form onSubmit={handleSaveEditItem} className="space-y-3">
          {editError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {editError}
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                Weekly Periods
              </label>
              <input
                type="number"
                min={1}
                max={15}
                value={editWeekly}
                onChange={(e) => setEditWeekly(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            {editingSubType === 'PRACTICAL' && (
              <div>
                <label className="block text-[12px] font-medium text-[#18181B] mb-1">
                  Practical Duration
                </label>
                <input
                  type="number"
                  min={1}
                  max={4}
                  value={editBlock}
                  onChange={(e) => setEditBlock(Number(e.target.value))}
                  className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
                />
              </div>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setEditingItem(null)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold"
            >
              {saving ? 'Saving...' : 'Save'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Preview & Apply Modal */}
      <Modal
        open={applyModalOpen}
        onClose={() => setApplyModalOpen(false)}
        title="Sync Requirements to Sections"
        subtitle="Confirmed timetables and existing faculty assignments are protected."
        maxWidthClass="max-w-lg"
      >
        <div className="space-y-3">
          {!previewResult ? (
            <div className="py-6 text-center text-[12.5px] text-[#52525B] flex items-center justify-center gap-2">
              <Eye className="w-4 h-4 text-[#4F46E5]" />
              <span>Calculating safe sync preview...</span>
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] space-y-1.5 text-[12px]">
              <div className="font-semibold text-[#18181B]">
                Preview (Revision {previewResult.curriculum_revision})
              </div>
              {previewResult.sections.map((sr) => (
                <div key={sr.section_id} className="text-[#52525B]">
                  <span className="font-semibold text-[#18181B]">{sr.section_name}:</span>{' '}
                  {sr.to_create.length} create, {sr.to_update_default.length} update
                  {sr.skipped_published_locked.length > 0 && (
                    <span className="text-amber-700 font-medium">
                      {' '}
                      · {sr.skipped_published_locked.length} locked by confirmed timetable
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setApplyModalOpen(false)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleConfirmApply}
              disabled={saving || !previewResult}
              className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[12.5px] font-semibold disabled:opacity-60"
            >
              <Check className="w-3.5 h-3.5" />
              <span>{saving ? 'Applying...' : 'Confirm Apply'}</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
