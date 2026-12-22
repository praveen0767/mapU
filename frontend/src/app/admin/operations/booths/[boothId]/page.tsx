import { ProtectedShell } from '@/components/ProtectedShell';
import { AdminBoothOperationDetailPage } from '@/screens/AdminBoothOperationDetailPage';

export default async function AdminBoothOperationDetailRoute({
  params,
}: {
  params: Promise<{ boothId: string }>;
}) {
  const { boothId } = await params;
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'COORDINATOR', 'AUDITOR']}>
      <AdminBoothOperationDetailPage boothId={boothId} />
    </ProtectedShell>
  );
}
