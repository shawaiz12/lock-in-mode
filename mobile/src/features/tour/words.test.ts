import { GUIDE, TOURS } from './words';

// No Node types in the app: loaded like this, as in features/demos/demos.test.ts.
const { existsSync } = jest.requireActual<{ existsSync(path: string): boolean }>('fs');
declare const __dirname: string;

it('the tour is short: four stops on Home, and never a wall of text', () => {
  expect(TOURS.home).toHaveLength(4);
  for (const step of Object.values(TOURS).flat()) expect(step.text.length).toBeLessThanOrEqual(140);
});

it('ends on what to do next', () => {
  expect(TOURS.home.at(-1)?.spot).toBe('start');
});

it('every "Show me" opens a screen that exists', () => {
  const links = GUIDE.flatMap((part) => part.topics).flatMap((topic) => topic.to ?? []);
  expect(links.length).toBeGreaterThan(5);
  for (const link of links) {
    const path = `${__dirname}/../../app${link.split('?')[0]}`;
    expect([link, existsSync(`${path}.tsx`) || existsSync(`${path}/index.tsx`)]).toEqual([link, true]);
  }
});

it('says what is Pro where it is Pro', () => {
  const topic = (name: string) => GUIDE.flatMap((part) => part.topics).find((t) => t.name === name);
  expect(topic('Change this workout')?.pro).toMatch(/One workout a month is free/);
  for (const name of ['Focus block', 'Skill tracks', 'Finishers']) expect(topic(name)?.pro).toBe('Pro');
  expect(topic('This week')?.pro).toBeUndefined();
});
