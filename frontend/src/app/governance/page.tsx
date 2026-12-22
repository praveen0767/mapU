import { ProtectedShell } from '@/components/ProtectedShell';
import { GovernancePage } from '@/screens/GovernancePage';

export default function Page() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'AUDITOR']}>
      <GovernancePage />
    </ProtectedShell>
  );
}
