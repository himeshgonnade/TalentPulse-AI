import React, { useEffect, useState } from 'react';
import {
  Upload,
  FileText,
  Trash2,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Lightbulb,
  MessageSquareQuote,
  HelpCircle,
  Copy,
  Check,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { AIAnalysis, Job, Resume } from '../types';
import { ScoreGauge } from '../components/ScoreGauge';

interface ResumeStudioPageProps {
  preselectedJobId?: number | null;
}

export const ResumeStudioPage: React.FC<ResumeStudioPageProps> = ({ preselectedJobId }) => {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(preselectedJobId || null);
  const [analysis, setAnalysis] = useState<AIAnalysis | null>(null);

  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');
  const [copiedCover, setCopiedCover] = useState(false);

  const loadInitial = async () => {
    try {
      const [rList, jList] = await Promise.all([
        apiRequest<Resume[]>('/api/resumes'),
        apiRequest<Job[]>('/api/jobs'),
      ]);
      setResumes(rList);
      setJobs(jList);
      if (rList.length > 0 && !selectedResumeId) setSelectedResumeId(rList[0].id);
      if (jList.length > 0 && !selectedJobId) setSelectedJobId(preselectedJobId || jList[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load studio data');
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  useEffect(() => {
    if (preselectedJobId) setSelectedJobId(preselectedJobId);
  }, [preselectedJobId]);

  const activeResume = resumes.find((r) => r.id === selectedResumeId) || null;

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const created = await apiRequest<Resume>('/api/resumes', {
        method: 'POST',
        body: formData,
      });
      setResumes((prev) => [created, ...prev]);
      setSelectedResumeId(created.id);
      setAnalysis(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF upload failed');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleDeleteResume = async (id: number) => {
    setError('');
    try {
      await apiRequest(`/api/resumes/${id}`, { method: 'DELETE' });
      const remaining = resumes.filter((r) => r.id !== id);
      setResumes(remaining);
      if (selectedResumeId === id) {
        setSelectedResumeId(remaining[0]?.id ?? null);
        setAnalysis(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete resume');
    }
  };

  const handleAnalyze = async (forceRefresh = false) => {
    if (!selectedResumeId || !selectedJobId) return;
    setError('');
    setAnalyzing(true);
    try {
      const res = await apiRequest<AIAnalysis>('/api/ai/analyze', {
        method: 'POST',
        body: JSON.stringify({
          resume_id: selectedResumeId,
          job_id: selectedJobId,
          force_refresh: forceRefresh,
        }),
      });
      setAnalysis(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed');
    } finally {
      setAnalyzing(false);
    }
  };

  const copyCoverNote = () => {
    if (!analysis?.cover_note_draft) return;
    navigator.clipboard.writeText(analysis.cover_note_draft);
    setCopiedCover(true);
    setTimeout(() => setCopiedCover(false), 2000);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI Resume Intelligence Studio</h1>
        <p className="text-sm text-slate-500">
          Upload your PDF resume, inspect extracted sections, and get grounded compatibility scoring &amp; tailored improvements for any job.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">{error}</div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Left Column: Upload + Resume List + Extracted Info */}
        <div className="lg:col-span-5 space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-slate-900">Your Resumes (PDF)</h2>
              <label className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold cursor-pointer">
                <Upload className="w-3.5 h-3.5" />
                {uploading ? 'Parsing PDF...' : 'Upload PDF'}
                <input
                  type="file"
                  accept="application/pdf,.pdf"
                  onChange={handleUpload}
                  disabled={uploading}
                  className="hidden"
                />
              </label>
            </div>

            {resumes.length === 0 ? (
              <div className="border-2 border-dashed border-slate-200 rounded-xl p-6 text-center text-sm text-slate-500">
                Upload a text-based PDF resume (max 5 MB) to extract skills, experience, education, and projects.
              </div>
            ) : (
              <div className="space-y-2">
                {resumes.map((r) => (
                  <div
                    key={r.id}
                    onClick={() => { setSelectedResumeId(r.id); setAnalysis(null); }}
                    className={`p-3 rounded-xl border flex items-center justify-between cursor-pointer transition-all ${
                      selectedResumeId === r.id
                        ? 'border-indigo-500 bg-indigo-50/70'
                        : 'border-slate-200 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText className="w-4 h-4 text-indigo-600 shrink-0" />
                      <div className="truncate">
                        <div className="text-sm font-semibold text-slate-900 truncate">{r.filename}</div>
                        <div className="text-xs text-slate-500">
                          {r.extracted_skills.length} skills · ~{r.estimated_years_experience} yrs exp
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); handleDeleteResume(r.id); }}
                      title="Delete resume"
                      className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg cursor-pointer"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {activeResume && (
            <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-slate-900">Extracted Resume Profile</h3>
                <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">
                  ~{activeResume.estimated_years_experience} yrs experience
                </span>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Skills</h4>
                <div className="flex flex-wrap gap-1.5">
                  {activeResume.extracted_skills.length > 0 ? (
                    activeResume.extracted_skills.map((s) => (
                      <span key={s} className="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-medium">
                        {s}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-slate-400">No standard skills detected.</span>
                  )}
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">Experience</h4>
                <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                  {activeResume.extracted_experience.length > 0 ? (
                    activeResume.extracted_experience.slice(0, 4).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))
                  ) : (
                    <li className="text-slate-400 list-none -ml-4">No explicit experience section parsed.</li>
                  )}
                </ul>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">Projects</h4>
                <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                  {activeResume.extracted_projects.length > 0 ? (
                    activeResume.extracted_projects.slice(0, 4).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))
                  ) : (
                    <li className="text-slate-400 list-none -ml-4">No explicit projects section parsed.</li>
                  )}
                </ul>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">Education</h4>
                <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                  {activeResume.extracted_education.length > 0 ? (
                    activeResume.extracted_education.slice(0, 3).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))
                  ) : (
                    <li className="text-slate-400 list-none -ml-4">No explicit education section parsed.</li>
                  )}
                </ul>
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Job Selector + AI Analysis Output */}
        <div className="lg:col-span-7 space-y-5">
          <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
            <h2 className="font-bold text-slate-900">Analyze Against Job Description</h2>
            <div className="flex flex-col sm:flex-row gap-3">
              <select
                value={selectedJobId || ''}
                onChange={(e) => { setSelectedJobId(Number(e.target.value)); setAnalysis(null); }}
                className="flex-1 px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              >
                <option value="" disabled>Select a target job...</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title} — {j.company} ({j.experience_required})
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={!selectedResumeId || !selectedJobId || analyzing}
                onClick={() => handleAnalyze(false)}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50 cursor-pointer"
              >
                <Sparkles className="w-4 h-4" />
                {analyzing ? 'Analyzing...' : 'Run AI Analysis'}
              </button>
            </div>
          </div>

          {analysis ? (
            <div className="space-y-5">
              {/* Score Overview */}
              <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row items-center gap-6">
                <ScoreGauge score={analysis.compatibility_score} label="Overall Fit" />
                <div className="flex-1 w-full space-y-3">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>Engine: <strong className="text-slate-700">{analysis.provider_used}</strong></span>
                    {analysis.cached && (
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 font-medium">
                        Cached Result (0 API cost)
                      </span>
                    )}
                  </div>
                  {[
                    { label: 'Skills Match (55%)', value: analysis.skills_score },
                    { label: 'Experience Fit (25%)', value: analysis.experience_score },
                    { label: 'Domain & Project Relevance (20%)', value: analysis.relevance_score },
                  ].map((bar) => (
                    <div key={bar.label} className="space-y-1">
                      <div className="flex justify-between text-xs font-medium text-slate-700">
                        <span>{bar.label}</span>
                        <span>{bar.value}%</span>
                      </div>
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-indigo-600 rounded-full transition-all"
                          style={{ width: `${bar.value}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Matching & Missing Skills */}
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-2.5">
                  <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Matching Skills ({analysis.matching_skills.length})
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {analysis.matching_skills.length > 0 ? (
                      analysis.matching_skills.map((s) => (
                        <span key={s} className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-medium">
                          {s}
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-slate-400">None matched yet.</span>
                    )}
                  </div>
                </div>

                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-2.5">
                  <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                    <AlertCircle className="w-4 h-4 text-amber-600" /> Missing Skills ({analysis.missing_skills.length})
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {analysis.missing_skills.length > 0 ? (
                      analysis.missing_skills.map((s) => (
                        <span key={s} className="px-2.5 py-1 rounded-lg bg-amber-50 text-amber-800 border border-amber-200 text-xs font-medium">
                          {s}
                        </span>
                      ))
                    ) : (
                      <span className="text-xs text-emerald-600 font-medium">All required skills covered!</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Grounded Suggestions */}
              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                  <Lightbulb className="w-4 h-4 text-indigo-600" /> Evidence-Grounded Improvement Suggestions
                </h3>
                <ul className="space-y-2 text-sm text-slate-700 list-disc pl-5">
                  {analysis.suggestions.map((sug, i) => (
                    <li key={i}>{sug}</li>
                  ))}
                </ul>
              </div>

              {/* Innovative Feature: Grounded Bullet Rewrites */}
              {analysis.bullet_rewrites.length > 0 && (
                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                  <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                    <MessageSquareQuote className="w-4 h-4 text-purple-600" /> Tailored Resume Bullet Rewrites (Grounded in Your Work)
                  </h3>
                  <div className="space-y-3">
                    {analysis.bullet_rewrites.map((b, i) => (
                      <div key={i} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                        <div className="text-xs text-slate-500">
                          <strong>Original:</strong> {b.original_context}
                        </div>
                        <div className="text-sm text-slate-900 font-medium">
                          <strong>Suggested:</strong> {b.suggested_rewrite}
                        </div>
                        <div className="text-xs text-indigo-700">{b.rationale}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Innovative Feature: Interview Prep + Cover Note */}
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-2.5">
                  <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                    <HelpCircle className="w-4 h-4 text-indigo-600" /> Tailored Interview Prep
                  </h3>
                  <ul className="space-y-2 text-xs text-slate-700 list-disc pl-4">
                    {analysis.interview_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>

                <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-2.5">
                  <div className="flex items-center justify-between">
                    <h3 className="font-bold text-slate-900 text-sm">Honest Cover Note Draft</h3>
                    <button
                      type="button"
                      onClick={copyCoverNote}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800 cursor-pointer"
                    >
                      {copiedCover ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                      {copiedCover ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed bg-slate-50 p-3 rounded-xl border border-slate-200">
                    {analysis.cover_note_draft}
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              Select a resume and a job above, then click <strong>Run AI Analysis</strong> to see your compatibility breakdown.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

