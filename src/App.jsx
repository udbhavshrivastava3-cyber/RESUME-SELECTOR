import React, { useState } from 'react';
import { ThemeProvider } from './context/ThemeContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { NotificationProvider } from './context/NotificationContext';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { SignupPage } from './pages/SignupPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { AppShell, APP_PAGES } from './components/app/AppShell';
import { DashboardPage } from './pages/DashboardPage';
import { JobsPage } from './pages/JobsPage';
import { ResumesPage } from './pages/ResumesPage';
import { ScreeningPage } from './pages/ScreeningPage';
import { CandidatesPage } from './pages/CandidatesPage';
import { InterviewsPage } from './pages/InterviewsPage';
import { ProfilePage } from './pages/ProfilePage';
import { SettingsPage } from './pages/SettingsPage';
import { JobDetailPage } from './components/jobs/JobDetailPage';
import { CandidateDetailPage } from './components/candidates/CandidateDetailPage';
import { ToastContainer } from './components/common/ToastContainer';

// Simple context-carrying router (no react-router in this project by design —
// the existing app uses a state-driven navigation model, kept as-is).
function AppRouter() {
  const { isAuthenticated, isBootstrapping } = useAuth();
  const [currentPage, setCurrentPage] = useState('landing');
  // Context passed between pages (e.g. "screen this job" → Screening with the job preselected)
  const [pageContext, setPageContext] = useState({});

  const navigate = (page, context = {}) => {
    // Allow pages to pass a bare id as context (e.g. onNavigate('candidate-detail', id)).
    const ctx = typeof context === 'object' && context !== null ? context : { id: context };
    setPageContext(ctx);
    setCurrentPage(page);
    window.scrollTo({ top: 0 });
  };

  const renderPage = () => {
    if (!isAuthenticated) {
      switch (currentPage) {
        case 'signup':
          return <SignupPage onNavigate={navigate} />;
        case 'forgot-password':
          return <ForgotPasswordPage onNavigate={navigate} />;
        case 'landing':
          return <LandingPage onNavigate={navigate} />;
        case 'login':
        default:
          // Any protected page requested while logged out → Login (guard).
          return <LoginPage onNavigate={navigate} />;
      }
    }
    // Authenticated app area
    switch (currentPage) {
      case 'dashboard':
        return <DashboardPage onNavigate={navigate} />;
      case 'jobs':
        return <JobsPage onNavigate={navigate} />;
      case 'job-detail':
        return pageContext.jobId
          ? <JobDetailPage jobId={pageContext.jobId} onNavigate={navigate} />
          : <JobsPage onNavigate={navigate} />;
      case 'resumes':
        return <ResumesPage initialJobId={pageContext.jobId} onViewCandidate={(candidateId) => navigate('candidate-detail', { candidateId })} />;
      case 'screening':
        return (
          <ScreeningPage
            initialJobId={pageContext.jobId}
            onViewInterview={(candidateId) => navigate('interviews', { candidateId })}
            onViewCandidate={(candidateId) => navigate('candidate-detail', { candidateId })}
          />
        );
      case 'candidates':
        return (
          <CandidatesPage
            onViewInterview={(candidateId) => navigate('interviews', { candidateId })}
            onViewCandidate={(candidateId) => navigate('candidate-detail', { candidateId })}
          />
        );
      case 'candidate-detail':
        return pageContext.candidateId
          ? <CandidateDetailPage candidateId={pageContext.candidateId} onNavigate={navigate} />
          : <CandidatesPage onViewCandidate={(candidateId) => navigate('candidate-detail', { candidateId })} />;
      case 'interviews':
        return <InterviewsPage selectedCandidateId={pageContext.candidateId} />;
      case 'profile':
        return <ProfilePage />;
      case 'settings':
        return <SettingsPage />;
      default:
        // Land on the first app page after login.
        return <DashboardPage onNavigate={navigate} />;
    }
  };

  if (isBootstrapping) {
    return (
      <div className="min-h-screen bg-dark-bg flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="p-3 rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-glow">
            <svg className="w-7 h-7 animate-spin text-white" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" strokeOpacity="0.25" />
              <path d="M22 12a10 10 0 0 0-10-10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
            </svg>
          </div>
          <p className="text-xs text-slate-500">Restoring your session…</p>
        </div>
      </div>
    );
  }

  return (
    <NotificationProvider>
      {isAuthenticated ? (
        <AppShell currentPage={currentPage} onNavigate={navigate}>
          {renderPage()}
        </AppShell>
      ) : (
        <>{renderPage()}<ToastContainer /></>
      )}
      {isAuthenticated && <ToastContainer />}
    </NotificationProvider>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppRouter />
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
