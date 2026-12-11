import React, { useEffect, useState } from 'react';
import { MainLayout } from '../components/layout/MainLayout';
import { StatusBadge } from '../components/common/StatusBadge';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import { AcademicYear, GenerationResponse, Section, SoftWeights } from '../types';
import {
  Cpu,
  Play,
  Clock,
  ShieldCheck,
  AlertTriangle,
  Settings2,
  ArrowRight,
  Calendar,
} from 'lucide-react';
import { Link } from 'react-router-dom';

export const GeneratorPage: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<GenerationResponse | null>(null);
  const [timeLimit, setTimeLimit] = useState(15.0);
  const [allowPartial, setAllowPartial] = useState(false);
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [academicTerms, setAcademicTerms] = useState<string[]>([]);
  const [selectedTerm, setSelectedTerm] = useState<string>('');
  const [selectedYearId, setSelectedYearId] = useState<string>('');
  const [sections, setSections] = useState<Section[]>([]);
  const [selectedSectionId, setSelectedSectionId] = useState<string>('');
  const [allocateLabRooms, setAllocateLabRooms] = useState<boolean>(false);
  const [publishOnGenerate, setPublishOnGenerate] = useState<boolean>(true);
  const [confirmRegenerate, setConfirmRegenerate] = useState<boolean>(false);

  const [weights, setWeights] = useState<SoftWeights>({
    w_faculty_gaps: 8,
    w_consecutive_workload: 6,
    w_daily_workload_balance: 5,
    w_weekly_workload_balance: 3,
    w_subject_distribution: 7,
    w_undesirable_slots: 2,
    w_lab_fragmentation: 4,
    w_section_gaps: 6,
  });

  useEffect(() => {
    async function loadTerms() {
      try {
        const [years, secs]: [AcademicYear[], Section[]] = await Promise.all([
          academicApi.getAcademicYears(),
          academicApi.getSections(),
        ]);
        setAcademicYears(years);
        setSections(secs);
        const terms = Array.from(new Set(years.map((y) => y.academic_term)));
        setAcademicTerms(terms);
        if (terms.length > 0) {
          setSelectedTerm(terms[0]);
        }
      } catch (err) {
        console.error('Failed to load academic years:', err);
      }
    }
    loadTerms();
  }, []);

  const handleWeightChange = (key: keyof SoftWeights, val: number) => {
    setWeights((prev) => ({ ...prev, [key]: val }));
  };

  const handleGenerate = async () => {
    setLoading(true);
    setResult(null);
    try {
      const response = await timetableApi.generateTimetable({
        config_name: `Interactive Run (${selectedTerm || 'All Terms'}${selectedYearId ? ` - ${selectedYearId}` : ''})`,
        academic_term: selectedTerm || undefined,
        academic_year_id: selectedYearId || undefined,
        section_id: selectedSectionId || undefined,
        allocate_lab_rooms: allocateLabRooms,
        publish: publishOnGenerate,
        confirm_regenerate: confirmRegenerate,
        time_limit_seconds: timeLimit,
        random_seed: 42,
        allow_partial: allowPartial,
        weights: weights,
        time_grid: {
          days: [0, 1, 2, 3, 4],
          periods_per_day: 7,
          break_periods: [3],
        },
      });
      setResult(response);
    } catch (err: any) {
      console.error('Optimization error:', err);
      const detail = err.response?.data?.detail;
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
        error_message: typeof detail === 'string' ? detail : err.message || 'Unknown server error',
      });
    } finally {
      setLoading(false);
    }
  };

  const isSuccess =
    result !== null &&
    (result.status === 'OPTIMAL' || result.status === 'FEASIBLE') &&
    result.validation_report?.is_valid === true;

  return (
    <MainLayout title="CP-SAT Timetable Optimizer">
      <div className="space-y-8 max-w-5xl mx-auto">
        {/* Header Info */}
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center space-x-2 text-indigo-600 font-semibold text-xs uppercase tracking-wider">
              <Cpu className="w-4 h-4" />
              <span>Google OR-Tools Constraint Programming Engine</span>
            </div>
            <h2 className="text-xl font-bold text-slate-800">Generate Conflict-Free Academic Timetable</h2>
            <p className="text-xs text-slate-500 max-w-2xl">
              Formulates an exact Boolean decision variable MIP model. Enforces all 13 hard constraints (H1-H13) unconditionally while minimizing the weighted soft penalty objective function Z = sum(w_i * p_i).
            </p>
          </div>

          <button
            onClick={handleGenerate}
            disabled={loading}
            className="flex items-center justify-center space-x-2 px-6 py-3 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm shadow-md shadow-indigo-600/30 disabled:opacity-60 transition-all shrink-0 cursor-pointer"
          >
            {loading ? (
              <>
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                <span>Solving CP-SAT...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4 fill-white" />
                <span>Run CP-SAT Optimizer</span>
              </>
            )}
          </button>
        </div>

        {/* Scope & Solver Settings */}
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm grid grid-cols-1 md:grid-cols-3 gap-6 text-xs">
          <div className="space-y-1.5">
            <label className="flex items-center space-x-1.5 font-semibold text-slate-700">
              <Calendar className="w-4 h-4 text-indigo-500" />
              <span>Target Academic Term</span>
            </label>
            <select
              value={selectedTerm}
              onChange={(e) => {
                setSelectedTerm(e.target.value);
                setSelectedYearId('');
              }}
              className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {academicTerms.length === 0 && <option value="">Default (All Terms)</option>}
              {academicTerms.map((term) => (
                <option key={term} value={term}>
                  {term}
                </option>
              ))}
            </select>
            <p className="text-[11px] text-slate-400">Schedules only sections and course assignments belonging to this term.</p>
          </div>

          <div className="space-y-1.5">
            <label className="flex items-center space-x-1.5 font-semibold text-slate-700">
              <Calendar className="w-4 h-4 text-indigo-500" />
              <span>Branch / Year Scope</span>
            </label>
            <select
              value={selectedYearId}
              onChange={(e) => setSelectedYearId(e.target.value)}
              className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="">All Branches in Term</option>
              {academicYears
                .filter((y) => !selectedTerm || y.academic_term === selectedTerm)
                .map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.department_id} — Year {y.year_number} Sem {y.semester}
                  </option>
                ))}
            </select>
            <p className="text-[11px] text-slate-400">Single-branch runs automatically respect other branches&apos; published commitments.</p>
          </div>

          <div className="space-y-1.5">
            <label className="flex items-center space-x-1.5 font-semibold text-slate-700">
              <Clock className="w-4 h-4 text-indigo-500" />
              <span>Solver Time Limit (seconds)</span>
            </label>
            <input
              type="number"
              min={1}
              max={120}
              value={timeLimit}
              onChange={(e) => setTimeLimit(Number(e.target.value))}
              className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <p className="text-[11px] text-slate-400">Maximum wall-clock search budget for CP-SAT.</p>
          </div>

          <div className="md:col-span-3 pt-2 border-t border-slate-100 grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 block">
                Generation Scope (Joint vs. Sequential Section)
              </label>
              <select
                value={selectedSectionId}
                onChange={(e) => setSelectedSectionId(e.target.value)}
                className="w-full bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="">All Sections in Scope (Joint Run)</option>
                {sections
                  .filter((s) => !selectedYearId || s.academic_year_id === selectedYearId)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      Section {s.name} (Sequential Mode)
                    </option>
                  ))}
              </select>
            </div>
            <label className="flex items-center space-x-2 cursor-pointer text-xs">
              <input
                type="checkbox"
                checked={allocateLabRooms}
                onChange={(e) => setAllocateLabRooms(e.target.checked)}
                className="w-4 h-4 accent-indigo-600 rounded"
              />
              <span className="font-semibold text-slate-700">
                Allocate Physical Lab Rooms
              </span>
            </label>
            <div className="flex items-center space-x-4 text-xs">
              <label className="flex items-center space-x-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={publishOnGenerate}
                  onChange={(e) => setPublishOnGenerate(e.target.checked)}
                  className="w-4 h-4 accent-indigo-600 rounded"
                />
                <span className="font-semibold text-slate-700">Publish Immediately</span>
              </label>
              <label className="flex items-center space-x-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmRegenerate}
                  onChange={(e) => setConfirmRegenerate(e.target.checked)}
                  className="w-4 h-4 accent-amber-600 rounded"
                />
                <span className="font-semibold text-slate-700">Confirm Replace Published</span>
              </label>
            </div>
          </div>

          <div className="md:col-span-3 pt-2 border-t border-slate-100 flex items-center justify-between">
            <label className="flex items-center space-x-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={allowPartial}
                onChange={(e) => setAllowPartial(e.target.checked)}
                className="w-4 h-4 accent-indigo-600 rounded"
              />
              <span className="font-semibold text-slate-700">
                Allow Partial Valid Timetable (Best-Effort Mode)
              </span>
            </label>
            <span className="text-[11px] text-slate-400">
              If complete scheduling is impossible, schedules maximum sessions without violating any hard constraint and explains unscheduled sessions.
            </span>
          </div>
        </div>

        {/* Configuration Sliders */}
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm space-y-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center space-x-2 text-slate-800 font-semibold text-sm">
              <Settings2 className="w-4 h-4 text-slate-500" />
              <span>Configurable Soft Constraint Weights (w1 to w8)</span>
            </div>
            <span className="text-xs text-slate-400">Scale: 0 (Ignored) to 10 (Strict Preference)</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
            {/* S1 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S1: Faculty Idle Gaps Penalty</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_faculty_gaps}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_faculty_gaps}
                onChange={(e) => handleWeightChange('w_faculty_gaps', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Avoids windows between faculty lectures</p>
            </div>

            {/* S2 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S2: Consecutive Teaching Load (&gt; 3h)</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_consecutive_workload}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_consecutive_workload}
                onChange={(e) => handleWeightChange('w_consecutive_workload', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Prevents teacher fatigue from 4+ continuous hours</p>
            </div>

            {/* S3 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S3: Faculty Daily Overload (&gt; 4h)</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_daily_workload_balance}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_daily_workload_balance}
                onChange={(e) => handleWeightChange('w_daily_workload_balance', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Avoids cramming 5+ classes into a single day</p>
            </div>

            {/* S4 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S4: Weekly Workload Balance</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_weekly_workload_balance}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_weekly_workload_balance}
                onChange={(e) => handleWeightChange('w_weekly_workload_balance', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Balances faculty load evenly across working days</p>
            </div>

            {/* S5 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S5: Subject Daily Clustering Penalty</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_subject_distribution}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_subject_distribution}
                onChange={(e) => handleWeightChange('w_subject_distribution', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Spreads subject lectures evenly across Mon-Fri</p>
            </div>

            {/* S7 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S7: Laboratory Fragmentation Penalty</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_lab_fragmentation}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_lab_fragmentation}
                onChange={(e) => handleWeightChange('w_lab_fragmentation', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Clusters lab bookings into cohesive blocks</p>
            </div>

            {/* S8 */}
            <div className="space-y-1.5">
              <div className="flex justify-between font-medium text-slate-700">
                <span>S8: Student Section Gaps Penalty</span>
                <span className="font-bold text-indigo-600 font-mono">{weights.w_section_gaps}</span>
              </div>
              <input
                type="range"
                min="0"
                max="10"
                value={weights.w_section_gaps}
                onChange={(e) => handleWeightChange('w_section_gaps', Number(e.target.value))}
                className="w-full accent-indigo-600 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400">Prevents empty idle periods in student timetables</p>
            </div>
          </div>
        </div>

        {/* Generation Result Banner & Independent Validation Card */}
        {result && (
          <div
            className={`p-6 rounded-xl border shadow-sm space-y-4 transition-all ${
              isSuccess && !result.is_partial
                ? 'bg-emerald-50/70 border-emerald-200 text-emerald-950'
                : result.is_partial
                ? 'bg-amber-50/80 border-amber-200 text-amber-950'
                : 'bg-rose-50 border-rose-200 text-rose-950'
            }`}
          >
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center space-x-3">
                <StatusBadge status={result.status} />
                {result.is_partial && (
                  <span className="text-xs px-2.5 py-0.5 rounded-full bg-amber-200 text-amber-900 font-bold">
                    PARTIAL TIMETABLE
                  </span>
                )}
                <span className="font-bold text-sm tracking-tight">Run ID: {result.run_id}</span>
                {result.academic_term && (
                  <span className="text-xs px-2 py-0.5 rounded bg-white/80 border border-slate-200 font-medium text-slate-700">
                    {result.academic_term}
                  </span>
                )}
              </div>
              <div className="flex items-center space-x-2 text-xs font-semibold">
                <Clock className="w-4 h-4" />
                <span>Solver Runtime: {(result.solve_time_seconds * 1000).toFixed(1)} ms</span>
              </div>
            </div>

            {result.validation_report && (
              <div className="space-y-3 pt-2 border-t border-slate-200/80 text-xs">
                <div className={`flex items-center space-x-2 font-semibold ${result.validation_report.is_valid ? 'text-emerald-800' : 'text-rose-800'}`}>
                  {result.validation_report.is_valid ? (
                    <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-rose-600" />
                  )}
                  <span>
                    Independent Timetable Verification:{' '}
                    {result.validation_report.hard_violations_count} Hard Violations (
                    {result.validation_report.is_valid
                      ? result.is_partial
                        ? 'H1-H12 Passed on Scheduled Sessions'
                        : 'H1-H13 Passed'
                      : 'Validation Failed'}
                    )
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 bg-white/80 p-3 rounded-lg border border-slate-200 text-slate-700">
                  <div>
                    <div className="text-[11px] text-slate-400">Scheduled Sessions</div>
                    <div className="font-bold text-slate-900">
                      {result.scheduled_sessions_count ?? result.validation_report.total_slots_scheduled}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-slate-400">Unscheduled Sessions</div>
                    <div className={`font-bold ${(result.unscheduled_sessions_count ?? 0) > 0 ? 'text-amber-700' : 'text-emerald-600'}`}>
                      {result.unscheduled_sessions_count ?? 0}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-slate-400">Objective Score</div>
                    <div className="font-bold text-indigo-700">
                      {result.objective_value !== null ? `${result.objective_value} pts` : '—'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-slate-400">Hard Violations</div>
                    <div className={`font-bold ${result.validation_report.hard_violations_count === 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                      {result.validation_report.hard_violations_count}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-slate-400">Published Timetable</div>
                    <div className="font-bold text-slate-800">{result.timetable_id || 'Not published'}</div>
                  </div>
                </div>

                {isSuccess && result.timetable_id && (
                  <div className="flex justify-end pt-2">
                    <Link
                      to="/timetable"
                      className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-medium text-xs transition-all shadow-sm"
                    >
                      <span>View Section & Faculty Timetables</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                )}
              </div>
            )}

            {/* Explainable Infeasibility & Unscheduled Sessions Diagnostics */}
            {result.diagnosis_report && (
              <div className="space-y-3 pt-3 border-t border-slate-200/80 text-xs">
                <div className="font-bold text-slate-900 flex items-center justify-between">
                  <span>Diagnosis Summary: {result.diagnosis_report.summary}</span>
                  {result.diagnosis_report.is_proven_infeasible && (
                    <span className="px-2 py-0.5 rounded bg-rose-200 text-rose-900 text-[10px] font-bold">
                      PROVEN INFEASIBLE
                    </span>
                  )}
                </div>

                {result.diagnosis_report.items.length > 0 && (
                  <div className="space-y-2">
                    {result.diagnosis_report.items.map((item, idx) => (
                      <div key={idx} className="bg-white/90 p-3.5 rounded-lg border border-slate-200 space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-slate-800">{item.title}</span>
                          <div className="flex items-center gap-1.5">
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]">
                              {item.category}
                            </span>
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                item.severity === 'PROVEN'
                                  ? 'bg-rose-100 text-rose-800'
                                  : 'bg-amber-100 text-amber-800'
                              }`}
                            >
                              {item.severity}
                            </span>
                          </div>
                        </div>
                        <p className="text-slate-700 leading-relaxed">{item.explanation}</p>
                        {Object.keys(item.affected_entities || {}).length > 0 && (
                          <div className="text-[11px] text-slate-500 font-mono">
                            Affected: {JSON.stringify(item.affected_entities)}
                          </div>
                        )}
                        {item.suggested_actions.length > 0 && (
                          <div className="text-[11px] text-indigo-700 pt-1">
                            <strong>Suggested Action:</strong> {item.suggested_actions.join(' ')}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {result.diagnosis_report.unscheduled_sessions.length > 0 && (
                  <div className="bg-white/90 p-3.5 rounded-lg border border-amber-200 space-y-2">
                    <div className="font-bold text-amber-900">
                      Unscheduled Sessions ({result.diagnosis_report.unscheduled_sessions.length})
                    </div>
                    <div className="space-y-1.5 max-h-60 overflow-y-auto">
                      {result.diagnosis_report.unscheduled_sessions.map((u) => (
                        <div key={u.session_id} className="p-2 rounded bg-amber-50/70 border border-amber-100 text-[11px]">
                          <span className="font-mono font-bold text-slate-800">{u.session_id}</span>{' '}
                          <span className="text-slate-600">({u.duration}h)</span> — {u.reason}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {result.error_message && !result.diagnosis_report && (
              <div className="text-xs text-rose-700 bg-white/80 p-3 rounded border border-rose-200">
                <span className="font-bold">Solver Diagnostics:</span> {result.error_message}
              </div>
            )}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
