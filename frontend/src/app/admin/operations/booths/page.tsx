import { ProtectedShell } from '@/components/ProtectedShell';
import { AdminBoothOperationsPage } from '@/screens/AdminBoothOperationsPage';

export default function AdminBoothOperationsRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'COORDINATOR', 'AUDITOR']}>
      <AdminBoothOperationsPage />
    </ProtectedShell>
  );
}
