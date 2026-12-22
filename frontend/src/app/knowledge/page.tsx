import { ProtectedShell } from '@/components/ProtectedShell';
import { PolicyKnowledgePage } from '@/screens/PolicyKnowledgePage';

export default function Page() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER', 'COORDINATOR', 'AUDITOR']}>
      <PolicyKnowledgePage />
    </ProtectedShell>
  );
}
