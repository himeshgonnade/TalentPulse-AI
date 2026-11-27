import React, { useEffect, useState } from 'react';
import { Briefcase, MapPin, FileText, Clock } from 'lucide-react';
import { apiRequest } from '../api/client';
import { Application } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { ScoreGauge } from '../components/ScoreGauge';

export const ApplicationsPage: React.FC = () => {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest<Application[]>('/api/applications/my')
      .then(setApplications)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load applications'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">My Applications</h1>
        <p className="text-sm text-slate-500">Track real-time hiring status updates and HR feedback.</p>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">{error}</div>
      )}

      {loading ? (
        <div className="text-center py-12 text-slate-500 text-sm">Loading your applications...</div>
      ) : applications.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-slate-500 text-sm">
          You haven&apos;t applied to any jobs yet. Browse open positions to get started!
        </div>
      ) : (
        <div className="space-y-4">
          {applications.map((app) => (
            <div key={app.id} className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h2 className="text-lg font-bold text-slate-900">{app.job_title}</h2>
                    <StatusBadge status={app.status} />
                    {app.compatibility_score !== null && app.compatibility_score !== undefined && (
                      <ScoreGauge score={app.compatibility_score} label="Fit" size="sm" />
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 mt-1">
                    <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                      <Briefcase className="w-3.5 h-3.5" /> {app.job_company}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5" /> {app.job_location}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <FileText className="w-3.5 h-3.5" /> {app.resume_filename}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" /> Applied {new Date(app.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </div>

              {app.hr_notes && (
                <div className="p-3 rounded-xl bg-indigo-50 border border-indigo-200 text-xs text-indigo-900">
                  <strong>HR Feedback:</strong> {app.hr_notes}
                </div>
              )}

              {app.history.length > 0 && (
                <div className="border-t border-slate-100 pt-3">
                  <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                    Status Timeline
                  </div>
                  <div className="flex flex-wrap gap-3">
                    {app.history.map((h) => (
                      <div key={h.id} className="text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5">
                        <span className="font-semibold text-slate-800">{h.status}</span>
                        <span className="text-slate-400 mx-1.5">·</span>
                        <span className="text-slate-500">{new Date(h.changed_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

