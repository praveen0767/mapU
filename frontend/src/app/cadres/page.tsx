import { ProtectedShell } from '@/components/ProtectedShell';
import { CadreDirectoryPage } from '@/screens/CadreDirectoryPage';

export default function CadreDirectoryRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <CadreDirectoryPage />
    </ProtectedShell>
  );
}
