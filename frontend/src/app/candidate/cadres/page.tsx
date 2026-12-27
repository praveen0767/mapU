'use client';

import { CandidateShell } from '@/components/CandidateShell';
import { CadreDirectoryPage } from '@/screens/CadreDirectoryPage';

export default function CandidateCadresRoute() {
  return (
    <CandidateShell>
      <CadreDirectoryPage portal="candidate" />
    </CandidateShell>
  );
}
