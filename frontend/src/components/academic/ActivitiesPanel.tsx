import React, { useMemo } from 'react';
import { Info, LayoutGrid } from 'lucide-react';
import { CourseAssignment, Section, Subject } from '../../types';

interface Props {
  assignments: CourseAssignment[];
  sections: Section[];
  subjects: Subject[];
}

export const ActivitiesPanel: React.FC<Props> = ({ assignments, sections, subjects }) => {
  const sectionById = useMemo(() => {
    const map = new Map<string, Section>();
    sections.forEach((s) => map.set(s.id, s));
    return map;
  }, [sections]);

  const subjectById = useMemo(() => {
    const map = new Map<string, Subject>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  // Existing no-faculty reservations (e.g. DA, LIB) persisted in course_assignments
  const noFacultyAssignments = useMemo(
    () => assignments.filter((a) => a.requires_faculty === false),
    [assignments]
  );

  return (
    <div className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-4">
      <div className="flex items-center gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
          <LayoutGrid className="w-[18px] h-[18px]" />
        </div>
        <div>
          <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">Activities</h2>
          <p className="text-[12.5px] text-[#52525B]">
            Reserved non-academic activity periods (Sports, SAC, Library, Presentation Skills, Self-learning).
          </p>
        </div>
      </div>

      {/* Honest Backend Support Notice */}
      <div className="p-3.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] flex items-start gap-2.5 text-[12.5px] text-[#27272A]">
        <Info className="w-4 h-4 text-[#6366F1] shrink-0 mt-0.5" />
        <div className="space-y-1">
          <div className="font-medium">Dedicated Activity Configuration Unavailable</div>
          <p className="text-[12px] text-[#71717A] leading-relaxed">
            Dedicated activity budgets, fixed/flexible slot rules, and optional supervising faculty
            configuration require backend activity endpoints not yet exposed by the API.
          </p>
        </div>
      </div>

      {/* Existing no-faculty reservations if present */}
      {noFacultyAssignments.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-[12.5px] font-semibold text-[#27272A]">
            Existing No-Faculty Section Reservations ({noFacultyAssignments.length})
          </h3>
          <div className="app-table-container border border-[#E2E8F0] rounded-lg overflow-hidden">
            <table className="w-full text-left border-collapse min-w-[460px]">
              <thead>
                <tr className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[12px] text-[#18181B] font-semibold">
                  <th className="py-2 px-4">Activity / Subject</th>
                  <th className="py-2 px-3">Section</th>
                  <th className="py-2 px-3">Weekly Periods</th>
                  <th className="py-2 px-4">Faculty Required</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]/70 text-[12.5px] text-[#27272A]">
                {noFacultyAssignments.map((a) => {
                  const sub = subjectById.get(a.subject_id);
                  const sec = sectionById.get(a.section_id);
                  return (
                    <tr key={a.id} className="h-10">
                      <td className="py-2 px-4 font-medium">
                        {sub ? `${sub.name} (${sub.code})` : a.subject_id}
                      </td>
                      <td className="py-2 px-3 text-[#71717A]">{sec ? sec.name : a.section_id}</td>
                      <td className="py-2 px-3 tabular-nums">{a.weekly_periods}</td>
                      <td className="py-2 px-4">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] bg-slate-100 text-[#71717A]">
                          No
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
