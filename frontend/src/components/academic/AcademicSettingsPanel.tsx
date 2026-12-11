import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  Check,
  Clock,
  Coffee,
  Info,
  Layers,
  RotateCcw,
  Save,
  Settings,
  ShieldAlert,
} from 'lucide-react';
import { academicApi } from '../../api/academicApi';
import {
  AcademicTermSettings,
  AcademicTermSettingsUpdate,
  AcademicYear,
  Department,
} from '../../types';
import { useTerm } from '../../context/TermContext';

interface Props {
  academicYears: AcademicYear[];
  departments: Department[];
  onBanner: (banner: { type: 'success' | 'error'; msg: string }) => void;
}

const WEEKDAYS = [
  { idx: 0, label: 'Mon' },
  { idx: 1, label: 'Tue' },
  { idx: 2, label: 'Wed' },
  { idx: 3, label: 'Thu' },
  { idx: 4, label: 'Fri' },
  { idx: 5, label: 'Sat' },
  { idx: 6, label: 'Sun' },
];

function yearLabel(year: number): string {
  if (year === 1) return '1st Year';
  if (year === 2) return '2nd Year';
  if (year === 3) return '3rd Year';
  return `${year}th Year`;
}

function parseHHMM(val: string): number | null {
  const m = /^(\d{1,2}):(\d{2})$/.exec((val || '').trim());
  if (!m) return null;
  const h = Number(m[1]);
  const min = Number(m[2]);
  if (h < 0 || h > 23 || min < 0 || min > 59) return null;
  return h * 60 + min;
}

function fmt12h(totalMins: number): string {
  const h24 = Math.floor(totalMins / 60) % 24;
  const m = totalMins % 60;
  const period = h24 >= 12 ? 'PM' : 'AM';
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${h12}:${String(m).padStart(2, '0')} ${period}`;
}

export const AcademicSettingsPanel: React.FC<Props> = ({
  academicYears,
  departments,
  onBanner,
}) => {
  const { terms, selectedTerm, setSelectedTerm, formatTermLabel } = useTerm();

  const [savedSettings, setSavedSettings] = useState<AcademicTermSettings | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Editable form state
  const [workingDays, setWorkingDays] = useState<number[]>([0, 1, 2, 3, 4, 5]);
  const [periodsPerDay, setPeriodsPerDay] = useState<number>(6);
  const [periodDuration, setPeriodDuration] = useState<number>(50);
  const [startTime, setStartTime] = useState<string>('09:50');
  const [endTime, setEndTime] = useState<string>('15:40');
  const [lunchAfter, setLunchAfter] = useState<number>(3);
  const [lunchDuration, setLunchDuration] = useState<number>(50);
  const [reservedActivity, setReservedActivity] = useState<number>(6);

  const applyServerToForm = (s: AcademicTermSettings) => {
    setWorkingDays(s.working_days);
    setPeriodsPerDay(s.teaching_periods_per_day);
    setPeriodDuration(s.period_duration_minutes);
    setStartTime(s.college_start_time);
    setEndTime(s.college_end_time);
    setLunchAfter(s.lunch_after_period);
    setLunchDuration(s.lunch_duration_minutes);
    setReservedActivity(s.reserved_activity_periods);
    setFormError(null);
  };

  useEffect(() => {
    if (!selectedTerm) {
      setSavedSettings(null);
      return;
    }
    let active = true;
    setLoading(true);
    setFormError(null);
    academicApi
      .getTermSettings(selectedTerm)
      .then((res) => {
        if (!active) return;
        setSavedSettings(res);
        applyServerToForm(res);
      })
      .catch((err) => {
        if (!active) return;
        setFormError(err?.response?.data?.detail || 'Failed to load term settings.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedTerm]);

  const deptById = useMemo(() => {
    const map = new Map<string, Department>();
    departments.forEach((d) => map.set(d.id, d));
    return map;
  }, [departments]);

  const matchingYears = useMemo(
    () => academicYears.filter((ay) => !selectedTerm || ay.academic_term === selectedTerm),
    [academicYears, selectedTerm]
  );

  // Live dynamic calculations
  const calc = useMemo(() => {
    const startM = parseHHMM(startTime);
    const endM = parseHHMM(endTime);
    const effectiveLunch = lunchAfter > 0 ? Math.max(0, lunchDuration) : 0;
    const reqMins = Math.max(0, periodsPerDay) * Math.max(0, periodDuration) + effectiveLunch;
    const availMins = startM !== null && endM !== null ? endM - startM : 0;
    const remMins = availMins - reqMins;
    const totalWeekly = workingDays.length * Math.max(0, periodsPerDay);
    const availableAcademic = totalWeekly - Math.max(0, reservedActivity);

    const slots: { kind: 'TEACHING' | 'LUNCH'; label: string; range: string }[] = [];
    if (startM !== null && periodsPerDay > 0 && periodDuration > 0) {
      let cursor = startM;
      for (let p = 1; p <= periodsPerDay; p += 1) {
        const pEnd = cursor + periodDuration;
        slots.push({
          kind: 'TEACHING',
          label: `P${p}`,
          range: `${fmt12h(cursor)} – ${fmt12h(pEnd)}`,
        });
        cursor = pEnd;
        if (lunchAfter > 0 && p === lunchAfter && effectiveLunch > 0) {
          const lEnd = cursor + effectiveLunch;
          slots.push({
            kind: 'LUNCH',
            label: 'Lunch',
            range: `${fmt12h(cursor)} – ${fmt12h(lEnd)}`,
          });
          cursor = lEnd;
        }
      }
    }

    return {
      startM,
      endM,
      reqMins,
      availMins,
      remMins,
      totalWeekly,
      availableAcademic,
      slots,
    };
  }, [workingDays, periodsPerDay, periodDuration, startTime, endTime, lunchAfter, lunchDuration, reservedActivity]);

  const isDirty = useMemo(() => {
    if (!savedSettings) return false;
    return (
      JSON.stringify([...workingDays].sort()) !== JSON.stringify([...savedSettings.working_days].sort()) ||
      periodsPerDay !== savedSettings.teaching_periods_per_day ||
      periodDuration !== savedSettings.period_duration_minutes ||
      startTime !== savedSettings.college_start_time ||
      endTime !== savedSettings.college_end_time ||
      lunchAfter !== savedSettings.lunch_after_period ||
      lunchDuration !== savedSettings.lunch_duration_minutes ||
      reservedActivity !== savedSettings.reserved_activity_periods
    );
  }, [
    savedSettings,
    workingDays,
    periodsPerDay,
    periodDuration,
    startTime,
    endTime,
    lunchAfter,
    lunchDuration,
    reservedActivity,
  ]);

  const toggleDay = (idx: number) => {
    setWorkingDays((prev) => {
      if (prev.includes(idx)) {
        return prev.filter((d) => d !== idx);
      }
      return [...prev, idx].sort((a, b) => a - b);
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTerm) return;
    setFormError(null);

    if (workingDays.length === 0) {
      setFormError('Select at least one working day.');
      return;
    }
    if (calc.startM === null || calc.endM === null || calc.endM <= calc.startM) {
      setFormError('College end time must be after college start time.');
      return;
    }
    if (calc.reqMins > calc.availMins) {
      setFormError(
        `Configured teaching periods and lunch (${calc.reqMins} mins) exceed operating hours (${calc.availMins} mins) by ${calc.reqMins - calc.availMins} mins.`
      );
      return;
    }
    if (reservedActivity < 0 || reservedActivity > calc.totalWeekly) {
      setFormError(
        `Reserved activity periods (${reservedActivity}) must be between 0 and ${calc.totalWeekly}.`
      );
      return;
    }

    const payload: AcademicTermSettingsUpdate = {
      working_days: [...workingDays].sort((a, b) => a - b),
      teaching_periods_per_day: periodsPerDay,
      period_duration_minutes: periodDuration,
      college_start_time: startTime,
      college_end_time: endTime,
      lunch_after_period: lunchAfter,
      lunch_duration_minutes: lunchAfter > 0 ? lunchDuration : 0,
      reserved_activity_periods: reservedActivity,
    };

    setSaving(true);
    try {
      const updated = await academicApi.updateTermSettings(selectedTerm, payload);
      setSavedSettings(updated);
      applyServerToForm(updated);
      onBanner({ type: 'success', msg: `Saved academic settings for ${formatTermLabel(selectedTerm)}.` });
    } catch (err: any) {
      const msg = err?.response?.data?.detail || 'Failed to save academic settings.';
      setFormError(msg);
      onBanner({ type: 'error', msg });
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = () => {
    if (savedSettings) applyServerToForm(savedSettings);
  };

  return (
    <form
      onSubmit={handleSave}
      className="bg-white border border-[#E2E8F0] rounded-xl p-4 sm:p-5 space-y-3.5"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
            <Settings className="w-[18px] h-[18px]" />
          </div>
          <div>
            <h2 className="text-[16px] font-bold text-[#18181B] leading-tight">
              Academic Settings
            </h2>
            <p className="text-[12.5px] text-[#52525B]">
              Configure working days, teaching periods, college timings, and weekly activity budgets.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={handleCancel}
            disabled={!isDirty || saving}
            className="h-8 inline-flex items-center gap-1.5 px-3 rounded-lg border border-[#E2E8F0] bg-white hover:bg-slate-50 text-[#18181B] text-[12.5px] font-medium disabled:opacity-45 transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5 text-[#52525B]" />
            <span>Cancel</span>
          </button>
          <button
            type="submit"
            disabled={saving || loading || !selectedTerm}
            className="h-8 inline-flex items-center gap-1.5 px-3.5 rounded-lg bg-[#6366F1] hover:bg-[#4F46E5] text-white text-[12.5px] font-semibold disabled:opacity-50 transition-colors"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? 'Saving...' : 'Save Settings'}</span>
          </button>
        </div>
      </div>

      {/* Confirmed Timetable Protection / Validation Messages */}
      {formError && (
        <div className="p-2.5 rounded-lg bg-[#FEF2F2] border border-red-200 text-red-700 text-[12px] font-medium flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{formError}</span>
        </div>
      )}

      {savedSettings?.has_confirmed_timetables && (
        <div className="px-3 py-2 rounded-lg bg-[#FFFBEB] border border-amber-200/80 text-amber-900 text-[12px] flex items-start gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Confirmed timetables exist for this term</span>{' '}
            ({savedSettings.working_days.length}-day, {savedSettings.time_grid.periods_per_day}-slot grid
            {!savedSettings.timings_persisted ? '; historical clock timings were not stored' : ''}).
            Incompatible grid changes are blocked unless you select another term or regenerate confirmed schedules.
          </div>
        </div>
      )}

      {/* Row 1: 5 Compact Configuration Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {/* 1. Academic Term */}
        <div className="border border-[#E2E8F0] rounded-xl p-3 space-y-2">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
              <Calendar className="w-3.5 h-3.5" />
            </div>
            <span className="text-[12.5px] font-semibold text-[#18181B]">Academic Term</span>
          </div>
          <select
            value={selectedTerm}
            onChange={(e) => setSelectedTerm(e.target.value)}
            disabled={terms.length === 0}
            aria-label="Academic Term"
            className="w-full h-8 px-2 rounded-lg border border-[#E2E8F0] bg-white text-[12px] font-medium text-[#18181B]"
          >
            {terms.length === 0 ? (
              <option value="">No terms</option>
            ) : (
              terms.map((t) => (
                <option key={t} value={t}>
                  {formatTermLabel(t)}
                </option>
              ))
            )}
          </select>
        </div>

        {/* 2. Working Days */}
        <div className="border border-[#E2E8F0] rounded-xl p-3 space-y-2 lg:col-span-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
                <Calendar className="w-3.5 h-3.5" />
              </div>
              <span className="text-[12.5px] font-semibold text-[#18181B]">Working Days</span>
            </div>
            <span className="text-[11px] font-medium text-[#52525B]">
              {workingDays.length} day{workingDays.length === 1 ? '' : 's'}/wk
            </span>
          </div>
          <div className="flex flex-wrap gap-1">
            {WEEKDAYS.map((day) => {
              const active = workingDays.includes(day.idx);
              return (
                <button
                  key={day.idx}
                  type="button"
                  onClick={() => toggleDay(day.idx)}
                  aria-pressed={active}
                  className={`inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11.5px] font-semibold transition-colors ${
                    active
                      ? 'bg-[#EEF2FF] text-[#4F46E5] border border-[#6366F1]/30'
                      : 'bg-slate-50 text-[#71717A] border border-[#E2E8F0] hover:text-[#18181B]'
                  }`}
                >
                  {active && <Check className="w-3 h-3" />}
                  <span>{day.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* 3. Periods Per Day */}
        <div className="border border-[#E2E8F0] rounded-xl p-3 space-y-2">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
              <Layers className="w-3.5 h-3.5" />
            </div>
            <span className="text-[12.5px] font-semibold text-[#18181B]">Periods Per Day</span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              max={12}
              value={periodsPerDay}
              onChange={(e) => {
                const v = Math.max(1, Math.min(12, Number(e.target.value) || 1));
                setPeriodsPerDay(v);
                if (lunchAfter > v) setLunchAfter(v);
              }}
              aria-label="Teaching periods per day"
              className="w-20 h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-semibold text-[#18181B]"
            />
            <span className="text-[11.5px] text-[#52525B]">teaching</span>
          </div>
        </div>

        {/* 4. Period Duration */}
        <div className="border border-[#E2E8F0] rounded-xl p-3 space-y-2">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
              <Clock className="w-3.5 h-3.5" />
            </div>
            <span className="text-[12.5px] font-semibold text-[#18181B]">Period Duration</span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={15}
              max={120}
              value={periodDuration}
              onChange={(e) => setPeriodDuration(Math.max(15, Math.min(120, Number(e.target.value) || 15)))}
              aria-label="Period duration in minutes"
              className="w-20 h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-semibold text-[#18181B]"
            />
            <span className="text-[11.5px] text-[#52525B]">minutes</span>
          </div>
        </div>
      </div>

      {/* Row 2: Teaching Schedule & Budget + Calculated Timing Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">
        {/* Left: College Hours, Lunch Break, Activity Budget */}
        <div className="lg:col-span-5 border border-[#E2E8F0] rounded-xl p-3.5 space-y-3">
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                College Start Time
              </label>
              <input
                type="time"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-medium text-[#18181B]"
              />
            </div>
            <div>
              <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                College End Time
              </label>
              <input
                type="time"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-medium text-[#18181B]"
              />
            </div>
            <div>
              <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                Lunch Break After
              </label>
              <select
                value={lunchAfter}
                onChange={(e) => setLunchAfter(Number(e.target.value))}
                className="w-full h-8 px-2 rounded-lg border border-[#E2E8F0] bg-white text-[12.5px] font-medium text-[#18181B]"
              >
                <option value={0}>No lunch break</option>
                {Array.from({ length: periodsPerDay }, (_, i) => i + 1).map((p) => (
                  <option key={p} value={p}>
                    After Period {p}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                Lunch Duration (min)
              </label>
              <input
                type="number"
                min={0}
                max={180}
                disabled={lunchAfter === 0}
                value={lunchAfter === 0 ? 0 : lunchDuration}
                onChange={(e) => setLunchDuration(Math.max(0, Number(e.target.value) || 0))}
                className="w-full h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-medium text-[#18181B] disabled:bg-slate-50 disabled:text-[#71717A]"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[11.5px] font-semibold text-[#18181B] mb-1">
                Reserved Weekly Activity Periods
              </label>
              <div className="flex items-center gap-2.5">
                <input
                  type="number"
                  min={0}
                  max={calc.totalWeekly}
                  value={reservedActivity}
                  onChange={(e) => setReservedActivity(Math.max(0, Number(e.target.value) || 0))}
                  className="w-24 h-8 px-2.5 rounded-lg border border-[#E2E8F0] text-[12.5px] font-semibold text-[#18181B]"
                />
                <span className="text-[11.5px] text-[#52525B]">
                  out of {calc.totalWeekly} total weekly periods
                </span>
              </div>
            </div>
          </div>

          {/* 3 Compact Capacity Pills */}
          <div className="grid grid-cols-3 gap-2 pt-1 border-t border-[#E2E8F0]">
            <div className="rounded-lg bg-[#EEF2FF]/60 px-2.5 py-1.5">
              <div className="text-[10.5px] text-[#52525B]">Total Weekly</div>
              <div className="text-[15px] font-bold text-[#18181B]">{calc.totalWeekly}</div>
            </div>
            <div className="rounded-lg bg-[#FFFBEB] px-2.5 py-1.5">
              <div className="text-[10.5px] text-[#52525B]">Activity</div>
              <div className="text-[15px] font-bold text-[#18181B]">{reservedActivity}</div>
            </div>
            <div className="rounded-lg bg-[#ECFDF5] px-2.5 py-1.5">
              <div className="text-[10.5px] text-[#52525B]">Academic</div>
              <div
                className={`text-[15px] font-bold ${
                  calc.availableAcademic < 0 ? 'text-red-600' : 'text-emerald-700'
                }`}
              >
                {calc.availableAcademic}
              </div>
            </div>
          </div>
        </div>

        {/* Right: Calculated Teaching Schedule Preview */}
        <div className="lg:col-span-7 border border-[#E2E8F0] rounded-xl p-3.5 flex flex-col justify-between space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Coffee className="w-4 h-4 text-[#4F46E5]" />
              <span className="text-[13px] font-semibold text-[#18181B]">
                Calculated Teaching Schedule Preview
              </span>
            </div>
            <span
              className={`text-[11.5px] font-medium ${
                calc.remMins < 0 ? 'text-red-600' : 'text-[#52525B]'
              }`}
            >
              {calc.remMins < 0
                ? `Exceeds operating hours by ${Math.abs(calc.remMins)} min`
                : `Required: ${calc.reqMins} min · Unused: ${calc.remMins} min`}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
            {calc.slots.map((slot, i) => (
              <div
                key={`${slot.label}-${i}`}
                className={`rounded-lg px-2.5 py-2 border text-[11.5px] ${
                  slot.kind === 'LUNCH'
                    ? 'bg-[#FFFBEB]/80 border-amber-200/80 text-amber-900'
                    : 'bg-[#F8FAFC] border-[#E2E8F0] text-[#18181B]'
                }`}
              >
                <div className="font-semibold leading-tight">{slot.label}</div>
                <div className="text-[11px] text-[#52525B] mt-0.5 tabular-nums">
                  {slot.range}
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-1.5 text-[11px] text-[#52525B] pt-1 border-t border-[#E2E8F0]">
            <Info className="w-3.5 h-3.5 text-[#4F46E5] shrink-0" />
            <span>
              Lunch is excluded from teaching periods. Timings are calculated automatically from college start time and durations.
            </span>
          </div>
        </div>
      </div>

      {/* Row 3: Persisted Academic Year Offerings */}
      <div className="border border-[#E2E8F0] rounded-xl px-3.5 py-2.5 flex flex-wrap items-center gap-2">
        <span className="text-[12px] font-semibold text-[#18181B] mr-1">
          Academic Year Offerings ({matchingYears.length}):
        </span>
        {matchingYears.length === 0 ? (
          <span className="text-[12px] text-[#71717A]">No academic year records found.</span>
        ) : (
          matchingYears.map((ay) => {
            const dept = deptById.get(ay.department_id);
            return (
              <span
                key={ay.id}
                className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#EEF2FF]/70 text-[12px] font-medium text-[#18181B]"
              >
                <span>
                  {dept ? dept.code : ay.department_id} · {yearLabel(ay.year_number)} · Semester {ay.semester}
                </span>
                {ay.regulation && (
                  <span className="text-[11px] text-[#4F46E5] font-semibold">{ay.regulation}</span>
                )}
              </span>
            );
          })
        )}
      </div>
    </form>
  );
};
