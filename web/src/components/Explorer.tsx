import { useMemo, useState } from "react";
import { METRIC_LABELS, formatMetric, num, t } from "../i18n";
import type { Bundle, Lang, Selection } from "../types";

interface Props {
  bundle: Bundle;
  lang: Lang;
  selection: Selection;
  onSelect: (s: Selection) => void;
}

const W = 640;
const H = 400;
const M = { l: 70, r: 20, t: 16, b: 52 };
const LOG = new Set(["population"]);

export function Explorer({ bundle, lang, selection, onSelect }: Props) {
  const options = useMemo(() => {
    const base = ["population", "gdp_per_capita", "business_locations_per_1k", "ki_business_locations_per_1k"];
    if (bundle.layers.science?.display) base.push("science_works_per_100k", "science_top10_share_pct");
    return base;
  }, [bundle]);
  const [xk, setXk] = useState("ki_business_locations_per_1k");
  const [yk, setYk] = useState("gdp_per_capita");
  const [sizeByPop, setSizeByPop] = useState(true);
  const scienceAxis = xk.startsWith("science_") || yk.startsWith("science_");


  const pts = bundle.regions.cma
    .filter((c) => c.cmatype === "B")
    .map((c) => {
      const x = c.metrics[xk];
      const y = c.metrics[yk];
      const pop = c.metrics.population?.value;
      return {
        c,
        x: x?.status === "ok" && typeof x.value === "number" ? x.value : null,
        y: y?.status === "ok" && typeof y.value === "number" ? y.value : null,
        pop: typeof pop === "number" ? pop : 0,
        flag: ((xk === "gdp_per_capita" || yk === "gdp_per_capita") && c.metrics.gdp_boundary_flag?.value === true)
          // Re-check m6: science values in a CMA hosting government HQs exclude that government research.
          || (scienceAxis && (bundle.science.by_cma[c.id]?.government_records ?? 0) > 0),
      };
    })
    .filter((p): p is typeof p & { x: number; y: number } => p.x !== null && p.y !== null);

  const scale = (k: string, vals: number[], a: number, b: number) => {
    const log = LOG.has(k);
    const f = (v: number) => (log ? Math.log10(v) : v);
    let lo = Math.min(...vals.map(f));
    let hi = Math.max(...vals.map(f));
    const pad = (hi - lo) * 0.06 || 1;
    lo -= pad;
    hi += pad;
    return { s: (v: number) => a + ((f(v) - lo) / (hi - lo)) * (b - a), lo, hi, log };
  };
  const sx = scale(xk, pts.map((p) => p.x), M.l, W - M.r);
  const sy = scale(yk, pts.map((p) => p.y), H - M.b, M.t);
  const maxPop = Math.max(...pts.map((p) => p.pop), 1);
  // "Nice" ticks: 1-2-5 steps on linear axes, 1-2-5 x powers of ten on log axes.
  const ticks = (sc: { lo: number; hi: number; log: boolean }): number[] => {
    if (sc.log) {
      const out: number[] = [];
      for (let p = Math.floor(sc.lo); p <= Math.ceil(sc.hi); p++) {
        for (const m of [1, 2, 5]) {
          const v = m * 10 ** p;
          if (Math.log10(v) >= sc.lo && Math.log10(v) <= sc.hi) out.push(v);
        }
      }
      return out;
    }
    const raw = (sc.hi - sc.lo) / 5;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const step = ([1, 2, 5, 10].find((m) => m * mag >= raw) ?? 10) * mag;
    const out: number[] = [];
    for (let v = Math.ceil(sc.lo / step) * step; v <= sc.hi; v += step) out.push(v);
    return out;
  };
  const tickDigits = (sc: { lo: number; hi: number; log: boolean }) => {
    if (sc.log) return 0;
    const step = (sc.hi - sc.lo) / 5;
    return step >= 1 ? 0 : step >= 0.1 ? 1 : 2;
  };

  // Labels: the selected city always; otherwise cities over 1M, largest first, dropping any label
  // whose box would overlap one already placed (Phase 5: Edmonton / Ottawa-Gatineau collided).
  const isSel = (id: string) => selection?.level === "cma" && selection.id === id;
  const labelIds = new Set<string>();
  {
    const boxes: [number, number, number, number][] = [];
    const hit = (b: [number, number, number, number]) => boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
    const order = [...pts].sort((a, b) => Number(isSel(b.c.id)) - Number(isSel(a.c.id)) || b.pop - a.pop);
    for (const p of order) {
      if (!isSel(p.c.id) && p.pop <= 1_000_000) continue;
      const r = sizeByPop ? 3 + 14 * Math.sqrt(p.pop / maxPop) : 5;
      const x = sx.s(p.x);
      const y = sy.s(p.y);
      const tw = p.c.name.length * 6.2;
      const box: [number, number, number, number] = x > W - 140 ? [x - r - 3 - tw, y - 7, x - r - 3, y + 7] : [x + r + 3, y - 7, x + r + 3 + tw, y + 7];
      if (isSel(p.c.id) || !hit(box)) {
        boxes.push(box);
        labelIds.add(p.c.id);
      }
    }
  }

  const label = (k: string) => METRIC_LABELS[k]?.[lang] ?? k;
  const select = (id: string, setter: (v: string) => void, value: string, labelText: string) => (
    <label className="explorer-ctl">
      {labelText}
      <select value={value} onChange={(e) => setter(e.target.value)} id={id}>
        {options.map((o) => <option key={o} value={o}>{label(o)}{LOG.has(o) ? ` (${t("logScale", lang)})` : ""}</option>)}
      </select>
    </label>
  );

  return (
    <div className="explorer">
      <div className="explorer-controls">
        {select("ex-x", setXk, xk, t("axisX", lang))}
        {select("ex-y", setYk, yk, t("axisY", lang))}
        <label className="explorer-ctl check">
          <input type="checkbox" checked={sizeByPop} onChange={(e) => setSizeByPop(e.target.checked)} /> {t("sizeByPop", lang)}
        </label>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="explorer-svg" role="img" aria-label={`${label(yk)} / ${label(xk)}`}>
        {ticks(sx).map((v, i) => (
          <g key={`x${i}`}>
            <line x1={sx.s(v)} x2={sx.s(v)} y1={M.t} y2={H - M.b} className="grid" />
            <text x={sx.s(v)} y={H - M.b + 16} textAnchor="middle" className="tick">{num(v, lang, tickDigits(sx))}</text>
          </g>
        ))}
        {ticks(sy).map((v, i) => (
          <g key={`y${i}`}>
            <line x1={M.l} x2={W - M.r} y1={sy.s(v)} y2={sy.s(v)} className="grid" />
            <text x={M.l - 6} y={sy.s(v)} textAnchor="end" dominantBaseline="middle" className="tick">{num(v, lang, tickDigits(sy))}</text>
          </g>
        ))}
        <text x={(M.l + W - M.r) / 2} y={H - 10} textAnchor="middle" className="axis-label">{label(xk)}</text>
        <text transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="axis-label">{label(yk)}</text>
        {[...pts].sort((a, b) => b.pop - a.pop).map((p) => {
          const r = sizeByPop ? 3 + 14 * Math.sqrt(p.pop / maxPop) : 5;
          const sel = selection?.level === "cma" && selection.id === p.c.id;
          return (
            <g key={p.c.id} className={`dot${sel ? " selected" : ""}${p.flag ? " flagged" : ""}`}
               onClick={() => onSelect({ level: "cma", id: p.c.id })} role="button" tabIndex={0}
               onKeyDown={(e) => { if (e.key === "Enter") onSelect({ level: "cma", id: p.c.id }); }}>
              <circle cx={sx.s(p.x)} cy={sy.s(p.y)} r={r} />
              <title>{`${p.c.name}: ${label(xk)} ${formatMetric(xk, p.c.metrics[xk], lang)}; ${label(yk)} ${formatMetric(yk, p.c.metrics[yk], lang)}`}</title>
              {labelIds.has(p.c.id) && (() => {
                const left = sx.s(p.x) > W - 140; // flip labels near the right edge so they are not clipped
                return (
                  <text x={left ? sx.s(p.x) - r - 3 : sx.s(p.x) + r + 3} y={sy.s(p.y)} textAnchor={left ? "end" : "start"}
                        dominantBaseline="middle" className="dot-label">{p.c.name}</text>
                );
              })()}
            </g>
          );
        })}
      </svg>
      {(xk === "gdp_per_capita" || yk === "gdp_per_capita") && <p className="small">○ {t("boundaryFlag", lang)}</p>}
      {scienceAxis && <p className="small">○ {t("scienceHqFlag", lang)}</p>}
    </div>
  );
}
