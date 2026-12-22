import { ProtectedShell } from '@/components/ProtectedShell';
import { CommandCentrePage } from '@/screens/CommandCentrePage';

export default function Page() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER', 'AUDITOR']}>
      <CommandCentrePage />
    </ProtectedShell>
  );
}
