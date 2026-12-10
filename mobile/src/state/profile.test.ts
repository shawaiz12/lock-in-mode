import type { Profile } from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';

import { NoProfileError, saveProfileChanges } from './profile';

jest.mock('@/api/endpoints', () => ({
  ...jest.requireActual('@/api/endpoints'),
  getProfileOrNull: jest.fn(),
  saveProfile: jest.fn(async (body: unknown) => body),
}));
const api = jest.mocked(endpoints);

const ON_SERVER = {
  goal: 'strength',
  level: 'experienced', // moved up since this phone loaded its copy
  location: 'gym',
  equipment: [],
  limits: ['back'],
  days_per_week: 4,
  minutes_per_session: 60,
  women_home_track: false,
  prefers_bro_split: true,
  shoulder_day: 'legs',
  obstacles: ['time'],
} as unknown as Profile;

beforeEach(() => {
  jest.clearAllMocks();
  api.getProfileOrNull.mockResolvedValue(ON_SERVER);
});

it('reads the profile fresh and sends it back with only the changes on top', async () => {
  await saveProfileChanges({ days_per_week: 3 });

  expect(api.getProfileOrNull).toHaveBeenCalledTimes(1);
  expect(api.saveProfile).toHaveBeenCalledWith({
    goal: 'strength',
    level: 'experienced', // as the server has it now: the level is never set from here
    location: 'gym',
    equipment: [],
    limits: ['back'],
    days_per_week: 3,
    minutes_per_session: 60,
    women_home_track: false,
    prefers_bro_split: true,
    shoulder_day: 'legs',
    obstacles: ['time'],
  });
});

it('changes can be worked out from the fresh copy', async () => {
  await saveProfileChanges((current) => ({ limits: [...current.limits, 'knees'] }));
  expect(api.saveProfile).toHaveBeenCalledWith(expect.objectContaining({ limits: ['back', 'knees'] }));
});

it('no profile on the server: nothing is sent', async () => {
  api.getProfileOrNull.mockResolvedValue(null);
  await expect(saveProfileChanges({ days_per_week: 3 })).rejects.toBeInstanceOf(NoProfileError);
  expect(api.saveProfile).not.toHaveBeenCalled();
});
