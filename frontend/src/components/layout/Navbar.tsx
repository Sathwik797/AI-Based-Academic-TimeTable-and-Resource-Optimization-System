import React, { useEffect, useState } from 'react';
import { Database, ShieldCheck, AlertTriangle, Zap } from 'lucide-react';
import { timetableApi } from '../../api/timetableApi';
import { DashboardAnalyticsResponse } from '../../types';

interface NavbarProps {
  title: string;
}

export const Navbar: React.FC<NavbarProps> = ({ title }) => {
  const [analytics, setAnalytics] = useState<DashboardAnalyticsResponse | null>(null);

  useEffect(() => {
    timetableApi
      .getLatestAnalytics()
      .then(setAnalytics)
      .catch(() => setAnalytics(null));
  }, [title]);

  const termLabel = analytics?.academic_term || 'No active term';
  const hasValidTimetable = analytics?.has_timetable && analytics?.is_valid === true;
  const hasInvalidTimetable = analytics?.has_timetable && analytics?.is_valid === false;

  return (
    <header className="h-16 bg-white border-b border-slate-200/80 px-8 flex items-center justify-between sticky top-0 z-10 shadow-sm">
      <div className="flex items-center space-x-3">
        <h2 className="text-lg font-semibold text-slate-800 tracking-tight">{title}</h2>
      </div>

      <div className="flex items-center space-x-4">
        {/* Term Badge */}
        <div className="flex items-center space-x-1.5 px-3 py-1 rounded-full bg-slate-100 text-slate-700 text-xs font-medium border border-slate-200">
          <Database className="w-3.5 h-3.5 text-slate-500" />
          <span>Term: {termLabel}</span>
        </div>

        {/* Global Conflict Status */}
        {hasValidTimetable ? (
          <div className="flex items-center space-x-1.5 px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-200/60">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
            <span>Validated: 0 Hard Clashes</span>
          </div>
        ) : hasInvalidTimetable ? (
          <div className="flex items-center space-x-1.5 px-3 py-1 rounded-full bg-rose-50 text-rose-700 text-xs font-medium border border-rose-200/60">
            <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
            <span>{analytics?.hard_violations_count} Hard Violations</span>
          </div>
        ) : (
          <div className="flex items-center space-x-1.5 px-3 py-1 rounded-full bg-slate-100 text-slate-500 text-xs font-medium border border-slate-200">
            <AlertTriangle className="w-3.5 h-3.5 text-slate-400" />
            <span>No timetable generated</span>
          </div>
        )}

        {/* Solver Mode */}
        <div className="flex items-center space-x-1 px-2.5 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs font-semibold">
          <Zap className="w-3 h-3 text-indigo-600" />
          <span>CP-SAT</span>
        </div>
      </div>
    </header>
  );
};
