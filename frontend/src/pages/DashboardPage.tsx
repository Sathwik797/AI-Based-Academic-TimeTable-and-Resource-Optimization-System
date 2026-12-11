import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Landmark,
  Layers,
  Users,
  CalendarCheck,
  BarChart3,
  Clock,
  ArrowRight,
  Eye,
  Pencil,
  Activity,
  AlertTriangle,
  CheckCircle2,
  Play,
  Settings,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  LabelList,
} from 'recharts';
import { MainLayout } from '../components/layout/MainLayout';
import { timetableApi } from '../api/timetableApi';
import { useTerm } from '../context/TermContext';
import { DashboardSummaryResponse } from '../types';

const DEPT_BAR_COLORS = [
  'bg-emerald-500',
  'bg-sky-500',
  'bg-indigo-400',
  'bg-amber-400',
  'bg-violet-400',
];

export const DashboardPage: React.FC = () => {
  const { selectedTerm, formatTermLabel } = useTerm();

  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    timetableApi
      .getDashboardSummary(selectedTerm || undefined)
      .then((res) => {
        if (!active) return;
        setSummary(res);
      })
      .catch((err) => {
        if (!active) return;
        console.error('Failed to load dashboard summary:', err);
        setError('Unable to reach backend API to load live dashboard metrics.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedTerm]);

  const recentRuns = useMemo(
    () => (summary?.recent_generations || []).slice(0, 3),
    [summary]
  );

  const hasConfirmedWorkload = useMemo(
    () => (summary?.confirmed_sections_count ?? 0) > 0 && (summary?.faculty_count ?? 0) > 0,
    [summary]
  );

  return (
    <MainLayout title="Academic Overview">
      <div className="space-y-3">
        {error && (
          <div className="p-2.5 rounded-[10px] bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px] font-medium flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Section A — Academic Overview Hero */}
        <section className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-[22px] font-bold text-[#18181B] tracking-tight leading-tight">
              Academic Overview
            </h1>
            <p className="text-[12.5px] text-[#52525B] mt-0.5">
              Manage your academic schedules, faculty resources and timetable generation.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/generate"
                className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold transition-colors"
              >
                <Play className="w-3.5 h-3.5" />
                <span>Generate Timetable</span>
              </Link>
              <Link
                to="/academic"
                className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-white hover:bg-slate-50 text-[#18181B] border border-[#E2E8F0] text-[12.5px] font-semibold transition-colors"
              >
                <Settings className="w-3.5 h-3.5 text-[#52525B]" />
                <span>Manage Academics</span>
              </Link>
            </div>

            {/* Lightweight Pastel Academic Illustration */}
            <div className="hidden lg:block shrink-0" aria-hidden="true">
              <svg
                width="142"
                height="60"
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
          </div>
        </section>

        {/* Section B — Overview Statistics (4 compact cards) */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {/* 1. Departments */}
          <div className="bg-white border border-[#E2E8F0] rounded-[10px] px-3.5 py-3 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#F3E8FF] text-[#7C3AED] flex items-center justify-center shrink-0">
              <Landmark className="w-[18px] h-[18px]" />
            </div>
            <div className="min-w-0">
              <div className="text-[12px] font-semibold text-[#52525B] leading-tight">Departments</div>
              <div className="text-[22px] font-bold text-[#18181B] leading-tight mt-0.5 tabular-nums">
                {loading || !summary ? '—' : summary.departments_count}
              </div>
              <div className="text-[11px] text-[#71717A] truncate">Active branches</div>
            </div>
          </div>

          {/* 2. Sections */}
          <div className="bg-white border border-[#E2E8F0] rounded-[10px] px-3.5 py-3 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#EFF6FF] text-[#2563EB] flex items-center justify-center shrink-0">
              <Layers className="w-[18px] h-[18px]" />
            </div>
            <div className="min-w-0">
              <div className="text-[12px] font-semibold text-[#52525B] leading-tight">Sections</div>
              <div className="text-[22px] font-bold text-[#18181B] leading-tight mt-0.5 tabular-nums">
                {loading || !summary ? '—' : summary.sections_count}
              </div>
              <div className="text-[11px] text-[#71717A] truncate">
                {selectedTerm ? 'In selected term' : 'Total sections'}
              </div>
            </div>
          </div>

          {/* 3. Faculty Members */}
          <div className="bg-white border border-[#E2E8F0] rounded-[10px] px-3.5 py-3 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#ECFDF5] text-[#059669] flex items-center justify-center shrink-0">
              <Users className="w-[18px] h-[18px]" />
            </div>
            <div className="min-w-0">
              <div className="text-[12px] font-semibold text-[#52525B] leading-tight">Faculty Members</div>
              <div className="text-[22px] font-bold text-[#18181B] leading-tight mt-0.5 tabular-nums">
                {loading || !summary ? '—' : summary.faculty_count}
              </div>
              <div className="text-[11px] text-[#71717A] truncate">Teaching staff</div>
            </div>
          </div>

          {/* 4. Confirmed Timetables */}
          <div className="bg-white border border-[#E2E8F0] rounded-[10px] px-3.5 py-3 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#FFFBEB] text-[#D97706] flex items-center justify-center shrink-0">
              <CalendarCheck className="w-[18px] h-[18px]" />
            </div>
            <div className="min-w-0">
              <div className="text-[12px] font-semibold text-[#52525B] leading-tight">
                Confirmed Timetables
              </div>
              <div className="text-[22px] font-bold text-[#18181B] leading-tight mt-0.5 tabular-nums">
                {loading || !summary
                  ? '—'
                  : `${summary.confirmed_sections_count} / ${summary.sections_count}`}
              </div>
              <div className="text-[11px] text-[#71717A] truncate">
                {loading || !summary
                  ? 'Loading...'
                  : summary.sections_count === 0
                  ? 'No sections in term'
                  : summary.pending_sections_count === 0
                  ? 'All sections confirmed'
                  : `${summary.pending_sections_count} section${summary.pending_sections_count === 1 ? '' : 's'} pending`}
              </div>
            </div>
          </div>
        </section>

        {/* Middle Grid: Department Progress & Faculty Workload Distribution */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-3">
          {/* Section C — Scheduling Progress by Department */}
          <div className="lg:col-span-5 bg-white border border-[#E2E8F0] rounded-[10px] p-3.5 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-[#4F46E5]" />
                  <h2 className="text-[14px] font-bold text-[#18181B]">
                    Scheduling Progress by Department
                  </h2>
                </div>
                {selectedTerm && (
                  <span className="text-[11px] font-medium text-[#52525B] truncate">
                    {formatTermLabel(selectedTerm)}
                  </span>
                )}
              </div>

              {loading ? (
                <div className="space-y-2.5 py-1">
                  {[1, 2, 3, 4].map((i) => (
                    <div key={i} className="h-4 rounded bg-slate-100 animate-pulse" />
                  ))}
                </div>
              ) : !summary || summary.department_progress.length === 0 ? (
                <div className="py-8 text-center text-[12px] text-[#71717A]">
                  No academic departments configured yet.
                </div>
              ) : (
                <div className="space-y-2.5 max-h-[156px] overflow-y-auto pr-1">
                  {summary.department_progress.map((dept, idx) => {
                    const barColor = DEPT_BAR_COLORS[idx % DEPT_BAR_COLORS.length];
                    return (
                      <div key={dept.department_id} className="flex items-center gap-2.5">
                        <span
                          className="w-12 text-[12.5px] font-semibold text-[#18181B] truncate shrink-0"
                          title={dept.name}
                        >
                          {dept.code || dept.name}
                        </span>
                        <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all duration-300 ${barColor}`}
                            style={{ width: `${dept.progress_percent}%` }}
                          />
                        </div>
                        <span className="text-[11.5px] font-medium text-[#52525B] tabular-nums shrink-0 w-24 text-right">
                          {dept.total_sections === 0
                            ? '0 / 0 (—)'
                            : `${dept.confirmed_sections} / ${dept.total_sections} (${dept.progress_percent}%)`}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* Section D — Faculty Workload Distribution */}
          <div className="lg:col-span-7 bg-white border border-[#E2E8F0] rounded-[10px] p-3.5 flex flex-col">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="flex items-center gap-2">
                <Users className="w-4 h-4 text-[#4F46E5]" />
                <h2 className="text-[14px] font-bold text-[#18181B]">
                  Faculty Workload Distribution
                </h2>
              </div>
              <span className="text-[11px] font-medium text-[#52525B]">
                College-wide weekly periods · Confirmed schedules
              </span>
            </div>

            <div className="flex-1 flex flex-col sm:flex-row gap-3 items-stretch">
              {/* Bar Chart */}
              <div className="flex-1 min-w-0 h-[160px]">
                {loading ? (
                  <div className="h-full rounded-lg bg-slate-50 animate-pulse" />
                ) : summary && summary.faculty_count > 0 && hasConfirmedWorkload ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={summary.workload_buckets}
                      margin={{ top: 18, right: 6, left: -16, bottom: 12 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                      <XAxis
                        dataKey="label"
                        tick={{ fontSize: 10.5, fill: '#52525B' }}
                        axisLine={{ stroke: '#E2E8F0' }}
                        tickLine={false}
                        label={{
                          value: 'Weekly Teaching Periods',
                          position: 'insideBottom',
                          offset: -8,
                          style: { fontSize: 10.5, fill: '#52525B' },
                        }}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fontSize: 10.5, fill: '#52525B' }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        cursor={{ fill: '#F8FAFC' }}
                        contentStyle={{
                          borderRadius: '8px',
                          border: '1px solid #E2E8F0',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="count" name="Faculty" fill="#C4B5FD" radius={[5, 5, 0, 0]} maxBarSize={34}>
                        <LabelList
                          dataKey="count"
                          position="top"
                          style={{ fontSize: 10.5, fontWeight: 600, fill: '#18181B' }}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full rounded-lg border border-dashed border-[#E2E8F0] flex items-center justify-center text-[12px] text-[#71717A] px-4 text-center">
                    {summary?.faculty_count === 0
                      ? 'No faculty members registered yet.'
                      : 'No confirmed timetables in this term yet.'}
                  </div>
                )}
              </div>

              {/* Workload Summary Mini-Cards */}
              <div className="w-full sm:w-44 shrink-0 flex flex-col justify-center gap-1.5">
                <div className="rounded-lg bg-[#EEF2FF]/70 border border-[#E2E8F0] px-2.5 py-2 flex items-center gap-2">
                  <div className="w-7 h-7 rounded-md bg-white text-[#4F46E5] flex items-center justify-center shrink-0 border border-[#E2E8F0]">
                    <Activity className="w-3.5 h-3.5" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[10.5px] font-medium text-[#52525B] leading-tight">
                      Avg. Workload
                    </div>
                    <div className="text-[13.5px] font-bold text-[#18181B] leading-tight truncate tabular-nums">
                      {summary ? `${summary.average_workload.toFixed(1)} periods` : '—'}
                    </div>
                  </div>
                </div>

                <div
                  className={`rounded-lg px-2.5 py-2 flex items-center gap-2 border ${
                    summary && summary.exceeding_limit_count > 0
                      ? 'bg-[#FEF2F2] border-red-200'
                      : 'bg-[#FFFBEB] border-amber-200/70'
                  }`}
                >
                  <div
                    className={`w-7 h-7 rounded-md bg-white flex items-center justify-center shrink-0 border ${
                      summary && summary.exceeding_limit_count > 0
                        ? 'text-red-600 border-red-200'
                        : 'text-amber-600 border-amber-200/70'
                    }`}
                  >
                    <AlertTriangle className="w-3.5 h-3.5" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[10.5px] font-medium text-[#52525B] leading-tight">
                      {summary && summary.exceeding_limit_count > 0
                        ? 'Exceeding Limit'
                        : 'Approaching Limit'}
                    </div>
                    <div className="text-[13.5px] font-bold text-[#18181B] leading-tight truncate tabular-nums">
                      {!summary
                        ? '—'
                        : summary.exceeding_limit_count > 0
                        ? `${summary.exceeding_limit_count} exceeding`
                        : `${summary.approaching_limit_count} faculty`}
                    </div>
                  </div>
                </div>

                <div className="rounded-lg bg-[#ECFDF5] border border-emerald-200/70 px-2.5 py-2 flex items-center gap-2">
                  <div className="w-7 h-7 rounded-md bg-white text-emerald-600 flex items-center justify-center shrink-0 border border-emerald-200/70">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[10.5px] font-medium text-[#52525B] leading-tight">
                      Within Limit (≤30)
                    </div>
                    <div className="text-[13.5px] font-bold text-[#18181B] leading-tight truncate tabular-nums">
                      {summary
                        ? `${summary.within_limit_count} / ${summary.total_faculty_evaluated}`
                        : '—'}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Section E — Recent Timetable Generations */}
        <section className="bg-white border border-[#E2E8F0] rounded-[10px] overflow-hidden">
          <div className="px-4 py-2.5 border-b border-[#E2E8F0] flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-[#4F46E5]" />
              <h2 className="text-[14px] font-bold text-[#18181B]">
                Recent Timetable Generations
              </h2>
            </div>
            <Link
              to="/reports"
              className="inline-flex items-center gap-1 text-[12px] font-semibold text-[#4F46E5] hover:text-[#4338CA] transition-colors"
            >
              <span>View All</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="app-table-container">
            <table className="w-full text-left border-collapse min-w-[780px]">
              <thead>
                <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
                  <th className="py-2 px-4">Timetable</th>
                  <th className="py-2 px-3">Generation Mode</th>
                  <th className="py-2 px-3">Scheduled Periods</th>
                  <th className="py-2 px-3">Completion</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Generated On</th>
                  <th className="py-2 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]/80 text-[12.5px] text-[#18181B]">
                {loading ? (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-[#71717A]">
                      Loading recent timetable generations...
                    </td>
                  </tr>
                ) : recentRuns.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-[#71717A]">
                      No timetable generations recorded for this term yet.
                    </td>
                  </tr>
                ) : (
                  recentRuns.map((item) => {
                    const isFailed = item.status === 'Failed';
                    const isConfirmed = item.status === 'Confirmed';
                    const isSuperseded = item.status === 'Superseded';
                    const barColor = isFailed
                      ? 'bg-red-400'
                      : item.is_partial
                      ? 'bg-amber-400'
                      : 'bg-emerald-500';

                    return (
                      <tr key={item.run_id} className="h-10 hover:bg-[#F8FAFC]/70 transition-colors">
                        <td className="py-1.5 px-4">
                          <span className="font-semibold text-[#18181B]">{item.timetable_name}</span>
                        </td>
                        <td className="py-1.5 px-3">
                          {item.generation_mode === 'Combined' ? (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold bg-[#EEF2FF] text-[#4F46E5]">
                              Combined
                            </span>
                          ) : item.generation_mode === 'Sequential' ? (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold bg-[#EFF6FF] text-[#2563EB]">
                              Sequential
                            </span>
                          ) : (
                            <span className="text-[#71717A]">Unavailable</span>
                          )}
                        </td>
                        <td className="py-1.5 px-3 tabular-nums font-medium text-[#18181B]">
                          {item.scheduled_periods != null && item.required_periods != null
                            ? `${item.scheduled_periods} / ${item.required_periods} periods`
                            : item.scheduled_periods != null
                            ? `${item.scheduled_periods} periods`
                            : '—'}
                        </td>
                        <td className="py-1.5 px-3">
                          {item.completion_percent != null ? (
                            <div className="flex items-center gap-2">
                              <span className="w-9 font-semibold tabular-nums">
                                {item.completion_percent}%
                              </span>
                              <div className="w-20 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                                <div
                                  className={`h-full rounded-full ${barColor}`}
                                  style={{ width: `${item.completion_percent}%` }}
                                />
                              </div>
                            </div>
                          ) : (
                            <span className="text-[#71717A]">—</span>
                          )}
                        </td>
                        <td className="py-1.5 px-3">
                          <div className="inline-flex items-center gap-1.5">
                            {isConfirmed ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#ECFDF5] text-emerald-700">
                                <CheckCircle2 className="w-3 h-3" />
                                Confirmed
                              </span>
                            ) : isFailed ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#FEF2F2] text-red-700">
                                <AlertTriangle className="w-3 h-3" />
                                Failed
                              </span>
                            ) : isSuperseded ? (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-[#52525B]">
                                <Clock className="w-3 h-3" />
                                Superseded
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-[#52525B]">
                                <Clock className="w-3 h-3" />
                                Draft
                              </span>
                            )}
                            {item.is_partial && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#FFFBEB] text-amber-700">
                                Partial
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-1.5 px-3 text-[12px] text-[#52525B] whitespace-nowrap">
                          {new Date(item.generated_at).toLocaleDateString(undefined, {
                            month: 'short',
                            day: 'numeric',
                            year: 'numeric',
                          })}{' '}
                          ·{' '}
                          {new Date(item.generated_at).toLocaleTimeString(undefined, {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </td>
                        <td className="py-1.5 px-4 text-right">
                          {isFailed || item.is_partial || isSuperseded ? (
                            <Link
                              to="/reports"
                              className="h-7 inline-flex items-center gap-1.5 px-2.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12px] font-semibold text-[#4F46E5] transition-colors"
                            >
                              <Pencil className="w-3 h-3" />
                              <span>Review</span>
                            </Link>
                          ) : (
                            <Link
                              to="/timetable"
                              className="h-7 inline-flex items-center gap-1.5 px-2.5 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[12px] font-semibold text-[#18181B] transition-colors"
                            >
                              <Eye className="w-3 h-3 text-[#4F46E5]" />
                              <span>View</span>
                            </Link>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </MainLayout>
  );
};
