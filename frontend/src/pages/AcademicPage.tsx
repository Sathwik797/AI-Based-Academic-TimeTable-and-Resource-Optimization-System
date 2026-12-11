import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  Calendar,
  CheckCircle2,
  Landmark,
  Layers,
  LayoutGrid,
  Settings,
  Users,
  X,
  AlertTriangle,
} from 'lucide-react';
import { MainLayout } from '../components/layout/MainLayout';
import { academicApi } from '../api/academicApi';
import {
  AcademicYear,
  Classroom,
  CourseAssignment,
  Department,
  Faculty,
  FacultyEligibility,
  Section,
  Subject,
} from '../types';
import { DepartmentsPanel } from '../components/academic/DepartmentsPanel';
import { SectionsPanel } from '../components/academic/SectionsPanel';
import { CurriculumPanel } from '../components/academic/CurriculumPanel';
import { FacultyPanel } from '../components/academic/FacultyPanel';
import { WeeklyPeriodsPanel } from '../components/academic/WeeklyPeriodsPanel';
import { ActivitiesPanel } from '../components/academic/ActivitiesPanel';
import { AcademicSettingsPanel } from '../components/academic/AcademicSettingsPanel';

type AcademicSectionKey =
  | 'departments'
  | 'sections'
  | 'curriculum'
  | 'faculty'
  | 'weekly-periods'
  | 'activities'
  | 'settings';

const STORAGE_KEY = 'tt_academic_active_section';

const SIDEBAR_ITEMS: {
  key: AcademicSectionKey;
  label: string;
  icon: React.FC<{ className?: string }>;
}[] = [
  { key: 'departments', label: 'Departments', icon: Landmark },
  { key: 'sections', label: 'Sections', icon: Layers },
  { key: 'curriculum', label: 'Curriculum', icon: BookOpen },
  { key: 'faculty', label: 'Faculty', icon: Users },
  { key: 'weekly-periods', label: 'Weekly Periods', icon: Calendar },
  { key: 'activities', label: 'Activities', icon: LayoutGrid },
  { key: 'settings', label: 'Academic Settings', icon: Settings },
];

export const AcademicPage: React.FC = () => {
  const [activeSection, setActiveSection] = useState<AcademicSectionKey>(() => {
    try {
      const saved = sessionStorage.getItem(STORAGE_KEY) as AcademicSectionKey | null;
      if (saved && SIDEBAR_ITEMS.some((i) => i.key === saved)) return saved;
    } catch {
      // Ignore storage errors
    }
    return 'departments';
  });

  const [departments, setDepartments] = useState<Department[]>([]);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [sections, setSections] = useState<Section[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [eligibilities, setEligibilities] = useState<FacultyEligibility[]>([]);
  const [assignments, setAssignments] = useState<CourseAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const handleSelectSection = (key: AcademicSectionKey) => {
    setActiveSection(key);
    setBanner(null);
    try {
      sessionStorage.setItem(STORAGE_KEY, key);
    } catch {
      // Ignore storage errors
    }
  };

  const fetchAll = async () => {
    try {
      const [d, ay, cr, s, sub, f, elig, asg] = await Promise.all([
        academicApi.getDepartments(),
        academicApi.getAcademicYears(),
        academicApi.getClassrooms(),
        academicApi.getSections(),
        academicApi.getSubjects(),
        academicApi.getFaculty(),
        academicApi.getFacultyEligibility(),
        academicApi.getCourseAssignments(),
      ]);
      setDepartments(d);
      setAcademicYears(ay);
      setClassrooms(cr);
      setSections(s);
      setSubjects(sub);
      setFaculty(f);
      setEligibilities(elig);
      setAssignments(asg);
    } catch (err: any) {
      setBanner({
        type: 'error',
        msg: err?.response?.data?.detail || 'Failed to load academic data from backend.',
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  return (
    <MainLayout title="Academic Management">
      <div className="space-y-4">
        {/* Compact Page Header */}
        <section className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div>
            <h1 className="text-[22px] font-bold text-[#18181B] tracking-tight leading-tight">
              Academic Management
            </h1>
            <p className="text-[13px] text-[#52525B] mt-0.5">
              Configure your academic structure, curriculum and faculty resources.
            </p>
          </div>

          <div className="hidden lg:block shrink-0" aria-hidden="true">
            <svg
              width="156"
              height="66"
              viewBox="0 0 250 108"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className="select-none"
            >
              <ellipse cx="125" cy="98" rx="110" ry="6" fill="#EEF2FF" />
              <circle cx="38" cy="76" r="14" fill="#DCFCE7" />
              <circle cx="54" cy="82" r="10" fill="#BBF7D0" />
              <circle cx="208" cy="78" r="13" fill="#DCFCE7" />
              <circle cx="192" cy="83" r="9" fill="#BBF7D0" />
              <rect x="64" y="48" width="122" height="48" rx="3" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.2" />
              <rect x="94" y="34" width="62" height="62" rx="3" fill="#EEF2FF" stroke="#A5B4FC" strokeWidth="1.2" />
              <polygon points="88,34 125,14 162,34" fill="#C7D2FE" stroke="#818CF8" strokeWidth="1.2" />
              <line x1="125" y1="6" x2="125" y2="14" stroke="#6366F1" strokeWidth="1.5" />
              <polygon points="125,6 137,9.5 125,13" fill="#6366F1" />
              <rect x="116" y="72" width="18" height="24" rx="2" fill="#818CF8" />
              <rect x="103" y="44" width="10" height="12" rx="1.5" fill="#FFFFFF" stroke="#A5B4FC" />
              <rect x="120" y="44" width="10" height="12" rx="1.5" fill="#FFFFFF" stroke="#A5B4FC" />
              <rect x="137" y="44" width="10" height="12" rx="1.5" fill="#FFFFFF" stroke="#A5B4FC" />
              <rect x="73" y="58" width="10" height="12" rx="1.5" fill="#F1F5F9" stroke="#CBD5E1" />
              <rect x="73" y="75" width="10" height="12" rx="1.5" fill="#F1F5F9" stroke="#CBD5E1" />
              <rect x="167" y="58" width="10" height="12" rx="1.5" fill="#F1F5F9" stroke="#CBD5E1" />
              <rect x="167" y="75" width="10" height="12" rx="1.5" fill="#F1F5F9" stroke="#CBD5E1" />
            </svg>
          </div>
        </section>

        {/* Feedback Banner */}
        {banner && (
          <div
            className={`px-3.5 py-2.5 rounded-xl border text-[12.5px] font-medium flex items-center justify-between gap-3 ${
              banner.type === 'success'
                ? 'bg-[#ECFDF5] border-emerald-200 text-emerald-800'
                : 'bg-[#FEF2F2] border-red-200 text-red-700'
            }`}
          >
            <div className="flex items-center gap-2 min-w-0">
              {banner.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
              ) : (
                <AlertTriangle className="w-4 h-4 shrink-0 text-red-600" />
              )}
              <span className="truncate">{banner.msg}</span>
            </div>
            <button
              type="button"
              onClick={() => setBanner(null)}
              aria-label="Dismiss message"
              className="p-0.5 rounded hover:bg-black/5 shrink-0"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Contextual Sidebar + Active Management Panel */}
        <div className="flex flex-col lg:flex-row gap-4 items-stretch">
          {/* Lightweight Contextual Sidebar */}
          <aside className="w-full lg:w-52 shrink-0 bg-white border border-[#E2E8F0] rounded-xl p-2.5">
            <div className="hidden lg:block px-2.5 pb-2 mb-1.5 border-b border-[#E2E8F0] text-[11px] font-bold uppercase tracking-wider text-[#52525B]">
              Academic Setup
            </div>
            <nav
              aria-label="Academic management sections"
              className="flex lg:flex-col gap-1 overflow-x-auto lg:overflow-visible"
            >
              {SIDEBAR_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = activeSection === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => handleSelectSection(item.key)}
                    className={`flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-[13px] whitespace-nowrap transition-colors text-left ${
                      active
                        ? 'bg-[#EEF2FF] text-[#4F46E5] font-semibold'
                        : 'text-[#3F3F46] hover:text-[#18181B] hover:bg-slate-50 font-medium'
                    }`}
                  >
                    <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-[#4F46E5]' : 'text-[#52525B]'}`} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </aside>

          {/* Main Workspace Area */}
          <div className="flex-1 min-w-0 w-full">
            {activeSection === 'departments' && (
              <DepartmentsPanel
                departments={departments}
                sections={sections}
                academicYears={academicYears}
                faculty={faculty}
                loading={loading}
                onRefresh={fetchAll}
                onBanner={setBanner}
              />
            )}

            {activeSection === 'sections' && (
              <SectionsPanel
                departments={departments}
                academicYears={academicYears}
                classrooms={classrooms}
                sections={sections}
                loading={loading}
                onRefresh={fetchAll}
                onBanner={setBanner}
              />
            )}

            {activeSection === 'curriculum' && (
              <CurriculumPanel
                departments={departments}
                academicYears={academicYears}
                sections={sections}
                subjects={subjects}
                onRefresh={fetchAll}
                onBanner={setBanner}
              />
            )}

            {activeSection === 'faculty' && (
              <FacultyPanel
                departments={departments}
                faculty={faculty}
                subjects={subjects}
                eligibilities={eligibilities}
                loading={loading}
                onRefresh={fetchAll}
                onBanner={setBanner}
              />
            )}

            {activeSection === 'weekly-periods' && (
              <WeeklyPeriodsPanel
                departments={departments}
                academicYears={academicYears}
                sections={sections}
                subjects={subjects}
                onRefresh={fetchAll}
                onBanner={setBanner}
              />
            )}

            {activeSection === 'activities' && (
              <ActivitiesPanel
                assignments={assignments}
                sections={sections}
                subjects={subjects}
              />
            )}

            {activeSection === 'settings' && (
              <AcademicSettingsPanel
                academicYears={academicYears}
                departments={departments}
                onBanner={setBanner}
              />
            )}
          </div>
        </div>
      </div>
    </MainLayout>
  );
};
