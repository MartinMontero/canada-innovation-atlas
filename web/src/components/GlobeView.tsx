// 3D globe view (Cesium), loaded lazily: visitors who stay on the 2D map never download it.
// Reads the same bundle and lens as the 2D map. Hexes in measured places are raised by their
// lens class (the same quantile classes and colours as the 2D legend): height carries no number
// that is not on the legend. N/A and estimated places stay low and grey, never raised as zero.
import {
  BoundingSphere, Cartesian2, Cartesian3, Color, ColorGeometryInstanceAttribute, ComponentDatatype, defined,
  Geometry, GeometryAttribute, GeometryAttributes, GeometryInstance, HeadingPitchRange, ImageryLayer, Ion, LabelCollection, LabelStyle,
  Math as CMath, Model, NearFarScalar, PerInstanceColorAppearance, PerspectiveFrustum, Primitive,
  PrimitiveType, Matrix4, ScreenSpaceEventHandler, ScreenSpaceEventType, Terrain, TileMapServiceImageryProvider,
  Transforms, VerticalOrigin, Viewer, buildModuleUrl,
} from "cesium";
import { useEffect, useMemo, useRef, useState } from "react";
import { CANADA_VIEW, CESIUM_ION_TOKEN, MAX_EXTRUSION_M } from "../cesium/config";
import { NO_DATA, NO_DEALS, RAMP } from "../colors";
import { toAlbers, toLonLat } from "../geo";
import { center, key, pointToHex, vertices } from "../hex";
import { formatMetric, regionName } from "../i18n";
import type { LensStyle } from "../lens";
import type { Bundle, Grid, Lang, Selection } from "../types";

type Bounds = [number, number, number, number];
type LonLatBounds = [number, number, number, number];
type SafeInsets = { top: number; right: number; bottom: number; left: number };
type PlaceSelection = Exclude<Selection, null>;
type MarkerPick = { selection: PlaceSelection; name: string };

const NO_INSETS: SafeInsets = { top: 0, right: 0, bottom: 0, left: 0 };

interface Props {
  bundle: Bundle;
  lens: LensStyle;
  lensId: string;
  lang: Lang;
  selection: Selection;
  inset: Grid | null;
  fitRequest: { bounds: Bounds; seq: number } | null;
  /** Screen space covered by the shell; camera targets are centred in what remains. */
  safe: SafeInsets;
  onSelect: (s: Selection) => void;
  onFallback: () => void;
  onReady?: (info: { ion: boolean; hexes: number; ms: number }) => void;
}

const LOW_M = 4_000; // grey places with no ranked value: low, so they read as "no data", not zero
const GOLD = "#ffe08a";

function ensureCss() {
  if (document.getElementById("cesium-widgets-css")) return;
  const l = document.createElement("link");
  l.id = "cesium-widgets-css";
  l.rel = "stylesheet";
  l.href = new URL("cesium/Widgets/widgets.css", document.baseURI).href;
  document.head.appendChild(l);
}

/** Bounding sphere of a lon/lat box, viewed from the south at a fixed tilt. The range and
 * aspect are calculated from the free rectangle, not from the panel-covered full canvas. */
function framing(bounds: LonLatBounds, safe: SafeInsets, width: number, height: number): { sphere: BoundingSphere; offset: HeadingPitchRange } {
  const [west, south, east, north] = bounds;
  const pts = [
    Cartesian3.fromDegrees(west, south, 0), Cartesian3.fromDegrees(east, south, 0),
    Cartesian3.fromDegrees(west, north, 0), Cartesian3.fromDegrees(east, north, 0),
    Cartesian3.fromDegrees((west + east) / 2, (south + north) / 2, MAX_EXTRUSION_M),
  ];
  const sphere = BoundingSphere.fromPoints(pts);
  const usable = width - safe.left - safe.right > 240 && height - safe.top - safe.bottom > 200 ? safe : NO_INSETS;
  const freeWidth = width - usable.left - usable.right;
  const freeHeight = height - usable.top - usable.bottom;
  const aspect = freeWidth / Math.max(1, freeHeight);
  const narrow = aspect < 1.25 ? Math.min(1.9, 1.25 / aspect) : 1;
  const pitch = aspect < 1 ? -74 : -52;
  return { sphere, offset: new HeadingPitchRange(0, CMath.toRadians(pitch), Math.max(sphere.radius * 2.3, 1_300_000) * narrow) };
}

function usableInsets(safe: SafeInsets, width: number, height: number): SafeInsets {
  return width - safe.left - safe.right > 240 && height - safe.top - safe.bottom > 200 ? safe : NO_INSETS;
}

/** Translate the camera in its own frame so the bounding-sphere target lands at the centre of
 * the free rectangle. Cesium's pixel dimensions convert CSS-pixel offsets to world metres. */
function offsetCamera(v: Viewer, safe: SafeInsets, range: number) {
  const width = v.scene.canvas.clientWidth;
  const height = v.scene.canvas.clientHeight;
  const s = usableInsets(safe, width, height);
  const dx = s.left + (width - s.left - s.right) / 2 - width / 2;
  const dy = s.top + (height - s.top - s.bottom) / 2 - height / 2;
  if (!dx && !dy) return;
  const frustum = v.camera.frustum;
  if (!(frustum instanceof PerspectiveFrustum)) return;
  const pixel = frustum.getPixelDimensions(width, height, range, 1, new Cartesian2());
  v.camera.moveRight(-dx * pixel.x);
  v.camera.moveUp(dy * pixel.y);
}

function fitCamera(v: Viewer, bounds: LonLatBounds, safe: SafeInsets, duration: number,
                   settled: (landed: boolean) => void = () => {}) {
  const f = framing(bounds, safe, v.scene.canvas.clientWidth, v.scene.canvas.clientHeight);
  if (duration > 0) {
    v.camera.flyToBoundingSphere(f.sphere, {
      offset: f.offset,
      duration,
      complete: () => { offsetCamera(v, safe, f.offset.range); settled(true); },
      cancel: () => settled(false),
    });
  } else {
    v.camera.viewBoundingSphere(f.sphere, f.offset);
    offsetCamera(v, safe, f.offset.range);
    v.camera.lookAtTransform(Matrix4.IDENTITY);
    settled(true);
  }
}

const sameInsets = (a: SafeInsets, b: SafeInsets) =>
  a.top === b.top && a.right === b.right && a.bottom === b.bottom && a.left === b.left;

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

function gridCorners(grid: Grid): number[][] {
  const d = grid.meta.spacing_m;
  const cols = grid.columns;
  const v = vertices(d);
  const out: number[][] = new Array(cols.q.length);
  for (let i = 0; i < cols.q.length; i++) {
    const [cx, cy] = center(cols.q[i]!, cols.r[i]!, d);
    const flat: number[] = [];
    for (const [vx, vy] of v) {
      const [lon, lat] = toLonLat(cx + vx, cy + vy);
      flat.push(lon, lat);
    }
    out[i] = flat;
  }
  return out;
}

/** Closed triangular prism with six ground vertices and six top vertices. Flat shading needs no
 * normal attribute. Primitive batches these small geometries into one draw mesh and retains IDs. */
function prismGeometry(corners: number[], height: number): Geometry {
  const points: Cartesian3[] = [];
  for (let i = 0; i < 6; i++) points.push(Cartesian3.fromDegrees(corners[i * 2]!, corners[i * 2 + 1]!, 0));
  for (let i = 0; i < 6; i++) points.push(Cartesian3.fromDegrees(corners[i * 2]!, corners[i * 2 + 1]!, height));
  const positions = new Float64Array(36);
  points.forEach((p, i) => { positions[i * 3] = p.x; positions[i * 3 + 1] = p.y; positions[i * 3 + 2] = p.z; });
  const indices: number[] = [];
  for (let i = 1; i < 5; i++) {
    indices.push(6, 6 + i, 6 + i + 1); // top, counter-clockwise from outside
    indices.push(0, i + 1, i); // bottom
  }
  for (let i = 0; i < 6; i++) {
    const next = (i + 1) % 6;
    indices.push(i, next, 6 + next, i, 6 + next, 6 + i); // outward side wall
  }
  const attributes = new GeometryAttributes();
  attributes.position = new GeometryAttribute({
    componentDatatype: ComponentDatatype.DOUBLE,
    componentsPerAttribute: 3,
    values: positions,
  });
  return new Geometry({
    attributes,
    indices: new Uint32Array(indices),
    primitiveType: PrimitiveType.TRIANGLES,
    boundingSphere: BoundingSphere.fromPoints(points),
  });
}

export default function GlobeView({ bundle, lens, lensId, lang, selection, inset, fitRequest, safe, onSelect, onFallback, onReady }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const credits = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const hexPrim = useRef<Primitive | null>(null);
  const prevSel = useRef<{ rows: number[]; colors: Map<number, Color> }>({ rows: [], colors: new Map() });
  const [tip, setTip] = useState<{ x: number; y: number; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(true);
  const [markerError, setMarkerError] = useState(false);
  const safeRef = useRef(safe);
  safeRef.current = safe;
  const insetRef = useRef(inset);
  insetRef.current = inset;
  const rowAtRef = useRef<(lon: number, lat: number) => number | null>(() => null);
  const onFallbackRef = useRef(onFallback);
  onFallbackRef.current = onFallback;
  const lastFit = useRef<LonLatBounds>([CANADA_VIEW.west, CANADA_VIEW.south, CANADA_VIEW.east, CANADA_VIEW.north]);
  // Where the last programmatic fit left the camera. A resize or a panel opening re-frames the view
  // only while the camera is still there (or still flying there), never after the reader has moved it.
  const fitState = useRef<{ flying: boolean; safe: SafeInsets; pos: Cartesian3 | null; dir: Cartesian3 | null }>(
    { flying: false, safe, pos: null, dir: null });
  const fitTo = (v: Viewer, bounds: LonLatBounds, s: SafeInsets, duration: number) => {
    lastFit.current = bounds;
    fitState.current = { flying: duration > 0, safe: s, pos: null, dir: null };
    fitCamera(v, bounds, s, duration, (landed) => {
      fitState.current = landed
        ? { flying: false, safe: s, pos: Cartesian3.clone(v.camera.positionWC), dir: Cartesian3.clone(v.camera.directionWC) }
        : { flying: false, safe: s, pos: null, dir: null };
    });
  };
  const refitIfUntouched = (v: Viewer, resized: boolean) => {
    const st = fitState.current;
    const s = safeRef.current;
    if (st.flying) {
      if (resized || !sameInsets(st.safe, s)) fitTo(v, lastFit.current, s, reducedMotion() ? 0 : 0.8);
      return;
    }
    if (!st.pos || !st.dir) return;
    const still = Cartesian3.distance(st.pos, v.camera.positionWC) < 1 && Cartesian3.dot(st.dir, v.camera.directionWC) > 0.999999;
    if (still && (resized || !sameInsets(st.safe, s))) fitTo(v, lastFit.current, s, 0);
  };
  const refitRef = useRef(refitIfUntouched);
  refitRef.current = refitIfUntouched;
  const fitToRef = useRef(fitTo);
  fitToRef.current = fitTo;

  const grid = bundle.grid;
  const cols = grid.columns;
  const d = grid.meta.spacing_m;
  const index = useMemo(() => {
    const m = new Map<string, number>();
    for (let i = 0; i < cols.q.length; i++) m.set(key(cols.q[i]!, cols.r[i]!), i);
    return m;
  }, [cols]);
  const cmaById = useMemo(() => new Map(bundle.regions.cma.map((c) => [c.id, c])), [bundle]);
  const erById = useMemo(() => new Map(bundle.regions.er.map((e) => [e.id, e])), [bundle]);
  const prById = useMemo(() => new Map(bundle.regions.pr.map((p) => [p.id, p])), [bundle]);
  // Hex corners in degrees, computed once per grid (six projections per hex).
  const corners = useMemo(() => gridCorners(grid), [grid]);
  const insetCorners = useMemo(() => (inset ? gridCorners(inset) : []), [inset]);
  const insetIndex = useMemo(() => {
    const m = new Map<string, number>();
    if (inset) for (let i = 0; i < inset.columns.q.length; i++) m.set(key(inset.columns.q[i]!, inset.columns.r[i]!), i);
    return m;
  }, [inset]);
  // Remove every base hex touched by an inset centre or corner; the remaining base cells and
  // the complete inset therefore tile the corridor without double-drawn overlapping prisms.
  const overlapped = useMemo(() => {
    const covered = new Set<number>();
    if (!inset) return covered;
    const sd = inset.meta.spacing_m;
    const sv = vertices(sd);
    for (let i = 0; i < inset.columns.q.length; i++) {
      const [cx, cy] = center(inset.columns.q[i]!, inset.columns.r[i]!, sd);
      const points = [[cx, cy], ...sv.map(([x, y]) => [cx + x, cy + y])];
      for (const [x, y] of points) {
        const [q, r] = pointToHex(x!, y!, d);
        const row = index.get(key(q, r));
        if (row !== undefined) covered.add(row);
      }
    }
    return covered;
  }, [inset, d, index]);

  // ---------------------------------------------------------------- viewer
  useEffect(() => {
    if (!host.current) return;
    // Probe on a disposable canvas so Cesium never starts (or requests ion) without WebGL2.
    const probe = document.createElement("canvas");
    if (!probe.getContext("webgl2")) {
      onFallbackRef.current();
      return;
    }
    ensureCss();
    (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = new URL("cesium/", document.baseURI).href;
    const ion = !!CESIUM_ION_TOKEN;
    if (ion) Ion.defaultAccessToken = CESIUM_ION_TOKEN!;
    let v: Viewer;
    try {
      v = new Viewer(host.current, {
      animation: false, timeline: false, baseLayerPicker: false, geocoder: false, homeButton: false,
      sceneModePicker: false, navigationHelpButton: false, fullscreenButton: false, infoBox: false,
      selectionIndicator: false, creditContainer: credits.current ?? undefined,
      // With an ion token: Cesium World Terrain and ion world imagery. Without: the Natural Earth II
      // texture shipped with Cesium, no network service and no token.
      ...(ion
        ? { terrain: Terrain.fromWorldTerrain() }
        : { baseLayer: ImageryLayer.fromProviderAsync(TileMapServiceImageryProvider.fromUrl(buildModuleUrl("Assets/Textures/NaturalEarthII"))) }),
      });
    } catch {
      onFallbackRef.current();
      return;
    }
    v.cesiumWidget.useBrowserRecommendedResolution = false;
    const capResolution = () => {
      const dpr = Math.max(1, window.devicePixelRatio || 1);
      v.cesiumWidget.resolutionScale = window.innerWidth < 900 ? Math.min(1, 1.5 / dpr) : 1;
    };
    capResolution();
    v.scene.globe.enableLighting = false;
    v.scene.backgroundColor = Color.fromCssColorString("#0b1a22");
    v.scene.globe.baseColor = Color.fromCssColorString("#1c4766");
    if (v.scene.skyAtmosphere) v.scene.skyAtmosphere.show = true;
    fitToRef.current(v, lastFit.current, safeRef.current, 0);
    v.camera.moveStart.addEventListener(() => setTip(null));
    viewer.current = v;
    const resize = new ResizeObserver(() => {
      if (!v.isDestroyed()) {
        capResolution();
        refitRef.current(v, true);
      }
    });
    resize.observe(host.current);

    const pickPlace = (pos: Cartesian2): number | MarkerPick | null => {
      const picked = v.scene.pick(pos);
      if (defined(picked) && typeof picked.id === "number") return picked.id;
      if (defined(picked) && picked.id && typeof picked.id === "object" && "selection" in picked.id) return picked.id as MarkerPick;
      const cart = v.camera.pickEllipsoid(pos, v.scene.globe.ellipsoid);
      if (!cart) return null;
      const c = v.scene.globe.ellipsoid.cartesianToCartographic(cart);
      const lon = CMath.toDegrees(c.longitude);
      const lat = CMath.toDegrees(c.latitude);
      return rowAtRef.current(lon, lat);
    };
    const handler = new ScreenSpaceEventHandler(v.scene.canvas);
    handler.setInputAction((e: { position: Cartesian2 }) => {
      const picked = pickPlace(e.position);
      if (picked === null) return;
      if (typeof picked !== "number") {
        onSelectRef.current(picked.selection);
        return;
      }
      const inInset = picked >= cols.q.length;
      const i = inInset ? picked - cols.q.length : picked;
      const activeCols = inInset && insetRef.current ? insetRef.current.columns : cols;
      const cma = activeCols.cma[i];
      onSelectRef.current(cma ? { level: "cma", id: cma } : { level: "er", id: activeCols.er[i]! });
    }, ScreenSpaceEventType.LEFT_CLICK);
    let raf = 0;
    handler.setInputAction((e: { endPosition: Cartesian2 }) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const picked = pickPlace(e.endPosition);
        const lines = typeof picked === "number" ? tipLinesRef.current(picked) : picked ? markerLinesRef.current(picked) : [];
        setTip(picked === null || !lines.length ? null : { x: e.endPosition.x, y: e.endPosition.y, lines });
      });
    }, ScreenSpaceEventType.MOUSE_MOVE);
    return () => {
      resize.disconnect();
      cancelAnimationFrame(raf);
      handler.destroy();
      v.destroy();
      viewer.current = null;
      hexPrim.current = null;
    };
  }, []);

  // Keep the latest callbacks without rebuilding the viewer.
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const tipLinesRef = useRef<(i: number) => string[]>(() => []);
  tipLinesRef.current = (pickedRow: number) => {
    const inInset = pickedRow >= cols.q.length;
    const i = inInset ? pickedRow - cols.q.length : pickedRow;
    const activeCols = inInset && inset ? inset.columns : cols;
    const cma = activeCols.cma[i] ? cmaById.get(activeCols.cma[i]!) : undefined;
    const er = erById.get(activeCols.er[i]!);
    const pr = prById.get(activeCols.pr[i]!);
    const lines = [cma ? cma.name : er ? regionName(er.name, lang) : "", pr ? (lang === "fr" ? pr.name_fr : pr.name) : ""];
    if (lens.metric && lens.level === "cma" && cma) lines.push(formatMetric(lens.metric, cma.metrics[lens.metric], lang));
    if (lens.metric && lens.level === "pr" && pr) lines.push(formatMetric(lens.metric, pr.metrics[lens.metric], lang));
    return lines.filter(Boolean);
  };
  const markerLinesRef = useRef<(marker: MarkerPick) => string[]>(() => []);
  markerLinesRef.current = (marker) => {
    const cma = marker.selection.level === "cma" ? cmaById.get(marker.selection.id) : undefined;
    const er = marker.selection.level === "er" ? erById.get(marker.selection.id) : undefined;
    const pr = prById.get(marker.selection.level === "pr" ? marker.selection.id : cma?.pruids[0] ?? er?.pruids[0] ?? "");
    const lines = [marker.name, pr ? (lang === "fr" ? pr.name_fr : pr.name) : ""];
    if (lens.metric && lens.level === "cma" && cma) lines.push(formatMetric(lens.metric, cma.metrics[lens.metric], lang));
    if (lens.metric && lens.level === "pr" && pr) lines.push(formatMetric(lens.metric, pr.metrics[lens.metric], lang));
    return lines.filter(Boolean);
  };

  function rowAt(lon: number, lat: number): number | null {
    // Forward projection, then the same hex lookup as the 2D map. In a corridor, fine cells win.
    const [x, y] = toAlbers(lon, lat);
    if (inset) {
      const [iq, ir] = pointToHex(x, y, inset.meta.spacing_m);
      const fine = insetIndex.get(key(iq, ir));
      if (fine !== undefined) return cols.q.length + fine;
    }
    const [q, r] = pointToHex(x, y, d);
    const base = index.get(key(q, r));
    return base === undefined || overlapped.has(base) ? null : base;
  }
  rowAtRef.current = rowAt;

  // ---------------------------------------------------------------- hexes for the lens
  useEffect(() => {
    const v = viewer.current;
    if (!v) return;
    if (hexPrim.current) {
      v.scene.primitives.remove(hexPrim.current);
      hexPrim.current = null;
    }
    prevSel.current = { rows: [], colors: new Map() };
    if (!lens.metric) {
      setBusy(false);
      onReady?.({ ion: !!CESIUM_ION_TOKEN, hexes: 0, ms: 0 });
      return;
    }
    setBusy(true);
    const t0 = performance.now();
    const instances: GeometryInstance[] = [];
    const addGrid = (active: Grid, projected: number[][], offset: number, skip?: Set<number>) => {
      const c = active.columns;
      for (let i = 0; i < c.q.length; i++) {
        if (skip?.has(i)) continue;
        const cma = c.cma[i] ?? null;
        if (lens.level === "cma" && !cma) continue; // context hexes stay as imagery
        const color = lens.colorOf(cma, c.pr[i]!, c.biome[i]!);
        const cls = RAMP.indexOf(color);
        if (cls < 0 && color !== NO_DATA && color !== NO_DEALS) continue;
        const h = cls >= 0 ? ((cls + 1) / RAMP.length) * MAX_EXTRUSION_M : LOW_M;
        instances.push(new GeometryInstance({
          id: offset + i,
          geometry: prismGeometry(projected[i]!, h),
          attributes: { color: ColorGeometryInstanceAttribute.fromColor(Color.fromCssColorString(color)) },
        }));
      }
    };
    addGrid(grid, corners, 0, overlapped);
    if (inset) addGrid(inset, insetCorners, cols.q.length);
    const prim = new Primitive({
      geometryInstances: instances,
      appearance: new PerInstanceColorAppearance({ closed: true, translucent: false, flat: true }),
      // Custom Geometry has no geometry worker; synchronous batching is required here.
      asynchronous: false,
      releaseGeometryInstances: false,
    });
    v.scene.primitives.add(prim);
    hexPrim.current = prim;
    let alive = true;
    const wait = () => {
      if (!alive) return;
      if (prim.ready) {
        setBusy(false);
        onReady?.({ ion: !!CESIUM_ION_TOKEN, hexes: instances.length, ms: Math.round(performance.now() - t0) });
        applySelection();
      } else requestAnimationFrame(wait);
    };
    requestAnimationFrame(wait);
    return () => { alive = false; };
  }, [lens, lensId, grid, corners, inset, insetCorners, overlapped, cols.q.length]);

  // ---------------------------------------------------------------- 3D markers and labels
  useEffect(() => {
    const v = viewer.current;
    if (!v) return;
    let alive = true;
    setMarkerError(false);
    const labels = new LabelCollection();
    const models: { model: Model; position: Cartesian3; pixels: number }[] = [];
    const at = (q: number, r: number, h: number) => {
      const [x, y] = center(q, r, d);
      const [lon, lat] = toLonLat(x, y);
      return Cartesian3.fromDegrees(lon, lat, h);
    };
    const selectionFor = (q: number, r: number, cma: string | null, er?: string): PlaceSelection | null => {
      if (cma) return { level: "cma", id: cma };
      if (er) return { level: "er", id: er };
      const row = index.get(key(q, r));
      if (row === undefined) return null;
      const id = cols.cma[row];
      return id ? { level: "cma", id } : { level: "er", id: cols.er[row]! };
    };
    const addModel = (file: string, q: number, r: number, h: number, pixels: number, selection: PlaceSelection | null, name: string) => {
      if (!selection) return;
      const position = at(q, r, h);
      const id: MarkerPick = { selection, name };
      const modelMatrix = Transforms.eastNorthUpToFixedFrame(position);
      void Model.fromGltfAsync({
        url: new URL(`models/${file}`, document.baseURI).href,
        modelMatrix, id, allowPicking: true, minimumPixelSize: 12, credit: "Atlas of Canadian Innovation (CC0)",
      }).then((model) => {
        if (!alive) { model.destroy(); return; }
        models.push({ model, position, pixels });
        v.scene.primitives.add(model);
        scaleModels();
      }).catch(() => { if (alive) setMarkerError(true); });
    };
    const scaleModels = () => {
      const frustum = v.camera.frustum;
      if (!(frustum instanceof PerspectiveFrustum)) return;
      const height = Math.max(1, v.scene.canvas.clientHeight);
      // fovy is the vertical angle; fov spans the wider side, which made markers too large on wide screens.
      const fov = frustum.fovy;
      if (fov === undefined || !Number.isFinite(fov)) return;
      for (const item of models) {
        const distance = Cartesian3.distance(v.camera.positionWC, item.position);
        item.model.scale = distance * 2 * Math.tan(fov / 2) * item.pixels / height;
      }
    };
    for (const w of bundle.features.wonders.items) {
      addModel("university-wonder.glb", w.q, w.r, MAX_EXTRUSION_M + 5000, 22, selectionFor(w.q, w.r, null), w.name);
    }
    if (bundle.layers.cluster_beacons?.display) for (const b of bundle.features.beacons.items) {
      addModel("cluster-beacon.glb", b.q, b.r, MAX_EXTRUSION_M + 8000, 20, selectionFor(b.q, b.r, b.cma), b.name);
    }
    if (bundle.layers.ai_compute?.display) for (const s of bundle.features.ai_compute.items) {
      addModel("ai-compute.glb", s.q, s.r, MAX_EXTRUSION_M + 6000, 18, selectionFor(s.q, s.r, s.cma, s.er), s.name);
    }
    const font = `700 15px "Crimson Text", Georgia, serif`;
    const pops = bundle.features.cities
      .filter((c) => c.cmatype === "B")
      .map((c) => ({ c, pop: cmaById.get(c.id)?.metrics.population?.value }))
      .filter((x): x is { c: (typeof x)["c"]; pop: number } => typeof x.pop === "number");
    for (const { c, pop } of pops) {
      labels.add({
        position: at(c.q, c.r, MAX_EXTRUSION_M + 20000), text: c.name, font,
        fillColor: Color.fromCssColorString("#f5ecd4"), outlineColor: Color.fromCssColorString("#071117"), outlineWidth: 4,
        style: LabelStyle.FILL_AND_OUTLINE, verticalOrigin: VerticalOrigin.BOTTOM, pixelOffset: new Cartesian2(0, -8),
        disableDepthTestDistance: Number.POSITIVE_INFINITY,
        translucencyByDistance: pop >= 900000 ? undefined : new NearFarScalar(pop >= 300000 ? 2.5e6 : 1.2e6, 1, pop >= 300000 ? 5e6 : 2.2e6, 0),
      });
    }
    v.scene.primitives.add(labels);
    const stopScaling = v.scene.preRender.addEventListener(scaleModels);
    return () => {
      alive = false;
      stopScaling();
      if (!v.isDestroyed()) {
        for (const { model } of models) v.scene.primitives.remove(model);
        v.scene.primitives.remove(labels);
      }
    };
  }, [bundle, cmaById, d, cols, index]);

  // ---------------------------------------------------------------- selection (gold hexes)
  function applySelection() {
    const prim = hexPrim.current;
    if (!prim || !prim.ready) return;
    for (const i of prevSel.current.rows) {
      const attrs = prim.getGeometryInstanceAttributes(i);
      const c = prevSel.current.colors.get(i);
      if (attrs && c) attrs.color = ColorGeometryInstanceAttribute.toValue(c);
    }
    prevSel.current = { rows: [], colors: new Map() };
    if (!selection) return;
    const gold = ColorGeometryInstanceAttribute.toValue(Color.fromCssColorString(GOLD));
    const selectGrid = (active: Grid, offset: number) => {
      const c = active.columns;
      const col = selection.level === "pr" ? c.pr : selection.level === "er" ? c.er : c.cma;
      for (let i = 0; i < col.length; i++) {
        if (col[i] !== selection.id) continue;
        const pickedRow = offset + i;
        const attrs = prim.getGeometryInstanceAttributes(pickedRow);
        if (!attrs) continue;
        const cur = Color.fromBytes(attrs.color[0], attrs.color[1], attrs.color[2], attrs.color[3]);
        prevSel.current.rows.push(pickedRow);
        prevSel.current.colors.set(pickedRow, cur);
        attrs.color = gold;
      }
    };
    selectGrid(grid, 0);
    if (inset) selectGrid(inset, cols.q.length);
  }
  useEffect(() => { applySelection(); });

  // ---------------------------------------------------------------- camera fits (presets, search)
  useEffect(() => {
    const v = viewer.current;
    if (!v || !fitRequest) return;
    const [x0, y0, x1, y1] = fitRequest.bounds;
    const pts = [toLonLat(x0, y0), toLonLat(x1, y0), toLonLat(x0, y1), toLonLat(x1, y1)];
    const lons = pts.map((p) => p[0]);
    const lats = pts.map((p) => p[1]);
    const bounds: LonLatBounds = [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
    fitTo(v, bounds, safe, reducedMotion() ? 0 : 1.6);
  }, [fitRequest]);

  // Opening/closing the inspector changes the free rectangle; keep the current target visible.
  useEffect(() => {
    const v = viewer.current;
    if (v) refitIfUntouched(v, false);
  }, [safe]);

  return (
    <div className="globe-wrap">
      <div ref={host} className="globe-host" role="img" aria-label={lang === "en" ? "3D globe of Canada" : "Globe 3D du Canada"} />
      <div ref={credits} className="globe-credits" />
      {busy && <div className="globe-busy">{lang === "en" ? "Raising the hexes…" : "Élévation des hexagones…"}</div>}
      {markerError && <div className="globe-marker-error" role="status">{lang === "en" ? "Some 3D markers could not be loaded." : "Certains repères 3D n’ont pas pu être chargés."}</div>}
      {tip && tip.lines.length > 0 && (
        <div className="map-tip" style={{ left: tip.x + 14, top: tip.y + 14 }}>
          <strong>{tip.lines[0]}</strong>
          {tip.lines.slice(1).map((l) => <span key={l}>{l}</span>)}
        </div>
      )}
    </div>
  );
}
