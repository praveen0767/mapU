import { ProtectedShell } from '@/components/ProtectedShell';
import { ReportingWorkspacePage } from '@/screens/ReportingWorkspacePage';

export default function ReportsRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <ReportingWorkspacePage />
    </ProtectedShell>
  );
}
