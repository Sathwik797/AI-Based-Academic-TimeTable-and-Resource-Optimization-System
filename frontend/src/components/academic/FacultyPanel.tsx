import React, { useMemo, useState } from 'react';
import { BookOpen, Pencil, Plus, Search, Trash2, Users } from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import { Department, Faculty, FacultyEligibility, Subject } from '../../types';
import { Modal } from './Modal';

interface Props {
  departments: Department[];
  faculty: Faculty[];
  subjects: Subject[];
  eligibilities: FacultyEligibility[];
  loading: boolean;
  onRefresh: () => Promise<void>;
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

const BADGE_TONES = [
  'bg-[#EFF6FF] text-[#2563EB]',
  'bg-[#EEF2FF] text-[#6366F1]',
  'bg-[#ECFDF5] text-[#059669]',
];

export const FacultyPanel: React.FC<Props> = ({
  departments,
  faculty,
  subjects,
  eligibilities,
  loading,
  onRefresh,
  onBanner,
}) => {
  const [filterDept, setFilterDept] = useState<string>('ALL');
  const [search, setSearch] = useState('');

  // Add / Edit Faculty Modal
  const [facModalOpen, setFacModalOpen] = useState(false);
  const [editingFac, setEditingFac] = useState<Faculty | null>(null);
  const [facName, setFacName] = useState('');
  const [facEmail, setFacEmail] = useState('');
  const [facDeptId, setFacDeptId] = useState('');
  const [facMaxWeekly, setFacMaxWeekly] = useState<number>(30);
  const [facMaxDaily, setFacMaxDaily] = useState<string>('6');
  const [facMinFree, setFacMinFree] = useState<number>(1);
  const [facError, setFacError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Eligibility Modal
  const [eligModalFac, setEligModalFac] = useState<Faculty | null>(null);
  const [eligSearch, setEligSearch] = useState('');

  // Delete target
  const [deleteTarget, setDeleteTarget] = useState<Faculty | null>(null);

  const deptById = useMemo(() => {
    const map = new Map<string, Department>();
    departments.forEach((d) => map.set(d.id, d));
    return map;
  }, [departments]);

  const subjectById = useMemo(() => {
    const map = new Map<string, Subject>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  const eligByFaculty = useMemo(() => {
    const map = new Map<string, FacultyEligibility[]>();
    eligibilities.forEach((el) => {
      const list = map.get(el.faculty_id) || [];
      list.push(el);
      map.set(el.faculty_id, list);
    });
    return map;
  }, [eligibilities]);

  const filteredFaculty = useMemo(() => {
    const q = search.trim().toLowerCase();
    return faculty.filter((f) => {
      if (filterDept !== 'ALL' && f.department_id !== filterDept) return false;
      if (q) {
        const deptCode = deptById.get(f.department_id)?.code.toLowerCase() || '';
        const eligNames = (eligByFaculty.get(f.id) || [])
          .map((e) => subjectById.get(e.subject_id)?.name.toLowerCase() || '')
          .join(' ');
        if (
          !f.name.toLowerCase().includes(q) &&
          !f.email.toLowerCase().includes(q) &&
          !deptCode.includes(q) &&
          !eligNames.includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [faculty, filterDept, search, deptById, eligByFaculty, subjectById]);

  const openCreate = () => {
    setEditingFac(null);
    setFacName('');
    setFacEmail('');
    setFacDeptId(filterDept !== 'ALL' ? filterDept : departments[0]?.id || '');
    setFacMaxWeekly(30);
    setFacMaxDaily('6');
    setFacMinFree(1);
    setFacError(null);
    setFacModalOpen(true);
  };

  const openEdit = (f: Faculty) => {
    setEditingFac(f);
    setFacName(f.name);
    setFacEmail(f.email);
    setFacDeptId(f.department_id);
    setFacMaxWeekly(f.max_weekly_periods ?? 30);
    setFacMaxDaily(f.max_daily_periods != null ? String(f.max_daily_periods) : '');
    setFacMinFree(f.min_daily_free_periods ?? 1);
    setFacError(null);
    setFacModalOpen(true);
  };

  const handleSaveFaculty = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!facName.trim() || !facEmail.trim() || !facDeptId) {
      setFacError('Name, email, and home department are required.');
      return;
    }
    if (facMaxWeekly < 1 || facMaxWeekly > 36) {
      setFacError('Weekly teaching limit must be between 1 and 36 periods.');
      return;
    }
    if (facMinFree < 1) {
      setFacError('At least 1 free period per working day is required.');
      return;
    }
    setSaving(true);
    setFacError(null);
    try {
      const payload = {
        name: facName.trim(),
        email: facEmail.trim(),
        department_id: facDeptId,
        max_weekly_periods: Number(facMaxWeekly),
        max_daily_periods: facMaxDaily.trim() ? Number(facMaxDaily) : null,
        min_daily_free_periods: Number(facMinFree),
      };
      if (editingFac) {
        await academicApi.updateFaculty(editingFac.id, payload);
        onBanner({ type: 'success', msg: `Updated faculty ${payload.name}.` });
      } else {
        const slug = facName
          .trim()
          .toUpperCase()
          .replace(/[^A-Z0-9]+/g, '_')
          .slice(0, 18);
        await academicApi.createFaculty({
          id: `FAC_${slug}_${Date.now().toString().slice(-4)}`,
          ...payload,
        });
        onBanner({ type: 'success', msg: `Added faculty ${payload.name}.` });
      }
      setFacModalOpen(false);
      await onRefresh();
    } catch (err: any) {
      setFacError(err?.response?.data?.detail || 'Failed to save faculty member.');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleEligibility = async (facId: string, subjectId: string) => {
    const existing = (eligByFaculty.get(facId) || []).find((e) => e.subject_id === subjectId);
    try {
      if (existing) {
        await academicApi.deleteFacultyEligibility(existing.id);
      } else {
        await academicApi.createFacultyEligibility({
          id: `ELIG_${facId}_${subjectId}_${Date.now().toString().slice(-4)}`,
          faculty_id: facId,
          subject_id: subjectId,
        });
      }
      await onRefresh();
    } catch (err: any) {
      onBanner({ type: 'error', msg: err?.response?.data?.detail || 'Failed to update eligibility.' });
    }
  };

  const handleDeleteFaculty = async () => {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await academicApi.deleteFaculty(deleteTarget.id);
      onBanner({ type: 'success', msg: `Deleted faculty ${deleteTarget.name}.` });
      setDeleteTarget(null);
      await onRefresh();
    } catch (err: any) {
      onBanner({
        type: 'error',
        msg: err?.response?.data?.detail || 'Cannot delete faculty while assigned to schedules.',
      });
      setDeleteTarget(null);
    } finally {
      setSaving(false);
    }
  };

  const modalSubjects = useMemo(() => {
    const q = eligSearch.trim().toLowerCase();
    if (!q) return subjects;
    return subjects.filter(
      (s) => s.name.toLowerCase().includes(q) || s.code.toLowerCase().includes(q)
    );
  }, [subjects, eligSearch]);

  return (
    <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <Users className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">
              Faculty Management
            </h2>
            <p className="text-[12.5px] text-[#52525B]">
              Manage teaching staff, subject eligibility (cross-department allowed), and weekly workload limits.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={openCreate}
          className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors shrink-0"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Faculty</span>
        </button>
      </div>

      {/* Filter & Search */}
      <div className="flex flex-wrap items-center gap-2.5">
        <select
          value={filterDept}
          onChange={(e) => setFilterDept(e.target.value)}
          aria-label="Filter by home department"
          className="w-44 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
        >
          <option value="ALL">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.code} — {d.name}
            </option>
          ))}
        </select>

        <div className="relative flex-1 min-w-[200px] max-w-sm">
          <Search className="w-4 h-4 text-[#52525B] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search faculty or subject..."
            aria-label="Search faculty"
            className="w-full h-8 pl-9 pr-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] text-[#18181B] placeholder:text-[#71717A] focus:outline-none focus:border-[#6366F1]"
          />
        </div>
      </div>

      {/* Table */}
      <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden">
        <table className="w-full text-left border-collapse min-w-[700px]">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
              <th className="py-2.5 px-4">Faculty Name</th>
              <th className="py-2.5 px-3">Home Department</th>
              <th className="py-2.5 px-3">Eligible Subjects</th>
              <th className="py-2.5 px-3">Weekly Teaching Limit</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E2E8F0]/80 text-[13px] text-[#18181B]">
            {loading ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-[12px] text-[#71717A]">
                  Loading faculty...
                </td>
              </tr>
            ) : filteredFaculty.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-[12px] text-[#71717A]">
                  No faculty members match the current filter.
                </td>
              </tr>
            ) : (
              filteredFaculty.map((f) => {
                const dept = deptById.get(f.department_id);
                const facEligs = eligByFaculty.get(f.id) || [];
                const visibleEligs = facEligs.slice(0, 3);
                const extraCount = facEligs.length - visibleEligs.length;
                const weeklyLimit = f.max_weekly_periods ?? 30;
                const isDefaultLimit = f.max_weekly_periods == null;

                return (
                  <tr key={f.id} className="h-11 hover:bg-[#F8FAFC]/70 transition-colors">
                    <td className="py-2 px-4">
                      <div className="font-medium text-[#27272A] leading-tight">{f.name}</div>
                      <div className="text-[11px] text-[#71717A] leading-tight">{f.email}</div>
                    </td>
                    <td className="py-2 px-3 text-[#71717A]">
                      {dept ? `${dept.code}` : '—'}
                    </td>
                    <td className="py-2 px-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {visibleEligs.length === 0 ? (
                          <span className="text-[11.5px] text-[#71717A]">None assigned</span>
                        ) : (
                          visibleEligs.map((el, idx) => {
                            const sub = subjectById.get(el.subject_id);
                            return (
                              <span
                                key={el.id}
                                className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium ${
                                  BADGE_TONES[idx % BADGE_TONES.length]
                                }`}
                              >
                                {sub ? sub.name : el.subject_id}
                              </span>
                            );
                          })
                        )}
                        {extraCount > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setEligSearch('');
                              setEligModalFac(f);
                            }}
                            title="View all eligible subjects"
                            className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-[#71717A] hover:text-[#27272A]"
                          >
                            +{extraCount} more
                          </button>
                        )}
                      </div>
                    </td>
                    <td className="py-2 px-3 tabular-nums text-[#27272A]">
                      {weeklyLimit} periods
                      {isDefaultLimit && (
                        <span className="ml-1 text-[11px] text-[#71717A]">(default)</span>
                      )}
                    </td>
                    <td className="py-2 px-4 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openEdit(f)}
                          title="Edit faculty & workload"
                          aria-label={`Edit ${f.name}`}
                          className="p-1.5 rounded-md text-[#52525B] hover:text-[#4F46E5] hover:bg-[#EEF2FF]/70 transition-colors"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEligSearch('');
                            setEligModalFac(f);
                          }}
                          title="Manage subject eligibility"
                          aria-label={`Manage eligibility for ${f.name}`}
                          className="p-1.5 rounded-md text-[#52525B] hover:text-[#4F46E5] hover:bg-[#EEF2FF]/70 transition-colors"
                        >
                          <BookOpen className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(f)}
                          title="Delete faculty"
                          aria-label={`Delete ${f.name}`}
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

      {/* Add / Edit Faculty Modal */}
      <Modal
        open={facModalOpen}
        onClose={() => setFacModalOpen(false)}
        title={editingFac ? 'Edit Faculty Member' : 'Add Faculty Member'}
        subtitle="Default weekly limit is 30 periods (recommended 24–30) with at least 1 daily free period."
      >
        <form onSubmit={handleSaveFaculty} className="space-y-3">
          {facError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {facError}
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">Full Name</label>
              <input
                type="text"
                value={facName}
                onChange={(e) => setFacName(e.target.value)}
                placeholder="e.g. Dr. Priya Sharma"
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">Email</label>
              <input
                type="email"
                value={facEmail}
                onChange={(e) => setFacEmail(e.target.value)}
                placeholder="priya@college.edu"
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Home Department
              </label>
              <select
                value={facDeptId}
                onChange={(e) => setFacDeptId(e.target.value)}
                className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Max Weekly Periods
              </label>
              <input
                type="number"
                min={1}
                max={36}
                value={facMaxWeekly}
                onChange={(e) => setFacMaxWeekly(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Min Daily Free Periods
              </label>
              <input
                type="number"
                min={1}
                max={4}
                value={facMinFree}
                onChange={(e) => setFacMinFree(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Max Daily Periods (optional)
              </label>
              <input
                type="number"
                min={1}
                max={8}
                value={facMaxDaily}
                onChange={(e) => setFacMaxDaily(e.target.value)}
                placeholder="Optional daily cap"
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setFacModalOpen(false)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-medium disabled:opacity-60"
            >
              {saving ? 'Saving...' : editingFac ? 'Save Changes' : 'Add Faculty'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Manage Subject Eligibility Modal */}
      <Modal
        open={Boolean(eligModalFac)}
        onClose={() => setEligModalFac(null)}
        title={`Subject Eligibility — ${eligModalFac?.name || ''}`}
        subtitle="Faculty may teach eligible subjects across any department."
        maxWidthClass="max-w-lg"
      >
        {eligModalFac && (
          <div className="space-y-3">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#71717A] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={eligSearch}
                onChange={(e) => setEligSearch(e.target.value)}
                placeholder="Filter subjects by code or name..."
                className="w-full h-8 pl-8 pr-3 rounded-lg border border-[#E2E8F0] text-[12.5px]"
              />
            </div>

            <div className="border border-[#E2E8F0] rounded-lg max-h-64 overflow-y-auto divide-y divide-[#E2E8F0]/70">
              {modalSubjects.map((sub) => {
                const checked = (eligByFaculty.get(eligModalFac.id) || []).some(
                  (e) => e.subject_id === sub.id
                );
                return (
                  <label
                    key={sub.id}
                    className="px-3 py-2 flex items-center justify-between gap-3 hover:bg-[#F8FAFC] cursor-pointer text-[12.5px]"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => handleToggleEligibility(eligModalFac.id, sub.id)}
                        className="rounded border-[#E2E8F0] text-[#6366F1]"
                      />
                      <span className="font-mono text-[11.5px] text-[#71717A] shrink-0">
                        {sub.code}
                      </span>
                      <span className="font-medium text-[#27272A] truncate">{sub.name}</span>
                    </div>
                    <span className="text-[11px] text-[#71717A] shrink-0">{sub.subject_type}</span>
                  </label>
                );
              })}
            </div>

            <div className="flex justify-end pt-1">
              <button
                type="button"
                onClick={() => setEligModalFac(null)}
                className="h-8 px-3.5 rounded-lg bg-[#6366F1] text-white text-[12.5px] font-medium"
              >
                Done
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Faculty Member"
        subtitle="This action cannot be undone."
        maxWidthClass="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-[13px] text-[#27272A]">
            Remove <span className="font-semibold">{deleteTarget?.name}</span> from faculty records?
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeleteTarget(null)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleDeleteFaculty}
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-[12.5px] font-medium"
            >
              {saving ? 'Deleting...' : 'Delete'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
