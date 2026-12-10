/**
 * Hands a JSON file to the person (ADR 0027 "Download my data"). Phones: written to the
 * cache folder, then the share sheet opens. The web app downloads it instead
 * (save-file.web.ts, ADR 0042). Returns false when this device can't share.
 */
import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';

export async function saveJsonFile(name: string, data: unknown, title: string): Promise<boolean> {
  const file = new File(Paths.cache, name);
  file.create({ overwrite: true });
  await file.write(JSON.stringify(data, null, 2));
  if (!(await Sharing.isAvailableAsync())) return false;
  await Sharing.shareAsync(file.uri, { mimeType: 'application/json', UTI: 'public.json', dialogTitle: title });
  return true;
}
