'use client';

import { ProtectedShell } from '@/components/ProtectedShell';
import { AssignmentPlannerPage } from '@/screens/AssignmentPlannerPage';

export default function AdminAssignmentsPlannerRoute() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'COORDINATOR']}>
      <AssignmentPlannerPage />
    </ProtectedShell>
  );
}
