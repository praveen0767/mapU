import { ProtectedShell } from '@/components/ProtectedShell';
import { QuestionnairePreviewPage } from '@/screens/QuestionnairePreviewPage';

export default function QuestionnairePreviewRoute() {
  return (
    <ProtectedShell allowedRoles={['RESEARCHER', 'ADMIN']}>
      <QuestionnairePreviewPage />
    </ProtectedShell>
  );
}
