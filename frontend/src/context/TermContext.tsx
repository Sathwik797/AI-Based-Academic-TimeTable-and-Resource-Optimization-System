import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { academicApi } from '../api/academicApi';
import { AcademicYear } from '../types';

const TERM_STORAGE_KEY = 'tt_selected_academic_term';

interface TermContextValue {
  academicYears: AcademicYear[];
  terms: string[];
  selectedTerm: string;
  setSelectedTerm: (term: string) => void;
  loadingTerms: boolean;
  termsError: string | null;
  formatTermLabel: (term: string) => string;
}

const TermContext = createContext<TermContextValue | undefined>(undefined);

export function formatAcademicTermLabel(term: string): string {
  if (!term) return 'No term selected';
  const match = term.trim().match(/^(\d{4})\s*[-–]\s*(\d{2,4})\s*[|·]?\s*(ODD|EVEN)$/i);
  if (match) {
    const startYear = match[1];
    const endYearRaw = match[2];
    const endYear = endYearRaw.length === 2 ? `${startYear.slice(0, 2)}${endYearRaw}` : endYearRaw;
    const semType = match[3].toUpperCase() === 'ODD' ? 'Odd Semester' : 'Even Semester';
    return `${startYear}–${endYear} · ${semType}`;
  }
  return term;
}

export const TermProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [academicYears, setAcademicYears] = useState<AcademicYear[]>([]);
  const [selectedTerm, setSelectedTermState] = useState<string>(() => {
    try {
      return localStorage.getItem(TERM_STORAGE_KEY) || '';
    } catch {
      return '';
    }
  });
  const [loadingTerms, setLoadingTerms] = useState(true);
  const [termsError, setTermsError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoadingTerms(true);
    academicApi
      .getAcademicYears()
      .then((years) => {
        if (!active) return;
        setAcademicYears(years);
        setTermsError(null);
        const availableTerms = Array.from(
          new Set(years.map((y) => y.academic_term).filter(Boolean))
        ).sort();
        setSelectedTermState((prev) => {
          if (prev && availableTerms.includes(prev)) return prev;
          const next = availableTerms[0] || '';
          try {
            if (next) localStorage.setItem(TERM_STORAGE_KEY, next);
          } catch {
            // Ignore storage errors
          }
          return next;
        });
      })
      .catch(() => {
        if (!active) return;
        setTermsError('Unable to load academic terms');
      })
      .finally(() => {
        if (active) setLoadingTerms(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const terms = useMemo(
    () => Array.from(new Set(academicYears.map((y) => y.academic_term).filter(Boolean))).sort(),
    [academicYears]
  );

  const setSelectedTerm = (term: string) => {
    setSelectedTermState(term);
    try {
      localStorage.setItem(TERM_STORAGE_KEY, term);
    } catch {
      // Ignore storage errors
    }
  };

  const value = useMemo<TermContextValue>(
    () => ({
      academicYears,
      terms,
      selectedTerm,
      setSelectedTerm,
      loadingTerms,
      termsError,
      formatTermLabel: formatAcademicTermLabel,
    }),
    [academicYears, terms, selectedTerm, loadingTerms, termsError]
  );

  return <TermContext.Provider value={value}>{children}</TermContext.Provider>;
};

export function useTerm(): TermContextValue {
  const ctx = useContext(TermContext);
  if (!ctx) {
    throw new Error('useTerm must be used within a TermProvider');
  }
  return ctx;
}
