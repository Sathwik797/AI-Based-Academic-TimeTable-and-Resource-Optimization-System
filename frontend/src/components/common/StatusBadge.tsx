import React from 'react';

interface StatusBadgeProps {
  status: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  const getBadgeStyle = () => {
    switch (status.toUpperCase()) {
      case 'OPTIMAL':
        return 'bg-emerald-100 text-emerald-800 border-emerald-300';
      case 'FEASIBLE':
        return 'bg-blue-100 text-blue-800 border-blue-300';
      case 'INFEASIBLE':
        return 'bg-rose-100 text-rose-800 border-rose-300';
      case 'MODEL_INVALID':
        return 'bg-amber-100 text-amber-800 border-amber-300';
      default:
        return 'bg-slate-100 text-slate-800 border-slate-300';
    }
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${getBadgeStyle()}`}
    >
      {status}
    </span>
  );
};

