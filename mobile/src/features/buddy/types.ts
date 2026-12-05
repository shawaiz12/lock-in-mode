/**
 * The buddy's drawings as data (ADR 0038), written by art/character/export_app.py from the
 * same rig as the model sheet. Never edited by hand: change the rig and run the exporter.
 */

/** Props for react-native-svg, already renamed (`strokeWidth`, `fillOpacity` …). A group
 * that moves also has `layer` (its keyframes' name) and `ox`/`oy` (the point it turns on). */
export type ArtProps = Record<string, string | number>;

export type ArtTag = 'g' | 'path' | 'circle' | 'ellipse' | 'rect' | 'mask';

/** One element: tag, props, and children for groups and masks. */
export type ArtNode = [ArtTag, ArtProps] | [ArtTag, ArtProps, ArtNode[]];

/** [move x, move y, turn (degrees, clockwise), stretch x, stretch y, opacity]. */
export type Pose = [number, number, number, number, number, number];

/** [percent of the loop, ...Pose]. */
export type Frame = [number, number, number, number, number, number, number];

/** [seconds per loop, delay seconds, frames]. */
export type Track = [number, number, Frame[]];

export type BuddyArt = {
  viewBox: string;
  tree: ArtNode[];
  /** Keyframes per layer name. */
  layers: Record<string, Track>;
  /** The resting pose per layer, for "reduce motion" (one-shots: the end pose). */
  still: Record<string, Pose>;
  /** One-shots (ADR 0039): play once, then hold the end pose. */
  once?: boolean;
};
