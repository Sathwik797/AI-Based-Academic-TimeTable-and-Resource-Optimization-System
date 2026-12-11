import React, { useEffect, useMemo, useState } from 'react';
import {
  Calendar,
  Check,
  Eye,
  Hourglass,
  Layers,
  Minus,
  Pencil,
  Plus,
  Save,
  Trash2,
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

export const WeeklyPeriodsPanel: React.FC<Props> = ({
  departments,
  academicYears,
  sections,
  subjects,
  onRefresh,
  onBanner,
}) => {
  const { selectedTerm } = useTerm();
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [loading, setLoading] = useState(true);

  const [filterDept, setFilterDept] = useState('');
  const [filterYear, setFilterYear] = useState<number>(1);
  const [filterSem, setFilterSem] = useState<number>(1);
  const [periodSummary, setPeriodSummary] = useState<SectionPeriodSummary | null>(null);
  const [termSettings, setTermSettings] = useState<AcademicTermSettings | null>(null);

  // Edit modal
  const [editingItem, setEditingItem] = useState<CurriculumSubject | null>(null);
  const [editWeekly, setEditWeekly] = useState(3);
  const [editBlock, setEditBlock] = useState(1);

  // Add requirement modal
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [addSubId, setAddSubId] = useState('');
  const [addWeekly, setAddWeekly] = useState(3);
  const [addBlock, setAddBlock] = useState(1);

  // Apply modal
  const [applyModalOpen, setApplyModalOpen] = useState(false);
  const [previewResult, setPreviewResult] = useState<CurriculumApplyResponse | null>(null);
  const [saving, setSaving] = useState(false);

  const loadCurricula = async () => {
    setLoading(true);
    try {
      const list = await academicApi.getCurricula();
      setCurricula(list);
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to load curricula.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCurricula();
  }, []);

  useEffect(() => {
    if (departments.length > 0 && !filterDept) setFilterDept(departments[0].id);
  }, [departments, filterDept]);

  const termAcademicYears = useMemo(() => {
    if (!selectedTerm) return academicYears;
    return academicYears.filter((ay) => ay.academic_term === selectedTerm);
  }, [academicYears, selectedTerm]);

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
        .filter((ay) => (!filterDept || ay.department_id === filterDept) && ay.year_number === filterYear)
        .map((ay) => ay.semester),
      ...curricula
        .filter((c) => (!filterDept || c.department_id === filterDept) && c.year_number === filterYear)
        .map((c) => c.semester),
    ]);
    const list = Array.from(sems).sort((a, b) => a - b);
    return list.length > 0 ? list : [filterYear * 2 - 1, filterYear * 2];
  }, [termAcademicYears, curricula, filterDept, filterYear]);

  useEffect(() => {
    if (!deptYears.includes(filterYear)) setFilterYear(deptYears[0]);
  }, [deptYears, filterYear]);

  useEffect(() => {
    if (!deptSemesters.includes(filterSem)) setFilterSem(deptSemesters[0]);
  }, [deptSemesters, filterSem]);

  const activeCurriculum = useMemo(() => {
    return curricula.find(
      (c) =>
        c.department_id === filterDept &&
        c.year_number === filterYear &&
        c.semester === filterSem
    );
  }, [curricula, filterDept, filterYear, filterSem]);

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

  const subjectById = useMemo(() => {
    const map = new Map<string, Subject>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  const allocatedPeriods = useMemo(() => {
    if (!activeCurriculum) return 0;
    return activeCurriculum.subjects.reduce((sum, item) => sum + item.default_weekly_periods, 0);
  }, [activeCurriculum]);

  const totalWeeklyCapacity =
    periodSummary?.teachable_capacity ??
    termSettings?.total_weekly_periods ??
    36;
  const reservedActivityBudget = termSettings?.reserved_activity_periods ?? 6;
  const availableAcademicBudget = Math.max(0, totalWeeklyCapacity - reservedActivityBudget);
  const remainingAcademic = availableAcademicBudget - allocatedPeriods;

  const handleStepPeriods = async (item: CurriculumSubject, delta: number) => {
    if (!activeCurriculum) return;
    const next = Math.max(1, item.default_weekly_periods + delta);
    if (next === item.default_weekly_periods) return;
    try {
      await academicApi.updateCurriculumSubject(activeCurriculum.id, item.id, {
        default_weekly_periods: next,
      });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to update periods.' });
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCurriculum || !editingItem) return;
    setSaving(true);
    try {
      await academicApi.updateCurriculumSubject(activeCurriculum.id, editingItem.id, {
        default_weekly_periods: Number(editWeekly),
        default_block_size: Number(editBlock),
      });
      setEditingItem(null);
      onBanner({ type: 'success', msg: 'Updated weekly period requirement.' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to update requirement.' });
    } finally {
      setSaving(false);
    }
  };

  const handleAddRequirement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCurriculum || !addSubId) return;
    setSaving(true);
    try {
      await academicApi.addCurriculumSubject(activeCurriculum.id, {
        id: `CS_${activeCurriculum.id}_${addSubId}_${Date.now().toString().slice(-4)}`,
        subject_id: addSubId,
        default_weekly_periods: Number(addWeekly),
        default_block_size: Number(addBlock),
        applies_to_all_batches: false,
        default_requires_faculty: true,
      });
      setAddModalOpen(false);
      onBanner({ type: 'success', msg: 'Added subject requirement to curriculum.' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to add requirement.' });
    } finally {
      setSaving(false);
    }
  };

  const handleRemove = async (item: CurriculumSubject) => {
    if (!activeCurriculum) return;
    const sub = subjectById.get(item.subject_id);
    if (!window.confirm(`Remove "${sub?.name || item.subject_id}" from weekly requirements?`)) return;
    try {
      await academicApi.removeCurriculumSubject(activeCurriculum.id, item.id);
      onBanner({ type: 'success', msg: 'Removed subject requirement.' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to remove requirement.' });
    }
  };

  const openSaveApply = async () => {
    if (!activeCurriculum || compatibleSections.length === 0) return;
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
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to preview curriculum sync.' });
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
        section_ids: compatibleSections.map((s) => s.id),
        dry_run: false,
        expected_curriculum_revision: previewResult.curriculum_revision,
        assignment_state_hash: previewResult.assignment_state_hash,
      });
      setApplyModalOpen(false);
      onBanner({
        type: 'success',
        msg: `Saved & synced requirements to ${compatibleSections.length} section(s) (${res.created_count} created, ${res.updated_count} updated).`,
      });
      await onRefresh();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to sync requirements.' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <Calendar className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">
              Weekly Periods
            </h2>
            <p className="text-[12.5px] text-[#52525B]">
              Configure shared weekly subject period requirements for each academic combination.
            </p>
          </div>
        </div>

        {activeCurriculum && (
          <button
            type="button"
            onClick={() => {
              const used = new Set(activeCurriculum.subjects.map((s) => s.subject_id));
              const unused = subjects.find((s) => !used.has(s.id));
              setAddSubId(unused?.id || subjects[0]?.id || '');
              setAddWeekly(3);
              setAddBlock(unused?.subject_type === 'PRACTICAL' ? 2 : 1);
              setAddModalOpen(true);
            }}
            className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Requirement</span>
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={filterDept}
          onChange={(e) => setFilterDept(e.target.value)}
          aria-label="Select Department"
          className="w-40 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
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
          className="w-32 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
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
          className="w-36 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
        >
          {deptSemesters.map((s) => (
            <option key={s} value={s}>
              Semester {s}
            </option>
          ))}
        </select>
      </div>

      {/* 3 Compact Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-[#F8FAFC] border border-[#E2E8F0] rounded-xl p-3.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#EEF2FF] text-[#6366F1] flex items-center justify-center shrink-0">
            <Calendar className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[12px] text-[#71717A]">Total Weekly Periods</div>
            <div className="text-[20px] font-bold text-[#27272A] leading-tight">
              {totalWeeklyCapacity}
            </div>
            <div className="text-[11px] text-[#71717A] truncate">
              {periodSummary
                ? `6 activity (intended) · ${availableAcademicBudget} academic`
                : 'Intended default (6×6 grid · 6 activity)'}
            </div>
          </div>
        </div>

        <div className="bg-[#ECFDF5]/60 border border-[#E2E8F0] rounded-xl p-3.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#ECFDF5] text-emerald-600 flex items-center justify-center shrink-0">
            <Layers className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[12px] text-[#71717A]">Allocated Academic Periods</div>
            <div className="text-[20px] font-bold text-[#27272A] leading-tight">
              {allocatedPeriods}
            </div>
            <div className="text-[11px] text-[#71717A] truncate">
              Across {activeCurriculum?.subjects.length ?? 0} curriculum subjects
            </div>
          </div>
        </div>

        <div className="bg-[#FFFBEB]/60 border border-[#E2E8F0] rounded-xl p-3.5 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#FFFBEB] text-amber-600 flex items-center justify-center shrink-0">
            <Hourglass className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <div className="text-[12px] text-[#71717A]">
              {remainingAcademic >= 0 ? 'Remaining Academic Budget' : 'Excess Academic Periods'}
            </div>
            <div
              className={`text-[20px] font-bold leading-tight ${
                remainingAcademic < 0 ? 'text-red-600' : 'text-[#27272A]'
              }`}
            >
              {Math.abs(remainingAcademic)}
            </div>
            <div className="text-[11px] text-[#71717A] truncate">
              Target budget: {availableAcademicBudget} academic periods
            </div>
          </div>
        </div>
      </div>

      {/* Table */}
      {loading ? (
        <div className="py-8 text-center text-[12px] text-[#71717A]">Loading requirements...</div>
      ) : !activeCurriculum ? (
        <div className="border border-dashed border-[#E2E8F0] rounded-xl py-8 px-4 text-center text-[12.5px] text-[#71717A]">
          No curriculum template exists for this Department, Year, and Semester yet. Create one in the{' '}
          <span className="font-medium text-[#27272A]">Curriculum</span> section first.
        </div>
      ) : (
        <>
          <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden">
            <table className="w-full text-left border-collapse min-w-[600px]">
              <thead>
                <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
                  <th className="py-2.5 px-4">Subject</th>
                  <th className="py-2.5 px-3">Type</th>
                  <th className="py-2.5 px-3">Required Weekly Periods</th>
                  <th className="py-2.5 px-3">Block Duration</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]/80 text-[13px] text-[#18181B]">
                {activeCurriculum.subjects.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-[12px] text-[#71717A]">
                      No subject requirements configured yet.
                    </td>
                  </tr>
                ) : (
                  activeCurriculum.subjects.map((item) => {
                    const sub = subjectById.get(item.subject_id);
                    const isPractical = sub?.subject_type === 'PRACTICAL';
                    return (
                      <tr key={item.id} className="h-11 hover:bg-[#F8FAFC]/70 transition-colors">
                        <td className="py-2 px-4">
                          <div className="font-medium text-[#27272A] leading-tight">
                            {sub?.name || item.subject_id}
                          </div>
                          <div className="text-[11px] font-mono text-[#71717A] leading-tight">
                            {sub?.code || item.subject_id}
                          </div>
                        </td>
                        <td className="py-2 px-3">
                          {isPractical ? (
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-[#ECFDF5] text-emerald-700">
                              Practical
                            </span>
                          ) : (
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-[#EEF2FF] text-[#6366F1]">
                              Theory
                            </span>
                          )}
                        </td>
                        <td className="py-2 px-3">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => handleStepPeriods(item, -1)}
                              disabled={item.default_weekly_periods <= 1}
                              aria-label="Decrease weekly periods"
                              className="w-6 h-6 rounded border border-[#E2E8F0] bg-white hover:bg-slate-50 flex items-center justify-center text-[#71717A] disabled:opacity-40"
                            >
                              <Minus className="w-3 h-3" />
                            </button>
                            <span className="w-6 text-center font-semibold tabular-nums">
                              {item.default_weekly_periods}
                            </span>
                            <button
                              type="button"
                              onClick={() => handleStepPeriods(item, 1)}
                              aria-label="Increase weekly periods"
                              className="w-6 h-6 rounded border border-[#E2E8F0] bg-white hover:bg-slate-50 flex items-center justify-center text-[#71717A]"
                            >
                              <Plus className="w-3 h-3" />
                            </button>
                          </div>
                        </td>
                        <td className="py-2 px-3 text-[#71717A] tabular-nums">
                          {isPractical ? `${item.default_block_size} periods` : '1 period'}
                        </td>
                        <td className="py-2 px-4 text-right">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingItem(item);
                                setEditWeekly(item.default_weekly_periods);
                                setEditBlock(item.default_block_size);
                              }}
                              title="Edit requirement"
                              className="p-1.5 rounded-md text-[#52525B] hover:text-[#4F46E5] hover:bg-[#EEF2FF]/70 transition-colors"
                            >
                              <Pencil className="w-4 h-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleRemove(item)}
                              title="Remove requirement"
                              className="p-1.5 rounded-md text-[#52525B] hover:text-red-600 hover:bg-[#FEF2F2] transition-colors"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Bottom Allocation Summary & Save/Apply Bar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
            <div className="text-[12.5px] text-[#27272A]">
              <span className="font-medium">Allocated academic periods:</span>{' '}
              <span className="font-semibold tabular-nums">
                {allocatedPeriods} / {availableAcademicBudget}
              </span>
              {compatibleSections.length > 0 && (
                <span className="text-[#71717A] ml-2">
                  ({compatibleSections.length} compatible section{compatibleSections.length > 1 ? 's' : ''})
                </span>
              )}
            </div>

            <button
              type="button"
              onClick={openSaveApply}
              disabled={compatibleSections.length === 0}
              className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-medium disabled:opacity-50 transition-colors shrink-0"
            >
              <Save className="w-3.5 h-3.5" />
              <span>Save & Apply to Sections</span>
            </button>
          </div>
        </>
      )}

      {/* Add Requirement Modal */}
      <Modal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        title="Add Weekly Period Requirement"
        maxWidthClass="max-w-sm"
      >
        <form onSubmit={handleAddRequirement} className="space-y-3">
          <div>
            <label className="block text-[12px] font-medium text-[#27272A] mb-1">Subject</label>
            <select
              value={addSubId}
              onChange={(e) => {
                setAddSubId(e.target.value);
                const sub = subjectById.get(e.target.value);
                setAddBlock(sub?.subject_type === 'PRACTICAL' ? 2 : 1);
              }}
              className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} — {s.name} ({s.subject_type})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Weekly Periods
              </label>
              <input
                type="number"
                min={1}
                max={12}
                value={addWeekly}
                onChange={(e) => setAddWeekly(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Block Duration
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
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] text-white text-[12.5px] font-medium"
            >
              {saving ? 'Adding...' : 'Add'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Edit Modal */}
      <Modal
        open={Boolean(editingItem)}
        onClose={() => setEditingItem(null)}
        title="Edit Weekly Requirement"
        subtitle={editingItem ? subjectById.get(editingItem.subject_id)?.name : undefined}
        maxWidthClass="max-w-sm"
      >
        <form onSubmit={handleSaveEdit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Weekly Periods
              </label>
              <input
                type="number"
                min={1}
                max={12}
                value={editWeekly}
                onChange={(e) => setEditWeekly(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Block Duration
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
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] text-white text-[12.5px] font-medium"
            >
              {saving ? 'Saving...' : 'Save'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Apply Preview Modal */}
      <Modal
        open={applyModalOpen}
        onClose={() => setApplyModalOpen(false)}
        title="Sync Requirements to Sections"
        subtitle="Preview changes before applying to all compatible sections."
        maxWidthClass="max-w-md"
      >
        <div className="space-y-3">
          {!previewResult ? (
            <div className="py-6 text-center text-[12.5px] text-[#71717A] flex items-center justify-center gap-2">
              <Eye className="w-4 h-4 text-[#6366F1]" />
              <span>Calculating diff...</span>
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] space-y-1.5 text-[12px]">
              {previewResult.sections.map((sr) => (
                <div key={sr.section_id} className="text-[#71717A]">
                  <span className="font-medium text-[#27272A]">{sr.section_name}:</span>{' '}
                  {sr.to_create.length} create, {sr.to_update_default.length} update
                  {sr.skipped_published_locked.length > 0 &&
                    `, ${sr.skipped_published_locked.length} locked`}
                </div>
              ))}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-1">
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
              className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[12.5px] font-medium disabled:opacity-60"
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
