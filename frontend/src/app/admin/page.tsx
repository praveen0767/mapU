import { ProtectedShell } from '@/components/ProtectedShell';
import { AdminWorkspacePage } from '@/screens/AdminWorkspacePage';

export default function AdminRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN']}>
      <AdminWorkspacePage />
    </ProtectedShell>
  );
}
