import { ProtectedShell } from '@/components/ProtectedShell';
import { CoordinatorWorkspacePage } from '@/screens/CoordinatorWorkspacePage';

export default function CoordinatorRoute() {
  return (
    <ProtectedShell allowedRoles={['COORDINATOR', 'ADMIN']}>
      <CoordinatorWorkspacePage />
    </ProtectedShell>
  );
}
