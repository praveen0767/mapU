import { ProtectedShell } from '@/components/ProtectedShell';
import { UnauthorizedPage } from '@/screens/UnauthorizedPage';

export default function UnauthorizedRoute() {
  return (
    <ProtectedShell>
      <UnauthorizedPage />
    </ProtectedShell>
  );
}
