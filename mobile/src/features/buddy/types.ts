/**
 * The buddy's drawings as data (ADR 0038), written by art/character/export_app.py from the
 * same rig as the model sheet. Never edited by hand: change the rig and run the exporter.
 */

/** Props for react-native-svg, already renamed (`strokeWidth`, `fillOpacity` …). */
export type ArtProps = Record<string, string | number>;

export type ArtTag = 'g' | 'path' | 'circle' | 'ellipse' | 'rect' | 'mask';

/** One element: tag, props, and children for groups and masks. */
export type ArtNode = [ArtTag, ArtProps] | [ArtTag, ArtProps, ArtNode[]];

/** Shapes that never move against each other: painted once into a small picture (ADR 0064).
 * `box`: [x, y, width, height] around them. `outline`: from the ink outline pass. */
export type Draw = { draw: ArtNode[]; box: [number, number, number, number]; outline?: true };

/** Parts that move together: on a layer's keyframes, or standing still at an angle (`pose`).
 * `ox`/`oy`: the point they turn on. */
export type Group = { layer?: string; pose?: Pose; ox: number; oy: number; parts: Part[] };

export type Part = Draw | Group;

/** [move x, move y, turn (degrees, clockwise), stretch x, stretch y, opacity]. */
export type Pose = [number, number, number, number, number, number];

/** [percent of the loop, ...Pose]. */
export type Frame = [number, number, number, number, number, number, number];

/** [seconds per loop, delay seconds, frames]. */
export type Track = [number, number, Frame[]];

export type BuddyArt = {
  viewBox: string;
  /** Back to front. */
  parts: Part[];
  /** Keyframes per layer name. */
  layers: Record<string, Track>;
  /** The resting pose per layer, for "reduce motion" (one-shots: the end pose). */
  still: Record<string, Pose>;
  /** One-shots (ADR 0039): play once, then hold the end pose. */
  once?: boolean;
};
