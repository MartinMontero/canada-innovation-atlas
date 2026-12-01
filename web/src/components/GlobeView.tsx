// 3D globe view (Cesium), loaded lazily: visitors who stay on the 2D map never download it.
// Reads the same bundle and lens as the 2D map. Hexes in measured places are raised by their
// lens class (the same quantile classes and colours as the 2D legend): height carries no number
// that is not on the legend. N/A and estimated places stay low and grey, never raised as zero.
import {
  ArcType, BoundingSphere, Cartesian2, Cartesian3, Color, ColorGeometryInstanceAttribute, defined, GeometryInstance,
  HeadingPitchRange, ImageryLayer, Ion, LabelCollection, LabelStyle, Math as CMath, NearFarScalar, PerInstanceColorAppearance,
  PointPrimitiveCollection, PolygonGeometry, PolygonHierarchy, Primitive, ScreenSpaceEventHandler,
  Matrix4, ScreenSpaceEventType, Terrain, TileMapServiceImageryProvider, VerticalOrigin, Viewer, buildModuleUrl,
} from "cesium";
import { useEffect, useMemo, useRef, useState } from "react";
import { CANADA_VIEW, CESIUM_ION_TOKEN, MAX_EXTRUSION_M } from "../cesium/config";
import { BEACON, COMPUTE, NO_DATA, NO_DEALS, RAMP, WONDER } from "../colors";
import { toAlbers, toLonLat } from "../geo";
import { center, key, pointToHex, vertices } from "../hex";
import { formatMetric, regionName } from "../i18n";
import type { LensStyle } from "../lens";
import type { Bundle, Lang, Selection } from "../types";

type Bounds = [number, number, number, number];

interface Props {
  bundle: Bundle;
  lens: LensStyle;
  lensId: string;
  lang: Lang;
  selection: Selection;
  fitRequest: { bounds: Bounds; seq: number } | null;
  onSelect: (s: Selection) => void;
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

/** Bounding sphere of a lon/lat box (with room for the tallest hexes), viewed from the south at
 *  a fixed tilt so raised hexes read as heights and the place sits in the middle of the screen. */
function framing(west: number, south: number, east: number, north: number): { sphere: BoundingSphere; offset: HeadingPitchRange } {
  const pts = [
    Cartesian3.fromDegrees(west, south, 0), Cartesian3.fromDegrees(east, south, 0),
    Cartesian3.fromDegrees(west, north, 0), Cartesian3.fromDegrees(east, north, 0),
    Cartesian3.fromDegrees((west + east) / 2, (south + north) / 2, MAX_EXTRUSION_M),
  ];
  const sphere = BoundingSphere.fromPoints(pts);
  // Small regions are shorter than the tallest columns: keep at least 1,300 km back so they fit.
  // Tall, narrow screens (phones in portrait) see less width, so stand back further.
  const aspect = window.innerWidth / Math.max(1, window.innerHeight);
  const narrow = aspect < 1.25 ? Math.min(1.9, 1.25 / aspect) : 1;
  // Portrait screens look down more steeply, so the place fills the tall frame instead of sky and sea.
  const pitch = aspect < 1 ? -74 : -52;
  return { sphere, offset: new HeadingPitchRange(0, CMath.toRadians(pitch), Math.max(sphere.radius * 2.3, 1_300_000) * narrow) };
}

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

export default function GlobeView({ bundle, lens, lensId, lang, selection, fitRequest, onSelect, onReady }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const credits = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const hexPrim = useRef<Primitive | null>(null);
  const prevSel = useRef<{ rows: number[]; colors: Map<number, Color> }>({ rows: [], colors: new Map() });
  const [tip, setTip] = useState<{ x: number; y: number; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(true);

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
  // Hex corners in degrees, computed once (7 projections per hex).
  const corners = useMemo(() => {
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
  }, [cols, d]);

  // ---------------------------------------------------------------- viewer
  useEffect(() => {
    if (!host.current) return;
    ensureCss();
    (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = new URL("cesium/", document.baseURI).href;
    const ion = !!CESIUM_ION_TOKEN;
    if (ion) Ion.defaultAccessToken = CESIUM_ION_TOKEN!;
    const v = new Viewer(host.current, {
      animation: false, timeline: false, baseLayerPicker: false, geocoder: false, homeButton: false,
      sceneModePicker: false, navigationHelpButton: false, fullscreenButton: false, infoBox: false,
      selectionIndicator: false, creditContainer: credits.current ?? undefined,
      // With an ion token: Cesium World Terrain and ion world imagery. Without: the Natural Earth II
      // texture shipped with Cesium, no network service and no token.
      ...(ion
        ? { terrain: Terrain.fromWorldTerrain() }
        : { baseLayer: ImageryLayer.fromProviderAsync(TileMapServiceImageryProvider.fromUrl(buildModuleUrl("Assets/Textures/NaturalEarthII"))) }),
    });
    v.scene.globe.enableLighting = false;
    v.scene.backgroundColor = Color.fromCssColorString("#0b1a22");
    v.scene.globe.baseColor = Color.fromCssColorString("#1c4766");
    if (v.scene.skyAtmosphere) v.scene.skyAtmosphere.show = true;
    {
      const f = framing(CANADA_VIEW.west, CANADA_VIEW.south, CANADA_VIEW.east, CANADA_VIEW.north);
      v.camera.viewBoundingSphere(f.sphere, f.offset);
      v.camera.lookAtTransform(Matrix4.IDENTITY);
    }
    v.camera.moveStart.addEventListener(() => setTip(null));
    viewer.current = v;

    const pickRow = (pos: Cartesian2): number | null => {
      const picked = v.scene.pick(pos);
      if (defined(picked) && typeof picked.id === "number") return picked.id;
      const cart = v.camera.pickEllipsoid(pos, v.scene.globe.ellipsoid);
      if (!cart) return null;
      const c = v.scene.globe.ellipsoid.cartesianToCartographic(cart);
      const lon = CMath.toDegrees(c.longitude);
      const lat = CMath.toDegrees(c.latitude);
      return rowAt(lon, lat);
    };
    const handler = new ScreenSpaceEventHandler(v.scene.canvas);
    handler.setInputAction((e: { position: Cartesian2 }) => {
      const i = pickRow(e.position);
      if (i === null) return;
      const cma = cols.cma[i];
      onSelectRef.current(cma ? { level: "cma", id: cma } : { level: "er", id: cols.er[i]! });
    }, ScreenSpaceEventType.LEFT_CLICK);
    let raf = 0;
    handler.setInputAction((e: { endPosition: Cartesian2 }) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const i = pickRow(e.endPosition);
        setTip(i === null ? null : { x: e.endPosition.x, y: e.endPosition.y, lines: tipLinesRef.current(i) });
      });
    }, ScreenSpaceEventType.MOUSE_MOVE);
    return () => {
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
  tipLinesRef.current = (i: number) => {
    const cma = cols.cma[i] ? cmaById.get(cols.cma[i]!) : undefined;
    const er = erById.get(cols.er[i]!);
    const pr = prById.get(cols.pr[i]!);
    const lines = [cma ? cma.name : er ? regionName(er.name, lang) : "", pr ? (lang === "fr" ? pr.name_fr : pr.name) : ""];
    if (lens.metric && lens.level === "cma" && cma) lines.push(formatMetric(lens.metric, cma.metrics[lens.metric], lang));
    if (lens.metric && lens.level === "pr" && pr) lines.push(formatMetric(lens.metric, pr.metrics[lens.metric], lang));
    return lines.filter(Boolean);
  };

  function rowAt(lon: number, lat: number): number | null {
    // Forward projection, then the 2D map's hex lookup.
    const [x, y] = toAlbers(lon, lat);
    const [q, r] = pointToHex(x, y, d);
    return index.get(key(q, r)) ?? null;
  }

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
    for (let i = 0; i < cols.q.length; i++) {
      const cma = cols.cma[i] ?? null;
      if (lens.level === "cma" && !cma) continue; // context hexes stay as imagery
      const color = lens.colorOf(cma, cols.pr[i]!, cols.biome[i]!);
      const cls = RAMP.indexOf(color);
      if (cls < 0 && color !== NO_DATA && color !== NO_DEALS) continue;
      const h = cls >= 0 ? ((cls + 1) / RAMP.length) * MAX_EXTRUSION_M : LOW_M;
      instances.push(new GeometryInstance({
        id: i,
        geometry: new PolygonGeometry({
          polygonHierarchy: new PolygonHierarchy(Cartesian3.fromDegreesArray(corners[i]!)),
          height: 0,
          extrudedHeight: h,
          arcType: ArcType.RHUMB,
          vertexFormat: PerInstanceColorAppearance.VERTEX_FORMAT,
        }),
        attributes: { color: ColorGeometryInstanceAttribute.fromColor(Color.fromCssColorString(color)) },
      }));
    }
    const prim = new Primitive({
      geometryInstances: instances,
      appearance: new PerInstanceColorAppearance({ closed: true, translucent: false }),
      asynchronous: true,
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
  }, [lens, lensId, corners]);

  // ---------------------------------------------------------------- markers and labels
  useEffect(() => {
    const v = viewer.current;
    if (!v) return;
    const points = new PointPrimitiveCollection();
    const labels = new LabelCollection();
    const at = (q: number, r: number, h: number) => {
      const [x, y] = center(q, r, d);
      const [lon, lat] = toLonLat(x, y);
      return Cartesian3.fromDegrees(lon, lat, h);
    };
    const pin = (pos: Cartesian3, color: string, size: number) => points.add({
      position: pos, color: Color.fromCssColorString(color), pixelSize: size,
      outlineColor: Color.WHITE, outlineWidth: 1.5, disableDepthTestDistance: Number.POSITIVE_INFINITY,
    });
    for (const w of bundle.features.wonders.items) pin(at(w.q, w.r, MAX_EXTRUSION_M + 5000), WONDER, 9);
    if (bundle.layers.cluster_beacons?.display) for (const b of bundle.features.beacons.items) pin(at(b.q, b.r, MAX_EXTRUSION_M + 8000), BEACON, 12);
    if (bundle.layers.ai_compute?.display) for (const s of bundle.features.ai_compute.items) pin(at(s.q, s.r, MAX_EXTRUSION_M + 6000), COMPUTE, 8);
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
        // Big cities stay labelled from far away; smaller ones appear as the camera comes closer.
        translucencyByDistance: pop >= 900000 ? undefined : new NearFarScalar(pop >= 300000 ? 2.5e6 : 1.2e6, 1, pop >= 300000 ? 5e6 : 2.2e6, 0),
      });
    }
    v.scene.primitives.add(points);
    v.scene.primitives.add(labels);
    return () => {
      if (!v.isDestroyed()) {
        v.scene.primitives.remove(points);
        v.scene.primitives.remove(labels);
      }
    };
  }, [bundle, cmaById, d]);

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
    const col = selection.level === "pr" ? cols.pr : selection.level === "er" ? cols.er : cols.cma;
    for (let i = 0; i < col.length; i++) {
      if (col[i] !== selection.id) continue;
      const attrs = prim.getGeometryInstanceAttributes(i);
      if (!attrs) continue;
      const cur = Color.fromBytes(attrs.color[0], attrs.color[1], attrs.color[2], attrs.color[3]);
      prevSel.current.rows.push(i);
      prevSel.current.colors.set(i, cur);
      attrs.color = ColorGeometryInstanceAttribute.toValue(Color.fromCssColorString(GOLD));
    }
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
    const f = framing(Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats));
    v.camera.flyToBoundingSphere(f.sphere, { offset: f.offset, duration: reducedMotion() ? 0 : 1.6 });
  }, [fitRequest]);

  return (
    <div className="globe-wrap">
      <div ref={host} className="globe-host" role="img" aria-label={lang === "en" ? "3D globe of Canada" : "Globe 3D du Canada"} />
      <div ref={credits} className="globe-credits" />
      {busy && <div className="globe-busy">{lang === "en" ? "Raising the hexes…" : "Élévation des hexagones…"}</div>}
      {tip && tip.lines.length > 0 && (
        <div className="map-tip" style={{ left: tip.x + 14, top: tip.y + 14 }}>
          <strong>{tip.lines[0]}</strong>
          {tip.lines.slice(1).map((l) => <span key={l}>{l}</span>)}
        </div>
      )}
    </div>
  );
}
