import React, { useMemo, useState } from 'react';
import { Landmark, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import { AcademicYear, Department, Faculty, Section } from '../../types';
import { useTerm } from '../../context/TermContext';
import { Modal } from './Modal';

interface Props {
  departments: Department[];
  sections: Section[];
  academicYears: AcademicYear[];
  faculty: Faculty[];
  loading: boolean;
  onRefresh: () => Promise<void>;
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

export const DepartmentsPanel: React.FC<Props> = ({
  departments,
  sections,
  academicYears,
  faculty,
  loading,
  onRefresh,
  onBanner,
}) => {
  const { selectedTerm } = useTerm();
  const [search, setSearch] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingDept, setEditingDept] = useState<Department | null>(null);
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Department | null>(null);

  const termSections = useMemo(() => {
    if (!selectedTerm || academicYears.length === 0) return sections;
    const yearIds = new Set(
      academicYears.filter((ay) => ay.academic_term === selectedTerm).map((ay) => ay.id)
    );
    return sections.filter((s) => yearIds.has(s.academic_year_id));
  }, [sections, academicYears, selectedTerm]);

  const sectionCountByDept = useMemo(() => {
    const map = new Map<string, number>();
    termSections.forEach((s) => map.set(s.department_id, (map.get(s.department_id) || 0) + 1));
    return map;
  }, [termSections]);

  // Count unique faculty members by their home department only (never by cross-branch teaching)
  const facultyCountByDept = useMemo(() => {
    const map = new Map<string, Set<string>>();
    faculty.forEach((f) => {
      if (!f.department_id) return;
      const set = map.get(f.department_id) || new Set<string>();
      set.add(f.id);
      map.set(f.department_id, set);
    });
    return map;
  }, [faculty]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return departments;
    return departments.filter(
      (d) => d.name.toLowerCase().includes(q) || d.code.toLowerCase().includes(q)
    );
  }, [departments, search]);

  const openCreate = () => {
    setEditingDept(null);
    setName('');
    setCode('');
    setFormError(null);
    setModalOpen(true);
  };

  const openEdit = (dept: Department) => {
    setEditingDept(dept);
    setName(dept.name);
    setCode(dept.code);
    setFormError(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanName = name.trim();
    const cleanCode = code.trim().toUpperCase();
    if (!cleanName || !cleanCode) {
      setFormError('Department name and code are required.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      if (editingDept) {
        await academicApi.updateDepartment(editingDept.id, {
          name: cleanName,
          code: cleanCode,
        });
        onBanner({ type: 'success', msg: `Updated department ${cleanName}.` });
      } else {
        const slug = cleanCode.replace(/[^A-Z0-9]+/g, '_');
        await academicApi.createDepartment({
          id: `DEP_${slug}_${Date.now().toString().slice(-4)}`,
          name: cleanName,
          code: cleanCode,
        });
        onBanner({ type: 'success', msg: `Added department ${cleanName}.` });
      }
      setModalOpen(false);
      await onRefresh();
    } catch (err: any) {
      setFormError(err?.response?.data?.detail || 'Failed to save department.');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await academicApi.deleteDepartment(deleteTarget.id);
      onBanner({ type: 'success', msg: `Deleted department ${deleteTarget.name}.` });
      setDeleteTarget(null);
      await onRefresh();
    } catch (err: any) {
      onBanner({
        type: 'error',
        msg: err?.response?.data?.detail || 'Cannot delete department while sections or faculty reference it.',
      });
      setDeleteTarget(null);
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
            <Landmark className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">Departments</h2>
            <p className="text-[12.5px] text-[#52525B]">
              Manage academic branches and department information.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={openCreate}
          className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors shrink-0"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Department</span>
        </button>
      </div>

      {/* Search */}
      <div className="relative max-w-sm">
        <Search className="w-4 h-4 text-[#52525B] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search departments..."
          aria-label="Search departments"
          className="w-full h-9 pl-9 pr-3 rounded-lg border border-[#E2E8F0] bg-white text-[13px] text-[#18181B] placeholder:text-[#71717A] focus:outline-none focus:border-[#6366F1]"
        />
      </div>

      {/* Table */}
      <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden">
        <table className="w-full text-left border-collapse min-w-[580px]">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
              <th className="py-2.5 px-4">Department Name</th>
              <th className="py-2.5 px-3">Department Code</th>
              <th className="py-2.5 px-3">Sections</th>
              <th className="py-2.5 px-3">Faculty</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E2E8F0]/80 text-[13px] text-[#18181B]">
            {loading ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-[12px] text-[#71717A]">
                  Loading departments...
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-[12px] text-[#71717A]">
                  {departments.length === 0
                    ? 'No academic departments configured yet.'
                    : 'No departments match your search.'}
                </td>
              </tr>
            ) : (
              filtered.map((dept) => (
                <tr key={dept.id} className="h-11 hover:bg-[#F8FAFC]/70 transition-colors">
                  <td className="py-2 px-4 font-medium text-[#18181B]">{dept.name}</td>
                  <td className="py-2 px-3">
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-[11.5px] font-semibold bg-[#EEF2FF] text-[#4F46E5]">
                      {dept.code}
                    </span>
                  </td>
                  <td className="py-2 px-3 tabular-nums font-medium text-[#18181B]">
                    {sectionCountByDept.get(dept.id) || 0}
                  </td>
                  <td className="py-2 px-3 tabular-nums font-medium text-[#18181B]">
                    {facultyCountByDept.get(dept.id)?.size || 0}
                  </td>
                  <td className="py-2 px-4 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => openEdit(dept)}
                        title="Edit department"
                        aria-label={`Edit ${dept.name}`}
                        className="p-1.5 rounded-md bg-[#EEF2FF]/70 text-[#4F46E5] hover:bg-[#EEF2FF] transition-colors"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeleteTarget(dept)}
                        title="Delete department"
                        aria-label={`Delete ${dept.name}`}
                        className="p-1.5 rounded-md text-[#52525B] hover:text-red-600 hover:bg-[#FEF2F2] transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Add / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingDept ? 'Edit Department' : 'Add Department'}
        subtitle="Provide a clear department name and short code."
      >
        <form onSubmit={handleSubmit} className="space-y-3">
          {formError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {formError}
            </div>
          )}
          <div>
            <label className="block text-[12px] font-medium text-[#27272A] mb-1">
              Department Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Computer Science and Engineering"
              className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px] text-[#27272A] focus:outline-none focus:border-[#6366F1]"
            />
          </div>
          <div>
            <label className="block text-[12px] font-medium text-[#27272A] mb-1">
              Department Code
            </label>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. CSE"
              className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px] text-[#27272A] uppercase focus:outline-none focus:border-[#6366F1]"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#27272A] hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-medium disabled:opacity-60"
            >
              {saving ? 'Saving...' : editingDept ? 'Save Changes' : 'Create Department'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Department"
        subtitle="This action cannot be undone."
        maxWidthClass="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-[13px] text-[#27272A]">
            Are you sure you want to delete{' '}
            <span className="font-semibold">{deleteTarget?.name}</span>? Departments with active sections or faculty cannot be deleted.
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeleteTarget(null)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#27272A] hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleConfirmDelete}
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-[12.5px] font-medium disabled:opacity-60"
            >
              {saving ? 'Deleting...' : 'Delete'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
