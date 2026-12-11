import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Calendar,
  Edit3,
  BarChart2,
  BookOpen,
  Cpu,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from 'lucide-react';

export const NAV_ITEMS = [
  { name: 'Dashboard', path: '/', icon: LayoutDashboard, group: 'Overview' },
  { name: 'Academic Setup', path: '/academic', icon: BookOpen, group: 'Configuration' },
  { name: 'CP-SAT Generator', path: '/generate', icon: Cpu, group: 'Optimization' },
  { name: 'Timetable Viewer', path: '/timetable', icon: Calendar, group: 'Schedules' },
  { name: 'Manual Editor', path: '/editor', icon: Edit3, group: 'Schedules' },
  { name: 'Reports & Analytics', path: '/reports', icon: BarChart2, group: 'Insights' },
];

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

interface TooltipState {
  label: string;
  top: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) => {
  const [tooltip, setTooltip] = useState<TooltipState | null>(null);

  const showTooltip = (label: string, el: HTMLElement) => {
    if (!collapsed) return;
    const rect = el.getBoundingClientRect();
    setTooltip({ label, top: rect.top + rect.height / 2 });
  };

  const hideTooltip = () => setTooltip(null);

  const renderBrand = (isCollapsed: boolean, showMobileClose: boolean) => (
    <div
      className={`h-16 flex items-center border-b border-slate-800/80 shrink-0 ${
        isCollapsed ? 'justify-center px-2' : 'justify-between px-4'
      }`}
    >
      <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'space-x-3'} min-w-0`}>
        <div className="w-8 h-8 rounded-lg bg-[#4F46E5] flex items-center justify-center font-bold text-xs tracking-tight text-white shadow-md shadow-[#4F46E5]/30 shrink-0">
          TT
        </div>
        {!isCollapsed && (
          <div className="min-w-0">
            <h1 className="font-semibold text-sm tracking-wide text-slate-100 truncate">
              AI TIMETABLE
            </h1>
            <p className="text-[10px] text-indigo-400 font-medium tracking-wider uppercase truncate">
              Academic Optimizer
            </p>
          </div>
        )}
      </div>

      {showMobileClose && (
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      )}
    </div>
  );

  const renderNavLinks = (isCollapsed: boolean, onItemClick?: () => void) => (
    <nav
      aria-label="Primary navigation"
      className={`flex-1 py-4 space-y-1 overflow-y-auto ${isCollapsed ? 'px-2' : 'px-3'}`}
    >
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/'}
            onClick={onItemClick}
            onMouseEnter={(e) => isCollapsed && showTooltip(item.name, e.currentTarget)}
            onMouseLeave={hideTooltip}
            onFocus={(e) => isCollapsed && showTooltip(item.name, e.currentTarget)}
            onBlur={hideTooltip}
            aria-label={item.name}
            title={isCollapsed ? item.name : undefined}
            className={({ isActive }) =>
              `group flex items-center rounded-lg text-sm font-medium transition-colors duration-150 ${
                isCollapsed ? 'justify-center h-10 w-10 mx-auto' : 'px-3 py-2.5 space-x-3'
              } ${
                isActive
                  ? 'bg-[#4F46E5] text-white shadow-sm shadow-[#4F46E5]/30'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-white/5'
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            {!isCollapsed && <span className="truncate">{item.name}</span>}
          </NavLink>
        );
      })}
    </nav>
  );

  const renderFooter = (isCollapsed: boolean, isDesktop: boolean) => (
    <div className="border-t border-slate-800/80 p-3 shrink-0 space-y-2">
      {isDesktop && (
        <button
          type="button"
          onClick={onToggleCollapse}
          onMouseEnter={(e) =>
            isCollapsed && showTooltip('Expand sidebar', e.currentTarget)
          }
          onMouseLeave={hideTooltip}
          aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className={`w-full flex items-center rounded-lg text-xs font-medium text-slate-400 hover:text-slate-100 hover:bg-white/5 transition-colors duration-150 ${
            isCollapsed ? 'justify-center h-9' : 'px-3 py-2 space-x-2.5'
          }`}
        >
          {isCollapsed ? (
            <PanelLeftOpen className="w-4 h-4 shrink-0" />
          ) : (
            <>
              <PanelLeftClose className="w-4 h-4 shrink-0" />
              <span>Collapse sidebar</span>
            </>
          )}
        </button>
      )}

      {!isCollapsed ? (
        <div className="px-3 py-1.5 text-xs text-slate-500">
          <div className="flex items-center space-x-2">
            <span className="w-2 h-2 rounded-full bg-[#10B981] shrink-0" />
            <span className="text-slate-300 font-medium truncate">CP-SAT Core v9.15</span>
          </div>
          <p className="mt-0.5 text-[11px] text-slate-500 truncate">Google OR-Tools Engine</p>
        </div>
      ) : (
        <div
          className="flex justify-center py-1"
          title="CP-SAT Core v9.15"
          aria-label="CP-SAT Core v9.15"
        >
          <span className="w-2 h-2 rounded-full bg-[#10B981]" />
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden md:flex flex-col bg-[#111827] text-white sticky top-0 h-screen shrink-0 border-r border-slate-800/60 transition-[width] duration-200 ease-in-out z-30 ${
          collapsed ? 'w-16' : 'w-[240px]'
        }`}
      >
        {renderBrand(collapsed, false)}
        {renderNavLinks(collapsed)}
        {renderFooter(collapsed, true)}
      </aside>

      {/* Floating Tooltip for Collapsed Desktop Sidebar */}
      {collapsed && tooltip && (
        <div
          role="tooltip"
          style={{ top: `${tooltip.top}px` }}
          className="hidden md:block fixed left-[72px] -translate-y-1/2 z-50 px-2.5 py-1.5 rounded-md bg-[#111827] text-white text-xs font-medium shadow-lg border border-slate-700/80 whitespace-nowrap pointer-events-none"
        >
          {tooltip.label}
        </div>
      )}

      {/* Mobile Drawer Navigation */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-[1px]"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative w-[240px] max-w-[80vw] bg-[#111827] text-white h-full flex flex-col shadow-2xl z-10">
            {renderBrand(false, true)}
            {renderNavLinks(false, onCloseMobile)}
            {renderFooter(false, false)}
          </aside>
        </div>
      )}
    </>
  );
};
