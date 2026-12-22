import { ProtectedShell } from '@/components/ProtectedShell';
import { BoothRegistryPage } from '@/screens/BoothRegistryPage';

export default function Page() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <BoothRegistryPage />
    </ProtectedShell>
  );
}
