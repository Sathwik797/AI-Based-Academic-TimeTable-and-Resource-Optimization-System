import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  CalendarCheck,
  Calendar,
  Edit3,
  BarChart2,
  BookOpen,
  Cpu,
} from 'lucide-react';

const navItems = [
  { name: 'Dashboard', path: '/', icon: LayoutDashboard },
  { name: 'Academic Setup', path: '/academic', icon: BookOpen },
  { name: 'CP-SAT Generator', path: '/generate', icon: Cpu },
  { name: 'Timetable Viewer', path: '/timetable', icon: Calendar },
  { name: 'Manual Editor', path: '/editor', icon: Edit3 },
  { name: 'Reports & Analytics', path: '/reports', icon: BarChart2 },
];

export const Sidebar: React.FC = () => {
  return (
    <aside className="w-64 bg-slate-900 text-white min-h-screen flex flex-col shadow-xl z-20">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-slate-800 space-x-3">
        <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white shadow-md shadow-indigo-500/30">
          TT
        </div>
        <div>
          <h1 className="font-semibold text-sm tracking-wide text-slate-100">AI TIMETABLE</h1>
          <p className="text-[10px] text-indigo-400 font-medium tracking-wider uppercase">CP-SAT Optimizer</p>
        </div>
      </div>

      {/* Nav Links */}
      <nav className="flex-1 px-4 py-6 space-y-1.5 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                `flex items-center space-x-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-600/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.name}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Footer System Status */}
      <div className="p-4 border-t border-slate-800 text-xs text-slate-500">
        <div className="flex items-center space-x-2">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          <span className="text-slate-400 font-medium">CP-SAT Core v9.15</span>
        </div>
        <p className="mt-1 text-[11px] text-slate-500">Google OR-Tools Engine</p>
      </div>
    </aside>
  );
};

