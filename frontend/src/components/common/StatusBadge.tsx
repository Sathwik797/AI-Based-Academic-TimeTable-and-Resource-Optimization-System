import React from 'react';

interface StatusBadgeProps {
  status: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  const getBadgeStyle = () => {
    switch (status.toUpperCase()) {
      case 'OPTIMAL':
        return 'bg-[#10B981]/10 text-[#047857] border-[#10B981]/30';
      case 'FEASIBLE':
        return 'bg-[#4F46E5]/10 text-[#4338CA] border-[#4F46E5]/30';
      case 'INFEASIBLE':
        return 'bg-[#EF4444]/10 text-[#B91C1C] border-[#EF4444]/30';
      case 'MODEL_INVALID':
        return 'bg-[#F59E0B]/10 text-[#B45309] border-[#F59E0B]/30';
      default:
        return 'bg-slate-100 text-[#64748B] border-slate-200';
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
