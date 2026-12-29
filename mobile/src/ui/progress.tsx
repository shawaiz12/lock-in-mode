/**
 * Deeper progress's drawings (ADR 0041), with react-native-svg:
 *
 *   LiftChart     one lift over time: a line through each workout's top set, new bests gold
 *   BlockBars     sets per training block, side by side
 *   ExampleChart  the free teaser: a faded sample line, labelled "Example" (never their data)
 *   PlanOption    one plan on the Pro screen (yearly / monthly), picked like a radio button
 *
 * The maths is in features/history/chart.ts (pure, tested); these only draw it.
 * Unity: LineRenderer positions from data; the bars are scaled quads.
 */
import { Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, G, Line, Path, Rect, Text as SvgText } from 'react-native-svg';

import type { BlockTrend, ExerciseHistory } from '@/api/endpoints';
import { barHeights, dots, linePath } from '@/features/history/chart';
import { dayLabel, valueText } from '@/features/history/words';
import { chunky, font, makeStyles, space, usePalette } from '@/ui/theme';

const HEIGHT = 200;
const PAD = 22;

/** The screen's width minus its padding and the card's: the graph fills the card. */
function useChartWidth(): number {
  const { width } = useWindowDimensions();
  return Math.max(220, Math.min(width, 560) - space.m * 2 - 32);
}

export function LiftChart({ history }: { history: ExerciseHistory }) {
  const styles = useStyles();
  const palette = usePalette();
  const width = useChartWidth();
  const values = history.points.map((p) => p.value);
  const placed = dots(values, { width, height: HEIGHT, pad: PAD }, history.measure === 'help');
  const bestTimes = new Set(history.bests.map((b) => b.at));
  const first = history.points[0];
  const last = history.points.at(-1);
  if (!first || !last) return null;
  // The best on the top line: for help on an assisted machine that's the smallest number.
  const range = [Math.min(...values), Math.max(...values)] as const;
  const [low, high] = history.measure === 'help' ? [range[1], range[0]] : range;
  const label = `Graph of ${history.exercise.name}: from ${valueText(first.value, history.measure)} to ${valueText(
    last.value,
    history.measure,
  )} over ${values.length} ${values.length === 1 ? 'workout' : 'workouts'}, best ${valueText(high, history.measure)}`;
  return (
    <View style={styles.chartCard} accessible accessibilityLabel={label}>
      <Svg width={width} height={HEIGHT}>
        {/* The best and the lowest, each on its own line (a flat line: one, in the middle). */}
        {low === high ? (
          <SvgText x={0} y={HEIGHT / 2 - 10} fontFamily={font.bold} fontSize={12} fill={palette.muted}>
            {valueText(high, history.measure)}
          </SvgText>
        ) : (
          <>
            <Line x1={0} y1={PAD} x2={width} y2={PAD} stroke={palette.line} strokeWidth={1.5} />
            <Line x1={0} y1={HEIGHT - PAD} x2={width} y2={HEIGHT - PAD} stroke={palette.line} strokeWidth={1.5} />
            <SvgText x={0} y={PAD - 5} fontFamily={font.bold} fontSize={12} fill={palette.muted}>
              {valueText(high, history.measure)}
            </SvgText>
            <SvgText x={0} y={HEIGHT - PAD + 15} fontFamily={font.bold} fontSize={12} fill={palette.muted}>
              {valueText(low, history.measure)}
            </SvgText>
          </>
        )}
        {placed.length > 1 ? (
          <Path
            d={linePath(placed)}
            stroke={palette.brand}
            strokeWidth={3}
            strokeLinejoin="round"
            strokeLinecap="round"
            fill="none"
          />
        ) : null}
        {placed.map((dot, i) => {
          const best = bestTimes.has(history.points[i]?.finished_at ?? '');
          return (
            <Circle
              key={history.points[i]?.finished_at ?? i}
              cx={dot.x}
              cy={dot.y}
              r={best ? 7 : 4.5}
              fill={best ? palette.gold : palette.brand}
              stroke={best ? palette.outline : palette.card}
              strokeWidth={best ? 1.5 : 2}
            />
          );
        })}
      </Svg>
      <View style={styles.chartDates}>
        <Text style={styles.scaleText}>{dayLabel(first.finished_at)}</Text>
        {values.length > 1 ? <Text style={styles.scaleText}>{dayLabel(last.finished_at)}</Text> : null}
      </View>
      <View style={styles.legend}>
        <View style={[styles.legendDot, { backgroundColor: palette.gold }]} />
        <Text style={styles.scaleText}>New best</Text>
      </View>
    </View>
  );
}

const BAR_HEIGHT = 110;

/** Sets per block: the habit made visible, block by block. */
export function BlockBars({ blocks }: { blocks: BlockTrend[] }) {
  const styles = useStyles();
  const palette = usePalette();
  const width = useChartWidth();
  const heights = barHeights(
    blocks.map((b) => b.sets),
    BAR_HEIGHT,
  );
  const slot = width / Math.max(blocks.length, 1);
  const bar = Math.min(44, slot * 0.6);
  const label = blocks.map((b) => `Block ${b.block}: ${b.sets} sets`).join(', ');
  return (
    <View style={styles.chartCard} accessible accessibilityLabel={`Sets per block. ${label}`}>
      <Svg width={width} height={BAR_HEIGHT + 40}>
        {blocks.map((b, i) => {
          const h = Math.max(heights[i] ?? 0, b.sets > 0 ? 4 : 0);
          const x = slot * i + (slot - bar) / 2;
          return (
            <G key={b.block}>
              <Rect
                x={x}
                y={BAR_HEIGHT - h + 16}
                width={bar}
                height={h}
                rx={8}
                fill={b.current ? palette.brand : palette.chip}
                stroke={palette.edge}
                strokeWidth={b.current ? 0 : 1.5}
              />
              <SvgText
                x={x + bar / 2}
                y={BAR_HEIGHT - h + 10}
                textAnchor="middle"
                fontFamily={font.heavy}
                fontSize={13}
                fill={palette.text}
              >
                {String(b.sets)}
              </SvgText>
              <SvgText
                x={x + bar / 2}
                y={BAR_HEIGHT + 34}
                textAnchor="middle"
                fontFamily={font.bold}
                fontSize={12}
                fill={palette.muted}
              >
                {`B${b.block}`}
              </SvgText>
            </G>
          );
        })}
      </Svg>
      <Text style={styles.scaleText}>Sets per block</Text>
    </View>
  );
}

const EXAMPLE = [8, 9, 9, 11, 10, 12, 14];

/** The free teaser: a sample line, faded and labelled, so it can't be mistaken for theirs. */
export function ExampleChart() {
  const styles = useStyles();
  const palette = usePalette();
  const width = useChartWidth();
  const placed = dots(EXAMPLE, { width, height: 120, pad: PAD });
  return (
    <View style={styles.example} accessible accessibilityLabel="Example graph, not your data">
      <Svg width={width} height={120} opacity={palette.dark ? 0.6 : 0.4}>
        <Path d={linePath(placed)} stroke={palette.brand} strokeWidth={3} fill="none" strokeLinejoin="round" />
        {placed.map((dot) => (
          <Circle key={`${dot.x}`} cx={dot.x} cy={dot.y} r={4} fill={palette.brand} />
        ))}
      </Svg>
      <Text style={styles.exampleTag}>Example</Text>
    </View>
  );
}

/** One plan, picked like a radio button: the yearly one shows the trial and its saving. */
export function PlanOption({
  name,
  price,
  detail,
  trialDays,
  picked,
  save,
  onPick,
}: {
  name: string;
  /** "$29.99 a year", or the store's own price. */
  price: string;
  /** A smaller extra: "$2.50 a month". */
  detail?: string | null;
  trialDays: number;
  picked: boolean;
  save: string | null;
  onPick: () => void;
}) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ checked: picked }}
      accessibilityLabel={`${name}, ${price}${trialDays ? `, ${trialDays} days free` : ''}`}
      onPress={onPick}
      style={({ pressed }) => [styles.plan, picked && styles.planPicked, pressed && styles.planDown]}
    >
      <View style={[styles.radio, picked && styles.radioOn]}>{picked ? <View style={styles.radioDot} /> : null}</View>
      <View style={styles.grow}>
        <View style={styles.planTop}>
          <Text style={styles.planName}>{name}</Text>
          {save ? (
            <View style={styles.saveTag}>
              <Text style={styles.saveText}>{save}</Text>
            </View>
          ) : null}
        </View>
        <Text style={styles.planPrice}>
          {price}
          {detail ? ` · ${detail}` : ''}
        </Text>
        {trialDays ? <Text style={styles.planTrial}>{trialDays} days free</Text> : null}
      </View>
    </Pressable>
  );
}

const useStyles = makeStyles((p) => ({
  grow: { flex: 1 },
  chartCard: {
    ...chunky,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 20,
    padding: 14,
    gap: 6,
  },
  chartDates: { flexDirection: 'row', justifyContent: 'space-between' },
  scaleText: { fontFamily: font.bold, color: p.muted, fontSize: 12 },
  legend: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  legendDot: { width: 10, height: 10, borderRadius: 5, borderWidth: 1, borderColor: p.outline },
  example: { alignItems: 'center', gap: 4 },
  exampleTag: {
    fontFamily: font.bold,
    color: p.muted,
    fontSize: 12,
    letterSpacing: 0.8,
    textTransform: 'uppercase',
  },
  plan: {
    ...chunky,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 18,
    padding: 14,
  },
  planPicked: { borderColor: p.brand },
  planDown: { borderBottomWidth: 2, marginTop: 3 },
  radio: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: p.edge,
    alignItems: 'center',
    justifyContent: 'center',
  },
  radioOn: { borderColor: p.brand },
  radioDot: { width: 12, height: 12, borderRadius: 6, backgroundColor: p.brand },
  planTop: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  planName: { fontFamily: font.heavy, color: p.text, fontSize: 18 },
  planPrice: { fontFamily: font.bold, color: p.text, fontSize: 15, marginTop: 2 },
  planTrial: { fontFamily: font.bold, color: p.chipText, fontSize: 13, marginTop: 2 },
  saveTag: { backgroundColor: p.chip, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  saveText: { fontFamily: font.bold, color: p.chipText, fontSize: 12 },
}));
