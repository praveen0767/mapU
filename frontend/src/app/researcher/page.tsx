import { ProtectedShell } from '@/components/ProtectedShell';
import { ResearcherWorkspacePage } from '@/screens/ResearcherWorkspacePage';

export default function ResearcherRoute() {
  return (
    <ProtectedShell allowedRoles={['RESEARCHER', 'ADMIN']}>
      <ResearcherWorkspacePage />
    </ProtectedShell>
  );
}
