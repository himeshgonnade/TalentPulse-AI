import React, { useEffect, useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Navbar, NavTab } from './components/Navbar';
import { AuthPage } from './pages/AuthPage';
import { JobsPage } from './pages/JobsPage';
import { ResumeStudioPage } from './pages/ResumeStudioPage';
import { ApplicationsPage } from './pages/ApplicationsPage';
import { HrDashboardPage } from './pages/HrDashboardPage';

const AppShell: React.FC = () => {
  const { user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>('jobs');
  const [studioJobId, setStudioJobId] = useState<number | null>(null);

  useEffect(() => {
    if (user?.role === 'hr') {
      setActiveTab('hr-dashboard');
    } else if (user?.role === 'candidate') {
      setActiveTab('jobs');
    }
  }, [user?.id, user?.role]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-500 text-sm">
        Loading TalentPulse AI...
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  const handleOpenStudioWithJob = (jobId: number) => {
    setStudioJobId(jobId);
    setActiveTab('resume-studio');
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar activeTab={activeTab} onSelectTab={setActiveTab} />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeTab === 'jobs' && <JobsPage onOpenStudioWithJob={handleOpenStudioWithJob} />}
        {activeTab === 'resume-studio' && user.role === 'candidate' && (
          <ResumeStudioPage preselectedJobId={studioJobId} />
        )}
        {activeTab === 'applications' && user.role === 'candidate' && <ApplicationsPage />}
        {activeTab === 'hr-dashboard' && user.role === 'hr' && <HrDashboardPage />}
      </main>
    </div>
  );
};

export function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}

export default App;

