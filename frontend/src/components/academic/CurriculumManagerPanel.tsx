import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Archive,
  Check,
  Edit3,
  Eye,
  Layers,
  Plus,
  RotateCcw,
  Trash2,
} from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import {
  AcademicYear,
  CourseAssignment,
  Curriculum,
  CurriculumApplyResponse,
  CurriculumSubject,
  Department,
  Section,
  SectionPeriodSummary,
  Subject,
} from '../../types';

interface Props {
  departments: Department[];
  academicYears: AcademicYear[];
  sections: Section[];
  subjects: Subject[];
  assignments: CourseAssignment[];
  onRefresh: () => Promise<void>;
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

export const CurriculumManagerPanel: React.FC<Props> = ({
  departments,
  academicYears,
  sections,
  subjects,
  assignments,
  onRefresh,
  onBanner,
}) => {
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [filterDept, setFilterDept] = useState('');
  const [filterReg, setFilterReg] = useState('R23');
  const [filterYear, setFilterYear] = useState(1);
  const [filterSem, setFilterSem] = useState(2);

  // Create curriculum form
  const [newCurName, setNewCurName] = useState('');

  // Add subject to curriculum
  const [addSubId, setAddSubId] = useState('');
  const [addWk, setAddWk] = useState(4);
  const [addBlk, setAddBlk] = useState(1);
  const [addBatchSplit, setAddBatchSplit] = useState(false);
  const [addReqFac, setAddReqFac] = useState(true);

  // Edit curriculum subject inline
  const [editingItemId, setEditingItemId] = useState<string | null>(null);
  const [editItemWk, setEditItemWk] = useState(4);
  const [editItemBlk, setEditItemBlk] = useState(1);

  // Bulk apply & preview
  const [selectedSectionIds, setSelectedSectionIds] = useState<string[]>([]);
  const [previewResult, setPreviewResult] = useState<CurriculumApplyResponse | null>(null);

  // Section period summary & inline assignment edit
  const [inspectSecId, setInspectSecId] = useState('');
  const [periodSummary, setPeriodSummary] = useState<SectionPeriodSummary | null>(null);
  const [editingAsgId, setEditingAsgId] = useState<string | null>(null);
  const [editAsgWk, setEditAsgWk] = useState(3);
  const [editAsgBlk, setEditAsgBlk] = useState(1);

  const loadCurricula = async () => {
    try {
      const list = await academicApi.getCurricula();
      setCurricula(list);
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to load curricula.' });
    }
  };

  useEffect(() => {
    loadCurricula();
  }, []);

  useEffect(() => {
    if (departments.length > 0 && !filterDept) setFilterDept(departments[0].id);
    if (subjects.length > 0 && !addSubId) setAddSubId(subjects[0].id);
    if (sections.length > 0 && !inspectSecId) setInspectSecId(sections[0].id);
  }, [departments, subjects, sections]);

  useEffect(() => {
    if (!inspectSecId) {
      setPeriodSummary(null);
      return;
    }
    academicApi
      .getSectionPeriodSummary(inspectSecId)
      .then(setPeriodSummary)
      .catch(() => setPeriodSummary(null));
  }, [inspectSecId, assignments]);

  const activeCurriculum = curricula.find(
    (c) =>
      c.department_id === filterDept &&
      c.regulation === filterReg &&
      c.year_number === filterYear &&
      c.semester === filterSem
  );

  const compatibleSections = sections.filter((sec) => {
    const ay = academicYears.find((a) => a.id === sec.academic_year_id);
    return (
      sec.department_id === filterDept &&
      ay &&
      ay.year_number === filterYear &&
      ay.semester === filterSem &&
      (!ay.regulation || ay.regulation === filterReg)
    );
  });

  const handleCreateCurriculum = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!filterDept || !filterReg.trim()) return;
    try {
      const created = await academicApi.createCurriculum({
        id: `CUR_${filterDept}_${filterReg.trim().toUpperCase()}_Y${filterYear}_S${filterSem}`,
        department_id: filterDept,
        regulation: filterReg.trim().toUpperCase(),
        year_number: filterYear,
        semester: filterSem,
        name: newCurName.trim() || `${filterDept} ${filterReg.toUpperCase()} Y${filterYear} Sem ${filterSem}`,
      });
      setNewCurName('');
      onBanner({ type: 'success', msg: `Created curriculum ${created.name}.` });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to create curriculum.' });
    }
  };

  const handleArchiveCurriculum = async (cur: Curriculum) => {
    if (!window.confirm(`Archive or delete curriculum "${cur.name}"?`)) return;
    try {
      const res = await academicApi.archiveCurriculum(cur.id);
      onBanner({ type: 'success', msg: `Curriculum ${res.action} (${res.id}).` });
      setPreviewResult(null);
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to archive curriculum.' });
    }
  };

  const handleAddSubject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCurriculum || !addSubId) return;
    try {
      await academicApi.addCurriculumSubject(activeCurriculum.id, {
        id: `CS_${activeCurriculum.id}_${addSubId}_${Date.now().toString().slice(-4)}`,
        subject_id: addSubId,
        default_weekly_periods: Number(addWk),
        default_block_size: Number(addBlk),
        applies_to_all_batches: addBatchSplit,
        default_requires_faculty: addReqFac,
      });
      setPreviewResult(null);
      onBanner({ type: 'success', msg: 'Added subject to curriculum template.' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to add curriculum subject.' });
    }
  };

  const handleSaveItem = async (item: CurriculumSubject) => {
    if (!activeCurriculum) return;
    try {
      await academicApi.updateCurriculumSubject(activeCurriculum.id, item.id, {
        default_weekly_periods: Number(editItemWk),
        default_block_size: Number(editItemBlk),
      });
      setEditingItemId(null);
      setPreviewResult(null);
      onBanner({ type: 'success', msg: 'Updated curriculum template default (use Preview & Apply to propagate).' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to update curriculum subject.' });
    }
  };

  const handleRemoveItem = async (item: CurriculumSubject) => {
    if (!activeCurriculum || !window.confirm('Remove subject from curriculum template?')) return;
    try {
      await academicApi.removeCurriculumSubject(activeCurriculum.id, item.id);
      setPreviewResult(null);
      onBanner({ type: 'success', msg: 'Removed subject from curriculum template (existing section assignments preserved).' });
      await loadCurricula();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to remove subject.' });
    }
  };

  const handlePreviewApply = async () => {
    if (!activeCurriculum || selectedSectionIds.length === 0) {
      onBanner({ type: 'error', msg: 'Select at least one compatible section to preview.' });
      return;
    }
    try {
      const res = await academicApi.applyCurriculum(activeCurriculum.id, {
        section_ids: selectedSectionIds,
        dry_run: true,
      });
      setPreviewResult(res);
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Preview failed.' });
    }
  };

  const handleConfirmApply = async () => {
    if (!activeCurriculum || !previewResult) return;
    try {
      const res = await academicApi.applyCurriculum(activeCurriculum.id, {
        section_ids: selectedSectionIds,
        dry_run: false,
        expected_curriculum_revision: previewResult.curriculum_revision,
        assignment_state_hash: previewResult.assignment_state_hash,
      });
      setPreviewResult(res);
      onBanner({
        type: 'success',
        msg: `Applied curriculum rev ${res.curriculum_revision}: created ${res.created_count}, updated ${res.updated_count}.`,
      });
      await onRefresh();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Apply failed (stale preview or conflict).' });
    }
  };

  const handleSaveAsgPeriods = async (asgId: string) => {
    try {
      await academicApi.updateCourseAssignment(asgId, {
        weekly_periods: Number(editAsgWk),
        block_size: Number(editAsgBlk),
      });
      setEditingAsgId(null);
      onBanner({ type: 'success', msg: `Updated weekly periods for ${asgId}.` });
      await onRefresh();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Cannot update assignment.' });
    }
  };

  const handleResetAsg = async (asgId: string) => {
    if (!window.confirm('Reset weekly periods and block size to curriculum default?')) return;
    try {
      await academicApi.resetAssignmentToCurriculum(asgId, ['weekly_periods', 'block_size']);
      onBanner({ type: 'success', msg: `Reset ${asgId} to curriculum default.` });
      await onRefresh();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Cannot reset assignment.' });
    }
  };

  const secAssignments = assignments.filter((a) => a.section_id === inspectSecId);

  return (
    <div className="space-y-6 p-4">
      {/* Cascade Filter Bar */}
      <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 flex flex-wrap items-end gap-3 text-xs">
        <div>
          <label className="block font-semibold text-slate-700 mb-1">Branch / Department</label>
          <select
            value={filterDept}
            onChange={(e) => {
              setFilterDept(e.target.value);
              setPreviewResult(null);
            }}
            className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
          >
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.code} - {d.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">Regulation</label>
          <input
            type="text"
            value={filterReg}
            onChange={(e) => {
              setFilterReg(e.target.value.toUpperCase());
              setPreviewResult(null);
            }}
            className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-24 font-mono"
          />
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">Study Year</label>
          <select
            value={filterYear}
            onChange={(e) => {
              setFilterYear(Number(e.target.value));
              setPreviewResult(null);
            }}
            className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
          >
            {[1, 2, 3, 4].map((y) => (
              <option key={y} value={y}>
                Year {y}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">Semester</label>
          <select
            value={filterSem}
            onChange={(e) => {
              setFilterSem(Number(e.target.value));
              setPreviewResult(null);
            }}
            className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
          >
            {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
              <option key={s} value={s}>
                Sem {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Curriculum Template Panel */}
      {!activeCurriculum ? (
        <form
          onSubmit={handleCreateCurriculum}
          className="p-5 bg-indigo-50/60 border border-indigo-200 rounded-xl flex flex-wrap items-end gap-3 text-xs"
        >
          <div>
            <p className="font-bold text-indigo-900 mb-1">
              No active curriculum found for {filterDept} • {filterReg} • Year {filterYear} • Sem {filterSem}
            </p>
            <input
              type="text"
              placeholder="Template Name (e.g. CSE R23 I-II)"
              value={newCurName}
              onChange={(e) => setNewCurName(e.target.value)}
              className="bg-white border border-indigo-300 rounded-lg px-3 py-1.5 w-64"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Create Curriculum Template</span>
          </button>
        </form>
      ) : (
        <div className="border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center space-x-2">
              <Layers className="w-4 h-4 text-indigo-600" />
              <span className="font-bold text-slate-800">{activeCurriculum.name}</span>
              <span className="px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 font-mono font-semibold">
                rev {activeCurriculum.revision}
              </span>
            </div>
            <button
              type="button"
              onClick={() => handleArchiveCurriculum(activeCurriculum)}
              className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg border border-slate-300 text-slate-600 hover:text-rose-700 hover:border-rose-300"
            >
              <Archive className="w-3.5 h-3.5" />
              <span>Archive</span>
            </button>
          </div>

          <form onSubmit={handleAddSubject} className="p-3 bg-white border-b border-slate-200 flex flex-wrap items-end gap-2 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Add Subject</label>
              <select
                value={addSubId}
                onChange={(e) => setAddSubId(e.target.value)}
                className="bg-white border border-slate-300 rounded-lg px-2 py-1.5"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} - {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Weekly</label>
              <input
                type="number"
                min={1}
                max={12}
                value={addWk}
                onChange={(e) => setAddWk(Number(e.target.value))}
                className="w-16 border border-slate-300 rounded-lg px-2 py-1.5"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Block</label>
              <input
                type="number"
                min={1}
                max={4}
                value={addBlk}
                onChange={(e) => setAddBlk(Number(e.target.value))}
                className="w-14 border border-slate-300 rounded-lg px-2 py-1.5"
              />
            </div>
            <label className="inline-flex items-center space-x-1.5 py-1.5 px-2 text-slate-700">
              <input type="checkbox" checked={addBatchSplit} onChange={(e) => setAddBatchSplit(e.target.checked)} />
              <span>Expand Batches</span>
            </label>
            <label className="inline-flex items-center space-x-1.5 py-1.5 px-2 text-slate-700">
              <input type="checkbox" checked={addReqFac} onChange={(e) => setAddReqFac(e.target.checked)} />
              <span>Requires Faculty</span>
            </label>
            <button
              type="submit"
              className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add to Template</span>
            </button>
          </form>

          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
              <tr>
                <th className="py-2.5 px-4">Subject</th>
                <th className="py-2.5 px-4">Default Weekly</th>
                <th className="py-2.5 px-4">Block Size</th>
                <th className="py-2.5 px-4">Batch Expansion</th>
                <th className="py-2.5 px-4">Faculty</th>
                <th className="py-2.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activeCurriculum.subjects.map((item) => {
                const sub = subjects.find((s) => s.id === item.subject_id);
                const isEd = editingItemId === item.id;
                return (
                  <tr key={item.id}>
                    <td className="py-2.5 px-4 font-semibold text-slate-800">
                      {sub ? `${sub.code} - ${sub.name}` : item.subject_id}
                    </td>
                    <td className="py-2.5 px-4">
                      {isEd ? (
                        <input
                          type="number"
                          min={1}
                          value={editItemWk}
                          onChange={(e) => setEditItemWk(Number(e.target.value))}
                          className="w-14 border border-slate-300 rounded px-1.5 py-0.5"
                        />
                      ) : (
                        `${item.default_weekly_periods} periods`
                      )}
                    </td>
                    <td className="py-2.5 px-4">
                      {isEd ? (
                        <input
                          type="number"
                          min={1}
                          value={editItemBlk}
                          onChange={(e) => setEditItemBlk(Number(e.target.value))}
                          className="w-14 border border-slate-300 rounded px-1.5 py-0.5"
                        />
                      ) : (
                        `${item.default_block_size}h`
                      )}
                    </td>
                    <td className="py-2.5 px-4">{item.applies_to_all_batches ? 'All Section Batches' : 'Whole Section'}</td>
                    <td className="py-2.5 px-4">{item.default_requires_faculty ? 'Required' : 'No Faculty (Activity)'}</td>
                    <td className="py-2.5 px-4 text-right space-x-1">
                      {isEd ? (
                        <>
                          <button type="button" onClick={() => handleSaveItem(item)} className="text-emerald-600 p-1">
                            <Check className="w-3.5 h-3.5" />
                          </button>
                          <button type="button" onClick={() => setEditingItemId(null)} className="text-slate-400 p-1">
                            ✕
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingItemId(item.id);
                              setEditItemWk(item.default_weekly_periods);
                              setEditItemBlk(item.default_block_size);
                            }}
                            className="text-slate-400 hover:text-indigo-600 p-1"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                          <button type="button" onClick={() => handleRemoveItem(item)} className="text-slate-400 hover:text-rose-600 p-1">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {/* Bulk Preview & Apply */}
          <div className="p-4 bg-slate-50 border-t border-slate-200 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold text-slate-700">Apply to Compatible Sections:</span>
                {compatibleSections.length === 0 ? (
                  <span className="text-slate-400">No matching sections in this branch/year/sem.</span>
                ) : (
                  compatibleSections.map((sec) => (
                    <label key={sec.id} className="inline-flex items-center space-x-1 bg-white px-2 py-1 rounded border border-slate-300">
                      <input
                        type="checkbox"
                        checked={selectedSectionIds.includes(sec.id)}
                        onChange={(e) =>
                          setSelectedSectionIds((prev) =>
                            e.target.checked ? [...prev, sec.id] : prev.filter((id) => id !== sec.id)
                          )
                        }
                      />
                      <span>{sec.name}</span>
                    </label>
                  ))
                )}
              </div>
              <div className="flex items-center space-x-2">
                <button
                  type="button"
                  onClick={handlePreviewApply}
                  className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-900 text-white font-semibold"
                >
                  <Eye className="w-3.5 h-3.5" />
                  <span>Preview Apply</span>
                </button>
                {previewResult && previewResult.dry_run && (
                  <button
                    type="button"
                    onClick={handleConfirmApply}
                    className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold"
                  >
                    <Check className="w-3.5 h-3.5" />
                    <span>Confirm Apply</span>
                  </button>
                )}
              </div>
            </div>

            {previewResult && (
              <div className="p-3 bg-white rounded-lg border border-slate-200 space-y-1.5">
                <div className="font-semibold text-slate-800">
                  {previewResult.dry_run ? 'Dry-Run Preview' : 'Applied Result'} (rev {previewResult.curriculum_revision}, hash{' '}
                  <code>{previewResult.assignment_state_hash}</code>):
                </div>
                {previewResult.sections.map((sr) => (
                  <div key={sr.section_id} className="text-[11px] text-slate-600">
                    <strong>{sr.section_name}:</strong> create={sr.to_create.length}, update={sr.to_update_default.length}, overridden=
                    {sr.skipped_overridden.length}, locked={sr.skipped_published_locked.length}
                    {sr.missing_batches.length > 0 && (
                      <span className="text-rose-600 ml-2">missing_batches={sr.missing_batches.join(', ')}</span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Section Period Summary & Inline Override Editor */}
      <div className="border border-slate-200 rounded-xl overflow-hidden text-xs">
        <div className="p-4 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center space-x-2">
            <span className="font-bold text-slate-800">Section Weekly Period Allocation:</span>
            <select
              value={inspectSecId}
              onChange={(e) => setInspectSecId(e.target.value)}
              className="bg-white border border-slate-300 rounded-lg px-2.5 py-1 font-medium"
            >
              {sections.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          {periodSummary && (
            <div className="flex items-center space-x-3">
              <span
                className={`px-2.5 py-1 rounded-full font-semibold ${
                  periodSummary.is_lower_bound_exceeded
                    ? 'bg-rose-100 text-rose-800'
                    : 'bg-emerald-100 text-emerald-800'
                }`}
              >
                Lower Bound: {periodSummary.lower_bound_student_periods} / {periodSummary.teachable_capacity} periods (Remaining:{' '}
                {periodSummary.remaining_lower_bound})
              </span>
            </div>
          )}
        </div>

        {periodSummary && periodSummary.feasibility_warnings.length > 0 && (
          <div className="px-4 py-2.5 bg-amber-50 border-b border-amber-200 text-amber-900 flex items-start space-x-2">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div>{periodSummary.feasibility_warnings.join(' ')}</div>
          </div>
        )}

        <table className="w-full text-left">
          <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
            <tr>
              <th className="py-2.5 px-4">Subject</th>
              <th className="py-2.5 px-4">Batch</th>
              <th className="py-2.5 px-4">Weekly Periods</th>
              <th className="py-2.5 px-4">Block Size</th>
              <th className="py-2.5 px-4">Curriculum Status</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {secAssignments.map((a) => {
              const sub = subjects.find((s) => s.id === a.subject_id);
              const isEd = editingAsgId === a.id;
              const ovrList: string[] = JSON.parse(a.overridden_fields_json || '[]');
              return (
                <tr key={a.id}>
                  <td className="py-2.5 px-4 font-semibold text-slate-800">{sub ? `${sub.code} - ${sub.name}` : a.subject_id}</td>
                  <td className="py-2.5 px-4">{a.batch_id || 'Whole Section'}</td>
                  <td className="py-2.5 px-4">
                    {isEd ? (
                      <input
                        type="number"
                        min={1}
                        value={editAsgWk}
                        onChange={(e) => setEditAsgWk(Number(e.target.value))}
                        className="w-14 border border-slate-300 rounded px-1.5 py-0.5"
                      />
                    ) : (
                      `${a.weekly_periods} / wk`
                    )}
                  </td>
                  <td className="py-2.5 px-4">
                    {isEd ? (
                      <input
                        type="number"
                        min={1}
                        value={editAsgBlk}
                        onChange={(e) => setEditAsgBlk(Number(e.target.value))}
                        className="w-14 border border-slate-300 rounded px-1.5 py-0.5"
                      />
                    ) : (
                      `${a.block_size}h`
                    )}
                  </td>
                  <td className="py-2.5 px-4">
                    {ovrList.length > 0 ? (
                      <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold text-[10px]">
                        Overridden ({ovrList.join(', ')})
                      </span>
                    ) : a.curriculum_subject_id ? (
                      <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold text-[10px]">From Curriculum</span>
                    ) : (
                      <span className="text-slate-400">Custom</span>
                    )}
                  </td>
                  <td className="py-2.5 px-4 text-right space-x-1">
                    {isEd ? (
                      <>
                        <button type="button" onClick={() => handleSaveAsgPeriods(a.id)} className="text-emerald-600 p-1">
                          <Check className="w-3.5 h-3.5" />
                        </button>
                        <button type="button" onClick={() => setEditingAsgId(null)} className="text-slate-400 p-1">
                          ✕
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingAsgId(a.id);
                            setEditAsgWk(a.weekly_periods);
                            setEditAsgBlk(a.block_size);
                          }}
                          className="text-slate-400 hover:text-indigo-600 p-1"
                          title="Edit weekly periods / block size"
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        {ovrList.length > 0 && a.curriculum_subject_id && (
                          <button
                            type="button"
                            onClick={() => handleResetAsg(a.id)}
                            className="text-slate-400 hover:text-amber-600 p-1"
                            title="Reset to curriculum default"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
