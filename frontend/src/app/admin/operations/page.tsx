import { ProtectedShell } from '@/components/ProtectedShell';
import { AdminSurveyOperationsPage } from '@/screens/AdminSurveyOperationsPage';

export default function AdminSurveyOperationsRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'COORDINATOR', 'AUDITOR']}>
      <AdminSurveyOperationsPage />
    </ProtectedShell>
  );
}
