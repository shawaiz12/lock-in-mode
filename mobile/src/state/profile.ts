/**
 * Changing answers after onboarding (ADR 0043). Every change reads the profile fresh from
 * the server first, then sends it back with only the changes on top: the level (moved up
 * on another phone, or by "Yes, move up" here) and the answers this screen doesn't ask
 * are always sent as they are now, never from an old copy. The server refuses another
 * level (409 level_is_automatic).
 * .NET: read-modify-write of the whole resource, like a PUT built from a fresh GET.
 */
import { getProfileOrNull, type Profile, type ProfileWrite, profileWithChanges, saveProfile } from '@/api/endpoints';

export class NoProfileError extends Error {
  constructor() {
    super('Your answers aren’t saved yet.');
    this.name = 'NoProfileError';
  }
}

type Changes = Omit<Partial<ProfileWrite>, 'level'>;

/** Save some answers. `changes` can be worked out from the profile as it is now (e.g. add
 * one sore area to the ones saved). Answers that change the plan rebuild it on the
 * server, at once. */
export async function saveProfileChanges(changes: Changes | ((current: Profile) => Changes)): Promise<Profile> {
  const current = await getProfileOrNull();
  if (!current) throw new NoProfileError();
  return saveProfile(profileWithChanges(current, typeof changes === 'function' ? changes(current) : changes));
}
