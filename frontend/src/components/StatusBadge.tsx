import React from 'react';
import { ApplicationStatus } from '../types';

const STATUS_STYLES: Record<ApplicationStatus, string> = {
  Applied: 'bg-slate-100 text-slate-700 border-slate-200',
  'Under Review': 'bg-amber-50 text-amber-700 border-amber-200',
  Shortlisted: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  Interview: 'bg-purple-50 text-purple-700 border-purple-200',
  Offered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Rejected: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const StatusBadge: React.FC<{ status: ApplicationStatus | string }> = ({ status }) => {
  const cls = STATUS_STYLES[status as ApplicationStatus] || STATUS_STYLES.Applied;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
      {status}
    </span>
  );
};

