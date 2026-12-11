import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { TermProvider } from './context/TermContext';
import { DashboardPage } from './pages/DashboardPage';
import { AcademicPage } from './pages/AcademicPage';
import { GeneratorPage } from './pages/GeneratorPage';
import { TimetableViewerPage } from './pages/TimetableViewerPage';
import { ManualEditorPage } from './pages/ManualEditorPage';
import { ReportsPage } from './pages/ReportsPage';

export const App: React.FC = () => {
  return (
    <TermProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/academic" element={<AcademicPage />} />
          <Route path="/generate" element={<GeneratorPage />} />
          <Route path="/timetable" element={<TimetableViewerPage />} />
          <Route path="/editor" element={<ManualEditorPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </TermProvider>
  );
};

export default App;
