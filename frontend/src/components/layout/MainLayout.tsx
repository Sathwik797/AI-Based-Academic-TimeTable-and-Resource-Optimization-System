import React from 'react';
import { Navbar } from './Navbar';

interface MainLayoutProps {
  title?: string;
  children: React.ReactNode;
}

export const MainLayout: React.FC<MainLayoutProps> = ({ children }) => {
  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-[#27272A] font-sans">
      <Navbar />
      <main className="flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-6 py-3.5 min-w-0">
        {children}
      </main>
    </div>
  );
};
