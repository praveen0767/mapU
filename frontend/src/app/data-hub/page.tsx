import { ProtectedShell } from '@/components/ProtectedShell';
import { DataHubPage } from '@/screens/DataHubPage';

export default function Page() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER', 'AUDITOR']}>
      <DataHubPage />
    </ProtectedShell>
  );
}
