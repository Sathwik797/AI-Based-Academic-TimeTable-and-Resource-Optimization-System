import React, { useEffect, useState } from 'react';
import { MainLayout } from '../components/layout/MainLayout';
import { academicApi } from '../api/academicApi';
import {
  AcademicYear,
  Classroom,
  CourseAssignment,
  Department,
  Faculty,
  FacultyAvailability,
  FacultyEligibility,
  Laboratory,
  Section,
  Subject,
} from '../types';
import { CurriculumManagerPanel } from '../components/academic/CurriculumManagerPanel';
import {
  BookOpen,
  Check,
  Edit3,
  FlaskConical,
  GraduationCap,
  Layers,
  MapPin,
  Plus,
  Trash2,
  Users,
  X,
} from 'lucide-react';

const DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export const AcademicPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'sections' | 'faculty' | 'labs' | 'subjects' | 'curriculum' | 'assignments'>('sections');
  const [departments, setDepartments] = useState<Department[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [sections, setSections] = useState<Section[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [eligibilities, setEligibilities] = useState<FacultyEligibility[]>([]);
  const [availabilities, setAvailabilities] = useState<FacultyAvailability[]>([]);
  const [assignments, setAssignments] = useState<CourseAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  // Add Faculty state
  const [facName, setFacName] = useState('');
  const [facEmail, setFacEmail] = useState('');
  const [facDeptId, setFacDeptId] = useState('');
  const [facMaxDaily, setFacMaxDaily] = useState('5');
  const [facMaxWeekly, setFacMaxWeekly] = useState('30');
  const [facMinFree, setFacMinFree] = useState('1');

  // Edit Faculty Workload state
  const [editingFacId, setEditingFacId] = useState<string | null>(null);
  const [editMaxDaily, setEditMaxDaily] = useState('');
  const [editMaxWeekly, setEditMaxWeekly] = useState('');
  const [editMinFree, setEditMinFree] = useState('1');

  // Add Eligibility state
  const [eligFacId, setEligFacId] = useState('');
  const [eligSubId, setEligSubId] = useState('');

  // Add Availability state
  const [availFacId, setAvailFacId] = useState('');
  const [availDay, setAvailDay] = useState(0);
  const [availPeriod, setAvailPeriod] = useState(0);

  // Add Classroom & Section state
  const [crName, setCrName] = useState('');
  const [crCap, setCrCap] = useState(60);
  const [secName, setSecName] = useState('');
  const [secDeptId, setSecDeptId] = useState('');
  const [secAyId, setSecAyId] = useState('');
  const [secRoomId, setSecRoomId] = useState('');
  const [secStudents, setSecStudents] = useState(50);

  // Add Lab state
  const [labName, setLabName] = useState('');
  const [labType, setLabType] = useState('SYSTEMS_LAB');
  const [labCap, setLabCap] = useState(60);

  // Add Subject state
  const [subCode, setSubCode] = useState('');
  const [subName, setSubName] = useState('');
  const [subType, setSubType] = useState<'THEORY' | 'PRACTICAL'>('THEORY');
  const [subLabType, setSubLabType] = useState('');

  // Add Course Assignment state
  const [asgSecId, setAsgSecId] = useState('');
  const [asgSubId, setAsgSubId] = useState('');
  const [asgFacId, setAsgFacId] = useState('');
  const [asgWeekly, setAsgWeekly] = useState(3);
  const [asgBlock, setAsgBlock] = useState(1);

  const showError = (err: any, fallback: string) => {
    const detail = err?.response?.data?.detail;
    setBanner({ type: 'error', msg: detail ? String(detail) : fallback });
  };

  const fetchAll = async () => {
    try {
      const [d, ay, cr, s, l, sub, f, elig, avail, asg] = await Promise.all([
        academicApi.getDepartments(),
        academicApi.getAcademicYears(),
        academicApi.getClassrooms(),
        academicApi.getSections(),
        academicApi.getLaboratories(),
        academicApi.getSubjects(),
        academicApi.getFaculty(),
        academicApi.getFacultyEligibility(),
        academicApi.getFacultyAvailability(),
        academicApi.getCourseAssignments(),
      ]);
      setDepartments(d);
      setAcademicYears(ay);
      setClassrooms(cr);
      setSections(s);
      setLabs(l);
      setSubjects(sub);
      setFaculty(f);
      setEligibilities(elig);
      setAvailabilities(avail);
      setAssignments(asg);

      if (d.length > 0 && !facDeptId) setFacDeptId(d[0].id);
      if (d.length > 0 && !secDeptId) setSecDeptId(d[0].id);
      if (ay.length > 0 && !secAyId) setSecAyId(ay[0].id);
      if (cr.length > 0 && !secRoomId) setSecRoomId(cr[0].id);
      if (f.length > 0 && !eligFacId) setEligFacId(f[0].id);
      if (f.length > 0 && !availFacId) setAvailFacId(f[0].id);
      if (sub.length > 0 && !eligSubId) setEligSubId(sub[0].id);
      if (s.length > 0 && !asgSecId) setAsgSecId(s[0].id);
      if (sub.length > 0 && !asgSubId) setAsgSubId(sub[0].id);
    } catch (err: any) {
      showError(err, 'Failed to load academic data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  // --- Faculty Handlers ---
  const handleAddFaculty = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!facName.trim() || !facEmail.trim() || !facDeptId) {
      setBanner({ type: 'error', msg: 'Faculty name, email, and department are required.' });
      return;
    }
    const slug = facName.trim().toUpperCase().replace(/[^A-Z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 20);
    const newId = `FAC_${slug || 'NEW'}_${Date.now().toString().slice(-4)}`;
    try {
      const created = await academicApi.createFaculty({
        id: newId,
        name: facName.trim(),
        email: facEmail.trim(),
        department_id: facDeptId,
        max_daily_periods: facMaxDaily ? Number(facMaxDaily) : null,
        max_weekly_periods: facMaxWeekly ? Number(facMaxWeekly) : null,
        min_daily_free_periods: facMinFree ? Number(facMinFree) : 1,
      });
      setFacName('');
      setFacEmail('');
      setEligFacId(created.id);
      setAvailFacId(created.id);
      setBanner({ type: 'success', msg: `Added faculty ${created.name} (${created.id}).` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add faculty.');
    }
  };

  const startEditFaculty = (f: Faculty) => {
    setEditingFacId(f.id);
    setEditMaxDaily(f.max_daily_periods != null ? String(f.max_daily_periods) : '');
    setEditMaxWeekly(f.max_weekly_periods != null ? String(f.max_weekly_periods) : '');
    setEditMinFree(String(f.min_daily_free_periods ?? 1));
  };

  const handleSaveFacultyWorkload = async (facId: string) => {
    setBanner(null);
    try {
      await academicApi.updateFaculty(facId, {
        max_daily_periods: editMaxDaily.trim() ? Number(editMaxDaily) : null,
        max_weekly_periods: editMaxWeekly.trim() ? Number(editMaxWeekly) : null,
        min_daily_free_periods: editMinFree.trim() ? Number(editMinFree) : 1,
      });
      setEditingFacId(null);
      setBanner({ type: 'success', msg: `Updated workload limits for ${facId}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to update faculty workload.');
    }
  };

  const handleDeleteFaculty = async (f: Faculty) => {
    if (!window.confirm(`Delete faculty ${f.name} (${f.id})?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteFaculty(f.id);
      setBanner({ type: 'success', msg: `Deleted faculty ${f.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot delete faculty.');
    }
  };

  // --- Eligibility Handlers ---
  const handleAddEligibility = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!eligFacId || !eligSubId) return;
    try {
      await academicApi.createFacultyEligibility({
        id: `ELIG_${eligFacId}_${eligSubId}_${Date.now()}`,
        faculty_id: eligFacId,
        subject_id: eligSubId,
      });
      setBanner({ type: 'success', msg: 'Added subject-teaching permission.' });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add subject eligibility.');
    }
  };

  const handleRemoveEligibility = async (eligId: string, label: string) => {
    if (!window.confirm(`Revoke permission ${label}?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteFacultyEligibility(eligId);
      setBanner({ type: 'success', msg: `Revoked ${label} permission.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot revoke subject eligibility.');
    }
  };

  // --- Availability Handlers ---
  const handleAddAvailability = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!availFacId) return;
    try {
      await academicApi.createFacultyAvailability({
        id: `UNAVAIL_${availFacId}_d${availDay}_p${availPeriod}_${Date.now()}`,
        faculty_id: availFacId,
        day: Number(availDay),
        period: Number(availPeriod),
        is_available: false,
      });
      setBanner({ type: 'success', msg: `Marked ${DAY_NAMES[availDay]} Period ${availPeriod} unavailable.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add unavailable slot.');
    }
  };

  const handleRemoveAvailability = async (availId: string) => {
    if (!window.confirm('Remove this unavailable time slot?')) return;
    setBanner(null);
    try {
      await academicApi.deleteFacultyAvailability(availId);
      setBanner({ type: 'success', msg: 'Removed unavailable slot.' });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to remove unavailable slot.');
    }
  };

  // --- Classroom / Section / Lab / Subject Handlers ---
  const handleAddClassroom = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!crName.trim() || crCap <= 0) return;
    try {
      const created = await academicApi.createClassroom({
        id: `CR_${Date.now().toString().slice(-6)}`,
        name: crName.trim(),
        capacity: Number(crCap),
      });
      setCrName('');
      setSecRoomId(created.id);
      setBanner({ type: 'success', msg: `Added classroom ${created.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add classroom.');
    }
  };

  const handleAddSection = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!secName.trim() || !secDeptId || !secAyId || !secRoomId || secStudents <= 0) return;
    try {
      const created = await academicApi.createSection({
        id: `SEC_${secName.trim().toUpperCase().replace(/[^A-Z0-9]+/g, '_')}_${Date.now().toString().slice(-4)}`,
        name: secName.trim(),
        department_id: secDeptId,
        academic_year_id: secAyId,
        fixed_classroom_id: secRoomId,
        student_count: Number(secStudents),
      });
      setSecName('');
      setBanner({ type: 'success', msg: `Added section ${created.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add section.');
    }
  };

  const handleDeleteSection = async (sec: Section) => {
    if (!window.confirm(`Delete section ${sec.name}?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteSection(sec.id);
      setBanner({ type: 'success', msg: `Deleted section ${sec.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot delete section.');
    }
  };

  const handleAddLab = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!labName.trim() || !labType.trim() || labCap <= 0) return;
    try {
      const created = await academicApi.createLaboratory({
        id: `LAB_${Date.now().toString().slice(-6)}`,
        name: labName.trim(),
        lab_type: labType.trim().toUpperCase(),
        capacity: Number(labCap),
      });
      setLabName('');
      setBanner({ type: 'success', msg: `Added laboratory ${created.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add laboratory.');
    }
  };

  const handleDeleteLab = async (lab: Laboratory) => {
    if (!window.confirm(`Delete laboratory ${lab.name}?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteLaboratory(lab.id);
      setBanner({ type: 'success', msg: `Deleted laboratory ${lab.name}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot delete laboratory.');
    }
  };

  const handleAddSubject = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!subCode.trim() || !subName.trim()) return;
    try {
      const created = await academicApi.createSubject({
        id: `SUB_${subCode.trim().toUpperCase().replace(/[^A-Z0-9]+/g, '_')}`,
        code: subCode.trim().toUpperCase(),
        name: subName.trim(),
        subject_type: subType,
        required_lab_type: subType === 'PRACTICAL' ? subLabType.trim() || null : null,
      });
      setSubCode('');
      setSubName('');
      setBanner({ type: 'success', msg: `Added subject ${created.code}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add subject.');
    }
  };

  const handleDeleteSubject = async (sub: Subject) => {
    if (!window.confirm(`Delete subject ${sub.code} - ${sub.name}?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteSubject(sub.id);
      setBanner({ type: 'success', msg: `Deleted subject ${sub.code}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot delete subject.');
    }
  };

  // --- Course Assignment Handlers ---
  const handleAddAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (!asgSecId || !asgSubId) return;
    if (asgWeekly <= 0 || asgBlock <= 0 || asgWeekly % asgBlock !== 0) {
      setBanner({ type: 'error', msg: 'Weekly periods must be positive and divisible by block size.' });
      return;
    }
    try {
      await academicApi.createCourseAssignment({
        id: `ASG_${Date.now()}`,
        section_id: asgSecId,
        subject_id: asgSubId,
        batch_id: null,
        faculty_id: asgFacId || null,
        weekly_periods: Number(asgWeekly),
        block_size: Number(asgBlock),
      });
      setBanner({ type: 'success', msg: 'Added course assignment.' });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Failed to add course assignment.');
    }
  };

  const handleDeleteAssignment = async (asg: CourseAssignment) => {
    if (!window.confirm(`Delete course assignment ${asg.id}?`)) return;
    setBanner(null);
    try {
      await academicApi.deleteCourseAssignment(asg.id);
      setBanner({ type: 'success', msg: `Deleted course assignment ${asg.id}.` });
      await fetchAll();
    } catch (err: any) {
      showError(err, 'Cannot delete course assignment.');
    }
  };

  const tabs = [
    { id: 'sections', label: 'Sections & Classrooms', icon: GraduationCap },
    { id: 'faculty', label: 'Faculty & Availability', icon: Users },
    { id: 'labs', label: 'Shared Laboratories', icon: FlaskConical },
    { id: 'subjects', label: 'Curriculum Subjects', icon: BookOpen },
    { id: 'curriculum', label: 'Curriculum & Periods', icon: Layers },
    { id: 'assignments', label: 'Course Assignments', icon: Layers },
  ];

  return (
    <MainLayout title="Academic Data Setup">
      <div className="space-y-6">
        <div className="bg-amber-50 border border-amber-200/80 rounded-xl p-4 flex items-start space-x-3 text-xs text-amber-900 leading-relaxed">
          <MapPin className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold">Architectural Principle: Fixed Classrooms vs. Shared Laboratories</span>
            <p className="mt-0.5 text-amber-800">
              Each section has its own permanent, designated classroom stored directly in the database (1-to-1 unique mapping). Laboratories are scarce resources shared across departments. Destructive edits/revocations check published timetable dependencies before applying.
            </p>
          </div>
        </div>

        {banner && (
          <div
            className={`px-4 py-3 rounded-xl border text-xs font-medium flex items-center justify-between ${
              banner.type === 'success'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : 'bg-rose-50 border-rose-200 text-rose-800'
            }`}
          >
            <span>{banner.msg}</span>
            <button type="button" onClick={() => setBanner(null)} className="ml-4 opacity-70 hover:opacity-100">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        <div className="flex border-b border-slate-200 space-x-2 overflow-x-auto">
          {tabs.map((t) => {
            const Icon = t.icon;
            const isActive = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id as any)}
                className={`flex items-center space-x-2 py-3 px-4 text-xs font-semibold border-b-2 transition-all whitespace-nowrap ${
                  isActive
                    ? 'border-indigo-600 text-indigo-600'
                    : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>

        <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
          {activeTab === 'sections' && (
            <div className="space-y-4">
              <div className="p-4 bg-slate-50 border-b border-slate-200 grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
                <form onSubmit={handleAddClassroom} className="flex flex-wrap items-end gap-2">
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">New Classroom</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Room 305"
                      value={crName}
                      onChange={(e) => setCrName(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-36"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Capacity</label>
                    <input
                      type="number"
                      min={1}
                      value={crCap}
                      onChange={(e) => setCrCap(Number(e.target.value))}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-20"
                    />
                  </div>
                  <button
                    type="submit"
                    className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-900 text-white font-semibold"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Room</span>
                  </button>
                </form>

                <form onSubmit={handleAddSection} className="flex flex-wrap items-end gap-2">
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Section Name</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. CSE 3C"
                      value={secName}
                      onChange={(e) => setSecName(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-28"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Dept / Term</label>
                    <select
                      value={secAyId}
                      onChange={(e) => {
                        setSecAyId(e.target.value);
                        const ay = academicYears.find((a) => a.id === e.target.value);
                        if (ay) setSecDeptId(ay.department_id);
                      }}
                      className="bg-white border border-slate-300 rounded-lg px-2 py-1.5"
                    >
                      {academicYears.map((ay) => (
                        <option key={ay.id} value={ay.id}>
                          {ay.department_id} Y{ay.year_number} ({ay.academic_term})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Classroom</label>
                    <select
                      value={secRoomId}
                      onChange={(e) => setSecRoomId(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2 py-1.5"
                    >
                      {classrooms.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Students</label>
                    <input
                      type="number"
                      min={1}
                      value={secStudents}
                      onChange={(e) => setSecStudents(Number(e.target.value))}
                      className="bg-white border border-slate-300 rounded-lg px-2 py-1.5 w-16"
                    />
                  </div>
                  <button
                    type="submit"
                    className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Section</span>
                  </button>
                </form>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                    <tr>
                      <th className="py-3.5 px-6">Section ID</th>
                      <th className="py-3.5 px-6">Section Name</th>
                      <th className="py-3.5 px-6">Department</th>
                      <th className="py-3.5 px-6">Students</th>
                      <th className="py-3.5 px-6">Fixed Designated Classroom</th>
                      <th className="py-3.5 px-6 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {sections.map((sec) => {
                      const cr = classrooms.find((c) => c.id === sec.fixed_classroom_id);
                      return (
                        <tr key={sec.id} className="hover:bg-slate-50/50">
                          <td className="py-3 px-6 font-mono font-medium text-slate-900">{sec.id}</td>
                          <td className="py-3 px-6 font-semibold text-slate-800">{sec.name}</td>
                          <td className="py-3 px-6">{sec.department_id}</td>
                          <td className="py-3 px-6">{sec.student_count}</td>
                          <td className="py-3 px-6">
                            <span className="inline-flex items-center space-x-1.5 px-2.5 py-0.5 rounded-md bg-indigo-50 text-indigo-700 border border-indigo-200/70 font-semibold text-[11px]">
                              <MapPin className="w-3 h-3 text-indigo-500" />
                              <span>{cr ? `${cr.name} (Cap: ${cr.capacity})` : sec.fixed_classroom_id}</span>
                            </span>
                          </td>
                          <td className="py-3 px-6 text-right">
                            <button
                              type="button"
                              onClick={() => handleDeleteSection(sec)}
                              className="text-slate-400 hover:text-rose-600 p-1"
                              title="Delete section"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'labs' && (
            <div className="space-y-4">
              <form onSubmit={handleAddLab} className="p-4 bg-slate-50 border-b border-slate-200 flex flex-wrap items-end gap-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Laboratory Name</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Cloud Computing Lab"
                    value={labName}
                    onChange={(e) => setLabName(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-48"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Lab Type</label>
                  <input
                    type="text"
                    required
                    value={labType}
                    onChange={(e) => setLabType(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-36 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Capacity</label>
                  <input
                    type="number"
                    min={1}
                    value={labCap}
                    onChange={(e) => setLabCap(Number(e.target.value))}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-20"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Laboratory</span>
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                    <tr>
                      <th className="py-3.5 px-6">Lab ID</th>
                      <th className="py-3.5 px-6">Laboratory Name</th>
                      <th className="py-3.5 px-6">Required Lab Type</th>
                      <th className="py-3.5 px-6">Capacity</th>
                      <th className="py-3.5 px-6 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {labs.map((lab) => (
                      <tr key={lab.id} className="hover:bg-slate-50/50">
                        <td className="py-3 px-6 font-mono font-medium text-slate-900">{lab.id}</td>
                        <td className="py-3 px-6 font-semibold text-slate-800">{lab.name}</td>
                        <td className="py-3 px-6">
                          <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200 font-mono text-[11px]">
                            {lab.lab_type}
                          </span>
                        </td>
                        <td className="py-3 px-6">{lab.capacity} seats</td>
                        <td className="py-3 px-6 text-right">
                          <button
                            type="button"
                            onClick={() => handleDeleteLab(lab)}
                            className="text-slate-400 hover:text-rose-600 p-1"
                            title="Delete laboratory"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'faculty' && (
            <div className="space-y-4">
              {/* Add Faculty */}
              <form
                onSubmit={handleAddFaculty}
                className="p-4 bg-white border-b border-slate-200 flex flex-wrap items-end gap-3 text-xs"
              >
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Dr. Jane Doe"
                    value={facName}
                    onChange={(e) => setFacName(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium w-40"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Email</label>
                  <input
                    type="email"
                    required
                    placeholder="jane.doe@college.edu"
                    value={facEmail}
                    onChange={(e) => setFacEmail(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium w-44"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Department</label>
                  <select
                    value={facDeptId}
                    onChange={(e) => setFacDeptId(e.target.value)}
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
                  <label className="block font-semibold text-slate-700 mb-1">Max / Day</label>
                  <input
                    type="number"
                    min={1}
                    max={12}
                    value={facMaxDaily}
                    onChange={(e) => setFacMaxDaily(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium w-16"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Max / Wk</label>
                  <input
                    type="number"
                    min={1}
                    max={60}
                    value={facMaxWeekly}
                    onChange={(e) => setFacMaxWeekly(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium w-16"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Min Free</label>
                  <input
                    type="number"
                    min={0}
                    max={6}
                    value={facMinFree}
                    onChange={(e) => setFacMinFree(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium w-16"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Faculty</span>
                </button>
              </form>

              {/* Add Subject Eligibility & Add Unavailable Slot */}
              <div className="p-4 bg-slate-50 border-b border-slate-200 grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
                <form onSubmit={handleAddEligibility} className="flex flex-wrap items-end gap-2">
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Faculty Member</label>
                    <select
                      value={eligFacId}
                      onChange={(e) => setEligFacId(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                    >
                      {faculty.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Eligible Subject</label>
                    <select
                      value={eligSubId}
                      onChange={(e) => setEligSubId(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                    >
                      {subjects.map((sub) => (
                        <option key={sub.id} value={sub.id}>
                          {sub.code} - {sub.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="submit"
                    className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add Eligibility</span>
                  </button>
                </form>

                <form onSubmit={handleAddAvailability} className="flex flex-wrap items-end gap-2">
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Faculty (Mark Unavailable)</label>
                    <select
                      value={availFacId}
                      onChange={(e) => setAvailFacId(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                    >
                      {faculty.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Day</label>
                    <select
                      value={availDay}
                      onChange={(e) => setAvailDay(Number(e.target.value))}
                      className="bg-white border border-slate-300 rounded-lg px-2 py-1.5 font-medium"
                    >
                      {DAY_NAMES.map((dName, idx) => (
                        <option key={dName} value={idx}>
                          {dName}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Period</label>
                    <input
                      type="number"
                      min={0}
                      max={8}
                      value={availPeriod}
                      onChange={(e) => setAvailPeriod(Number(e.target.value))}
                      className="bg-white border border-slate-300 rounded-lg px-2 py-1.5 w-16 font-medium"
                    />
                  </div>
                  <button
                    type="submit"
                    className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Mark Unavailable</span>
                  </button>
                </form>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                    <tr>
                      <th className="py-3.5 px-6">Faculty ID</th>
                      <th className="py-3.5 px-6">Name</th>
                      <th className="py-3.5 px-6">Eligible Subjects (× to revoke)</th>
                      <th className="py-3.5 px-6">Unavailable Slots</th>
                      <th className="py-3.5 px-6">Workload Limits (Day / Wk / Min Free)</th>
                      <th className="py-3.5 px-6 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {faculty.map((f) => {
                      const facEligs = eligibilities.filter((e) => e.faculty_id === f.id);
                      const facAvails = availabilities.filter((a) => a.faculty_id === f.id && !a.is_available);
                      const isEditing = editingFacId === f.id;
                      return (
                        <tr key={f.id} className="hover:bg-slate-50/50">
                          <td className="py-3 px-6 font-mono font-medium text-slate-900">{f.id}</td>
                          <td className="py-3 px-6 font-semibold text-slate-800">{f.name}</td>
                          <td className="py-3 px-6">
                            <div className="flex flex-wrap gap-1">
                              {facEligs.length > 0 ? (
                                facEligs.map((elig) => {
                                  const code = subjects.find((s) => s.id === elig.subject_id)?.code || elig.subject_id;
                                  return (
                                    <span
                                      key={elig.id}
                                      className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-mono text-[10px] font-semibold"
                                    >
                                      <span>{code}</span>
                                      <button
                                        type="button"
                                        title={`Revoke ${code} permission`}
                                        onClick={() => handleRemoveEligibility(elig.id, `${f.name} → ${code}`)}
                                        className="text-indigo-400 hover:text-rose-600 transition-colors"
                                      >
                                        <X className="w-2.5 h-2.5" />
                                      </button>
                                    </span>
                                  );
                                })
                              ) : (
                                <span className="text-slate-400">None</span>
                              )}
                            </div>
                          </td>
                          <td className="py-3 px-6">
                            <div className="flex flex-wrap gap-1">
                              {facAvails.length > 0 ? (
                                facAvails.map((av) => (
                                  <span
                                    key={av.id}
                                    className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 font-mono text-[10px]"
                                  >
                                    <span>
                                      {DAY_NAMES[av.day] ?? `D${av.day}`} P{av.period}
                                    </span>
                                    <button
                                      type="button"
                                      onClick={() => handleRemoveAvailability(av.id)}
                                      className="text-amber-500 hover:text-rose-600"
                                      title="Remove unavailable slot"
                                    >
                                      <X className="w-2.5 h-2.5" />
                                    </button>
                                  </span>
                                ))
                              ) : (
                                <span className="text-slate-400">All open</span>
                              )}
                            </div>
                          </td>
                          <td className="py-3 px-6 font-mono text-[11px] text-slate-600">
                            {isEditing ? (
                              <div className="flex items-center gap-1">
                                <input
                                  type="number"
                                  min={0}
                                  placeholder="Day"
                                  value={editMaxDaily}
                                  onChange={(e) => setEditMaxDaily(e.target.value)}
                                  className="w-12 border border-slate-300 rounded px-1 py-0.5"
                                />
                                <span>/</span>
                                <input
                                  type="number"
                                  min={0}
                                  placeholder="Wk"
                                  value={editMaxWeekly}
                                  onChange={(e) => setEditMaxWeekly(e.target.value)}
                                  className="w-12 border border-slate-300 rounded px-1 py-0.5"
                                />
                                <span>/</span>
                                <input
                                  type="number"
                                  min={0}
                                  placeholder="Free"
                                  value={editMinFree}
                                  onChange={(e) => setEditMinFree(e.target.value)}
                                  className="w-12 border border-slate-300 rounded px-1 py-0.5"
                                />
                              </div>
                            ) : (
                              <span>
                                {f.max_daily_periods ?? '∞'} / {f.max_weekly_periods ?? '∞'} / min {f.min_daily_free_periods ?? 1} free
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-6 text-right space-x-1 whitespace-nowrap">
                            {isEditing ? (
                              <>
                                <button
                                  type="button"
                                  onClick={() => handleSaveFacultyWorkload(f.id)}
                                  className="text-emerald-600 hover:text-emerald-800 p-1"
                                  title="Save workload"
                                >
                                  <Check className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setEditingFacId(null)}
                                  className="text-slate-400 hover:text-slate-600 p-1"
                                  title="Cancel"
                                >
                                  <X className="w-3.5 h-3.5" />
                                </button>
                              </>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  onClick={() => startEditFaculty(f)}
                                  className="text-slate-400 hover:text-indigo-600 p-1"
                                  title="Edit workload limits"
                                >
                                  <Edit3 className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleDeleteFaculty(f)}
                                  className="text-slate-400 hover:text-rose-600 p-1"
                                  title="Delete faculty"
                                >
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
              </div>
            </div>
          )}

          {activeTab === 'subjects' && (
            <div className="space-y-4">
              <form onSubmit={handleAddSubject} className="p-4 bg-slate-50 border-b border-slate-200 flex flex-wrap items-end gap-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Subject Code</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. CS304"
                    value={subCode}
                    onChange={(e) => setSubCode(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-28 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Subject Name</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Compiler Design"
                    value={subName}
                    onChange={(e) => setSubName(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-48"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Type</label>
                  <select
                    value={subType}
                    onChange={(e) => setSubType(e.target.value as 'THEORY' | 'PRACTICAL')}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5"
                  >
                    <option value="THEORY">THEORY</option>
                    <option value="PRACTICAL">PRACTICAL</option>
                  </select>
                </div>
                {subType === 'PRACTICAL' && (
                  <div>
                    <label className="block font-semibold text-slate-700 mb-1">Required Lab Type</label>
                    <input
                      type="text"
                      placeholder="e.g. SYSTEMS_LAB"
                      value={subLabType}
                      onChange={(e) => setSubLabType(e.target.value)}
                      className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 w-36 font-mono"
                    />
                  </div>
                )}
                <button
                  type="submit"
                  className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Subject</span>
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                    <tr>
                      <th className="py-3.5 px-6">Subject Code</th>
                      <th className="py-3.5 px-6">Name</th>
                      <th className="py-3.5 px-6">Type</th>
                      <th className="py-3.5 px-6">Required Lab Type</th>
                      <th className="py-3.5 px-6 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {subjects.map((sub) => (
                      <tr key={sub.id} className="hover:bg-slate-50/50">
                        <td className="py-3 px-6 font-mono font-bold text-slate-900">{sub.code}</td>
                        <td className="py-3 px-6 font-semibold text-slate-800">{sub.name}</td>
                        <td className="py-3 px-6">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                              sub.subject_type === 'PRACTICAL' ? 'bg-purple-100 text-purple-800' : 'bg-indigo-100 text-indigo-800'
                            }`}
                          >
                            {sub.subject_type}
                          </span>
                        </td>
                        <td className="py-3 px-6">
                          {sub.required_lab_type ? (
                            <span className="font-mono text-purple-700 bg-purple-50 px-2 py-0.5 rounded border border-purple-200 text-[11px]">
                              {sub.required_lab_type}
                            </span>
                          ) : (
                            <span className="text-slate-400">Fixed Section Classroom</span>
                          )}
                        </td>
                        <td className="py-3 px-6 text-right">
                          <button
                            type="button"
                            onClick={() => handleDeleteSubject(sub)}
                            className="text-slate-400 hover:text-rose-600 p-1"
                            title="Delete subject"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'curriculum' && (
            <CurriculumManagerPanel
              departments={departments}
              academicYears={academicYears}
              sections={sections}
              subjects={subjects}
              assignments={assignments}
              onRefresh={fetchAll}
              onBanner={setBanner}
            />
          )}

          {activeTab === 'assignments' && (
            <div className="space-y-4">
              <form
                onSubmit={handleAddAssignment}
                className="p-4 bg-slate-50 border-b border-slate-200 flex flex-wrap items-end gap-3 text-xs"
              >
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Section</label>
                  <select
                    value={asgSecId}
                    onChange={(e) => setAsgSecId(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                  >
                    {sections.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Subject</label>
                  <select
                    value={asgSubId}
                    onChange={(e) => setAsgSubId(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                  >
                    {subjects.map((sub) => (
                      <option key={sub.id} value={sub.id}>
                        {sub.code} - {sub.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Faculty (Optional)</label>
                  <select
                    value={asgFacId}
                    onChange={(e) => setAsgFacId(e.target.value)}
                    className="bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                  >
                    <option value="">Auto-assign by CP-SAT Optimizer</option>
                    {faculty.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name} (Pinned)
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Weekly Periods</label>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    value={asgWeekly}
                    onChange={(e) => setAsgWeekly(Number(e.target.value))}
                    className="w-20 bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Block Size</label>
                  <input
                    type="number"
                    min={1}
                    max={4}
                    value={asgBlock}
                    onChange={(e) => setAsgBlock(Number(e.target.value))}
                    className="w-16 bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 font-medium"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Requirement</span>
                </button>
              </form>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                    <tr>
                      <th className="py-3.5 px-6">Assignment ID</th>
                      <th className="py-3.5 px-6">Subject</th>
                      <th className="py-3.5 px-6">Section</th>
                      <th className="py-3.5 px-6">Faculty Mode</th>
                      <th className="py-3.5 px-6">Weekly Hours</th>
                      <th className="py-3.5 px-6">Block Duration</th>
                      <th className="py-3.5 px-6 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {assignments.map((asg) => {
                      const sub = subjects.find((s) => s.id === asg.subject_id);
                      const fac = asg.faculty_id ? faculty.find((f) => f.id === asg.faculty_id) : null;
                      const sec = sections.find((s) => s.id === asg.section_id);
                      return (
                        <tr key={asg.id} className="hover:bg-slate-50/50">
                          <td className="py-3 px-6 font-mono font-medium text-slate-900">{asg.id}</td>
                          <td className="py-3 px-6 font-semibold text-slate-800">
                            {sub ? `${sub.code} - ${sub.name}` : asg.subject_id}
                          </td>
                          <td className="py-3 px-6 font-medium text-slate-700">{sec?.name || asg.section_id}</td>
                          <td className="py-3 px-6">
                            {asg.faculty_id ? (
                              <span className="text-slate-800">{fac?.name || asg.faculty_id}</span>
                            ) : (
                              <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold text-[10px]">
                                Auto-assigned by CP-SAT
                              </span>
                            )}
                          </td>
                          <td className="py-3 px-6 font-bold text-indigo-700">{asg.weekly_periods} periods/wk</td>
                          <td className="py-3 px-6">
                            {asg.block_size > 1 ? (
                              <span className="px-2 py-0.5 rounded bg-purple-100 text-purple-800 font-semibold text-[10px]">
                                {asg.block_size} Consecutive Periods
                              </span>
                            ) : (
                              <span className="text-slate-500">1 Period</span>
                            )}
                          </td>
                          <td className="py-3 px-6 text-right">
                            <button
                              type="button"
                              onClick={() => handleDeleteAssignment(asg)}
                              className="text-slate-400 hover:text-rose-600 p-1"
                              title="Delete assignment"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </MainLayout>
  );
};
