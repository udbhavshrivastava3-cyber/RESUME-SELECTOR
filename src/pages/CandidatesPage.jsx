import React, { useEffect, useState, useCallback } from 'react';
import { Users, Loader2, Search, MessageSquarePlus, Trash2 } from 'lucide-react';
import { candidatesApi, interviewsApi } from '../services/api';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { ScoreRing, Chip, EmptyState, recommendationBadge } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

const STATUSES = ['Screening', 'Shortlisted', 'Interview Recommended', 'Interviewed', 'Rejected'];

const statusChip = (status) => {
  switch (status) {
    case 'Shortlisted': return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25';
    case 'Interview Recommended': return 'bg-indigo-500/10 text-indigo-300 border-indigo-500/25';
    case 'Interviewed': return 'bg-cyan-500/10 text-cyan-300 border-cyan-500/25';
    case 'Rejected': return 'bg-rose-500/10 text-rose-300 border-rose-500/25';
    default: return 'bg-amber-500/10 text-amber-300 border-amber-500/25';
  }
};

export const CandidatesPage = ({ onViewInterview, onViewCandidate }) => {
  const { addToast } = useNotifications();
  const [candidates, setCandidates] = useState(null);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [generating, setGenerating] = useState(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const params = {};
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      const data = await candidatesApi.list(params);
      setCandidates(data.candidates || []);
    } catch (err) {
      setError(err.message || 'Could not load candidates.');
    }
  }, [search, statusFilter]);

  useEffect(() => { load(); }, [load]);

  const updateStatus = async (candidate, status) => {
    try {
      await candidatesApi.updateStatus(candidate.id, status);
      addToast(`${candidate.name}: status → ${status}`, 'success');
      load();
    } catch (err) {
      addToast(err.message || 'Could not update status.', 'error');
    }
  };

  const generateInterview = async (candidate) => {
    setGenerating(candidate.id);
    try {
      await interviewsApi.generate(candidate.id);
      addToast(`Interview questions generated for ${candidate.name}.`, 'success');
      onViewInterview?.(candidate.id);
      load();
    } catch (err) {
      addToast(err.message || 'Could not generate interview.', 'error');
    } finally {
      setGenerating(null);
    }
  };

  const removeCandidate = async (candidate) => {
    if (!window.confirm(`Remove "${candidate.name}" from the pipeline?`)) return;
    try {
      await candidatesApi.remove(candidate.id);
      addToast('Candidate removed.', 'success');
      load();
    } catch (err) {
      addToast(err.message || 'Could not remove candidate.', 'error');
    }
  };

  return (
    <>
      <PageHeader title="Candidates" subtitle="Every screened candidate with pipeline status and interview verdicts" />

      <div className="flex flex-wrap items-center gap-3 mb-6">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search candidates…"
            className="w-full bg-dark-card border border-dark-border rounded-xl pl-10 pr-3.5 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="bg-dark-card border border-dark-border rounded-xl px-4 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
        >
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {error && <EmptyState icon={Users} title="Could not load candidates" hint={error} action={<Button onClick={load}>Retry</Button>} />}

      {!error && candidates === null && (
        <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
      )}

      {!error && candidates && candidates.length === 0 && (
        <EmptyState icon={Users} title="No candidates yet." hint="Upload resumes and run screening — candidates appear here automatically." />
      )}

      {!error && candidates && candidates.length > 0 && (
        <div className="space-y-3">
          {candidates.map((c) => (
            <div
              key={c.id}
              className="bg-dark-card border border-dark-border rounded-2xl p-5 flex flex-wrap items-center gap-4 cursor-pointer hover:border-slate-600 transition-colors"
              onClick={() => onViewCandidate?.(c.id)}
            >
              <ScoreRing score={c.match_score} size={56} />

              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <h3 className="font-semibold text-slate-100 truncate">{c.name || 'Unknown'}</h3>
                  <Chip className={statusChip(c.status)}>{c.status || 'Screening'}</Chip>
                  {c.interview_recommendation?.verdict && (
                    <Chip className={recommendationBadge(c.interview_recommendation.verdict)}>
                      Interview: {c.interview_recommendation.verdict}
                    </Chip>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-1 truncate">{c.email || '—'} · {c.role_applied || c.job_title || 'General application'}</p>
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {(c.skills || []).slice(0, 6).map((s) => (
                    <Chip key={s} className="bg-slate-800/60 text-slate-300 border-slate-700">{s}</Chip>
                  ))}
                  {(c.skills || []).length > 6 && (
                    <Chip className="bg-slate-800/40 text-slate-500 border-slate-800">+{(c.skills || []).length - 6}</Chip>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0" onClick={(e) => e.stopPropagation()}>
                <select
                  value={c.status || 'Screening'}
                  onChange={(e) => updateStatus(c, e.target.value)}
                  className="bg-dark-bg border border-dark-border rounded-lg px-2.5 py-1.5 text-xs text-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
                >
                  {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
                <Button
                  size="xs"
                  variant="secondary"
                  icon={MessageSquarePlus}
                  isLoading={generating === c.id}
                  onClick={() => generateInterview(c)}
                >
                  Interview
                </Button>
                <button onClick={() => removeCandidate(c)} title="Remove candidate" className="p-2 rounded-lg text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
};
