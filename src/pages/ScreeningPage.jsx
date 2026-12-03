import React, { useEffect, useState, useCallback } from 'react';
import { Filter, Loader2, Play, Trophy, Sparkles, User } from 'lucide-react';
import { jobsApi, screeningApi } from '../services/api';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { ScoreRing, Chip, EmptyState, recommendationBadge } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

export const ScreeningPage = ({ initialJobId, onViewInterview, onViewCandidate }) => {
  const { addToast } = useNotifications();
  const [jobs, setJobs] = useState(null);
  const [jobId, setJobId] = useState(initialJobId || '');
  const [ranking, setRanking] = useState(null);
  const [running, setRunning] = useState(false);
  const [loadingRanking, setLoadingRanking] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (initialJobId) setJobId(initialJobId);
  }, [initialJobId]);

  useEffect(() => {
    (async () => {
      try {
        const data = await jobsApi.list({ limit: 100 });
        setJobs(data.jobs || []);
      } catch (err) {
        setError(err.message || 'Could not load jobs.');
      }
    })();
  }, []);

  const loadRanking = useCallback(async (id) => {
    if (!id) return;
    setLoadingRanking(true);
    setError(null);
    try {
      const data = await screeningApi.ranking(id);
      setRanking(data.ranking || []);
    } catch (err) {
      setRanking([]);
      setError(err.message || 'Could not load ranking.');
    } finally {
      setLoadingRanking(false);
    }
  }, []);

  useEffect(() => { if (jobId) loadRanking(jobId); }, [jobId, loadRanking]);

  const runScreening = async () => {
    if (!jobId) return;
    setRunning(true);
    try {
      const data = await screeningApi.runForJob(jobId);
      setRanking(data.ranking || []);
      addToast(`Screened ${data.screened} candidate${data.screened === 1 ? '' : 's'}.`, 'success');
    } catch (err) {
      addToast(err.message || 'Screening failed.', 'error');
    } finally {
      setRunning(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Screening"
        subtitle="Hybrid ML scoring: semantic similarity + skills + experience + education + projects"
        actions={
          <Button icon={Play} isLoading={running} disabled={!jobId} onClick={runScreening}>
            {running ? 'Screening…' : 'Run Screening'}
          </Button>
        }
      />

      {jobs === null ? (
        <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
      ) : jobs.length === 0 ? (
        <EmptyState icon={Filter} title="No jobs to screen against." hint="Create a job first, then upload resumes, then run screening." />
      ) : (
        <>
          <div className="flex items-center gap-3 mb-6">
            <select
              value={jobId}
              onChange={(e) => setJobId(e.target.value)}
              className="bg-dark-card border border-dark-border rounded-xl px-4 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 min-w-[280px]"
            >
              <option value="">Select a job…</option>
              {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
            </select>
            {jobId && ranking && (
              <span className="text-xs text-slate-500">{ranking.length} candidate{ranking.length === 1 ? '' : 's'} ranked</span>
            )}
          </div>

          {error && <EmptyState icon={Filter} title="Could not load ranking" hint={error} action={<Button onClick={() => loadRanking(jobId)}>Retry</Button>} />}

          {!error && jobId && loadingRanking && (
            <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
          )}

          {!error && jobId && !loadingRanking && ranking && ranking.length === 0 && (
            <EmptyState
              icon={Filter}
              title="No screening results for this job yet."
              hint="Upload resumes first, then click Run Screening to score every candidate."
              action={<Button icon={Play} isLoading={running} onClick={runScreening}>Run Screening</Button>}
            />
          )}

          {!error && !loadingRanking && ranking && ranking.length > 0 && (
            <div className="space-y-3">
              {ranking.map((r) => {
                const scores = r.scores || {};
                const breakdown = r.breakdown || {};
                const skills = r.skills || {};
                return (
                  <div key={r.id} className="bg-dark-card border border-dark-border rounded-2xl p-5">
                    <div className="flex items-start gap-4">
                      {/* Rank badge */}
                      <div className="w-9 h-9 shrink-0 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center font-bold text-sm text-white shadow-glow-sm">
                        #{r.rank ?? '—'}
                      </div>

                      <ScoreRing score={scores.overall} size={64} />

                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0">
                            <h3 className="font-semibold text-slate-100 truncate">{r.candidate_name || 'Unknown'}</h3>
                            <p className="text-xs text-slate-500 mt-0.5">Resume screened against this job · {r.engine || 'hybrid-ml'}</p>
                          </div>
                          <Chip className={`shrink-0 ${recommendationBadge(r.recommendation)}`}>{r.recommendation || '—'}</Chip>
                        </div>

                        {/* Sub-scores */}
                        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mt-4">
                          {[
                            ['Semantic', scores.semantic],
                            ['Skills', breakdown.skillsMatch ?? scores.skill],
                            ['Experience', breakdown.experienceMatch ?? scores.experience],
                            ['Education', breakdown.educationMatch ?? scores.education],
                            ['Projects', breakdown.projectRelevance ?? scores.project],
                            ['Keywords', breakdown.keywordMatch ?? scores.keyword],
                          ].map(([label, val]) => (
                            <div key={label} className="bg-dark-bg border border-dark-border rounded-xl px-3 py-2">
                              <p className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</p>
                              <p className={`text-sm font-bold ${scoreColorOf(val)}`}>{val != null ? Math.round(val) : '—'}</p>
                            </div>
                          ))}
                        </div>

                        {/* Skill match */}
                        <div className="flex flex-wrap gap-1.5 mt-4">
                          {(skills.matched || []).map((s) => (
                            <Chip key={s} className="bg-emerald-500/10 text-emerald-300 border-emerald-500/25">✓ {s}</Chip>
                          ))}
                          {(skills.missing || []).map((s) => (
                            <Chip key={s} className="bg-rose-500/10 text-rose-300 border-rose-500/25">✗ {s}</Chip>
                          ))}
                          {(skills.additional || []).slice(0, 4).map((s) => (
                            <Chip key={s} className="bg-slate-800/60 text-slate-400 border-slate-700">+{s}</Chip>
                          ))}
                          {(skills.additional || []).length > 4 && (
                            <Chip className="bg-slate-800/40 text-slate-500 border-slate-800">+{(skills.additional || []).length - 4} more</Chip>
                          )}
                        </div>

                        {r.explainable_reasoning?.length > 0 && (
                          <div className="mt-3 space-y-1">
                            {r.explainable_reasoning.slice(0, 2).map((e, i) => (
                              <p key={i} className="text-xs text-slate-500">
                                <span className={e.type === 'positive' ? 'text-emerald-400' : 'text-amber-400'}>{e.type === 'positive' ? '▲' : '▼'}</span>{' '}
                                <span className="text-slate-400 font-medium">{e.title}:</span> {e.description}
                              </p>
                            ))}
                          </div>
                        )}

                        {onViewInterview && (
                          <button
                            onClick={() => onViewInterview(r.candidate_id)}
                            className="mt-4 inline-flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 font-medium"
                          >
                            <Sparkles className="w-3.5 h-3.5" /> Generate AI interview questions
                          </button>
                        )}
                        {onViewCandidate && r.candidate_id && (
                          <button
                            onClick={() => onViewCandidate(r.candidate_id)}
                            className="mt-2 ml-4 inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 font-medium"
                          >
                            <User className="w-3.5 h-3.5" /> View candidate details
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}
    </>
  );
};

// local helper to avoid circular import noise
function scoreColorOf(val) {
  if (val == null) return 'text-slate-400';
  if (val >= 90) return 'text-emerald-400';
  if (val >= 80) return 'text-indigo-400';
  if (val >= 70) return 'text-amber-400';
  return 'text-rose-400';
}
