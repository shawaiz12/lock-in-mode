/** Walks a buddy drawing (ADR 0064): every shape, with the layers around it, outermost first. */
import type { ArtNode, Part } from '@/features/buddy/types';

export function eachNode(parts: Part[], visit: (node: ArtNode, layers: string[]) => void, layers: string[] = []): void {
  const shapes = (node: ArtNode) => {
    visit(node, layers);
    node[2]?.forEach(shapes);
  };
  for (const part of parts) {
    if ('draw' in part) part.draw.forEach(shapes);
    else eachNode(part.parts, visit, part.layer ? [...layers, part.layer] : layers);
  }
}
