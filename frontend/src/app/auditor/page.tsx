import { ProtectedShell } from '@/components/ProtectedShell';
import { AuditorWorkspacePage } from '@/screens/AuditorWorkspacePage';

export default function AuditorRoute() {
  return (
    <ProtectedShell allowedRoles={['AUDITOR', 'ADMIN']}>
      <AuditorWorkspacePage />
    </ProtectedShell>
  );
}
