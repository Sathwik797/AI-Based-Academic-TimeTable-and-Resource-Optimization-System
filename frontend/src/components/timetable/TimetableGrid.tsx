import React from 'react';
import { TimetableGridCell } from '../../types';
import { FlaskConical, BookOpen, User, MapPin } from 'lucide-react';

interface TimetableGridProps {
  cells: TimetableGridCell[];
  onCellClick?: (cell: TimetableGridCell) => void;
  selectable?: boolean;
  showSectionBadge?: boolean;
}

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const PERIODS = [0, 1, 2, 3, 4, 5, 6];
const LUNCH_PERIOD = 3;

export const TimetableGrid: React.FC<TimetableGridProps> = ({
  cells,
  onCellClick,
  selectable = false,
  showSectionBadge = false,
}) => {
  // Map cells by (day, period) -> array of cells (supports multi-section department view & parallel batches)
  const cellMap = new Map<string, TimetableGridCell[]>();
  cells.forEach((cell) => {
    cell.periods.forEach((p) => {
      const key = `${cell.day}_${p}`;
      const existing = cellMap.get(key) || [];
      existing.push(cell);
      cellMap.set(key, existing);
    });
  });

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase tracking-wider">
              <th className="py-3 px-4 w-28 border-r border-slate-200">Day</th>
              {PERIODS.map((p) => (
                <th
                  key={p}
                  className={`py-3 px-3 text-center border-r border-slate-200 last:border-r-0 ${
                    p === LUNCH_PERIOD ? 'bg-amber-50/70 text-amber-800 w-24' : 'min-w-[140px]'
                  }`}
                >
                  {p === LUNCH_PERIOD ? (
                    <div>
                      <span>P3</span>
                      <div className="text-[10px] text-amber-700 font-bold lowercase tracking-normal">lunch break</div>
                    </div>
                  ) : (
                    <div>
                      <span>Period {p}</span>
                      <div className="text-[10px] text-slate-400 font-normal">
                        {p < 3 ? `09:${p * 50 + 10}` : `13:${(p - 4) * 50 + 30}`}
                      </div>
                    </div>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 text-sm">
            {DAYS.map((dayName, dayIdx) => (
              <tr key={dayIdx} className="hover:bg-slate-50/50 transition-colors">
                <td className="py-4 px-4 font-semibold text-slate-700 bg-slate-50/80 border-r border-slate-200">
                  {dayName}
                </td>
                {PERIODS.map((p) => {
                  if (p === LUNCH_PERIOD) {
                    return (
                      <td
                        key={p}
                        className="py-2 px-2 text-center bg-amber-50/40 border-r border-slate-200 text-amber-600 font-medium text-xs select-none"
                      >
                        <span className="opacity-70 text-[11px]">— LUNCH —</span>
                      </td>
                    );
                  }

                  const slotCells = cellMap.get(`${dayIdx}_${p}`) || [];

                  return (
                    <td
                      key={p}
                      className="py-2 px-2 border-r border-slate-200 last:border-r-0 align-top h-24"
                    >
                      {slotCells.length > 0 ? (
                        <div className="space-y-1.5 h-full">
                          {slotCells.map((cell) => (
                            <div
                              key={cell.entry_id}
                              onClick={() => selectable && onCellClick && onCellClick(cell)}
                              className={`p-2.5 rounded-lg border text-xs flex flex-col justify-between transition-all ${
                                slotCells.length === 1 ? 'h-full' : ''
                              } ${
                                cell.subject_type === 'PRACTICAL'
                                  ? 'bg-purple-50/80 border-purple-200 text-purple-900 shadow-sm'
                                  : 'bg-indigo-50/60 border-indigo-200 text-indigo-950 shadow-sm'
                              } ${
                                selectable
                                  ? 'cursor-pointer hover:ring-2 hover:ring-indigo-400 hover:shadow-md'
                                  : ''
                              }`}
                            >
                              <div>
                                <div className="flex items-center justify-between font-bold mb-1 gap-1">
                                  <span className="truncate">{cell.subject_code}</span>
                                  <span
                                    className={`text-[9px] px-1.5 py-0.5 rounded font-semibold uppercase shrink-0 ${
                                      cell.subject_type === 'PRACTICAL'
                                        ? 'bg-purple-200 text-purple-800'
                                        : 'bg-indigo-200 text-indigo-800'
                                    }`}
                                  >
                                    {cell.subject_type === 'PRACTICAL' ? `Lab (${cell.duration}h)` : 'Theory'}
                                  </span>
                                </div>
                                <div className="font-medium text-slate-800 line-clamp-1 text-[11px]">
                                  {cell.subject_name}
                                </div>
                                {(showSectionBadge || slotCells.length > 1 || cell.batch_id) && (
                                  <div className="mt-1 flex flex-wrap gap-1">
                                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-200/80 text-slate-700 font-semibold">
                                      {cell.section_name}
                                    </span>
                                    {cell.batch_id && (
                                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">
                                        {cell.batch_id}
                                      </span>
                                    )}
                                  </div>
                                )}
                              </div>

                              <div className="mt-2 pt-1 border-t border-slate-200/60 space-y-0.5 text-[10px] text-slate-600">
                                <div className="flex items-center space-x-1">
                                  <User className="w-3 h-3 text-slate-400 shrink-0" />
                                  <span className="truncate">{cell.faculty_name}</span>
                                </div>
                                <div className="flex items-center space-x-1">
                                  {cell.laboratory_name ? (
                                    <>
                                      <FlaskConical className="w-3 h-3 text-purple-500 shrink-0" />
                                      <span className="truncate font-semibold text-purple-700">
                                        {cell.laboratory_name}
                                      </span>
                                    </>
                                  ) : (
                                    <>
                                      <MapPin className="w-3 h-3 text-indigo-400 shrink-0" />
                                      <span className="truncate text-slate-600">
                                        Room: {cell.classroom_name}
                                      </span>
                                    </>
                                  )}
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="h-full flex items-center justify-center text-[11px] text-slate-300 font-medium">
                          Free
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

