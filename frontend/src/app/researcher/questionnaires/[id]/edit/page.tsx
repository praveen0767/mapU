import { ProtectedShell } from '@/components/ProtectedShell';
import { QuestionnaireEditorPage } from '@/screens/QuestionnaireEditorPage';

export default function QuestionnaireEditorRoute() {
  return (
    <ProtectedShell allowedRoles={['RESEARCHER', 'ADMIN']}>
      <QuestionnaireEditorPage />
    </ProtectedShell>
  );
}
