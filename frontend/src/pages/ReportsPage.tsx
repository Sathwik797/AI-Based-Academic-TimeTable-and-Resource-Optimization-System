import React, { useEffect, useState } from 'react';
import { MainLayout } from '../components/layout/MainLayout';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import { AcademicYear, BenchmarkComparisonResponse, OptimizationRun } from '../types';
import { BarChart2, RefreshCw } from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';

export const ReportsPage: React.FC = () => {
  const [academicTerms, setAcademicTerms] = useState<string[]>([]);
  const [selectedTerm, setSelectedTerm] = useState<string>('');
  const [benchmark, setBenchmark] = useState<BenchmarkComparisonResponse | null>(null);
  const [runs, setRuns] = useState<OptimizationRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBenchmark = async (term?: string) => {
    setLoading(true);
    setError(null);
    try {
      const [data, optRuns] = await Promise.all([
        timetableApi.getBenchmark(term || undefined, 42),
        timetableApi.getOptimizationRuns(term || undefined),
      ]);
      setBenchmark(data);
      setRuns(optRuns);
    } catch (err: any) {
      console.error('Failed to run live benchmark:', err);
      setError('Failed to execute live benchmark against backend API.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    async function init() {
      try {
        const years: AcademicYear[] = await academicApi.getAcademicYears();
        const terms = Array.from(new Set(years.map((y) => y.academic_term)));
        setAcademicTerms(terms);
        const initialTerm = terms.length > 0 ? terms[0] : '';
        setSelectedTerm(initialTerm);
        await loadBenchmark(initialTerm);
      } catch (err) {
        await loadBenchmark();
      }
    }
    init();
  }, []);

  const chartData =
    benchmark?.components.map((c) => ({
      name: `${c.constraint_id} ${c.name} (w=${c.weight})`,
      cpsat: c.cpsat_weighted,
      greedy: c.greedy_weighted,
    })) || [];

  return (
    <MainLayout title="Optimization Reports & Comparative Evaluation">
      <div className="space-y-8 max-w-5xl mx-auto">
        {error && (
          <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
            {error}
          </div>
        )}

        {/* Executive Summary Card */}
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
            <div className="flex items-center space-x-2">
              <BarChart2 className="w-5 h-5 text-indigo-600" />
              <h3 className="font-bold text-slate-800 text-sm">
                Live Evaluation: Google OR-Tools CP-SAT vs. Greedy Baseline
              </h3>
            </div>

            <div className="flex items-center space-x-2">
              {academicTerms.length > 0 && (
                <select
                  value={selectedTerm}
                  onChange={(e) => {
                    setSelectedTerm(e.target.value);
                    loadBenchmark(e.target.value);
                  }}
                  className="text-xs font-semibold text-slate-700 bg-slate-50 border border-slate-300 rounded-lg px-2.5 py-1.5"
                >
                  {academicTerms.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              )}
              <button
                onClick={() => loadBenchmark(selectedTerm)}
                disabled={loading}
                className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                <span>{loading ? 'Running...' : 'Re-run Benchmark'}</span>
              </button>
            </div>
          </div>

          {loading && !benchmark ? (
            <div className="py-12 text-center text-xs text-slate-400">
              Executing CP-SAT and Greedy Baseline on live database inputs...
            </div>
          ) : benchmark ? (
            <>
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span>
                  Evaluated on term <strong>{benchmark.academic_term}</strong> ({benchmark.cpsat.total_sessions} sessions, seed={benchmark.random_seed}).
                </span>
                {benchmark.penalty_reduction_percent !== null && benchmark.penalty_reduction_percent !== undefined ? (
                  <span className="font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                    {benchmark.penalty_reduction_percent}% Penalty Reduction
                  </span>
                ) : (
                  <span className="font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                    No reduction metric (0 baseline or infeasible)
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 text-xs">
                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200/60">
                  <div className="text-slate-400 font-medium">Algorithm Status</div>
                  <div className="text-base font-bold text-slate-800 mt-1">
                    {benchmark.cpsat.status} vs {benchmark.greedy.status}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    {benchmark.cpsat.scheduled_sessions}/{benchmark.cpsat.total_sessions} vs {benchmark.greedy.scheduled_sessions}/{benchmark.greedy.total_sessions} scheduled
                  </div>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200/60">
                  <div className="text-slate-400 font-medium">Hard Constraint Violations</div>
                  <div className="text-base font-bold text-emerald-600 mt-1">
                    {benchmark.cpsat.hard_violations} vs {benchmark.greedy.hard_violations}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">Verified by independent validator</div>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200/60">
                  <div className="text-slate-400 font-medium">Total Weighted Penalty</div>
                  <div className="text-base font-bold text-indigo-600 mt-1">
                    {benchmark.cpsat.total_weighted_penalty} pts vs {benchmark.greedy.total_weighted_penalty} pts
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">Lower is better</div>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200/60">
                  <div className="text-slate-400 font-medium">Execution Time</div>
                  <div className="text-base font-bold text-slate-800 mt-1">
                    {benchmark.cpsat.execution_time_ms.toFixed(1)} ms vs {benchmark.greedy.execution_time_ms.toFixed(2)} ms
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">Measured wall-clock runtime</div>
                </div>
              </div>
            </>
          ) : null}
        </div>

        {/* Penalty Component Comparison Chart */}
        {benchmark && (
          <>
            <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm space-y-4">
              <div>
                <h4 className="font-bold text-slate-800 text-sm">Soft Constraint Penalty Points by Category (Weighted)</h4>
                <p className="text-xs text-slate-500">Lower penalty indicates a better balanced timetable</p>
              </div>

              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#64748b' }} interval={0} angle={-15} textAnchor="end" height={70} />
                    <YAxis tick={{ fontSize: 12, fill: '#64748b' }} unit=" pts" />
                    <Tooltip cursor={{ fill: '#f8fafc' }} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="cpsat" name="Google OR-Tools CP-SAT" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="greedy" name="Greedy Baseline Heuristic" fill="#f87171" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Detailed Comparison Table (Raw vs Weighted) */}
            <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden text-xs">
              <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
                <h4 className="font-bold text-slate-800 text-sm">Component Breakdown: Raw Violations vs Weighted Penalty</h4>
                <span className="text-slate-400 font-mono text-[11px]">GET /api/v1/timetable/benchmark</span>
              </div>
              <table className="w-full text-left">
                <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                  <tr>
                    <th className="py-3 px-6">Constraint</th>
                    <th className="py-3 px-4">Weight</th>
                    <th className="py-3 px-6 text-indigo-700">CP-SAT (Raw → Weighted)</th>
                    <th className="py-3 px-6 text-slate-700">Greedy (Raw → Weighted)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {benchmark.components.map((c) => (
                    <tr key={c.constraint_id}>
                      <td className="py-3 px-6 font-medium">
                        {c.constraint_id}: {c.name}
                      </td>
                      <td className="py-3 px-4 font-mono">w={c.weight}</td>
                      <td className="py-3 px-6 font-semibold text-indigo-700">
                        {c.cpsat_raw} raw → {c.cpsat_weighted} pts
                      </td>
                      <td className="py-3 px-6 text-slate-700">
                        {c.greedy_raw} raw → {c.greedy_weighted} pts
                      </td>
                    </tr>
                  ))}
                  <tr className="bg-slate-50 font-bold">
                    <td className="py-3 px-6">TOTAL WEIGHTED PENALTY</td>
                    <td className="py-3 px-4">—</td>
                    <td className="py-3 px-6 text-indigo-700 text-sm">{benchmark.cpsat.total_weighted_penalty} pts</td>
                    <td className="py-3 px-6 text-slate-800 text-sm">{benchmark.greedy.total_weighted_penalty} pts</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Optimization & Infeasibility Diagnostic History */}
            <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden text-xs">
              <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
                <h4 className="font-bold text-slate-800 text-sm">Optimization Run Diagnostics & Partial Schedule Audit</h4>
                <span className="text-slate-400 font-mono text-[11px]">GET /api/v1/timetable/runs</span>
              </div>
              <div className="divide-y divide-slate-100">
                {runs.slice(0, 6).map((r) => {
                  let parsed: any = null;
                  if (r.validation_report_json) {
                    try {
                      parsed = JSON.parse(r.validation_report_json);
                    } catch {
                      parsed = null;
                    }
                  }
                  const diag = parsed?.diagnosis_report;
                  return (
                    <div key={r.id} className="p-4 space-y-1">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <span className="font-mono font-bold text-slate-900">{r.id}</span>
                          <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold text-[10px]">
                            {r.status}
                          </span>
                          {parsed?.is_partial && (
                            <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold text-[10px]">
                              PARTIAL ({parsed.scheduled_sessions_count}/{parsed.scheduled_sessions_count + parsed.unscheduled_sessions_count})
                            </span>
                          )}
                        </div>
                        <span className="text-slate-400">{(r.solve_time_seconds * 1000).toFixed(1)} ms</span>
                      </div>
                      {diag?.summary && <p className="text-slate-600">{diag.summary}</p>}
                    </div>
                  );
                })}
                {runs.length === 0 && (
                  <div className="p-6 text-center text-slate-400">No optimization runs recorded for this term.</div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </MainLayout>
  );
};
