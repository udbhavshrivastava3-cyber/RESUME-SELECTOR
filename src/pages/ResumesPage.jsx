import React, { useEffect, useState, useCallback } from 'react';
import { FileText, Upload, Trash2, Loader2, Search, User, Mail, GraduationCap, Award, Sparkles, Filter } from 'lucide-react';
import { resumesApi, jobsApi, screeningApi } from '../services/api';
import { useNotifications } from '../context/NotificationContext';
import { Button } from '../components/common/Button';
import { Modal } from '../components/common/Modal';
import { Chip, EmptyState, ScoreRing, recommendationBadge } from '../components/common/widgets';
import { PageHeader } from '../components/app/AppShell';

const ACCEPT = '.pdf,.docx';

export const ResumesPage = ({ initialJobId, onViewCandidate }) => {
  const { addToast } = useNotifications();
  const [resumes, setResumes] = useState(null);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [showUpload, setShowUpload] = useState(false);
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({ done: 0, total: 0 });
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [jobs, setJobs] = useState([]);
  const [targetJobId, setTargetJobId] = useState(initialJobId || '');
  const [screeningResume, setScreeningResume] = useState(null); // { id, name }
  const [screenJobId, setScreenJobId] = useState('');
  const [screenResult, setScreenResult] = useState(null);
  const [screeningNow, setScreeningNow] = useState(false);

  // Jobs for upload targeting + screen-against selection
  useEffect(() => {
    (async () => {
      try {
        const data = await jobsApi.list({ limit: 100 });
        setJobs(data.jobs || []);
      } catch {
        setJobs([]);
      }
    })();
  }, []);

  const load = useCallback(async () => {
    try {
      setError(null);
      const data = await resumesApi.list(search ? { search } : {});
      setResumes(data);
    } catch (err) {
      setError(err.message || 'Could not load resumes.');
    }
  }, [search]);

  useEffect(() => { load(); }, [load]);

  const handleUpload = async () => {
    if (!files.length) return;
    setUploading(true);
    setUploadProgress({ done: 0, total: files.length });
    let okCount = 0;
    for (const file of files) {
      try {
        await resumesApi.upload(file, targetJobId ? { jobId: targetJobId } : {});
        okCount += 1;
      } catch (err) {
        addToast(`${file.name}: ${err.message || 'upload failed'}`, 'error');
      }
      setUploadProgress((p) => ({ ...p, done: p.done + 1 }));
    }
    setUploading(false);
    setFiles([]);
    setShowUpload(false);
    if (okCount > 0) addToast(`${okCount} resume${okCount > 1 ? 's' : ''} uploaded & parsed.`, 'success');
    load();
  };

  const openDetail = async (r) => {
    setDetailLoading(true);
    setDetail({ name: r.parsed?.name || r.original_name }); // optimistic
    try {
      const data = await resumesApi.get(r.id);
      setDetail(data.resume);
    } catch (err) {
      addToast(err.message || 'Could not load resume details.', 'error');
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  };

  const handleDelete = async (r) => {
    if (!window.confirm(`Delete resume of "${r.parsed?.name || r.original_name}"? This also removes its screening results.`)) return;
    try {
      await resumesApi.remove(r.id);
      addToast('Resume deleted.', 'success');
      load();
    } catch (err) {
      addToast(err.message || 'Could not delete resume.', 'error');
    }
  };

  // ---- Screen one resume against one job (POST /screening/{job}/{resume}) ----
  const openScreenPanel = (r) => {
    setScreeningResume({ id: r.id, name: r.parsed?.name || r.original_name });
    setScreenJobId(targetJobId || (jobs.length === 1 ? jobs[0].id : ''));
    setScreenResult(null);
  };

  const runSingleScreening = async () => {
    if (!screeningResume || !screenJobId) return;
    setScreeningNow(true);
    try {
      const data = await screeningApi.screenOne(screenJobId, screeningResume.id);
      setScreenResult(data.screening);
      addToast(`Screened ${screeningResume.name} — match ${Math.round(data.screening?.scores?.overall ?? 0)}%.`, 'success');
    } catch (err) {
      addToast(err.message || 'Screening failed.', 'error');
    } finally {
      setScreeningNow(false);
    }
  };

  const inputCls = 'w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/50';

  return (
    <>
      <PageHeader
        title="Resumes"
        subtitle="Upload candidate resumes — parsed automatically with AI (PDF & DOCX)"
        actions={<Button icon={Upload} onClick={() => setShowUpload(true)}>Upload</Button>}
      />

      <div className="relative mb-6 max-w-md">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by candidate name, email or filename…" className={`${inputCls} pl-10`} />
      </div>

      {error && <EmptyState icon={FileText} title="Could not load resumes" hint={error} action={<Button onClick={load}>Retry</Button>} />}

      {!error && resumes === null && (
        <div className="flex justify-center py-32"><Loader2 className="w-8 h-8 animate-spin text-indigo-400" /></div>
      )}

      {!error && resumes && resumes.resumes.length === 0 && (
        <EmptyState
          icon={FileText}
          title={search ? 'No resumes match your search.' : 'No resumes uploaded yet.'}
          hint={search ? 'Try a different search.' : 'Upload PDF or DOCX resumes — the backend extracts skills, education, experience and projects automatically.'}
          action={<Button icon={Upload} onClick={() => setShowUpload(true)}>Upload Resumes</Button>}
        />
      )}

      {!error && resumes && resumes.resumes.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {resumes.resumes.map((r) => {
            const p = r.parsed || {};
            return (
              <div key={r.id} className="bg-dark-card border border-dark-border rounded-2xl p-5 hover:border-slate-600 transition-colors flex flex-col">
                <div className="flex items-start justify-between gap-2">
                  <div className="p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/20">
                    <FileText className="w-5 h-5 text-indigo-400" />
                  </div>
                  <Chip className="bg-slate-800/60 text-slate-400 border-slate-700 uppercase">{r.file_type || 'file'}</Chip>
                </div>
                <h3 className="font-semibold text-slate-100 mt-3 truncate">{p.name || r.original_name}</h3>
                <p className="text-xs text-slate-500 truncate mt-0.5">{p.email || r.original_name}</p>
                <div className="flex flex-wrap gap-1.5 mt-3 flex-1 content-start">
                  {(p.skills || []).slice(0, 6).map((s) => (
                    <Chip key={s} className="bg-slate-800/60 text-slate-300 border-slate-700">{s}</Chip>
                  ))}
                  {(p.skills || []).length > 6 && (
                    <Chip className="bg-slate-800/40 text-slate-500 border-slate-800">+{(p.skills || []).length - 6}</Chip>
                  )}
                </div>
                <div className="flex items-center gap-2 mt-4 pt-4 border-t border-dark-border">
                  <Button size="xs" variant="secondary" onClick={() => openDetail(r)}>Details</Button>
                  <Button size="xs" icon={Sparkles} onClick={() => openScreenPanel(r)}>Screen</Button>
                  <button onClick={() => handleDelete(r)} title="Delete resume" className="ml-auto p-2 rounded-lg text-slate-600 hover:text-rose-400 hover:bg-rose-500/10 transition-colors">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Upload modal */}
      <Modal isOpen={showUpload} onClose={() => !uploading && setShowUpload(false)} title="Upload Resumes">
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => { e.preventDefault(); setFiles(Array.from(e.dataTransfer.files || [])); }}
          className="border-2 border-dashed border-slate-700 rounded-2xl p-8 text-center hover:border-indigo-500/50 transition-colors cursor-pointer"
          onClick={() => document.getElementById('resume-file-input')?.click()}
        >
          <Upload className="w-8 h-8 text-indigo-400 mx-auto mb-3" />
          <p className="text-sm text-slate-300">Drag & drop resumes here, or <span className="text-indigo-400">browse</span></p>
          <p className="text-xs text-slate-500 mt-1">PDF or DOCX · up to 15 MB each · parsed automatically on upload</p>
          <input
            id="resume-file-input"
            type="file"
            accept={ACCEPT}
            multiple
            className="hidden"
            onChange={(e) => setFiles(Array.from(e.target.files || []))}
          />
        </div>

        {/* Optional job targeting (sent as job_id on the upload) */}
        <div className="mt-4">
          <label className="text-xs text-slate-400 mb-1.5 block">Target job (optional)</label>
          <select
            value={targetJobId}
            onChange={(e) => setTargetJobId(e.target.value)}
            className="w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
          >
            <option value="">No specific job</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </select>
        </div>
        {files.length > 0 && (
          <div className="mt-4 space-y-1.5 max-h-40 overflow-auto">
            {files.map((f) => (
              <div key={f.name} className="flex items-center justify-between text-xs bg-dark-bg border border-dark-border rounded-lg px-3 py-2">
                <span className="text-slate-300 truncate">{f.name}</span>
                <span className="text-slate-500 ml-2 shrink-0">{(f.size / 1024).toFixed(0)} KB</span>
              </div>
            ))}
          </div>
        )}
        {uploading && uploadProgress.total > 0 && (
          <div className="mt-4">
            <div className="flex justify-between text-xs text-slate-400 mb-1">
              <span>Parsing with AI…</span><span>{uploadProgress.done}/{uploadProgress.total}</span>
            </div>
            <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
              <div className="h-full bg-indigo-500 rounded-full transition-all" style={{ width: `${(uploadProgress.done / uploadProgress.total) * 100}%` }} />
            </div>
          </div>
        )}
        <div className="flex justify-end gap-3 mt-5">
          <Button variant="ghost" disabled={uploading} onClick={() => setShowUpload(false)}>Cancel</Button>
          <Button icon={Upload} isLoading={uploading} disabled={files.length === 0} onClick={handleUpload}>
            Upload {files.length > 0 ? `(${files.length})` : ''}
          </Button>
        </div>
      </Modal>

      {/* Detail modal */}
      <Modal isOpen={!!detail} onClose={() => setDetail(null)} title={detail?.name || 'Resume Details'}>
        {detailLoading || !detail ? (
          <div className="flex justify-center py-10"><Loader2 className="w-6 h-6 animate-spin text-indigo-400" /></div>
        ) : (
          <div className="space-y-5 max-h-[60vh] overflow-auto pr-1">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/20"><User className="w-5 h-5 text-indigo-400" /></div>
              <div>
                <p className="text-sm font-semibold text-slate-100">{detail.parsed?.name || '—'}</p>
                <p className="text-xs text-slate-500 flex items-center gap-1"><Mail className="w-3 h-3" />{detail.parsed?.email || '—'}{detail.parsed?.phone ? ` · ${detail.parsed.phone}` : ''}</p>
              </div>
            </div>
            {detail.parsed?.summary && (
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5">Summary</p>
                <p className="text-sm text-slate-300">{detail.parsed.summary}</p>
              </div>
            )}
            <div>
              <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5">Skills</p>
              <div className="flex flex-wrap gap-1.5">
                {(detail.parsed?.skills || []).map((s) => <Chip key={s} className="bg-indigo-500/10 text-indigo-300 border-indigo-500/25">{s}</Chip>)}
                {!(detail.parsed?.skills || []).length && <p className="text-sm text-slate-500">None detected.</p>}
              </div>
            </div>
            {!!(detail.parsed?.education || []).length && (
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5 flex items-center gap-1"><GraduationCap className="w-3.5 h-3.5" />Education</p>
                <div className="space-y-1.5">
                  {detail.parsed.education.map((e, i) => (
                    <p key={i} className="text-sm text-slate-300">{e.degree || e.title || '—'}{e.university ? ` — ${e.university}` : ''}{e.year ? ` (${e.year})` : ''}</p>
                  ))}
                </div>
              </div>
            )}
            {!!(detail.parsed?.experience || []).length && (
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5">Experience</p>
                <div className="space-y-2">
                  {detail.parsed.experience.map((e, i) => (
                    <div key={i}>
                      <p className="text-sm text-slate-200">{e.title || '—'}{e.company ? ` @ ${e.company}` : ''}</p>
                      {e.duration && <p className="text-xs text-slate-500">{e.duration}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}
            {!!(detail.parsed?.projects || []).length && (
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5">Projects</p>
                <div className="space-y-2">
                  {detail.parsed.projects.map((p, i) => (
                    <div key={i}>
                      <p className="text-sm text-slate-200">{p.name || '—'}</p>
                      {p.description && <p className="text-xs text-slate-500">{p.description}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}
            {!!(detail.parsed?.certifications || []).length && (
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1.5 flex items-center gap-1"><Award className="w-3.5 h-3.5" />Certifications</p>
                <ul className="space-y-1">
                  {detail.parsed.certifications.map((c, i) => <li key={i} className="text-sm text-slate-300">• {typeof c === 'string' ? c : c.name || '—'}</li>)}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Screen-one modal: pick job → POST /screening/{job}/{resume} → show real result */}
      <Modal isOpen={!!screeningResume} onClose={() => !screeningNow && setScreeningResume(null)} title="Screen Candidate">
        {screeningResume && (
          <div className="space-y-4">
            <p className="text-sm text-slate-300">
              Score <span className="font-semibold text-slate-100">{screeningResume.name}</span> against a job using the hybrid ML engine.
            </p>
            <div>
              <label className="text-xs text-slate-400 mb-1.5 block">Job</label>
              <select
                value={screenJobId}
                onChange={(e) => { setScreenJobId(e.target.value); setScreenResult(null); }}
                className="w-full bg-dark-bg border border-dark-border rounded-xl px-3.5 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
              >
                <option value="">Select a job…</option>
                {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
              </select>
            </div>

            {screenResult && (
              <div className="border border-dark-border rounded-2xl p-4 bg-dark-bg space-y-4">
                <div className="flex items-center gap-4">
                  <ScoreRing score={screenResult.scores?.overall} size={64} />
                  <div>
                    <Chip className={recommendationBadge(screenResult.recommendation)}>{screenResult.recommendation}</Chip>
                    <p className="text-[10px] text-slate-500 mt-1">{screenResult.engine}</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                  {[
                    ['Semantic', screenResult.scores?.semantic],
                    ['Skills', screenResult.scores?.skill],
                    ['Experience', screenResult.scores?.experience],
                    ['Education', screenResult.scores?.education],
                    ['Projects', screenResult.scores?.project],
                    ['Keywords', screenResult.scores?.keyword],
                  ].map(([label, val]) => (
                    <div key={label} className="bg-dark-card border border-dark-border rounded-xl px-3 py-2">
                      <p className="text-[10px] text-slate-500 uppercase tracking-wide">{label}</p>
                      <p className="text-sm font-bold text-slate-200">{val != null ? Math.round(val) : '—'}</p>
                    </div>
                  ))}
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-slate-400">Skill gap</span>
                    <span className="text-slate-200 font-semibold">{screenResult.skill_gap_percent ?? 0}%</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                    <div className="h-full bg-amber-500 rounded-full" style={{ width: `${Math.min(100, screenResult.skill_gap_percent ?? 0)}%` }} />
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(screenResult.skills?.matched || []).map((s) => <Chip key={s} className="bg-emerald-500/10 text-emerald-300 border-emerald-500/25">✓ {s}</Chip>)}
                  {(screenResult.skills?.missing || []).map((s) => <Chip key={s} className="bg-rose-500/10 text-rose-300 border-rose-500/25">✗ {s}</Chip>)}
                  {(screenResult.skills?.additional || []).slice(0, 5).map((s) => <Chip key={s} className="bg-slate-800/60 text-slate-400 border-slate-700">{s}</Chip>)}
                </div>
                {!!(screenResult.explainable_reasoning || []).length && (
                  <div className="space-y-1.5">
                    {screenResult.explainable_reasoning.slice(0, 3).map((e, i) => (
                      <p key={i} className="text-xs text-slate-500">
                        <span className={e.type === 'positive' ? 'text-emerald-400' : e.type === 'negative' ? 'text-rose-400' : 'text-amber-400'}>▲</span>{' '}
                        <span className="text-slate-400 font-medium">{e.title}:</span> {e.description}
                      </p>
                    ))}
                  </div>
                )}
                {onViewCandidate && screenResult.candidate_id && (
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={Filter}
                    onClick={() => { setScreeningResume(null); onViewCandidate(screenResult.candidate_id); }}
                  >
                    Open candidate details
                  </Button>
                )}
              </div>
            )}

            <div className="flex justify-end gap-3 pt-1">
              <Button variant="ghost" disabled={screeningNow} onClick={() => setScreeningResume(null)}>Close</Button>
              <Button
                icon={Sparkles}
                isLoading={screeningNow}
                disabled={!screenJobId}
                onClick={runSingleScreening}
              >
                {screenResult ? 'Re-run Screening' : 'Run Screening'}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </>
  );
};
