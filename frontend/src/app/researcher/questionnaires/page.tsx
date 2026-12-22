import { ProtectedShell } from '@/components/ProtectedShell';
import { ResearcherWorkspacePage } from '@/screens/ResearcherWorkspacePage';

export default function ResearcherQuestionnairesRoute() {
  return (
    <ProtectedShell allowedRoles={['RESEARCHER', 'ADMIN']}>
      <ResearcherWorkspacePage />
    </ProtectedShell>
  );
}
