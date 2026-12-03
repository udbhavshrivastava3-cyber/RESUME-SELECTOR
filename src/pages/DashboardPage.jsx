import React, { useEffect, useState, useCallback } from 'react';
import {
  Users, Briefcase, FileText, Gauge, TrendingUp, Loader2, Activity,
  Upload, Play, Award, AlertTriangle,
} from 'lucide-react';
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid,
  BarChart, Bar, Cell, PieChart, Pie, Legend,
} from 'recharts';
import { dashboardApi } from '../services/api';
import { ScoreRing, StatCard, Chip, EmptyState } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';
import { Button } from '../components/common/Button';

const tooltipStyle = {
  backgroundColor: '#131d33',
  border: '1px solid rgba(255,255,255,0.1)',
  borderRadius: 12,
  fontSize: 12,
  color: '#e2e8f0',
};

export const DashboardPage = ({ onNavigate }) => {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);
  const [loadFn, setLoadFn] = useState(0);

  const load = useCallback(async () => {
    try {
      setError(null);
      const data = await dashboardApi.stats();
      setStats(data);
    } catch (err) {
      setError(err.message || 'Could not load stats.');
    }
  }, []);

  useEffect(() => { load(); }, [load, loadFn]);

  if (error) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle="Recruitment pipeline at a glance" />
        <EmptyState
          icon={Gauge}
          title="Dashboard unavailable"
          hint={error}
          action={<Button onClick={() => setLoadFn((n) => n + 1)}>Retry</Button>}
        />
      </>
    );
  }

  if (!stats) {
    return (
      <div className="flex items-center justify-center py-32">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-400" />
      </div>
    );
  }

  const trend = (stats.screeningTrends || []).map((t) => ({
    ...t,
    label: (t.date || '').slice(5), // MM-DD
  }));

  const quickActions = onNavigate ? (
    <div className="flex flex-wrap items-center gap-2">
      <Button size="sm" icon={Upload} onClick={() => onNavigate('resumes')}>Upload Resume</Button>
      <Button size="sm" variant="secondary" icon={Briefcase} onClick={() => onNavigate('jobs')}>New Job</Button>
      <Button size="sm" variant="secondary" icon={Play} onClick={() => onNavigate('screening')}>Run Screening</Button>
    </div>
  ) : null;

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Live recruitment pipeline — all data from the ResumeIQ API" actions={quickActions} />

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 mb-8">
        <StatCard icon={Users} label="Total Candidates" value={stats.totalCandidates ?? 0} sub={`${stats.totalResumes ?? 0} resumes uploaded`} />
        <StatCard icon={Briefcase} label="Total Jobs" value={stats.totalJobs ?? 0} sub={`${stats.resumesScreened ?? 0} screening runs`} accent="cyan" />
        <StatCard icon={FileText} label="Shortlisted" value={stats.shortlistedCount ?? 0} sub={`${stats.interviewsRecommendedCount ?? 0} interview recommendations`} accent="violet" />
        <StatCard icon={Gauge} label="Avg Match Score" value={stats.averageMatchScore != null ? Math.round(stats.averageMatchScore) : 0} sub="across all screened resumes" accent="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 14-day screening trend */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-indigo-400" /> Screening Activity — Last 14 Days
          </h3>
          {trend.length === 0 ? (
            <p className="text-sm text-slate-500 py-10 text-center">
              No screening activity yet — run screening on a job to populate this chart.
            </p>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trend} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gScreened" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#6366f1" stopOpacity={0.45} />
                      <stop offset="100%" stopColor="#6366f1" stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="gShortlisted" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#10b981" stopOpacity={0.4} />
                      <stop offset="100%" stopColor="#10b981" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="label" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: 'rgba(99,102,241,0.3)' }} />
                  <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
                  <Area type="monotone" dataKey="screened" name="Screened" stroke="#6366f1" strokeWidth={2} fill="url(#gScreened)" />
                  <Area type="monotone" dataKey="shortlisted" name="Strongly Recommended" stroke="#10b981" strokeWidth={2} fill="url(#gShortlisted)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Match score distribution */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <Gauge className="w-4 h-4 text-indigo-400" /> Match Score Distribution
          </h3>
          {(stats.matchScoreDistribution || []).every((b) => !b.count) ? (
            <p className="text-sm text-slate-500 py-10 text-center">No screening data yet.</p>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.matchScoreDistribution} margin={{ top: 4, right: 8, left: -22, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                  <XAxis dataKey="range" tick={{ fill: '#64748b', fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                  <Bar dataKey="count" name="Candidates" radius={[6, 6, 0, 0]}>
                    {(stats.matchScoreDistribution || []).map((b) => (
                      <Cell key={b.range} fill={b.color || '#6366f1'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Pipeline status donut */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <Users className="w-4 h-4 text-cyan-400" /> Pipeline Status
          </h3>
          {(stats.statusBreakdown || []).every((s) => !s.value) ? (
            <p className="text-sm text-slate-500 py-10 text-center">No candidates in the pipeline yet.</p>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.statusBreakdown.filter((s) => s.value > 0)}
                    dataKey="value"
                    nameKey="name"
                    innerRadius="55%"
                    outerRadius="82%"
                    paddingAngle={3}
                    stroke="none"
                  >
                    {stats.statusBreakdown.filter((s) => s.value > 0).map((s) => (
                      <Cell key={s.name} fill={s.color || '#6366f1'} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Top skills */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <Award className="w-4 h-4 text-violet-400" /> Top Skills Across Resumes
          </h3>
          {(stats.topSkillsDistribution || []).length === 0 ? (
            <p className="text-sm text-slate-500 py-10 text-center">Upload resumes to see skill distribution.</p>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.topSkillsDistribution} layout="vertical" margin={{ top: 0, right: 16, left: 8, bottom: 0 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="skill" width={110} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                  <Bar dataKey="count" name="Resumes" fill="#8b5cf6" radius={[0, 6, 6, 0]} barSize={14} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Common skill gaps */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" /> Common Skill Gaps
          </h3>
          {(stats.commonSkillGaps || []).length === 0 ? (
            <p className="text-sm text-slate-500 py-10 text-center">Screen candidates to identify recurring skill gaps.</p>
          ) : (
            <div className="space-y-3">
              {(stats.commonSkillGaps || []).map((g) => (
                <div key={g.skill} className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm text-slate-200 truncate">{g.skill}</p>
                    <p className="text-xs text-slate-500">missing from {g.missingCount} candidate{g.missingCount === 1 ? '' : 's'}</p>
                  </div>
                  <Chip className={
                    g.impact === 'High'
                      ? 'bg-rose-500/10 text-rose-300 border-rose-500/25'
                      : 'bg-amber-500/10 text-amber-300 border-amber-500/25'
                  }>
                    {g.impact || 'Medium'} impact
                  </Chip>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent activity */}
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
            <Activity className="w-4 h-4 text-indigo-400" /> Recent Screening Activity
          </h3>
          {(stats.recentActivity || []).length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">No activity yet.</p>
          ) : (
            <div className="divide-y divide-dark-border">
              {stats.recentActivity.map((a, i) => (
                <div key={i} className="flex items-center justify-between py-3 gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <ScoreRing score={a.score} size={38} stroke={4} />
                    <div className="min-w-0">
                      <p className="text-sm text-slate-200 truncate">{a.candidate || 'Unknown candidate'}</p>
                      <p className="text-xs text-slate-500 truncate">{a.job || '—'}{a.at ? ` · ${new Date(a.at).toLocaleString()}` : ''}</p>
                    </div>
                  </div>
                  <Chip className={a.score >= 80
                    ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25'
                    : 'bg-amber-500/10 text-amber-300 border-amber-500/25'}>
                    {a.recommendation || '—'}
                  </Chip>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </>
  );
};
