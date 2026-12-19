import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { SurveyPage } from './pages/SurveyPage';
import { CoordinatorVisitsPage } from './pages/CoordinatorVisitsPage';
import { HouseholdProfilePage } from './pages/HouseholdProfilePage';
import { SurveyFormPage } from './pages/SurveyFormPage';
import { AdminDashboardPage } from './pages/AdminDashboardPage';
import { AdminHouseholdsPage } from './pages/AdminHouseholdsPage';
import { AdminCoordinatorsPage } from './pages/AdminCoordinatorsPage';
import { AdminSurveyBuilderPage } from './pages/AdminSurveyBuilderPage';
import { AdminVisitsExportsPage } from './pages/AdminVisitsExportsPage';
import type { UserRole } from './types';

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading mapU...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={user.role === 'admin' ? '/admin' : '/survey'} replace />;
  }

  return <Layout>{children}</Layout>;
}

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === 'admin' ? '/admin' : '/survey'} replace />;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<RootRedirect />} />

          {/* Simplified Coordinator Google-Forms-Style Routes */}
          <Route
            path="/survey"
            element={
              <ProtectedRoute allowedRoles={['coordinator']}>
                <SurveyPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/submissions"
            element={
              <ProtectedRoute allowedRoles={['coordinator']}>
                <CoordinatorVisitsPage />
              </ProtectedRoute>
            }
          />

          {/* Legacy coordinator paths redirect directly to /survey or /submissions */}
          <Route path="/coordinator" element={<Navigate to="/survey" replace />} />
          <Route path="/coordinator/visits" element={<Navigate to="/submissions" replace />} />

          {/* Admin Household & Survey Inspection Routes */}
          <Route
            path="/households/:id"
            element={
              <ProtectedRoute allowedRoles={['admin', 'coordinator']}>
                <HouseholdProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/households/:id/survey/:visitNumber"
            element={
              <ProtectedRoute allowedRoles={['admin', 'coordinator']}>
                <SurveyFormPage />
              </ProtectedRoute>
            }
          />

          {/* Admin Routes */}
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/households"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminHouseholdsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/coordinators"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminCoordinatorsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/surveys"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminSurveyBuilderPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/exports"
            element={
              <ProtectedRoute allowedRoles={['admin']}>
                <AdminVisitsExportsPage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<RootRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
