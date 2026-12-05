/** The buddy's data, motion and words (ADR 0038). */
import type { Week } from '@/api/endpoints';

import { ART } from './art';
import { matrix, sample } from './motion';
import type { ArtNode, Pose } from './types';
import {
  artKey,
  bodyFor,
  buddyName,
  celebration,
  celebrationArt,
  celebrationLabel,
  celebrationLines,
  figureLabel,
  type Moment,
  moodFor,
  moodLine,
  nodsAfter,
} from './words';

const WEEK = { done: 1, keep_at: 2, kept: false, last_week: 'kept' } as Week;

function close(actual: Pose, expected: number[]) {
  actual.forEach((v, i) => expect(v).toBeCloseTo(expected[i] as number, 4));
}

describe('motion: the same numbers as the rig (art/character/chibi_anim.py sample())', () => {
  const kept = ART['him-athletic-kept']!();
  const ready = ART['him-athletic-ready']!();

  it.each([
    ['head', 2.7, [-4, -2, -6.016882, 1, 1, 1]],
    ['mug', 3.0, [0, 0, 29.426503, 1, 1, 1]],
    ['eyesShut', 2.5, [0, 0, 0, 1, 1, 1]],
    ['upper', 1.0, [0, -2.25, 0, 1.009, 0.99625, 1]],
  ] as const)('week kept: %s at %ss', (layer, t, expected) => {
    close(sample(kept.layers[layer]!, t), [...expected]);
  });

  it('wraps before the delay starts (JS % keeps the sign)', () => {
    close(sample(ready.layers.head!, 0.05), [0, -0.042249, -0.033799, 1, 1, 1]);
  });

  it('turns around the pivot: the pivot itself never moves', () => {
    const [a, b, c, d, e, f] = matrix([0, 0, 37, 1.2, 0.8, 1], 150, 172);
    expect(a * 150 + c * 172 + e).toBeCloseTo(150, 6);
    expect(b * 150 + d * 172 + f).toBeCloseTo(172, 6);
  });

  it('no pose is the identity', () => {
    close(matrix([0, 0, 0, 1, 1, 1], 40, 90), [1, 0, 0, 1, 0, 0]);
  });
});

describe('the exported drawings', () => {
  const names = ['him', 'her'].flatMap((who) =>
    ['slim', 'chubby', 'athletic', 'buff'].flatMap((body) =>
      ['ready', 'kept', 'asleep', 'nod', 'pump', 'level', 'back', 'stage']
        .filter((state) => !(state === 'stage' && body === 'buff'))
        .map((state) => `${who}-${body}-${state}`),
    ),
  );

  it('has every buddy × body × state (no new stage from Buff: it is the last)', () => {
    expect(Object.keys(ART).sort()).toEqual([...names].sort());
  });

  it.each(names)('%s: every layer has keyframes and a still pose; only drawable tags', (name) => {
    const art = ART[name]!();
    const seen = new Set<string>();
    const walk = (node: ArtNode) => {
      expect(['g', 'path', 'circle', 'ellipse', 'rect', 'mask']).toContain(node[0]);
      const layer = node[1].layer;
      if (typeof layer === 'string') {
        seen.add(layer);
        expect(typeof node[1].ox).toBe('number');
        expect(typeof node[1].oy).toBe('number');
      }
      node[2]?.forEach(walk);
    };
    art.tree.forEach(walk);
    expect(seen.size).toBeGreaterThan(3);
    for (const layer of seen) {
      expect(art.layers[layer]).toBeDefined();
      expect(art.still[layer]).toHaveLength(6);
    }
  });

  it('her drawings move her ponytail like his headband tails', () => {
    expect(ART['her-slim-ready']!().layers.pony).toEqual(ART['him-slim-ready']!().layers.tails);
    expect(ART['him-slim-ready']!().layers.pony).toBeUndefined();
  });

  it('one-shots play once and rest on their end pose; the Home loops repeat', () => {
    for (const name of names) {
      const once = /-(nod|pump|level|back|stage)$/.test(name);
      expect(ART[name]!().once === true).toBe(once);
    }
    // the fist pump rests with the fist down by the shoulder (PUMP_END = 30°), not reaching up
    expect(ART['him-athletic-pump']!().still.armR?.[2]).toBeCloseTo(30, 1);
  });
});

describe('words', () => {
  it('the mood follows the week the ring shows', () => {
    expect(moodFor({ ...WEEK, done: 2 })).toBe('kept');
    expect(moodFor({ ...WEEK, done: 0, last_week: 'missed' })).toBe('asleep');
    expect(moodFor({ ...WEEK, done: 0, last_week: 'frozen' })).toBe('asleep');
    expect(moodFor({ ...WEEK, done: 1, last_week: 'missed' })).toBe('ready'); // a workout wakes them
    expect(moodFor({ ...WEEK, done: 0, last_week: null })).toBe('ready'); // before the first week
    expect(moodFor({ ...WEEK, done: 0, last_week: 'kept' })).toBe('ready');
  });

  it('the body comes from the stage; only stage 1 knows the path', () => {
    expect(bodyFor({ stage: 1, path: 'lean' })).toBe('slim');
    expect(bodyFor({ stage: 1, path: 'chubby' })).toBe('chubby');
    expect(bodyFor({ stage: 2, path: 'chubby' })).toBe('athletic');
    expect(bodyFor({ stage: 3, path: 'lean' })).toBe('buff');
    expect(artKey('her', { stage: 2, path: 'lean' }, 'kept')).toBe('her-athletic-kept');
  });

  it('names, the bubble and the label never use body words or guilt', () => {
    expect(buddyName('him')).toBe('Mr. Locked-In');
    expect(buddyName('her')).toBe('Ms. Locked-In');
    expect(moodLine('asleep', { ...WEEK, done: 0 })).toBe('Locked-In’s resting. Ready when you are.');
    expect(moodLine('ready', WEEK)).toBe('1 more this week?');
    const all = [
      ...(['ready', 'kept', 'asleep'] as const).flatMap((m) => [
        moodLine(m, WEEK),
        figureLabel('him', m),
        figureLabel('her', m),
      ]),
    ].join(' ');
    expect(all).not.toMatch(/fat|chubby|weight|skinny|slim|weak|miss|sad|waiting/i);
  });
});

describe('celebrations (ADR 0039)', () => {
  const plain: Moment = { buddy: 'her', path: 'lean', stage_before: 1, stage_after: 1, won_back: false, comeback: false };

  it('only the biggest moment plays: comeback > new stage > level-up > new best > calm', () => {
    expect(celebration({ ...plain, comeback: true, stage_after: 2 }, true, 3)).toBe('back');
    expect(celebration({ ...plain, stage_after: 2 }, true, 3)).toBe('stage');
    expect(celebration(plain, true, 3)).toBe('level');
    expect(celebration(plain, false, 1)).toBe('pump');
    expect(celebration(plain, false, 0)).toBe('ready');
  });

  it('a new stage is drawn from the body before it; everything else from the body now', () => {
    expect(celebrationArt('her', { ...plain, stage_after: 2 }, 'stage')).toBe('her-slim-stage');
    expect(celebrationArt('him', { ...plain, path: 'chubby', stage_after: 2 }, 'stage')).toBe('him-chubby-stage');
    expect(celebrationArt('her', { ...plain, stage_before: 2, stage_after: 3 }, 'stage')).toBe('her-athletic-stage');
    expect(celebrationArt('her', { ...plain, stage_before: 3, stage_after: 3 }, 'pump')).toBe('her-buff-pump');
    expect(celebrationArt('him', { ...plain, path: 'chubby' }, 'back')).toBe('him-chubby-back');
    for (const kind of ['back', 'stage', 'level', 'pump', 'ready'] as const) {
      const name = celebrationArt('her', { ...plain, stage_after: kind === 'stage' ? 2 : 1 }, kind);
      expect(ART[name]).toBeDefined();
    }
  });

  it('words: kept weeks and muscle memory, never a gap, a drop or a body', () => {
    expect(celebrationLines({ ...plain, stage_after: 2 }, 'stage')).toEqual(['Athletic · 4 kept weeks. That’s consistency.']);
    expect(celebrationLines({ ...plain, stage_before: 2, stage_after: 3, won_back: true }, 'stage')).toEqual([
      'Buff again. That’s muscle memory.',
    ]);
    expect(celebrationLines(plain, 'pump')).toEqual([]);
    const all = [
      ...celebrationLines({ ...plain, comeback: true }, 'back'),
      ...celebrationLines({ ...plain, stage_after: 2, won_back: true }, 'stage'),
      ...(['back', 'stage', 'level', 'pump', 'ready'] as const).map((k) => celebrationLabel('her', k)),
    ].join(' ');
    expect(all).not.toMatch(/fat|chubby|weight|skinny|slim|lost|drop|days|missed|away|sad/i);
  });

  it('the nod: the last set of a main or finisher exercise only', () => {
    const set = { set: 3, sets: 3, kind: 'reps', part: 'main' };
    expect(nodsAfter(set)).toBe(true);
    expect(nodsAfter({ ...set, set: 2 })).toBe(false);
    expect(nodsAfter({ ...set, part: 'finisher' })).toBe(true);
    expect(nodsAfter({ ...set, part: 'warm_up' })).toBe(false);
    expect(nodsAfter({ ...set, kind: 'practice' })).toBe(false);
    expect(artKey('him', { stage: 2, path: 'lean' }, 'nod')).toBe('him-athletic-nod');
  });
});
