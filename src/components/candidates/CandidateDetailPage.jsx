import React, { useEffect, useState, useCallback } from 'react';
import {
  ArrowLeft, Loader2, Mail, Phone, MapPin, Briefcase, GraduationCap,
  Award, FolderKanban, Sparkles, MessageSquareText, User,
} from 'lucide-react';
import { candidatesApi, interviewsApi } from '../../services/api';
import { useNotifications } from '../../context/NotificationContext';
import { Button } from '../common/Button';
import { Chip, EmptyState, ScoreRing, recommendationBadge, scoreColor } from '../common/widgets';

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

const diffChip = (d) => {
  switch (d) {
    case 'Hard': return 'bg-rose-500/10 text-rose-300 border-rose-500/25';
    case 'Medium': return 'bg-amber-500/10 text-amber-300 border-amber-500/25';
    default: return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25';
  }
};

const catChip = (cat) => {
  switch (cat) {
    case 'Technical': return 'bg-indigo-500/10 text-indigo-300 border-indigo-500/25';
    case 'Coding': return 'bg-cyan-500/10 text-cyan-300 border-cyan-500/25';
    case 'Project': return 'bg-violet-500/10 text-violet-300 border-violet-500/25';
    case 'Behavioral': return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25';
    case 'Situational': return 'bg-amber-500/10 text-amber-300 border-amber-500/25';
    case 'Skill Gap': return 'bg-rose-500/10 text-rose-300 border-rose-500/25';
    default: return 'bg-slate-800/60 text-slate-300 border-slate-700';
  }
};

export const CandidateDetailPage = ({ candidateId, onNavigate }) => {
  const { addToast } = useNotifications();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(async () => {
    try {
      setError(null);
      const d = await candidatesApi.get(candidateId);
      setData(d);
    } catch (err) {
      setError(err.message || 'Could not load candidate.');
    }
  }, [candidateId]);

  useEffect(() => { load(); }, [load]);

  const updateStatus = async (status) => {
    setUpdatingStatus(true);
    try {
      await candidatesApi.updateStatus(candidateId, status);
      addToast(`Status updated to ${status}.`, 'success');
      load();
    } catch (err) {
      addToast(err.message || 'Could not update status.', 'error');
    } finally {
      setUpdatingStatus(false);
    }
  };

  const generateInterview = async () => {
    setGenerating(true);
    try {
      const res = await interviewsApi.generate(candidateId);
      setData((d) => ({ ...d, interview_recommendation: res.interview_recommendation }));
      addToast('Interview questions generated with AI.', 'success');
    } catch (err) {
      addToast(err.message || 'Could not generate interview.', 'error');
    } finally {
      setGenerating(false);
    }
  };

  if (error) {
    return (
      <EmptyState
        icon={User}
        title="Could not load candidate"
        hint={error}
        action={<Button icon={ArrowLeft} onClick={() => onNavigate('candidates')}>Back to Candidates</Button>}
      />
    );
  }
  if (!data) {
    return <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>;
  }

  const { candidate, screening, interview_recommendation, resume } = data;
  const parsed = resume?.parsed || {};
  const scores = screening?.scores || {};
  const skills = screening?.skills || {};
  const reasoning = screening?.explainable_reasoning || [];

  return (
    <>
      <button
        onClick={() => onNavigate('candidates')}
        className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 mb-4 transition-colors"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Candidates
      </button>

      {/* Header card */}
      <div className="bg-dark-card border border-dark-border rounded-2xl p-6 mb-6 flex flex-wrap items-start gap-5">
        <ScoreRing score={candidate.match_score} size={76} label="match" />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold text-slate-100 tracking-tight">{candidate.name || 'Unknown'}</h1>
            <Chip className={statusChip(candidate.status)}>{candidate.status || 'Screening'}</Chip>
            {interview_recommendation?.verdict && (
              <Chip className={recommendationBadge(interview_recommendation.verdict)}>
                Interview: {interview_recommendation.verdict}
              </Chip>
            )}
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1"><Mail className="w-3.5 h-3.5" />{candidate.email || '—'}</span>
            {candidate.phone && <span className="inline-flex items-center gap-1"><Phone className="w-3.5 h-3.5" />{candidate.phone}</span>}
            {candidate.location && <span className="inline-flex items-center gap-1"><MapPin className="w-3.5 h-3.5" />{candidate.location}</span>}
            {candidate.job_title && <span className="inline-flex items-center gap-1"><Briefcase className="w-3.5 h-3.5" />Applied: {candidate.job_title}</span>}
            {candidate.years_of_experience != null && <span>{candidate.years_of_experience} yrs experience</span>}
          </div>
        </div>
        <div className="flex flex-col items-end gap-2">
          <select
            value={candidate.status || 'Screening'}
            disabled={updatingStatus}
            onChange={(e) => updateStatus(e.target.value)}
            className="bg-dark-bg border border-dark-border rounded-xl px-3 py-2 text-sm text-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
          >
            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <Button size="sm" icon={Sparkles} isLoading={generating} onClick={generateInterview}>
            {interview_recommendation ? 'Regenerate Interview' : 'Generate Interview'}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Screening analysis */}
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
            <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-400" /> Match Analysis
              {screening?.engine && <span className="text-[10px] font-normal text-slate-500 ml-auto">{screening.engine}</span>}
            </h3>
            {screening ? (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-5">
                  {[
                    ['Overall', scores.overall],
                    ['Semantic', scores.semantic],
                    ['Skills', scores.skill],
                    ['Experience', scores.experience],
                    ['Education', scores.education],
                    ['Projects', scores.project],
                  ].map(([label, val]) => (
                    <div key={label} className="bg-dark-bg border border-dark-border rounded-xl px-3 py-2.5">
                      <p className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</p>
                      <p className={`text-lg font-bold ${scoreColor(val ?? 0)}`}>{val != null ? Math.round(val) : '—'}</p>
                    </div>
                  ))}
                </div>

                {/* Skill gap */}
                <div className="mb-5">
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-slate-400 font-medium">Skill Gap</span>
                    <span className="text-slate-300 font-bold">{screening.skill_gap_percent ?? 0}%</span>
                  </div>
                  <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-emerald-500 to-amber-500 rounded-full transition-all"
                      style={{ width: `${Math.min(100, screening.skill_gap_percent ?? 0)}%` }}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <p className="text-[10px] uppercase tracking-wider text-emerald-400 mb-1.5">Matched Skills</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(skills.matched || []).map((s) => (
                        <Chip key={s} className="bg-emerald-500/10 text-emerald-300 border-emerald-500/25">✓ {s}</Chip>
                      ))}
                      {!(skills.matched || []).length && <p className="text-xs text-slate-500">None.</p>}
                    </div>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase tracking-wider text-rose-400 mb-1.5">Missing Skills</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(skills.missing || []).map((s) => (
                        <Chip key={s} className="bg-rose-500/10 text-rose-300 border-rose-500/25">✗ {s}</Chip>
                      ))}
                      {!(skills.missing || []).length && <p className="text-xs text-slate-500">None.</p>}
                    </div>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">Additional Skills</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(skills.additional || []).map((s) => (
                        <Chip key={s} className="bg-slate-800/60 text-slate-400 border-slate-700">{s}</Chip>
                      ))}
                      {!(skills.additional || []).length && <p className="text-xs text-slate-500">None.</p>}
                    </div>
                  </div>
                </div>

                {(screening.strengths || []).length > 0 && (
                  <div className="mt-5">
                    <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-1.5">Strengths</p>
                    <ul className="space-y-1">
                      {screening.strengths.map((s, i) => <li key={i} className="text-xs text-slate-300">• {s}</li>)}
                    </ul>
                  </div>
                )}
                {(screening.weaknesses || []).length > 0 && (
                  <div className="mt-3">
                    <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-1.5">Weaknesses</p>
                    <ul className="space-y-1">
                      {screening.weaknesses.map((w, i) => <li key={i} className="text-xs text-slate-400">• {w}</li>)}
                    </ul>
                  </div>
                )}
              </>
            ) : (
              <p className="text-sm text-slate-500 py-6 text-center">
                This candidate has not been screened yet — run screening for their job.
              </p>
            )}
          </div>

          {/* Explainable reasoning */}
          {reasoning.length > 0 && (
            <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
              <h3 className="text-sm font-semibold text-slate-200 mb-3">Why this score?</h3>
              <div className="space-y-2.5">
                {reasoning.map((r, i) => (
                  <div key={i} className={`rounded-xl px-3.5 py-2.5 border ${
                    r.type === 'positive' ? 'bg-emerald-950/30 border-emerald-500/20'
                    : r.type === 'negative' ? 'bg-rose-950/30 border-rose-500/20'
                    : 'bg-slate-900/40 border-slate-700/50'
                  }`}>
                    <p className="text-xs font-semibold text-slate-200">{r.title}</p>
                    <p className="text-xs text-slate-400 mt-0.5">{r.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Resume sections */}
          {resume && (
            <div className="bg-dark-card border border-dark-border rounded-2xl p-6 space-y-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                  <User className="w-4 h-4 text-indigo-400" /> Resume
                </h3>
                <Chip className="bg-slate-800/60 text-slate-400 border-slate-700 uppercase">{resume.original_name}</Chip>
              </div>

              {parsed.summary && <p className="text-sm text-slate-400 leading-relaxed">{parsed.summary}</p>}

              <div>
                <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-1.5">Skills</p>
                <div className="flex flex-wrap gap-1.5">
                  {(parsed.skills || []).map((s) => (
                    <Chip key={s} className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25">{s}</Chip>
                  ))}
                  {!(parsed.skills || []).length && <p className="text-xs text-slate-500">None detected.</p>}
                </div>
              </div>

              {!!(parsed.experience || []).length && (
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-2">Experience</p>
                  <div className="space-y-2.5">
                    {parsed.experience.map((e, i) => (
                      <div key={i} className="border-l-2 border-indigo-500/40 pl-3.5">
                        <p className="text-sm text-slate-200">{e.title || '—'}{e.company ? ` @ ${e.company}` : ''}</p>
                        {e.duration && <p className="text-xs text-slate-500">{e.duration}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {!!(parsed.education || []).length && (
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-2 flex items-center gap-1">
                    <GraduationCap className="w-3.5 h-3.5" /> Education
                  </p>
                  <div className="space-y-2">
                    {parsed.education.map((e, i) => (
                      <div key={i} className="border-l-2 border-cyan-500/40 pl-3.5">
                        <p className="text-sm text-slate-200">{e.degree || e.title || '—'}</p>
                        {e.university && <p className="text-xs text-slate-500">{e.university}{e.year ? ` · ${e.year}` : ''}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {!!(parsed.projects || []).length && (
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-2 flex items-center gap-1">
                    <FolderKanban className="w-3.5 h-3.5" /> Projects
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {parsed.projects.map((p, i) => (
                      <div key={i} className="bg-dark-bg border border-dark-border rounded-xl p-3.5">
                        <p className="text-sm text-slate-200 font-medium">{p.name || '—'}</p>
                        {p.description && <p className="text-xs text-slate-500 mt-1 leading-relaxed">{p.description}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {!!(parsed.certifications || []).length && (
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-2 flex items-center gap-1">
                    <Award className="w-3.5 h-3.5" /> Certifications
                  </p>
                  <ul className="space-y-1">
                    {parsed.certifications.map((c, i) => <li key={i} className="text-sm text-slate-300">• {typeof c === 'string' ? c : c.name || JSON.stringify(c)}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Interview recommendation sidebar */}
        <div className="space-y-6">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                <MessageSquareText className="w-4 h-4 text-violet-400" /> Interview Recommendation
              </h3>
              {interview_recommendation?.generated_by && (
                <Chip className="bg-violet-500/10 text-violet-300 border-violet-500/25">{interview_recommendation.generated_by}</Chip>
              )}
            </div>

            {!interview_recommendation ? (
              <div className="text-center py-6">
                <p className="text-xs text-slate-500 mb-3">No interview recommendation generated yet.</p>
                <Button size="sm" icon={Sparkles} isLoading={generating} onClick={generateInterview}>Generate with AI</Button>
              </div>
            ) : (
              <>
                <div className="flex items-center gap-3 mb-3">
                  <ScoreRing score={interview_recommendation.score} size={52} />
                  <div className="min-w-0">
                    <Chip className={recommendationBadge(interview_recommendation.verdict)}>{interview_recommendation.verdict}</Chip>
                  </div>
                </div>
                {interview_recommendation.summary && (
                  <p className="text-xs text-slate-400 leading-relaxed">{interview_recommendation.summary}</p>
                )}
                {interview_recommendation.suggested_focus && (
                  <p className="text-xs text-amber-300/90 mt-2">
                    <span className="font-semibold">Focus:</span> {interview_recommendation.suggested_focus}
                  </p>
                )}
              </>
            )}
          </div>

          {interview_recommendation?.questions?.length > 0 && (
            <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
              <h3 className="text-sm font-semibold text-slate-200 mb-3">Personalized Questions</h3>
              <div className="space-y-3 max-h-[520px] overflow-auto pr-1">
                {interview_recommendation.questions.map((q, i) => (
                  <div key={q.id || i} className="bg-dark-bg border border-dark-border rounded-xl p-3.5">
                    <div className="flex items-center gap-1.5 mb-1.5 flex-wrap">
                      <Chip className={catChip(q.category)}>{q.category}</Chip>
                      <Chip className={diffChip(q.difficulty)}>{q.difficulty}</Chip>
                    </div>
                    <p className="text-xs text-slate-300 leading-relaxed">{q.question}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
};
