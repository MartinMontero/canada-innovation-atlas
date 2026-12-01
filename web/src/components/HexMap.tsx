import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BEACON, COMPUTE, WONDER } from "../colors";
import { NEIGHBOURS, center, edgeOffsets, key, pointToHex, vertices } from "../hex";
import { formatMetric, regionName, t } from "../i18n";
import type { LensStyle } from "../lens";
import type { Bundle, Finding, Grid, Lang, Selection } from "../types";

export type PresetId = "national" | "qc_windsor" | "bc_coast" | "ab_corridor" | "atlantic" | "north";

interface View {
  cx: number;
  cy: number;
  k: number; // CSS pixels per metre
}

interface Props {
  bundle: Bundle;
  lens: LensStyle;
  lang: Lang;
  selection: Selection;
  highlight: Finding | null;
  inset: Grid | null;
  fitRequest: { bounds: Bounds; seq: number } | null;
  /** Screen space covered by floating panels; fits centre the map in what is left. */
  safe?: { top: number; right: number; bottom: number; left: number };
  onSelect: (s: Selection) => void;
}

export type Bounds = [number, number, number, number];

interface Built {
  fills: Map<string, Path2D>;
  provinces: Path2D;
  cmas: Path2D;
  coast: Path2D;
}

function buildPaths(grid: Grid, lens: LensStyle): Built {
  const d = grid.meta.spacing_m;
  const verts = vertices(d);
  const edges = edgeOffsets(d);
  const c = grid.columns;
  const idx = new Map<string, number>();
  for (let i = 0; i < c.q.length; i++) idx.set(key(c.q[i]!, c.r[i]!), i);
  const fills = new Map<string, Path2D>();
  const provinces = new Path2D();
  const cmas = new Path2D();
  const coast = new Path2D();
  for (let i = 0; i < c.q.length; i++) {
    const q = c.q[i]!;
    const r = c.r[i]!;
    const [x, y] = center(q, r, d);
    const color = lens.colorOf(c.cma[i] ?? null, c.pr[i]!, c.biome[i]!);
    let p = fills.get(color);
    if (!p) {
      p = new Path2D();
      fills.set(color, p);
    }
    p.moveTo(x + verts[0]![0], y + verts[0]![1]);
    for (let k = 1; k < 6; k++) p.lineTo(x + verts[k]![0], y + verts[k]![1]);
    p.closePath();
    NEIGHBOURS.forEach(([dq, dr], n) => {
      const j = idx.get(key(q + dq, r + dr));
      const [a, b] = edges[n]!;
      if (j === undefined) {
        coast.moveTo(x + a[0], y + a[1]);
        coast.lineTo(x + b[0], y + b[1]);
      }
      if (j === undefined || c.pr[j] !== c.pr[i]) {
        provinces.moveTo(x + a[0], y + a[1]);
        provinces.lineTo(x + b[0], y + b[1]);
      } else if (c.cma[i] && c.cma[j] !== c.cma[i]) {
        cmas.moveTo(x + a[0], y + a[1]);
        cmas.lineTo(x + b[0], y + b[1]);
      }
    });
  }
  return { fills, provinces, cmas, coast };
}

// Outline of the set of hexes for which `inSet(i)` is true.
function outline(grid: Grid, inSet: (i: number) => boolean): Path2D {
  const d = grid.meta.spacing_m;
  const edges = edgeOffsets(d);
  const c = grid.columns;
  const idx = new Map<string, number>();
  for (let i = 0; i < c.q.length; i++) idx.set(key(c.q[i]!, c.r[i]!), i);
  const p = new Path2D();
  for (let i = 0; i < c.q.length; i++) {
    if (!inSet(i)) continue;
    const [x, y] = center(c.q[i]!, c.r[i]!, d);
    NEIGHBOURS.forEach(([dq, dr], n) => {
      const j = idx.get(key(c.q[i]! + dq, c.r[i]! + dr));
      if (j === undefined || !inSet(j)) {
        const [a, b] = edges[n]!;
        p.moveTo(x + a[0], y + a[1]);
        p.lineTo(x + b[0], y + b[1]);
      }
    });
  }
  return p;
}

export function gridBounds(grid: Grid, keep: (i: number) => boolean = () => true): Bounds {
  const d = grid.meta.spacing_m;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const c = grid.columns;
  for (let i = 0; i < c.q.length; i++) {
    if (!keep(i)) continue;
    const [x, y] = center(c.q[i]!, c.r[i]!, d);
    x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
  }
  return [x0 - d, y0 - d, x1 + d, y1 + d];
}

export function HexMap({ bundle, lens, lang, selection, highlight, inset, fitRequest, onSelect, safe }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState<[number, number]>([800, 600]);
  const [view, setView] = useState<View | null>(null);
  const [hover, setHover] = useState<{ i: number; sx: number; sy: number } | null>(null);
  const drag = useRef<{ x: number; y: number; cx: number; cy: number; moved: boolean } | null>(null);

  const grid = bundle.grid;
  const d = grid.meta.spacing_m;
  const cols = grid.columns;
  const index = useMemo(() => {
    const m = new Map<string, number>();
    for (let i = 0; i < cols.q.length; i++) m.set(key(cols.q[i]!, cols.r[i]!), i);
    return m;
  }, [cols]);
  const cmaById = useMemo(() => new Map(bundle.regions.cma.map((c) => [c.id, c])), [bundle]);
  const erById = useMemo(() => new Map(bundle.regions.er.map((e) => [e.id, e])), [bundle]);
  const prById = useMemo(() => new Map(bundle.regions.pr.map((p) => [p.id, p])), [bundle]);

  const built = useMemo(() => buildPaths(grid, lens), [grid, lens]);
  const builtInset = useMemo(() => (inset ? buildPaths(inset, lens) : null), [inset, lens]);
  // Outline a set of regions. When a 10 km inset is active and the regions are CMAs that it covers,
  // outline them on the inset grid so the outline matches the 10 km fills (Phase 5 finding).
  const regionOutline = useCallback((level: "cma" | "er" | "pr", ids: Set<string>): Path2D => {
    const pick = (g: Grid) => (level === "pr" ? g.columns.pr : level === "er" ? g.columns.er : g.columns.cma);
    if (inset && level === "cma") {
      const col = pick(inset);
      if (col.some((v) => v !== null && ids.has(v))) return outline(inset, (i) => ids.has(col[i] ?? ""));
    }
    const col = pick(grid);
    return outline(grid, (i) => ids.has(col[i] ?? ""));
  }, [grid, inset]);
  const highlightPath = useMemo(
    () => (highlight ? regionOutline(highlight.highlight.level, new Set(highlight.highlight.ids)) : null),
    [highlight, regionOutline]);
  const selectionPath = useMemo(
    () => (selection ? regionOutline(selection.level, new Set([selection.id])) : null),
    [selection, regionOutline]);

  const fit = useCallback((b: Bounds) => {
    const [w, h] = size;
    // Fit into the area the floating panels leave free (when it is big enough), centred there.
    const s = safe && w - safe.left - safe.right > 240 && h - safe.top - safe.bottom > 200 ? safe : { top: 0, right: 0, bottom: 0, left: 0 };
    const fw = w - s.left - s.right;
    const fh = h - s.top - s.bottom;
    const k = Math.min(fw / (b[2] - b[0]), fh / (b[3] - b[1])) * 0.95;
    const fcx = s.left + fw / 2;
    const fcy = s.top + fh / 2;
    setView({ cx: (b[0] + b[2]) / 2 + (w / 2 - fcx) / k, cy: (b[1] + b[3]) / 2 - (h / 2 - fcy) / k, k });
  }, [size, safe]);

  // Canvas labels use the page's web font: redraw once fonts have loaded.
  useEffect(() => {
    document.fonts?.ready.then(() => setSize((s) => [s[0], s[1]])).catch(() => {});
  }, []);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => {
      if (e) setSize([Math.max(200, e.contentRect.width), Math.max(200, e.contentRect.height)]);
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Until the user pans or zooms, keep the latest requested bounds fitted to the current size,
  // so the first layout pass (and later resizes) never leave Canada cropped.
  const userMoved = useRef(false);
  const lastBounds = useRef<Bounds | null>(null);
  useEffect(() => {
    if (!lastBounds.current) lastBounds.current = gridBounds(grid);
    if (!view || !userMoved.current) fit(lastBounds.current);
  }, [size, grid]);

  useEffect(() => {
    if (fitRequest) {
      lastBounds.current = fitRequest.bounds;
      userMoved.current = false;
      fit(fitRequest.bounds);
    }
  }, [fitRequest, fit]);

  // ---------------------------------------------------------------- draw
  useEffect(() => {
    const cv = canvas.current;
    if (!cv || !view) return;
    const dpr = window.devicePixelRatio || 1;
    const [w, h] = size;
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    const ctx = cv.getContext("2d");
    if (!ctx) return;
    const css = getComputedStyle(cv);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = css.getPropertyValue("--map-sea").trim() || "#dfe7ef";
    ctx.fillRect(0, 0, cv.width, cv.height);

    const toWorld = () => ctx.setTransform(dpr * view.k, 0, 0, -dpr * view.k, dpr * (w / 2 - view.cx * view.k), dpr * (h / 2 + view.cy * view.k));
    toWorld();
    const px = 1 / view.k;
    const cssv = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
    const glow = cssv("--map-coast-glow", "");
    const paint = (b: Built, cmaWidth: number) => {
      if (glow) {
        // Shallow-water glow along the coast, drawn under the land so only its outer half shows.
        ctx.strokeStyle = glow;
        ctx.lineWidth = 9 * px;
        ctx.lineJoin = "round";
        ctx.stroke(b.coast);
      }
      b.fills.forEach((path, color) => {
        ctx.fillStyle = color;
        ctx.fill(path);
      });
      ctx.strokeStyle = cssv("--map-cma-line", "rgba(40,40,40,0.55)");
      ctx.lineWidth = cmaWidth * px;
      ctx.stroke(b.cmas);
      ctx.strokeStyle = css.getPropertyValue("--map-border").trim() || "#3a3a3a";
      ctx.lineWidth = 1.4 * px;
      ctx.stroke(b.provinces);
    };
    paint(built, 0.7);
    if (builtInset) paint(builtInset, 0.9);
    if (highlightPath) {
      ctx.strokeStyle = "#d62d20";
      ctx.lineWidth = 3 * px;
      ctx.stroke(highlightPath);
    }
    if (selectionPath) {
      ctx.strokeStyle = cssv("--map-select-under", "#111");
      ctx.lineWidth = 3.2 * px;
      ctx.stroke(selectionPath);
      ctx.strokeStyle = cssv("--map-select", "#fff");
      ctx.lineWidth = 1.4 * px;
      ctx.stroke(selectionPath);
    }
    if (hover) {
      const [x, y] = center(cols.q[hover.i]!, cols.r[hover.i]!, d);
      const v = vertices(d);
      ctx.beginPath();
      ctx.moveTo(x + v[0]![0], y + v[0]![1]);
      for (let k = 1; k < 6; k++) ctx.lineTo(x + v[k]![0], y + v[k]![1]);
      ctx.closePath();
      ctx.strokeStyle = cssv("--map-select", "#111");
      ctx.lineWidth = 2 * px;
      ctx.stroke();
    }

    // Screen-space overlays: cities, wonders, labels.
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const toScreen = (x: number, y: number): [number, number] => [w / 2 + (x - view.cx) * view.k, h / 2 - (y - view.cy) * view.k];
    const hexPx = d * view.k;
    for (const c of bundle.features.cities) {
      const isCma = c.cmatype === "B";
      if (!isCma && hexPx < 14) continue;
      const [sx, sy] = toScreen(...center(c.q, c.r, d));
      if (sx < -20 || sy < -20 || sx > w + 20 || sy > h + 20) continue;
      ctx.beginPath();
      ctx.arc(sx, sy, isCma ? 3.4 : 2.2, 0, 2 * Math.PI);
      ctx.fillStyle = cssv("--map-city", "#1b1b1b");
      ctx.fill();
      ctx.strokeStyle = cssv("--map-city-ring", "#fff");
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }
    for (const wd of bundle.features.wonders.items) {
      const [sx, sy] = toScreen(...center(wd.q, wd.r, d));
      const off = Math.max(6, hexPx * 0.28);
      ctx.beginPath();
      ctx.moveTo(sx + off, sy - off - 5);
      ctx.lineTo(sx + off + 5, sy - off);
      ctx.lineTo(sx + off, sy - off + 5);
      ctx.lineTo(sx + off - 5, sy - off);
      ctx.closePath();
      ctx.fillStyle = WONDER;
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    // Global Innovation Cluster head offices: larger blue diamonds, lower-left of the city hex.
    if (bundle.layers.cluster_beacons?.display) {
      for (const b of bundle.features.beacons.items) {
        const [sx, sy] = toScreen(...center(b.q, b.r, d));
        const off = Math.max(6, hexPx * 0.28);
        const cx = sx - off;
        const cy = sy + off;
        ctx.beginPath();
        ctx.moveTo(cx, cy - 8);
        ctx.lineTo(cx + 8, cy);
        ctx.lineTo(cx, cy + 8);
        ctx.lineTo(cx - 8, cy);
        ctx.closePath();
        ctx.fillStyle = BEACON;
        ctx.fill();
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }
    }
    // AI compute & infrastructure (BC only): orange squares, upper-left of the hex; several on one hex fan out.
    if (bundle.layers.ai_compute?.display) {
      const perHex = new Map<string, number>();
      for (const s of bundle.features.ai_compute.items) {
        const k = `${s.q},${s.r}`;
        const n = perHex.get(k) ?? 0;
        perHex.set(k, n + 1);
        const [sx, sy] = toScreen(...center(s.q, s.r, d));
        const off = Math.max(6, hexPx * 0.28);
        const cx = sx - off + (n % 3) * 7;
        const cy = sy - off + Math.floor(n / 3) * 7;
        ctx.fillStyle = COMPUTE;
        ctx.fillRect(cx - 4, cy - 4, 8, 8);
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 1;
        ctx.strokeRect(cx - 4, cy - 4, 8, 8);
      }
    }
    ctx.font = cssv("--map-label-font", "600 12px system-ui, -apple-system, 'Segoe UI', sans-serif");
    ctx.textBaseline = "middle";
    // Labels: largest cities first; a label is placed right of its dot, else left, and skipped
    // if it would overlap a label already placed (Phase 5: overlapping labels in the corridor view).
    const minPop = hexPx > 30 ? 0 : hexPx > 12 ? 300000 : 900000;
    const placed: [number, number, number, number][] = [];
    const overlaps = (r: [number, number, number, number]) =>
      placed.some((p) => r[0] < p[2] && r[2] > p[0] && r[1] < p[3] && r[3] > p[1]);
    const labelled = bundle.features.cities
      .filter((c) => c.cmatype === "B")
      .map((c) => ({ c, pop: cmaById.get(c.id)?.metrics.population?.value }))
      .filter((x): x is { c: (typeof x)["c"]; pop: number } => typeof x.pop === "number" && x.pop >= minPop)
      .sort((a, b) => b.pop - a.pop);
    for (const { c } of labelled) {
      const [sx, sy] = toScreen(...center(c.q, c.r, d));
      if (sx < 0 || sy < 0 || sx > w || sy > h) continue;
      const tw = ctx.measureText(c.name).width;
      const right: [number, number, number, number] = [sx + 5, sy - 8, sx + 9 + tw, sy + 8];
      const left: [number, number, number, number] = [sx - 9 - tw, sy - 8, sx - 5, sy + 8];
      const box = !overlaps(right) && right[2] <= w ? right : !overlaps(left) && left[0] >= 0 ? left : null;
      if (!box) continue;
      placed.push(box);
      ctx.lineWidth = 3;
      ctx.strokeStyle = cssv("--map-label-halo", "rgba(255,255,255,0.9)");
      ctx.strokeText(c.name, box[0] + 2, sy);
      ctx.fillStyle = cssv("--map-label", "#111");
      ctx.fillText(c.name, box[0] + 2, sy);
    }
  }, [view, size, built, builtInset, highlightPath, selectionPath, hover, bundle, cols, d, cmaById]);

  // ---------------------------------------------------------------- interaction
  const worldAt = (ex: number, ey: number): [number, number] | null => {
    if (!view || !canvas.current) return null;
    const rect = canvas.current.getBoundingClientRect();
    const sx = ex - rect.left;
    const sy = ey - rect.top;
    return [view.cx + (sx - size[0] / 2) / view.k, view.cy - (sy - size[1] / 2) / view.k];
  };
  const hexAt = (ex: number, ey: number): number | null => {
    const p = worldAt(ex, ey);
    if (!p) return null;
    const [q, r] = pointToHex(p[0], p[1], d);
    return index.get(key(q, r)) ?? null;
  };

  const onPointerDown = (e: React.PointerEvent) => {
    if (!view) return;
    (e.target as Element).setPointerCapture(e.pointerId);
    drag.current = { x: e.clientX, y: e.clientY, cx: view.cx, cy: view.cy, moved: false };
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const g = drag.current;
    if (g && view) {
      const dx = e.clientX - g.x;
      const dy = e.clientY - g.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) g.moved = true;
      if (g.moved) {
        userMoved.current = true;
        setView({ ...view, cx: g.cx - dx / view.k, cy: g.cy + dy / view.k });
        setHover(null);
        return;
      }
    }
    const i = hexAt(e.clientX, e.clientY);
    const rect = canvas.current?.getBoundingClientRect();
    setHover(i === null || !rect ? null : { i, sx: e.clientX - rect.left, sy: e.clientY - rect.top });
  };
  const onPointerUp = (e: React.PointerEvent) => {
    const g = drag.current;
    drag.current = null;
    if (g && !g.moved) {
      const i = hexAt(e.clientX, e.clientY);
      if (i === null) return;
      const cma = cols.cma[i];
      onSelect(cma ? { level: "cma", id: cma } : { level: "er", id: cols.er[i]! });
    }
  };
  const zoomBy = useCallback((f: number, at?: [number, number]) => {
    userMoved.current = true;
    setView((v) => {
      if (!v) return v;
      const k = Math.min(Math.max(v.k * f, 1e-5), 0.02);
      if (!at) return { ...v, k };
      const [wx, wy] = at;
      return { cx: wx - (wx - v.cx) * (v.k / k), cy: wy - (wy - v.cy) * (v.k / k), k };
    });
  }, []);
  useEffect(() => {
    const cv = canvas.current;
    if (!cv) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const p = worldAt(e.clientX, e.clientY);
      zoomBy(e.deltaY < 0 ? 1.2 : 1 / 1.2, p ?? undefined);
    };
    cv.addEventListener("wheel", onWheel, { passive: false });
    return () => cv.removeEventListener("wheel", onWheel);
  });
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!view) return;
    const step = 80 / view.k;
    const moves: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    const mv = moves[e.key];
    if (mv) {
      e.preventDefault();
      userMoved.current = true;
      setView({ ...view, cx: view.cx + mv[0], cy: view.cy + mv[1] });
    } else if (e.key === "+" || e.key === "=") zoomBy(1.25);
    else if (e.key === "-") zoomBy(0.8);
  };

  const tip = (() => {
    if (!hover) return null;
    const i = hover.i;
    const cma = cols.cma[i] ? cmaById.get(cols.cma[i]!) : undefined;
    const er = erById.get(cols.er[i]!);
    const pr = prById.get(cols.pr[i]!);
    const name = cma ? cma.name : er ? regionName(er.name, lang) : "";
    const prName = pr ? (lang === "fr" ? pr.name_fr : pr.name) : "";
    let value = "";
    if (lens.metric && lens.level === "cma" && cma) value = formatMetric(lens.metric, cma.metrics[lens.metric], lang);
    if (lens.metric && lens.level === "pr" && pr) value = formatMetric(lens.metric, pr.metrics[lens.metric], lang);
    return { name, prName, value };
  })();

  return (
    <div ref={wrap} className="map-wrap">
      <canvas
        ref={canvas}
        className="map-canvas"
        style={{ width: size[0], height: size[1] }}
        tabIndex={0}
        role="img"
        aria-label={`${t("title", lang)}. ${t("selectHint", lang)}`}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => setHover(null)}
        onKeyDown={onKeyDown}
      />
      <div className="map-zoom">
        <button type="button" aria-label={t("zoomIn", lang)} onClick={() => zoomBy(1.4)}>+</button>
        <button type="button" aria-label={t("zoomOut", lang)} onClick={() => zoomBy(1 / 1.4)}>−</button>
      </div>
      {tip && hover && (
        <div className="map-tip" style={{ left: Math.min(hover.sx + 14, size[0] - 220), top: hover.sy + 14 }}>
          <strong>{tip.name}</strong>
          <span>{tip.prName}</span>
          {tip.value && <span className="map-tip-value">{tip.value}</span>}
        </div>
      )}
    </div>
  );
}
