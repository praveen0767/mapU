import { ProtectedShell } from '@/components/ProtectedShell';
import { IntelligenceDashboardPage } from '@/screens/IntelligenceDashboardPage';

export default function IntelligenceRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <IntelligenceDashboardPage />
    </ProtectedShell>
  );
}
