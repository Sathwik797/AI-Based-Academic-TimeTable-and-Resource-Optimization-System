import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import {
  Home,
  BookOpen,
  PlayCircle,
  Calendar,
  Pencil,
  BarChart2,
  CalendarDays,
  ChevronDown,
  Check,
  Menu,
  X,
} from 'lucide-react';
import { useTerm } from '../../context/TermContext';

export const NAV_ITEMS = [
  { name: 'Overview', path: '/', icon: Home },
  { name: 'Academics', path: '/academic', icon: BookOpen },
  { name: 'Generate', path: '/generate', icon: PlayCircle },
  { name: 'Timetables', path: '/timetable', icon: Calendar },
  { name: 'Editor', path: '/editor', icon: Pencil },
  { name: 'Analytics', path: '/reports', icon: BarChart2 },
];

export const Navbar: React.FC = () => {
  const location = useLocation();
  const { terms, selectedTerm, setSelectedTerm, loadingTerms, termsError, formatTermLabel } =
    useTerm();
  const [termMenuOpen, setTermMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const termDropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMobileMenuOpen(false);
    setTermMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (termDropdownRef.current && !termDropdownRef.current.contains(event.target as Node)) {
        setTermMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setTermMenuOpen(false);
        setMobileMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const currentTermText = loadingTerms
    ? 'Loading terms...'
    : termsError
    ? 'Terms unavailable'
    : selectedTerm
    ? formatTermLabel(selectedTerm)
    : 'No academic terms';

  return (
    <header className="bg-white border-b border-[#E2E8F0] sticky top-0 z-30">
      <div className="w-full max-w-[1440px] mx-auto px-4 sm:px-6 h-[52px] flex items-center justify-between gap-3">
        {/* Left: Brand Identity */}
        <Link to="/" className="flex items-center gap-2 shrink-0 group">
          <div className="w-8 h-8 rounded-lg bg-[#EEF2FF] border border-[#6366F1]/20 flex items-center justify-center text-[#6366F1]">
            <CalendarDays className="w-4 h-4" />
          </div>
          <div className="leading-tight">
            <div className="text-[15px] font-bold text-[#18181B] tracking-tight leading-tight group-hover:text-[#4F46E5] transition-colors">
              AI Timetable
            </div>
            <div className="text-[10.5px] text-[#52525B] font-medium leading-tight">
              Academic Scheduling System
            </div>
          </div>
        </Link>

        {/* Center: Horizontal Navigation (Desktop) */}
        <nav
          aria-label="Primary navigation"
          className="hidden lg:flex items-center gap-1"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[13px] transition-colors ${
                    isActive
                      ? 'bg-[#EEF2FF] text-[#4F46E5] font-semibold'
                      : 'text-[#3F3F46] hover:text-[#18181B] hover:bg-slate-50 font-medium'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.name}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* Right: Dynamic Academic Term Selector + Mobile Menu Trigger */}
        <div className="flex items-center gap-2 shrink-0">
          <div className="relative hidden sm:block" ref={termDropdownRef}>
            <button
              type="button"
              onClick={() => terms.length > 0 && setTermMenuOpen((prev) => !prev)}
              disabled={loadingTerms || terms.length === 0}
              aria-haspopup="listbox"
              aria-expanded={termMenuOpen}
              className="h-8 inline-flex items-center gap-1.5 px-2.5 rounded-lg bg-white border border-[#E2E8F0] text-[12px] font-semibold text-[#18181B] hover:bg-slate-50 disabled:opacity-60 disabled:cursor-not-allowed transition-colors"
            >
              <Calendar className="w-3.5 h-3.5 text-[#71717A]" />
              <span className="max-w-[180px] truncate">{currentTermText}</span>
              {terms.length > 0 && (
                <ChevronDown className="w-3.5 h-3.5 text-[#71717A]" />
              )}
            </button>

            {termMenuOpen && terms.length > 0 && (
              <div
                role="listbox"
                aria-label="Academic Terms"
                className="absolute right-0 mt-1.5 w-60 bg-white border border-[#E2E8F0] rounded-lg shadow-md py-1 z-40"
              >
                {terms.map((term) => {
                  const isSelected = term === selectedTerm;
                  return (
                    <button
                      key={term}
                      type="button"
                      role="option"
                      aria-selected={isSelected}
                      onClick={() => {
                        setSelectedTerm(term);
                        setTermMenuOpen(false);
                      }}
                      className={`w-full flex items-center justify-between px-3 py-2 text-xs text-left transition-colors ${
                        isSelected
                          ? 'bg-[#EEF2FF] text-[#6366F1] font-medium'
                          : 'text-[#27272A] hover:bg-slate-50'
                      }`}
                    >
                      <span className="truncate">{formatTermLabel(term)}</span>
                      {isSelected && <Check className="w-3.5 h-3.5 text-[#6366F1] shrink-0" />}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
            className="lg:hidden inline-flex items-center justify-center p-2 rounded-lg border border-[#E2E8F0] text-[#71717A] hover:text-[#27272A] hover:bg-slate-50 transition-colors"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile / Tablet Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden border-t border-[#E2E8F0] bg-white px-4 py-3 space-y-3">
          <nav aria-label="Mobile navigation" className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
                      isActive
                        ? 'bg-[#EEF2FF] text-[#6366F1] font-medium'
                        : 'text-[#71717A] hover:text-[#27272A] hover:bg-slate-50'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{item.name}</span>
                </NavLink>
              );
            })}
          </nav>

          {/* Mobile Term Selector */}
          <div className="sm:hidden pt-2 border-t border-[#E2E8F0]">
            <label htmlFor="mobile-term-select" className="block text-[11px] font-medium text-[#71717A] mb-1">
              Academic Term
            </label>
            <select
              id="mobile-term-select"
              value={selectedTerm}
              onChange={(e) => setSelectedTerm(e.target.value)}
              disabled={loadingTerms || terms.length === 0}
              className="w-full px-3 py-2 rounded-lg border border-[#E2E8F0] bg-white text-xs text-[#27272A]"
            >
              {terms.length === 0 ? (
                <option value="">{currentTermText}</option>
              ) : (
                terms.map((term) => (
                  <option key={term} value={term}>
                    {formatTermLabel(term)}
                  </option>
                ))
              )}
            </select>
          </div>
        </div>
      )}
    </header>
  );
};
