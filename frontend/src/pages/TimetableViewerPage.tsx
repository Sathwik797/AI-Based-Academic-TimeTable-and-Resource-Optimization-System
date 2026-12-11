import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { MainLayout } from '../components/layout/MainLayout';
import { TimetableGrid } from '../components/timetable/TimetableGrid';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import {
  Department,
  Section,
  Laboratory,
  Faculty,
  TimetableViewResponse,
} from '../types';
import {
  GraduationCap,
  Users,
  FlaskConical,
  Building,
  Filter,
  Download,
  Printer,
} from 'lucide-react';

export const TimetableViewerPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialSectionParam = searchParams.get('section') || '';
  const initialTimetableIdParam = searchParams.get('timetable_id') || '';
  const [viewMode, setViewMode] = useState<'section' | 'faculty' | 'laboratory' | 'department'>('section');
  const [sections, setSections] = useState<Section[]>([]);
  const [faculty, setFaculty] = useState<Faculty[]>([]);
  const [labs, setLabs] = useState<Laboratory[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [academicTerms, setAcademicTerms] = useState<string[]>([]);
  const [selectedTerm, setSelectedTerm] = useState<string>('');

  const [selectedEntityId, setSelectedEntityId] = useState<string>('');
  const [timetableData, setTimetableData] = useState<TimetableViewResponse | null>(null);
  const [loading, setLoading] = useState(false);

  // Initial load of selector lists
  useEffect(() => {
    async function loadSelectors() {
      try {
        const [s, f, l, d, years] = await Promise.all([
          academicApi.getSections(),
          academicApi.getFaculty(),
          academicApi.getLaboratories(),
          academicApi.getDepartments(),
          academicApi.getAcademicYears(),
        ]);
        setSections(s);
        setFaculty(f);
        setLabs(l);
        setDepartments(d);
        const terms = Array.from(new Set(years.map((y) => y.academic_term)));
        setAcademicTerms(terms);
        if (terms.length > 0) {
          setSelectedTerm(terms[0]);
        }

        // Default to query section param if provided, else first section
        if (initialSectionParam && s.some((sec) => sec.id === initialSectionParam)) {
          setSelectedEntityId(initialSectionParam);
        } else if (s.length > 0) {
          setSelectedEntityId(s[0].id);
        }
      } catch (err) {
        console.error('Failed to load selectors:', err);
      }
    }
    loadSelectors();
  }, []);

  // When viewMode, selectedEntityId, or selectedTerm changes, load grid
  useEffect(() => {
    if (!selectedEntityId) return;

    async function fetchTimetable() {
      setLoading(true);
      try {
        let res: TimetableViewResponse | null = null;
        const termParam = selectedTerm || undefined;
        if (viewMode === 'section') {
          res = await timetableApi.getSectionTimetable(
            selectedEntityId,
            termParam,
            initialTimetableIdParam || undefined
          );
        } else if (viewMode === 'faculty') {
          res = await timetableApi.getFacultyTimetable(selectedEntityId, termParam);
        } else if (viewMode === 'laboratory') {
          res = await timetableApi.getLaboratoryTimetable(selectedEntityId, termParam);
        } else if (viewMode === 'department') {
          res = await timetableApi.getDepartmentTimetable(selectedEntityId, termParam);
        }
        setTimetableData(res);
      } catch (err) {
        console.error('Failed to fetch timetable:', err);
      } finally {
        setLoading(false);
      }
    }
    fetchTimetable();
  }, [viewMode, selectedEntityId, selectedTerm]);

  // Handle switching view mode
  const handleModeChange = (mode: 'section' | 'faculty' | 'laboratory' | 'department') => {
    setViewMode(mode);
    if (mode === 'section' && sections.length > 0) setSelectedEntityId(sections[0].id);
    if (mode === 'faculty' && faculty.length > 0) setSelectedEntityId(faculty[0].id);
    if (mode === 'laboratory' && labs.length > 0) setSelectedEntityId(labs[0].id);
    if (mode === 'department' && departments.length > 0) setSelectedEntityId(departments[0].id);
  };

  return (
    <MainLayout title="Multi-View Academic Timetable Grid">
      <div className="space-y-6">
        {/* View Mode Toolbar */}
        <div className="no-print bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          {/* Mode Tabs */}
          <div className="flex items-center space-x-1.5 bg-slate-100 p-1 rounded-lg text-xs font-semibold">
            <button
              onClick={() => handleModeChange('section')}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md transition-all ${
                viewMode === 'section'
                  ? 'bg-white text-indigo-600 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <GraduationCap className="w-4 h-4" />
              <span>Section View</span>
            </button>

            <button
              onClick={() => handleModeChange('faculty')}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md transition-all ${
                viewMode === 'faculty'
                  ? 'bg-white text-indigo-600 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Users className="w-4 h-4" />
              <span>Faculty View</span>
            </button>

            <button
              onClick={() => handleModeChange('laboratory')}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md transition-all ${
                viewMode === 'laboratory'
                  ? 'bg-white text-indigo-600 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <FlaskConical className="w-4 h-4" />
              <span>Lab Utilization</span>
            </button>

            <button
              onClick={() => handleModeChange('department')}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-md transition-all ${
                viewMode === 'department'
                  ? 'bg-white text-indigo-600 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Building className="w-4 h-4" />
              <span>Department View</span>
            </button>
          </div>

          {/* Term & Entity Selector Dropdowns */}
          <div className="flex items-center space-x-2 flex-wrap gap-2">
            {academicTerms.length > 0 && (
              <select
                value={selectedTerm}
                onChange={(e) => setSelectedTerm(e.target.value)}
                className="text-xs font-semibold text-slate-700 bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                {academicTerms.map((term) => (
                  <option key={term} value={term}>
                    {term}
                  </option>
                ))}
              </select>
            )}
            <Filter className="w-4 h-4 text-slate-400" />
            <select
              value={selectedEntityId}
              onChange={(e) => setSelectedEntityId(e.target.value)}
              className="text-xs font-semibold text-slate-800 bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {viewMode === 'section' &&
                sections.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} (Fixed Room: {s.fixed_classroom_id})
                  </option>
                ))}
              {viewMode === 'faculty' &&
                faculty.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} ({f.department_id})
                  </option>
                ))}
              {viewMode === 'laboratory' &&
                labs.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name} [{l.lab_type}]
                  </option>
                ))}
              {viewMode === 'department' &&
                departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.code})
                  </option>
                ))}
            </select>
          </div>
        </div>

        {/* Schedule Grid */}
        {loading ? (
          <div className="h-96 bg-white rounded-xl border border-slate-200 flex items-center justify-center">
            <div className="flex flex-col items-center space-y-3">
              <div className="w-8 h-8 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin"></div>
              <span className="text-xs font-medium text-slate-500">Loading timetable matrix...</span>
            </div>
          </div>
        ) : timetableData ? (
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs text-slate-500 px-1 flex-wrap gap-2">
              <div>
                Displaying timetable for <span className="font-bold text-slate-800">{timetableData.entity_name}</span> ({timetableData.academic_term})
              </div>
              <div className="no-print flex items-center space-x-2">
                {(['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
                  <a
                    key={fmt}
                    href={timetableApi.getExportUrl(viewMode, selectedEntityId, fmt, timetableData.academic_term)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center space-x-1 px-2.5 py-1 rounded border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 font-semibold uppercase"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>{fmt}</span>
                  </a>
                ))}
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center space-x-1 px-2.5 py-1 rounded border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 font-semibold"
                >
                  <Printer className="w-3.5 h-3.5" />
                  <span>Print</span>
                </button>
              </div>
              <div className="flex items-center space-x-4">
                <span className="flex items-center space-x-1.5">
                  <span className="w-3 h-3 rounded bg-indigo-100 border border-indigo-300 inline-block"></span>
                  <span>Theory (Fixed Room)</span>
                </span>
                <span className="flex items-center space-x-1.5">
                  <span className="w-3 h-3 rounded bg-purple-100 border border-purple-300 inline-block"></span>
                  <span>Practical Lab (2h Consecutive)</span>
                </span>
                <span className="flex items-center space-x-1.5">
                  <span className="w-3 h-3 rounded bg-amber-100 border border-amber-300 inline-block"></span>
                  <span>Lunch Break</span>
                </span>
              </div>
            </div>

            <TimetableGrid cells={timetableData.cells} showSectionBadge={viewMode !== 'section'} />
          </div>
        ) : (
          <div className="h-64 bg-white rounded-xl border border-slate-200 flex items-center justify-center text-slate-400 text-xs">
            No timetable generated yet. Please visit the CP-SAT Generator tab.
          </div>
        )}
      </div>
    </MainLayout>
  );
};

