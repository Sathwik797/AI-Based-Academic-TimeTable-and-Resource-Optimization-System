import React, { useEffect, useState } from 'react';
import { MainLayout } from '../components/layout/MainLayout';
import { TimetableGrid } from '../components/timetable/TimetableGrid';
import { academicApi } from '../api/academicApi';
import { timetableApi } from '../api/timetableApi';
import { Section, TimetableGridCell, TimetableViewResponse } from '../types';
import {
  Edit3,
  AlertOctagon,
  CheckCircle2,
  X,
  Calendar,
  Clock,
  FlaskConical,
} from 'lucide-react';

export const ManualEditorPage: React.FC = () => {
  const [sections, setSections] = useState<Section[]>([]);
  const [selectedSectionId, setSelectedSectionId] = useState<string>('');
  const [timetableData, setTimetableData] = useState<TimetableViewResponse | null>(null);

  // Edit Modal State
  const [activeCell, setActiveCell] = useState<TimetableGridCell | null>(null);
  const [newDay, setNewDay] = useState<number>(0);
  const [newStartPeriod, setNewStartPeriod] = useState<number>(0);

  const [saving, setSaving] = useState(false);
  const [conflictError, setConflictError] = useState<{
    message: string;
    details: string[];
  } | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    async function loadSections() {
      try {
        const secs = await academicApi.getSections();
        setSections(secs);
        if (secs.length > 0) {
          setSelectedSectionId(secs[0].id);
        }
      } catch (err) {
        console.error(err);
      }
    }
    loadSections();
  }, []);

  const refreshTimetable = async (secId: string) => {
    try {
      const res = await timetableApi.getSectionTimetable(secId);
      setTimetableData(res);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    if (selectedSectionId) {
      refreshTimetable(selectedSectionId);
    }
  }, [selectedSectionId]);

  const handleCellSelect = (cell: TimetableGridCell) => {
    setActiveCell(cell);
    setNewDay(cell.day);
    setNewStartPeriod(cell.start_period);
    setConflictError(null);
    setSuccessMsg(null);
  };

  const handleSaveEdit = async () => {
    if (!activeCell) return;
    setSaving(true);
    setConflictError(null);
    setSuccessMsg(null);

    try {
      const res = await timetableApi.editTimetableEntry(activeCell.entry_id, {
        day: Number(newDay),
        start_period: Number(newStartPeriod),
        laboratory_id: activeCell.laboratory_id,
      });

      if (res.success) {
        setSuccessMsg('Successfully moved entry! Hard constraints revalidated.');
        await refreshTimetable(selectedSectionId);
        setTimeout(() => {
          setActiveCell(null);
          setSuccessMsg(null);
        }, 1200);
      }
    } catch (err: any) {
      // Catch HTTP 409 Conflict
      if (err.response && err.response.status === 409) {
        const detail = err.response.data.detail;
        setConflictError({
          message: detail.message || 'Hard constraint conflict detected!',
          details: detail.conflict_details || ['Conflict detected by independent validator.'],
        });
      } else {
        setConflictError({
          message: err.message || 'Failed to update entry',
          details: [],
        });
      }
    } finally {
      setSaving(false);
    }
  };

  const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];

  return (
    <MainLayout title="Manual Timetable Editor & Conflict Validator">
      <div className="space-y-6">
        {/* Header Directive */}
        <div className="bg-indigo-50 border border-indigo-200/80 rounded-xl p-4 flex items-start space-x-3 text-xs text-indigo-950">
          <Edit3 className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <span className="font-bold">Real-Time Constraint Revalidation Protocol:</span>
            <p className="text-indigo-800 leading-relaxed">
              Click any scheduled session on the grid to adjust its assigned day or period. Every change triggers the backend independent TimetableValidator to check Section clashes (H1), Global Faculty double-bookings (H2), Shared Lab overlaps (H6), and Lunch break restrictions (H12). Conflicting edits are strictly rejected with an <strong>HTTP 409 Conflict</strong> response, leaving the database intact.
            </p>
          </div>
        </div>

        {/* Section Picker */}
        <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <span className="text-xs font-semibold text-slate-700">Select Section to Edit:</span>
            <select
              value={selectedSectionId}
              onChange={(e) => setSelectedSectionId(e.target.value)}
              className="text-xs font-semibold text-slate-800 bg-slate-50 border border-slate-300 rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {sections.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} (Room: {s.fixed_classroom_id})
                </option>
              ))}
            </select>
          </div>

          <span className="text-xs text-slate-400">Click a cell below to edit slot</span>
        </div>

        {/* Interactive Grid */}
        {timetableData && (
          <TimetableGrid
            cells={timetableData.cells}
            selectable={true}
            onCellClick={handleCellSelect}
          />
        )}

        {/* Edit Slide-over / Modal */}
        {activeCell && (
          <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-in fade-in">
            <div className="bg-white w-full max-w-lg rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col">
              {/* Modal Header */}
              <div className="px-6 py-4 bg-slate-900 text-white flex items-center justify-between">
                <div>
                  <h3 className="font-bold text-sm tracking-tight">Adjust Session Slot</h3>
                  <p className="text-xs text-slate-400 font-mono mt-0.5">{activeCell.session_id}</p>
                </div>
                <button
                  onClick={() => setActiveCell(null)}
                  className="p-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white transition-colors"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Modal Body */}
              <div className="p-6 space-y-5 text-xs">
                {/* Session Card Info */}
                <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200/80 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-800 text-sm">{activeCell.subject_name}</span>
                    <span className="font-mono px-2 py-0.5 rounded bg-slate-200 font-bold text-slate-700">
                      {activeCell.subject_code}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-slate-600">
                    <div>Faculty: <strong className="text-slate-800">{activeCell.faculty_name}</strong></div>
                    <div>Section: <strong className="text-slate-800">{activeCell.section_name}</strong></div>
                    <div>Duration: <strong className="text-slate-800">{activeCell.duration} period(s)</strong></div>
                    <div>Room / Lab: <strong className="text-purple-700">{activeCell.laboratory_name || `Room ${activeCell.classroom_name}`}</strong></div>
                  </div>
                </div>

                {/* Conflict Alert Banner */}
                {conflictError && (
                  <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-900 space-y-2 animate-in fade-in">
                    <div className="flex items-center space-x-2 font-bold text-rose-800">
                      <AlertOctagon className="w-4 h-4 text-rose-600 shrink-0" />
                      <span>{conflictError.message}</span>
                    </div>
                    <ul className="list-disc pl-5 space-y-1 text-[11px] text-rose-800">
                      {conflictError.details.map((d, i) => (
                        <li key={i}>{d}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Success Banner */}
                {successMsg && (
                  <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-900 flex items-center space-x-2 animate-in fade-in font-semibold">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    <span>{successMsg}</span>
                  </div>
                )}

                {/* Input Fields */}
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <label className="font-semibold text-slate-700">Target Working Day</label>
                    <select
                      value={newDay}
                      onChange={(e) => setNewDay(Number(e.target.value))}
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium text-slate-800 focus:ring-2 focus:ring-indigo-500"
                    >
                      {DAYS.map((dName, dIdx) => (
                        <option key={dIdx} value={dIdx}>
                          {dName}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label className="font-semibold text-slate-700">Starting Period</label>
                    <select
                      value={newStartPeriod}
                      onChange={(e) => setNewStartPeriod(Number(e.target.value))}
                      className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium text-slate-800 focus:ring-2 focus:ring-indigo-500"
                    >
                      <option value={0}>Period 0 (09:10)</option>
                      <option value={1}>Period 1 (10:00)</option>
                      <option value={2}>Period 2 (10:50)</option>
                      <option value={3} className="text-rose-600 font-bold">
                        Period 3 (LUNCH BREAK — Forbidden)
                      </option>
                      <option value={4}>Period 4 (13:30)</option>
                      <option value={5}>Period 5 (14:20)</option>
                      <option value={6}>Period 6 (15:10)</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Modal Footer */}
              <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex items-center justify-end space-x-3">
                <button
                  onClick={() => setActiveCell(null)}
                  className="px-4 py-2 rounded-lg text-slate-600 hover:text-slate-900 font-medium text-xs"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSaveEdit}
                  disabled={saving}
                  className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-md shadow-indigo-600/30 disabled:opacity-50 transition-all flex items-center space-x-1.5"
                >
                  {saving && <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>}
                  <span>Validate & Save Change</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};

