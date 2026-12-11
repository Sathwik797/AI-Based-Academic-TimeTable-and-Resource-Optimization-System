import React, { useEffect, useMemo, useState } from 'react';
import { Layers, MapPin, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import { AcademicYear, Classroom, Department, Section } from '../../types';
import { useTerm } from '../../context/TermContext';
import { Modal } from './Modal';

interface Props {
  departments: Department[];
  academicYears: AcademicYear[];
  classrooms: Classroom[];
  sections: Section[];
  loading: boolean;
  onRefresh: () => Promise<void>;
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

function yearLabel(year: number): string {
  if (year === 1) return '1st Year';
  if (year === 2) return '2nd Year';
  if (year === 3) return '3rd Year';
  return `${year}th Year`;
}

export const SectionsPanel: React.FC<Props> = ({
  departments,
  academicYears,
  classrooms,
  sections,
  loading,
  onRefresh,
  onBanner,
}) => {
  const { selectedTerm } = useTerm();

  const [filterDept, setFilterDept] = useState<string>('ALL');
  const [filterYear, setFilterYear] = useState<string>('ALL');
  const [filterSem, setFilterSem] = useState<string>('ALL');
  const [search, setSearch] = useState('');

  // Section Modal
  const [secModalOpen, setSecModalOpen] = useState(false);
  const [editingSec, setEditingSec] = useState<Section | null>(null);
  const [secName, setSecName] = useState('');
  const [secDeptId, setSecDeptId] = useState('');
  const [secYearNum, setSecYearNum] = useState<number>(1);
  const [secSemNum, setSecSemNum] = useState<number>(1);
  const [secRoomId, setSecRoomId] = useState('');
  const [secStudents, setSecStudents] = useState<number>(60);
  const [secError, setSecError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Classroom Modal
  const [roomModalOpen, setRoomModalOpen] = useState(false);
  const [roomName, setRoomName] = useState('');
  const [roomCap, setRoomCap] = useState<number>(60);
  const [roomError, setRoomError] = useState<string | null>(null);

  // Delete target
  const [deleteTarget, setDeleteTarget] = useState<Section | null>(null);

  const ayById = useMemo(() => {
    const map = new Map<string, AcademicYear>();
    academicYears.forEach((ay) => map.set(ay.id, ay));
    return map;
  }, [academicYears]);

  const roomById = useMemo(() => {
    const map = new Map<string, Classroom>();
    classrooms.forEach((c) => map.set(c.id, c));
    return map;
  }, [classrooms]);

  const deptById = useMemo(() => {
    const map = new Map<string, Department>();
    departments.forEach((d) => map.set(d.id, d));
    return map;
  }, [departments]);

  const termAcademicYears = useMemo(() => {
    if (!selectedTerm) return academicYears;
    return academicYears.filter((ay) => ay.academic_term === selectedTerm);
  }, [academicYears, selectedTerm]);

  const availableYears = useMemo(() => {
    const subset =
      filterDept === 'ALL'
        ? termAcademicYears
        : termAcademicYears.filter((ay) => ay.department_id === filterDept);
    return Array.from(new Set(subset.map((ay) => ay.year_number))).sort((a, b) => a - b);
  }, [termAcademicYears, filterDept]);

  const availableSemesters = useMemo(() => {
    const subset = termAcademicYears.filter(
      (ay) =>
        (filterDept === 'ALL' || ay.department_id === filterDept) &&
        (filterYear === 'ALL' || ay.year_number === Number(filterYear))
    );
    return Array.from(new Set(subset.map((ay) => ay.semester))).sort((a, b) => a - b);
  }, [termAcademicYears, filterDept, filterYear]);

  useEffect(() => {
    if (filterYear !== 'ALL' && !availableYears.includes(Number(filterYear))) {
      setFilterYear('ALL');
    }
  }, [availableYears, filterYear]);

  useEffect(() => {
    if (filterSem !== 'ALL' && !availableSemesters.includes(Number(filterSem))) {
      setFilterSem('ALL');
    }
  }, [availableSemesters, filterSem]);

  const usedRoomIds = useMemo(() => {
    const set = new Set<string>();
    sections.forEach((s) => {
      if (!editingSec || s.id !== editingSec.id) {
        set.add(s.fixed_classroom_id);
      }
    });
    return set;
  }, [sections, editingSec]);

  const filteredSections = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sections.filter((sec) => {
      const ay = ayById.get(sec.academic_year_id);
      if (selectedTerm && ay && ay.academic_term !== selectedTerm) return false;
      if (filterDept !== 'ALL' && sec.department_id !== filterDept) return false;
      if (filterYear !== 'ALL' && (!ay || ay.year_number !== Number(filterYear))) return false;
      if (filterSem !== 'ALL' && (!ay || ay.semester !== Number(filterSem))) return false;
      if (q) {
        const roomNameStr = roomById.get(sec.fixed_classroom_id)?.name.toLowerCase() || '';
        const deptStr = deptById.get(sec.department_id)?.code.toLowerCase() || '';
        if (
          !sec.name.toLowerCase().includes(q) &&
          !roomNameStr.includes(q) &&
          !deptStr.includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [sections, ayById, roomById, deptById, selectedTerm, filterDept, filterYear, filterSem, search]);

  const openCreateSection = () => {
    const defaultDept = filterDept !== 'ALL' ? filterDept : departments[0]?.id || '';
    const matchingAy =
      termAcademicYears.find((ay) => ay.department_id === defaultDept) || termAcademicYears[0];
    const freeRoom = classrooms.find((c) => !sections.some((s) => s.fixed_classroom_id === c.id));
    setEditingSec(null);
    setSecName('');
    setSecDeptId(defaultDept);
    setSecYearNum(matchingAy?.year_number ?? 1);
    setSecSemNum(matchingAy?.semester ?? 1);
    setSecRoomId(freeRoom?.id || classrooms[0]?.id || '');
    setSecStudents(60);
    setSecError(null);
    setSecModalOpen(true);
  };

  const openEditSection = (sec: Section) => {
    const ay = ayById.get(sec.academic_year_id);
    setEditingSec(sec);
    setSecName(sec.name);
    setSecDeptId(sec.department_id);
    setSecYearNum(ay?.year_number ?? 1);
    setSecSemNum(ay?.semester ?? 1);
    setSecRoomId(sec.fixed_classroom_id);
    setSecStudents(sec.student_count);
    setSecError(null);
    setSecModalOpen(true);
  };

  const modalAvailableAys = useMemo(() => {
    return termAcademicYears.filter((ay) => ay.department_id === secDeptId);
  }, [termAcademicYears, secDeptId]);

  const modalYears = useMemo(
    () => Array.from(new Set(modalAvailableAys.map((ay) => ay.year_number))).sort((a, b) => a - b),
    [modalAvailableAys]
  );

  const modalSemesters = useMemo(
    () =>
      Array.from(
        new Set(
          modalAvailableAys.filter((ay) => ay.year_number === secYearNum).map((ay) => ay.semester)
        )
      ).sort((a, b) => a - b),
    [modalAvailableAys, secYearNum]
  );

  const handleSaveSection = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanName = secName.trim();
    if (!cleanName || !secDeptId || !secRoomId) {
      setSecError('Section name, department, and permanent classroom are required.');
      return;
    }
    const targetAy =
      modalAvailableAys.find(
        (ay) => ay.year_number === secYearNum && ay.semester === secSemNum
      ) ||
      academicYears.find(
        (ay) =>
          ay.department_id === secDeptId &&
          ay.year_number === secYearNum &&
          ay.semester === secSemNum
      );
    if (!targetAy) {
      setSecError(
        'No academic year record matches this Department, Year, and Semester in the current term.'
      );
      return;
    }
    setSaving(true);
    setSecError(null);
    try {
      if (editingSec) {
        await academicApi.updateSection(editingSec.id, {
          name: cleanName,
          department_id: secDeptId,
          academic_year_id: targetAy.id,
          fixed_classroom_id: secRoomId,
          student_count: Number(secStudents),
        });
        onBanner({ type: 'success', msg: `Updated section ${cleanName}.` });
      } else {
        const slug = cleanName.toUpperCase().replace(/[^A-Z0-9]+/g, '_').slice(0, 16);
        await academicApi.createSection({
          id: `SEC_${slug}_${Date.now().toString().slice(-4)}`,
          name: cleanName,
          department_id: secDeptId,
          academic_year_id: targetAy.id,
          fixed_classroom_id: secRoomId,
          student_count: Number(secStudents),
        });
        onBanner({ type: 'success', msg: `Created section ${cleanName}.` });
      }
      setSecModalOpen(false);
      await onRefresh();
    } catch (err: any) {
      setSecError(err?.response?.data?.detail || 'Failed to save section.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSection = async () => {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await academicApi.deleteSection(deleteTarget.id);
      onBanner({ type: 'success', msg: `Deleted section ${deleteTarget.name}.` });
      setDeleteTarget(null);
      await onRefresh();
    } catch (err: any) {
      onBanner({
        type: 'error',
        msg: err?.response?.data?.detail || 'Cannot delete section while assignments or timetables reference it.',
      });
      setDeleteTarget(null);
    } finally {
      setSaving(false);
    }
  };

  const handleAddClassroom = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = roomName.trim();
    if (!clean) {
      setRoomError('Classroom name is required.');
      return;
    }
    setSaving(true);
    setRoomError(null);
    try {
      const slug = clean.toUpperCase().replace(/[^A-Z0-9]+/g, '_').slice(0, 16);
      await academicApi.createClassroom({
        id: `CR_${slug}_${Date.now().toString().slice(-4)}`,
        name: clean,
        capacity: Number(roomCap),
      });
      setRoomName('');
      onBanner({ type: 'success', msg: `Added classroom ${clean}.` });
      await onRefresh();
    } catch (err: any) {
      setRoomError(err?.response?.data?.detail || 'Failed to create classroom.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteClassroom = async (room: Classroom) => {
    try {
      await academicApi.deleteClassroom(room.id);
      onBanner({ type: 'success', msg: `Deleted classroom ${room.name}.` });
      await onRefresh();
    } catch (err: any) {
      setRoomError(
        err?.response?.data?.detail || 'Classroom is assigned to a section and cannot be deleted.'
      );
    }
  };

  return (
    <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <Layers className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">
              Sections & Classrooms
            </h2>
            <p className="text-[12.5px] text-[#52525B]">
              Manage sections and permanent 1-to-1 classroom assignments.
            </p>
          </div>
        </div>
      </div>

      {/* Filters & Toolbar */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filterDept}
            onChange={(e) => setFilterDept(e.target.value)}
            aria-label="Filter by department"
            className="w-40 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
          >
            <option value="ALL">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.code} — {d.name}
              </option>
            ))}
          </select>

          <select
            value={filterYear}
            onChange={(e) => setFilterYear(e.target.value)}
            aria-label="Filter by B.Tech Year"
            className="w-32 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
          >
            <option value="ALL">All Years</option>
            {availableYears.map((y) => (
              <option key={y} value={String(y)}>
                {yearLabel(y)}
              </option>
            ))}
          </select>

          <select
            value={filterSem}
            onChange={(e) => setFilterSem(e.target.value)}
            aria-label="Filter by Semester"
            className="w-36 h-8 px-2.5 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B] focus:outline-none focus:border-[#6366F1]"
          >
            <option value="ALL">All Semesters</option>
            {availableSemesters.map((s) => (
              <option key={s} value={String(s)}>
                Semester {s}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="relative flex-1 max-w-sm">
            <Search className="w-4 h-4 text-[#52525B] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search sections..."
              aria-label="Search sections"
              className="w-full h-8 pl-9 pr-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] text-[#18181B] placeholder:text-[#71717A] focus:outline-none focus:border-[#6366F1]"
            />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                setRoomError(null);
                setRoomModalOpen(true);
              }}
              className="h-8 inline-flex items-center gap-1.5 px-3 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[#18181B] text-[12.5px] font-semibold transition-colors"
            >
              <Plus className="w-3.5 h-3.5 text-[#52525B]" />
              <span>Classroom</span>
            </button>
            <button
              type="button"
              onClick={openCreateSection}
              className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Section</span>
            </button>
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden">
        <table className="w-full text-left border-collapse min-w-[640px]">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
              <th className="py-2.5 px-4">Section Name</th>
              <th className="py-2.5 px-3">Academic Year</th>
              <th className="py-2.5 px-3">Semester</th>
              <th className="py-2.5 px-3">Students</th>
              <th className="py-2.5 px-3">Permanent Classroom</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E2E8F0]/80 text-[13px] text-[#18181B]">
            {loading ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-[12px] text-[#71717A]">
                  Loading sections...
                </td>
              </tr>
            ) : filteredSections.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-[12px] text-[#71717A]">
                  No sections match the selected filters.
                </td>
              </tr>
            ) : (
              filteredSections.map((sec) => {
                const ay = ayById.get(sec.academic_year_id);
                const room = roomById.get(sec.fixed_classroom_id);
                const dept = deptById.get(sec.department_id);
                return (
                  <tr key={sec.id} className="h-11 hover:bg-[#F8FAFC]/70 transition-colors">
                    <td className="py-2 px-4">
                      <div className="flex items-center gap-2">
                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-[12px] font-semibold bg-[#EEF2FF] text-[#4F46E5]">
                          {sec.name}
                        </span>
                        {dept && (
                          <span className="text-[11.5px] font-medium text-[#52525B]">{dept.code}</span>
                        )}
                      </div>
                    </td>
                    <td className="py-2 px-3 text-[#18181B]">
                      {ay ? yearLabel(ay.year_number) : '—'}
                    </td>
                    <td className="py-2 px-3 text-[#52525B]">
                      {ay ? `Semester ${ay.semester}` : '—'}
                    </td>
                    <td className="py-2 px-3 tabular-nums font-medium text-[#18181B]">
                      {sec.student_count}
                    </td>
                    <td className="py-2 px-3">
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[12px] font-medium bg-[#EEF2FF]/80 text-[#3F3F46]">
                        <MapPin className="w-3.5 h-3.5 text-[#4F46E5]" />
                        <span>{room ? room.name : 'Unassigned'}</span>
                      </span>
                    </td>
                    <td className="py-2 px-4 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openEditSection(sec)}
                          title="Edit section"
                          aria-label={`Edit ${sec.name}`}
                          className="p-1.5 rounded-md text-[#52525B] hover:text-[#4F46E5] hover:bg-[#EEF2FF]/70 transition-colors"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(sec)}
                          title="Delete section"
                          aria-label={`Delete ${sec.name}`}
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

      {/* Add / Edit Section Modal */}
      <Modal
        open={secModalOpen}
        onClose={() => setSecModalOpen(false)}
        title={editingSec ? 'Edit Section' : 'Add Section'}
        subtitle="Each section is permanently bound 1-to-1 to a dedicated classroom for the semester."
      >
        <form onSubmit={handleSaveSection} className="space-y-3">
          {secError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {secError}
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Department
              </label>
              <select
                value={secDeptId}
                onChange={(e) => setSecDeptId(e.target.value)}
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
                B.Tech Year
              </label>
              <select
                value={secYearNum}
                onChange={(e) => setSecYearNum(Number(e.target.value))}
                className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
              >
                {(modalYears.length > 0 ? modalYears : [1, 2, 3, 4]).map((y) => (
                  <option key={y} value={y}>
                    {yearLabel(y)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Semester
              </label>
              <select
                value={secSemNum}
                onChange={(e) => setSecSemNum(Number(e.target.value))}
                className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
              >
                {(modalSemesters.length > 0 ? modalSemesters : [1, 2, 3, 4, 5, 6, 7, 8]).map(
                  (s) => (
                    <option key={s} value={s}>
                      Semester {s}
                    </option>
                  )
                )}
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Section Name
              </label>
              <input
                type="text"
                value={secName}
                onChange={(e) => setSecName(e.target.value)}
                placeholder="e.g. CSE 3A"
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Students
              </label>
              <input
                type="number"
                min={1}
                value={secStudents}
                onChange={(e) => setSecStudents(Number(e.target.value))}
                className="w-full h-9 px-3 rounded-lg border border-[#E2E8F0] text-[13px]"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[12px] font-medium text-[#27272A] mb-1">
                Permanent Classroom
              </label>
              <select
                value={secRoomId}
                onChange={(e) => setSecRoomId(e.target.value)}
                className="w-full h-9 px-2.5 rounded-lg border border-[#E2E8F0] text-[13px] bg-white"
              >
                {classrooms.map((c) => {
                  const inUse = usedRoomIds.has(c.id);
                  return (
                    <option key={c.id} value={c.id} disabled={inUse}>
                      {c.name} (Cap: {c.capacity}){inUse ? ' — Assigned' : ''}
                    </option>
                  );
                })}
              </select>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setSecModalOpen(false)}
              className="h-8 px-3 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#27272A] hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-medium disabled:opacity-60"
            >
              {saving ? 'Saving...' : editingSec ? 'Save Changes' : 'Create Section'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Classroom Management Modal */}
      <Modal
        open={roomModalOpen}
        onClose={() => setRoomModalOpen(false)}
        title="Manage Classrooms"
        subtitle="Classrooms are statically assigned 1-to-1 to sections."
        maxWidthClass="max-w-lg"
      >
        <div className="space-y-4">
          {roomError && (
            <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px]">
              {roomError}
            </div>
          )}
          <form onSubmit={handleAddClassroom} className="flex items-end gap-2">
            <div className="flex-1">
              <label className="block text-[11.5px] font-medium text-[#27272A] mb-1">
                Classroom Name
              </label>
              <input
                type="text"
                value={roomName}
                onChange={(e) => setRoomName(e.target.value)}
                placeholder="e.g. Room 101"
                className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
              />
            </div>
            <div className="w-24">
              <label className="block text-[11.5px] font-medium text-[#27272A] mb-1">
                Capacity
              </label>
              <input
                type="number"
                min={1}
                value={roomCap}
                onChange={(e) => setRoomCap(Number(e.target.value))}
                className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px]"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="h-8 px-3 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-medium shrink-0"
            >
              Add
            </button>
          </form>

          <div className="border border-[#E2E8F0] rounded-lg max-h-56 overflow-y-auto divide-y divide-[#E2E8F0]/70">
            {classrooms.length === 0 ? (
              <div className="py-6 text-center text-[12px] text-[#71717A]">
                No classrooms configured yet.
              </div>
            ) : (
              classrooms.map((room) => {
                const assignedSec = sections.find((s) => s.fixed_classroom_id === room.id);
                return (
                  <div
                    key={room.id}
                    className="px-3 py-2 flex items-center justify-between text-[12.5px]"
                  >
                    <div>
                      <span className="font-medium text-[#27272A]">{room.name}</span>
                      <span className="text-[#71717A] ml-2">Cap: {room.capacity}</span>
                      {assignedSec && (
                        <span className="ml-2 text-[11px] px-2 py-0.5 rounded bg-[#EEF2FF] text-[#6366F1]">
                          {assignedSec.name}
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDeleteClassroom(room)}
                      disabled={Boolean(assignedSec)}
                      title={
                        assignedSec
                          ? 'Assigned to a section'
                          : 'Delete classroom'
                      }
                      className="p-1 rounded text-[#71717A] hover:text-red-600 disabled:opacity-35 disabled:cursor-not-allowed"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </Modal>

      {/* Delete Section Confirmation */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Section"
        subtitle="This action cannot be undone."
        maxWidthClass="max-w-sm"
      >
        <div className="space-y-4">
          <p className="text-[13px] text-[#27272A]">
            Delete section <span className="font-semibold">{deleteTarget?.name}</span>?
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
              onClick={handleDeleteSection}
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
