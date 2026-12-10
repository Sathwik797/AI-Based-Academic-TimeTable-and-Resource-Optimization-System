import React, { useEffect, useState } from 'react';
import { MainLayout } from '../components/layout/MainLayout';
import { StatusBadge } from '../components/common/StatusBadge';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import { DashboardAnalyticsResponse, OptimizationRun } from '../types';
import {
  Users,
  Building,
  GraduationCap,
  FlaskConical,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';

export const DashboardPage: React.FC = () => {
  const [counts, setCounts] = useState({
    depts: 0,
    sections: 0,
    faculty: 0,
    labs: 0,
  });
  const [runs, setRuns] = useState<OptimizationRun[]>([]);
  const [analytics, setAnalytics] = useState<DashboardAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [depts, secs, facs, labs, optRuns, latestAnalytics] = await Promise.all([
          academicApi.getDepartments(),
          academicApi.getSections(),
          academicApi.getFaculty(),
          academicApi.getLaboratories(),
          timetableApi.getOptimizationRuns(),
          timetableApi.getLatestAnalytics(),
        ]);
        setCounts({
          depts: depts.length,
          sections: secs.length,
          faculty: facs.length,
          labs: labs.length,
        });
        setRuns(optRuns);
        setAnalytics(latestAnalytics);
      } catch (err: any) {
        console.error('Failed to load dashboard data:', err);
        setError('Unable to reach backend API to load live dashboard metrics.');
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const totalLabPeriods = analytics?.lab_utilization.reduce((acc, item) => acc + item.periods, 0) ?? 0;

  return (
    <MainLayout title="Academic Scheduling Dashboard">
      <div className="space-y-8">
        {error && (
          <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
            {error}
          </div>
        )}

        {/* KPI Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
            <div className="p-3 bg-indigo-50 text-indigo-600 rounded-lg">
              <Building className="w-6 h-6" />
            </div>
            <div>
              <div className="text-2xl font-bold text-slate-800">{counts.depts}</div>
              <div className="text-xs text-slate-500 font-medium">Academic Departments</div>
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
            <div className="p-3 bg-blue-50 text-blue-600 rounded-lg">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <div className="text-2xl font-bold text-slate-800">{counts.sections}</div>
              <div className="text-xs text-slate-500 font-medium">Sections (Fixed Classrooms)</div>
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
            <div className="p-3 bg-emerald-50 text-emerald-600 rounded-lg">
              <Users className="w-6 h-6" />
            </div>
            <div>
              <div className="text-2xl font-bold text-slate-800">{counts.faculty}</div>
              <div className="text-xs text-slate-500 font-medium">Global Faculty Members</div>
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center space-x-4">
            <div className="p-3 bg-purple-50 text-purple-600 rounded-lg">
              <FlaskConical className="w-6 h-6" />
            </div>
            <div>
              <div className="text-2xl font-bold text-slate-800">{counts.labs}</div>
              <div className="text-xs text-slate-500 font-medium">Shared Laboratories</div>
            </div>
          </div>
        </div>

        {/* Latest Solver Run Status Banner */}
        <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-xl p-6 text-white shadow-lg border border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center space-x-3">
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                LATEST OPTIMIZATION RUN
              </span>
              {analytics?.latest_status && <StatusBadge status={analytics.latest_status} />}
            </div>
            <h3 className="text-xl font-bold tracking-tight text-white">
              {loading
                ? 'Loading optimization status...'
                : analytics?.has_timetable
                ? `Solver Status: ${analytics.latest_status} (${analytics.academic_term})`
                : analytics?.latest_status
                ? `Last Run Status: ${analytics.latest_status} — No timetable generated`
                : 'No timetable generated'}
            </h3>
            <p className="text-xs text-slate-300 max-w-2xl leading-relaxed">
              {analytics?.has_timetable
                ? `Independent validator checked ${analytics.total_slots_scheduled} / ${analytics.expected_slots} sessions: ${analytics.hard_violations_count ?? 0} hard constraint violations.`
                : 'Run the CP-SAT Optimizer from the generator page to produce and validate a conflict-free timetable.'}
            </p>
          </div>

          <div className="flex items-center space-x-6 border-t md:border-t-0 md:border-l border-slate-800 pt-4 md:pt-0 md:pl-6 shrink-0">
            <div>
              <div className="text-xs text-slate-400 font-medium">Execution Time</div>
              <div className="text-xl font-bold text-emerald-400">
                {analytics?.solve_time_seconds !== null && analytics?.solve_time_seconds !== undefined
                  ? `${(analytics.solve_time_seconds * 1000).toFixed(1)} ms`
                  : '—'}
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400 font-medium">Objective Score</div>
              <div className="text-xl font-bold text-indigo-300">
                {analytics?.objective_value !== null && analytics?.objective_value !== undefined
                  ? `${analytics.objective_value} pts`
                  : '—'}
              </div>
            </div>
          </div>
        </div>

        {/* Resource Analytics Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Lab Utilization */}
          <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h4 className="font-semibold text-slate-800 text-sm">Shared Laboratory Utilization</h4>
                <p className="text-xs text-slate-500">Periods allocated from latest valid timetable</p>
              </div>
              <span className="text-xs font-semibold text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded">
                {analytics?.has_timetable ? `${totalLabPeriods} Total Periods` : 'No data'}
              </span>
            </div>
            <div className="h-64">
              {analytics?.has_timetable && analytics.lab_utilization.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.lab_utilization}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748b' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#64748b' }} unit=" hrs" />
                    <Tooltip cursor={{ fill: '#f8fafc' }} />
                    <Bar dataKey="periods" fill="#6366f1" radius={[4, 4, 0, 0]} barSize={40} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-slate-400">
                  No timetable generated yet.
                </div>
              )}
            </div>
          </div>

          {/* Faculty Teaching Load */}
          <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h4 className="font-semibold text-slate-800 text-sm">Faculty Workload Distribution</h4>
                <p className="text-xs text-slate-500">Teaching periods per week from latest timetable</p>
              </div>
              <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded">
                Cross-Dept Global
              </span>
            </div>
            <div className="h-64">
              {analytics?.has_timetable && analytics.faculty_workload.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.faculty_workload}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#64748b' }} interval={0} angle={-15} textAnchor="end" height={50} />
                    <YAxis tick={{ fontSize: 12, fill: '#64748b' }} unit=" hrs" />
                    <Tooltip cursor={{ fill: '#f8fafc' }} />
                    <Bar dataKey="periods" fill="#10b981" radius={[4, 4, 0, 0]} barSize={28} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-slate-400">
                  No timetable generated yet.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Recent Optimization Runs Table */}
        <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200/80 flex items-center justify-between">
            <h4 className="font-semibold text-slate-800 text-sm">Optimization Run History</h4>
            <span className="text-xs text-slate-400 font-medium">Persisted audit trail</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-b border-slate-200">
                <tr>
                  <th className="py-3 px-6">Run ID</th>
                  <th className="py-3 px-6">Configuration</th>
                  <th className="py-3 px-6">Status</th>
                  <th className="py-3 px-6">Solver Runtime</th>
                  <th className="py-3 px-6">Objective Score</th>
                  <th className="py-3 px-6">Created At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {runs.length > 0 ? (
                  runs.slice(0, 5).map((run) => (
                    <tr key={run.id} className="hover:bg-slate-50/60">
                      <td className="py-3.5 px-6 font-mono font-medium text-slate-900">{run.id}</td>
                      <td className="py-3.5 px-6 text-slate-600">{run.config_id}</td>
                      <td className="py-3.5 px-6">
                        <StatusBadge status={run.status} />
                      </td>
                      <td className="py-3.5 px-6 font-medium text-slate-800">
                        {(run.solve_time_seconds * 1000).toFixed(1)} ms
                      </td>
                      <td className="py-3.5 px-6 font-semibold text-indigo-700">
                        {run.objective_value !== null ? `${run.objective_value} pts` : '—'}
                      </td>
                      <td className="py-3.5 px-6 text-slate-400">
                        {new Date(run.created_at).toLocaleDateString()} {new Date(run.created_at).toLocaleTimeString()}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-slate-400">
                      No optimization runs recorded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </MainLayout>
  );
};
