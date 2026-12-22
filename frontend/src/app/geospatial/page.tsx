import { ProtectedShell } from '@/components/ProtectedShell';
import { GeospatialIntelligencePage } from '@/screens/GeospatialIntelligencePage';

export default function GeospatialRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <GeospatialIntelligencePage />
    </ProtectedShell>
  );
}
