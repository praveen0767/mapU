import { ProtectedShell } from '@/components/ProtectedShell';
import { SettingsLanguagePage } from '@/screens/SettingsLanguagePage';

export default function SettingsRoute() {
  return (
    <ProtectedShell>
      <SettingsLanguagePage />
    </ProtectedShell>
  );
}
