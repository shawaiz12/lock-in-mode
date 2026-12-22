/**
 * Settings → Your data (ADR 0024, 0027, 0036): download everything, or delete the account.
 *
 * - Download: GET /me/export becomes one JSON file in the phone's cache folder, then the
 *   phone's own share sheet opens (save to Files or Drive, send it anywhere). Nothing is
 *   kept after that: the cache folder is the phone's to clear.
 * - Delete: a guest is erased on the server at once, a Google account after 30 days
 *   (signing in before then cancels it); then this phone starts again as a brand-new guest
 *   (`useStartOver`), so nothing of the old account is left on it.
 * .NET: like a small application service the Settings page calls.
 */
import { useMutation } from '@tanstack/react-query';

import { deleteAccount, exportMyData, type LeavingReason } from '@/api/endpoints';
import { forgetGoogle } from '@/api/google';
import { TRIAL_TEXT } from '@/features/pro/trial';
import { scheduleReminder, scheduleTrialReminder } from '@/state/reminders';
import { saveJsonFile } from '@/state/save-file';
import { useStartOver } from '@/state/startup';
import { forgetUnfinished } from '@/state/store';

export const EXPORT_FILE = 'lock-in-mode-data.json';

/** Writes the export to a file and offers it. Returns false if this phone can't share. */
export async function shareMyData(): Promise<boolean> {
  const data = await exportMyData();
  return saveJsonFile(EXPORT_FILE, data, 'Your Lock In Mode data');
}

export function useDownloadMyData() {
  return useMutation({ mutationFn: shareMyData });
}

export function useDeleteAccount() {
  const startOver = useStartOver();
  return useMutation({
    mutationFn: (reason: LeavingReason | null) => deleteAccount(reason),
    onSuccess: async () => {
      await leaveNothingOnThePhone();
      await startOver();
    },
  });
}

/** What the phone itself keeps for an account, outside the app's own storage: Google's
 * "last used account" and the scheduled reminders. Never throws: leaving always works.
 * A subscription isn't on the phone: it stays with Google Play until they cancel it there. */
export async function leaveNothingOnThePhone(): Promise<void> {
  await forgetGoogle();
  await scheduleReminder(null).catch(() => {});
  await scheduleTrialReminder(null, TRIAL_TEXT).catch(() => {});
  forgetUnfinished();
}
