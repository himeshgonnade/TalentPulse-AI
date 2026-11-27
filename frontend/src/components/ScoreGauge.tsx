import React from 'react';

interface ScoreGaugeProps {
  score: number;
  label?: string;
  size?: 'sm' | 'lg';
}

export const ScoreGauge: React.FC<ScoreGaugeProps> = ({ score, label = 'Match', size = 'lg' }) => {
  const clamped = Math.max(0, Math.min(100, score));
  const color =
    clamped >= 75 ? 'text-emerald-600 border-emerald-200 bg-emerald-50' :
    clamped >= 50 ? 'text-amber-600 border-amber-200 bg-amber-50' :
    'text-rose-600 border-rose-200 bg-rose-50';

  if (size === 'sm') {
    return (
      <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold border ${color}`}>
        {clamped}% {label}
      </span>
    );
  }

  return (
    <div className={`flex flex-col items-center justify-center w-28 h-28 rounded-2xl border-2 ${color}`}>
      <span className="text-3xl font-extrabold tracking-tight">{clamped}%</span>
      <span className="text-xs font-semibold uppercase tracking-wider opacity-80">{label}</span>
    </div>
  );
};

