import React, { useEffect, useState, useCallback } from 'react';
import { MessageSquareText, Loader2, Wand2, ChevronDown, ChevronRight, Search, Star, CheckCircle2, Circle } from 'lucide-react';
import { candidatesApi, interviewsApi } from '../services/api';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { Chip, EmptyState, recommendationBadge, ScoreRing } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

const CATEGORIES = ['Technical', 'Coding', 'Project', 'Skill Gap', 'Behavioral', 'Situational', 'HR'];
const DIFFICULTIES = ['Easy', 'Medium', 'Hard'];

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

const diffChip = (d) => {
  switch (d) {
    case 'Hard': return 'bg-rose-500/10 text-rose-300 border-rose-500/25';
    case 'Medium': return 'bg-amber-500/10 text-amber-300 border-amber-500/25';
    default: return 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25';
  }
};

// Frontend-local persistence (the backend has no interview progress endpoints).
const LS_KEY = 'resumeiq_interview_progress';
const readProgress = () => {
  try { return JSON.parse(localStorage.getItem(LS_KEY)) || {}; } catch { return {}; }
};
const writeProgress = (p) => {
  try { localStorage.setItem(LS_KEY, JSON.stringify(p)); } catch { /* ignore */ }
};

export const InterviewsPage = ({ selectedCandidateId }) => {
  const { addToast } = useNotifications();
  const [candidates, setCandidates] = useState(null);
  const [candidateId, setCandidateId] = useState(selectedCandidateId || '');
  const [rec, setRec] = useState(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [expanded, setExpanded] = useState({});
  const [favorites, setFavorites] = useState({});
  const [completed, setCompleted] = useState({});
  const [categoryFilter, setCategoryFilter] = useState('');
  const [difficultyFilter, setDifficultyFilter] = useState('');
  const [search, setSearch] = useState('');
  const [showFavoritesOnly, setShowFavoritesOnly] = useState(false);

  useEffect(() => {
    if (selectedCandidateId) setCandidateId(selectedCandidateId);
  }, [selectedCandidateId]);

  useEffect(() => {
    (async () => {
      try {
        const data = await candidatesApi.list({ limit: 100 });
        setCandidates(data.candidates || []);
      } catch (err) {
        addToast(err.message || 'Could not load candidates.', 'error');
        setCandidates([]);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadRec = useCallback(async (id) => {
    if (!id) return;
    setLoading(true);
    setRec(null);
    try {
      const data = await interviewsApi.forCandidate(id);
      setRec(data.interview_recommendation || null);
    } catch (err) {
      if (err?.status === 404) {
        setRec(null); // not generated yet — show generate CTA
      } else {
        addToast(err.message || 'Could not load interview recommendation.', 'error');
      }
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { if (candidateId) loadRec(candidateId); }, [candidateId, loadRec]);

  // Load local progress for this candidate
  useEffect(() => {
    const p = readProgress();
    setFavorites(p[candidateId]?.favorites || {});
    setCompleted(p[candidateId]?.completed || {});
    setExpanded({});
  }, [candidateId, rec?.id]);

  const persistProgress = (favorites, completed) => {
    const p = readProgress();
    p[candidateId] = { favorites, completed };
    writeProgress(p);
  };

  const toggleFavorite = (qid) => {
    setFavorites((f) => {
      const next = { ...f, [qid]: !f[qid] };
      persistProgress(next, completed);
      return next;
    });
  };

  const toggleCompleted = (qid) => {
    setCompleted((c) => {
      const next = { ...c, [qid]: !c[qid] };
      persistProgress(favorites, next);
      return next;
    });
  };

  const generate = async () => {
    if (!candidateId) return;
    setGenerating(true);
    try {
      const data = await interviewsApi.generate(candidateId);
      setRec(data.interview_recommendation || null);
      addToast('Interview questions generated with AI.', 'success');
    } catch (err) {
      addToast(err.message || 'Generation failed.', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const selected = (candidates || []).find((c) => c.id === candidateId);

  const questions = (rec?.questions || []).filter((q) => {
    if (categoryFilter && q.category !== categoryFilter) return false;
    if (difficultyFilter && q.difficulty !== difficultyFilter) return false;
    if (showFavoritesOnly && !favorites[q.id]) return false;
    if (search && !q.question.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  const completedCount = (rec?.questions || []).filter((q) => completed[q.id]).length;

  return (
    <>
      <PageHeader
        title="Interviews"
        subtitle="AI-generated, resume-grounded interview questions with grading rubrics"
        actions={
          candidateId && !rec && !loading ? (
            <Button icon={Wand2} isLoading={generating} onClick={generate}>Generate Questions</Button>
          ) : null
        }
      />

      {candidates === null ? (
        <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
      ) : candidates.length === 0 ? (
        <EmptyState icon={MessageSquareText} title="No candidates yet." hint="Screen some candidates first — interviews are generated per candidate." />
      ) : (
        <>
          <div className="flex items-center gap-3 mb-6 flex-wrap">
            <select
              value={candidateId}
              onChange={(e) => setCandidateId(e.target.value)}
              className="bg-dark-card border border-dark-border rounded-xl px-4 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 min-w-[260px]"
            >
              <option value="">Select a candidate…</option>
              {candidates.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name || 'Unknown'}{c.match_score != null ? ` — ${Math.round(c.match_score)}%` : ''}
                </option>
              ))}
            </select>
            {rec?.generated_by && (
              <Chip className="bg-violet-500/10 text-violet-300 border-violet-500/25">{rec.generated_by}</Chip>
            )}
          </div>

          {loading && (
            <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
          )}

          {!loading && candidateId && !rec && (
            <EmptyState
              icon={Wand2}
              title="No interview recommendation yet for this candidate."
              hint="Generate personalized questions based on their actual resume, skills, projects and skill gaps."
              action={<Button icon={Wand2} isLoading={generating} onClick={generate}>Generate with AI</Button>}
            />
          )}

          {!loading && !candidateId && (
            <EmptyState
              icon={MessageSquareText}
              title="Select a candidate"
              hint="Pick a candidate above to view or generate their personalized interview questions."
            />
          )}

          {!loading && rec && (
            <div className="space-y-5">
              {/* Summary card */}
              <div className="bg-dark-card border border-dark-border rounded-2xl p-6 flex flex-wrap items-start gap-5">
                <ScoreRing score={rec.score} size={72} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <h3 className="font-semibold text-slate-100">{selected?.name || 'Candidate'}</h3>
                    {rec.verdict && <Chip className={recommendationBadge(rec.verdict)}>{rec.verdict}</Chip>}
                  </div>
                  {rec.summary && <p className="text-sm text-slate-400 mt-2">{rec.summary}</p>}
                  {rec.suggested_focus && (
                    <p className="text-xs text-amber-300/90 mt-2">
                      <span className="font-semibold">Suggested focus:</span> {rec.suggested_focus}
                    </p>
                  )}
                  <p className="text-xs text-slate-500 mt-2">
                    {rec.questions?.length || 0} questions · {completedCount} marked complete (saved locally in your browser)
                  </p>
                </div>
                <div className="flex flex-col gap-2">
                  <Button size="sm" variant="ghost" icon={Wand2} isLoading={generating} onClick={generate}>
                    Regenerate
                  </Button>
                  {completedCount > 0 && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => { setCompleted({}); persistProgress(favorites, {}); }}
                    >
                      Reset progress
                    </Button>
                  )}
                </div>
              </div>

              {/* Filters */}
              <div className="flex flex-wrap items-center gap-2.5">
                <div className="relative flex-1 min-w-[200px] max-w-xs">
                  <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search questions…"
                    className="w-full bg-dark-card border border-dark-border rounded-xl pl-10 pr-3.5 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
                  />
                </div>
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="bg-dark-card border border-dark-border rounded-xl px-3.5 py-2 text-sm text-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
                >
                  <option value="">All categories</option>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
                <select
                  value={difficultyFilter}
                  onChange={(e) => setDifficultyFilter(e.target.value)}
                  className="bg-dark-card border border-dark-border rounded-xl px-3.5 py-2 text-sm text-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
                >
                  <option value="">All difficulties</option>
                  {DIFFICULTIES.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
                <button
                  onClick={() => setShowFavoritesOnly((v) => !v)}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm border transition-colors ${
                    showFavoritesOnly
                      ? 'bg-amber-500/10 text-amber-300 border-amber-500/30'
                      : 'bg-dark-card text-slate-400 border-dark-border hover:text-slate-200'
                  }`}
                >
                  <Star className={`w-4 h-4 ${showFavoritesOnly ? 'fill-amber-400' : ''}`} /> Favorites
                </button>
              </div>

              {/* Questions */}
              {questions.length === 0 ? (
                <EmptyState
                  icon={MessageSquareText}
                  title="No questions match your filters."
                  hint="Adjust the search, category or difficulty filters."
                />
              ) : (
                <div className="space-y-3">
                  {questions.map((q, i) => {
                    const isOpen = expanded[q.id] ?? false;
                    return (
                      <div key={q.id || i} className="bg-dark-card border border-dark-border rounded-2xl overflow-hidden">
                        <div className="p-5">
                          <div className="flex items-center gap-2 mb-2.5 flex-wrap">
                            <span className="text-xs font-bold text-slate-600">#{i + 1}</span>
                            <Chip className={catChip(q.category)}>{q.category}</Chip>
                            <Chip className={diffChip(q.difficulty)}>{q.difficulty}</Chip>
                            <div className="ml-auto flex items-center gap-1">
                              <button
                                onClick={() => toggleFavorite(q.id)}
                                title="Favorite"
                                className="p-1.5 rounded-lg text-slate-600 hover:text-amber-400 hover:bg-amber-500/10 transition-colors"
                              >
                                <Star className={`w-4 h-4 ${favorites[q.id] ? 'fill-amber-400 text-amber-400' : ''}`} />
                              </button>
                              <button
                                onClick={() => toggleCompleted(q.id)}
                                title="Mark as completed"
                                className="p-1.5 rounded-lg text-slate-600 hover:text-emerald-400 hover:bg-emerald-500/10 transition-colors"
                              >
                                {completed[q.id]
                                  ? <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                                  : <Circle className="w-4 h-4" />}
                              </button>
                              <button
                                onClick={() => setExpanded((e) => ({ ...e, [q.id]: !isOpen }))}
                                title="Toggle rubric"
                                className="p-1.5 rounded-lg text-slate-600 hover:text-slate-200 hover:bg-slate-800/50 transition-colors"
                              >
                                {isOpen ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                              </button>
                            </div>
                          </div>
                          <p className={`text-sm text-slate-200 leading-relaxed ${completed[q.id] ? 'opacity-60' : ''}`}>
                            {q.question}
                          </p>
                          {isOpen && q.rubric && (
                            <div className="mt-3 bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5">
                              <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-1">What a good answer contains</p>
                              <p className="text-xs text-slate-400 leading-relaxed">{q.rubric}</p>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </>
  );
};
