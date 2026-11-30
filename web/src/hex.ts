// Pointy-top axial hex geometry in Canada Albers metres (matches pipeline/builders/hexgrid.py).
//   x = d (q + r/2),  y = 1.5 s r,  s = d / sqrt(3)

export const SQRT3 = Math.sqrt(3);

export function side(d: number): number {
  return d / SQRT3;
}

export function center(q: number, r: number, d: number): [number, number] {
  return [d * (q + r / 2), 1.5 * side(d) * r];
}

export function vertices(d: number): [number, number][] {
  const s = side(d);
  const out: [number, number][] = [];
  for (let k = 0; k < 6; k++) {
    const a = ((30 + 60 * k) * Math.PI) / 180;
    out.push([s * Math.cos(a), s * Math.sin(a)]);
  }
  return out;
}

// World point -> containing hex (cube rounding).
export function pointToHex(x: number, y: number, d: number): [number, number] {
  const r = y / (1.5 * side(d));
  const q = x / d - r / 2;
  const cx = q;
  const cz = r;
  const cy = -cx - cz;
  let rx = Math.round(cx);
  let ry = Math.round(cy);
  let rz = Math.round(cz);
  const dx = Math.abs(rx - cx);
  const dy = Math.abs(ry - cy);
  const dz = Math.abs(rz - cz);
  if (dx > dy && dx > dz) rx = -ry - rz;
  else if (dy > dz) ry = -rx - rz;
  else rz = -rx - ry;
  return [rx, rz];
}

export const NEIGHBOURS: [number, number][] = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]];

// For each neighbour direction, the two vertex offsets of the shared edge.
export function edgeOffsets(d: number): [[number, number], [number, number]][] {
  const s = side(d);
  return NEIGHBOURS.map(([dq, dr]) => {
    const [dx, dy] = center(dq, dr, d);
    const a = Math.atan2(dy, dx);
    const a1 = a - Math.PI / 6;
    const a2 = a + Math.PI / 6;
    return [[s * Math.cos(a1), s * Math.sin(a1)], [s * Math.cos(a2), s * Math.sin(a2)]];
  });
}

export function key(q: number, r: number): string {
  return `${q},${r}`;
}
