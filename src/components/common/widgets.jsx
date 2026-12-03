import React from 'react';

// Static class maps so Tailwind can see every class at build time.
const ACCENT_BOX = {
  indigo: 'bg-indigo-500/10 border-indigo-500/20',
  cyan: 'bg-cyan-500/10 border-cyan-500/20',
  violet: 'bg-violet-500/10 border-violet-500/20',
  emerald: 'bg-emerald-500/10 border-emerald-500/20',
  amber: 'bg-amber-500/10 border-amber-500/20',
  rose: 'bg-rose-500/10 border-rose-500/20',
};
const ACCENT_ICON = {
  indigo: 'text-indigo-400',
  cyan: 'text-cyan-400',
  violet: 'text-violet-400',
  emerald: 'text-emerald-400',
  amber: 'text-amber-400',
  rose: 'text-rose-400',
};

// ---------- score color helpers ----------
export const scoreColor = (score) => {
  if (score >= 90) return 'text-emerald-400';
  if (score >= 80) return 'text-indigo-400';
  if (score >= 70) return 'text-amber-400';
  return 'text-rose-400';
};

export const scoreBgColor = (score) => {
  if (score >= 90) return 'bg-emerald-500';
  if (score >= 80) return 'bg-indigo-500';
  if (score >= 70) return 'bg-amber-500';
  return 'bg-rose-500';
};

export const recommendationBadge = (rec) => {
  const r = (rec || '').toLowerCase();
  if (r.includes('strongly') || r.includes('strong')) return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
  if (r.includes('recommend') || r.includes('interview')) return 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30';
  if (r.includes('review') || r.includes('screening')) return 'bg-amber-500/15 text-amber-300 border-amber-500/30';
  return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
};

// ---------- circular score ----------
export const ScoreRing = ({ score, size = 56, stroke = 5, label }) => {
  const radius = (size - stroke) / 2;
  const circ = 2 * Math.PI * radius;
  const pct = Math.max(0, Math.min(100, score ?? 0));
  const color = pct >= 90 ? '#10b981' : pct >= 80 ? '#6366f1' : pct >= 70 ? '#f59e0b' : '#f43f5e';
  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} stroke="rgba(255,255,255,0.08)" strokeWidth={stroke} fill="none" />
        <circle
          cx={size / 2} cy={size / 2} r={radius} stroke={color} strokeWidth={stroke} fill="none"
          strokeDasharray={circ} strokeDashoffset={circ - (pct / 100) * circ} strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 0.8s ease' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={`font-bold ${scoreColor(pct)}`} style={{ fontSize: size / 3.2 }}>{Math.round(pct)}</span>
        {label && <span className="text-[9px] text-slate-500 uppercase tracking-wide">{label}</span>}
      </div>
    </div>
  );
};

// ---------- dashboard stat card ----------
export const StatCard = ({ icon: Icon, label, value, sub, accent = 'indigo' }) => (
  <div className="bg-dark-card border border-dark-border rounded-2xl p-5 hover:border-slate-600 transition-colors">
    <div className="flex items-start justify-between">
      <div>
        <p className="text-xs text-slate-400 uppercase tracking-wider">{label}</p>
        <p className="text-3xl font-bold text-slate-100 mt-1">{value}</p>
        {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-xl border ${ACCENT_BOX[accent] || ACCENT_BOX.indigo}`}>
          <Icon className={`w-5 h-5 ${ACCENT_ICON[accent] || ACCENT_ICON.indigo}`} />
        </div>
      )}
    </div>
  </div>
);

// ---------- generic small badge ----------
export const Chip = ({ children, className = '' }) => (
  <span className={`inline-flex items-center px-2 py-0.5 rounded-lg text-[11px] font-medium border ${className}`}>
    {children}
  </span>
);

// ---------- empty / error state ----------
export const EmptyState = ({ icon: Icon, title, hint, action }) => (
  <div className="flex flex-col items-center justify-center py-16 text-center">
    {Icon && (
      <div className="p-4 rounded-2xl bg-dark-card border border-dark-border mb-4">
        <Icon className="w-8 h-8 text-slate-500" />
      </div>
    )}
    <p className="text-slate-300 font-medium">{title}</p>
    {hint && <p className="text-sm text-slate-500 mt-1 max-w-sm">{hint}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

// ---------- progress bar ----------
export const ScoreBar = ({ value, max = 100 }) => (
  <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
    <div
      className={`h-full rounded-full ${scoreBgColor((value / max) * 100)}`}
      style={{ width: `${Math.min(100, (value / max) * 100)}%`, transition: 'width 0.6s ease' }}
    />
  </div>
);
