// Custom SVG visuals for the About card and the Field guide. Decorative shapes are labelled as
// illustrative; the only data drawn here are counts and statuses passed in from the bundle.
import type { ReactNode } from "react";

type IconName = "lab" | "shield" | "rocket" | "growth" | "lens" | "pin" | "compare" | "gold" | "science" | "industry" | "alarm"
  | "menu" | "spark" | "hex" | "wonder" | "beacon" | "compass" | "chart" | "info" | "terrain" | "chain" | "globe"
  | "people" | "chip";

export function Icon({ name, size = 22 }: { name: IconName | string; size?: number }) {
  const p = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  let body: ReactNode = null;
  switch (name) {
    case "lab":
      body = <><path {...p} d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3" /><path {...p} d="M7.5 15h9" /></>;
      break;
    case "shield":
      body = <><path {...p} d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z" /><path {...p} d="M9 12l2 2 4-4" /></>;
      break;
    case "rocket":
      body = <><path {...p} d="M12 3c3 2 5 6 4 11l-2 3h-4l-2-3c-1-5 1-9 4-11z" /><circle {...p} cx="12" cy="9" r="1.6" /><path {...p} d="M8 14l-3 3 1 2 3-1M16 14l3 3-1 2-3-1M11 20h2" /></>;
      break;
    case "growth":
      body = <><path {...p} d="M4 19h16" /><path {...p} d="M6 16v-3M10 16v-6M14 16v-4M18 16V7" /><path {...p} d="M5 10l4-4 4 3 6-5" /></>;
      break;
    case "lens":
      body = <><circle {...p} cx="10" cy="10" r="6" /><path {...p} d="M14.5 14.5L20 20" /></>;
      break;
    case "pin":
      body = <><path {...p} d="M12 21s-6-6-6-11a6 6 0 0 1 12 0c0 5-6 11-6 11z" /><circle {...p} cx="12" cy="10" r="2" /></>;
      break;
    case "compare":
      body = <><rect {...p} x="3" y="6" width="7" height="13" rx="1" /><rect {...p} x="14" y="3" width="7" height="16" rx="1" /></>;
      break;
    case "gold":
      body = <><circle {...p} cx="12" cy="12" r="8" /><circle {...p} cx="12" cy="12" r="4.5" /></>;
      break;
    case "science":
      body = <><circle {...p} cx="12" cy="12" r="1.6" /><ellipse {...p} cx="12" cy="12" rx="9" ry="3.6" /><ellipse {...p} cx="12" cy="12" rx="9" ry="3.6" transform="rotate(60 12 12)" /><ellipse {...p} cx="12" cy="12" rx="9" ry="3.6" transform="rotate(120 12 12)" /></>;
      break;
    case "industry":
      body = <><circle {...p} cx="12" cy="12" r="3" /><path {...p} d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1" /></>;
      break;
    case "alarm":
      body = <><path {...p} d="M12 3l9 16H3z" /><path {...p} d="M12 10v4M12 17v.5" /></>;
      break;
    case "globe":
      body = <><circle {...p} cx="12" cy="12" r="9" /><path {...p} d="M3 12h18M12 3c2.6 2.8 3.8 5.8 3.8 9s-1.2 6.2-3.8 9c-2.6-2.8-3.8-5.8-3.8-9S9.4 5.8 12 3z" /></>;
      break;
    case "menu":
      body = <path {...p} d="M4 7h16M4 12h16M4 17h16" />;
      break;
    case "spark":
      body = <path {...p} d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM18 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z" />;
      break;
    case "hex":
      body = <path {...p} d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z" />;
      break;
    case "wonder":
      body = <><path {...p} d="M4 9l8-5 8 5" /><path {...p} d="M6 10v7M10 10v7M14 10v7M18 10v7M4 20h16" /></>;
      break;
    case "beacon":
      body = <><path {...p} d="M12 3l8 9-8 9-8-9z" /><circle {...p} cx="12" cy="12" r="2.5" /></>;
      break;
    case "compass":
      body = <><circle {...p} cx="12" cy="12" r="9" /><path {...p} d="M15.5 8.5l-2 5-5 2 2-5z" /></>;
      break;
    case "chart":
      body = <><path {...p} d="M4 4v16h16" /><path {...p} d="M8 15l3-4 3 2 5-6" /></>;
      break;
    case "info":
      body = <><circle {...p} cx="12" cy="12" r="9" /><path {...p} d="M12 11v6M12 7.5v.5" /></>;
      break;
    case "terrain":
      body = <><path {...p} d="M3 19l6-9 4 6 3-4 5 7z" /><circle {...p} cx="17" cy="6" r="2" /></>;
      break;
    case "chain":
      body = <><path {...p} d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path {...p} d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></>;
      break;
    case "people":
      body = <><circle {...p} cx="9" cy="8" r="3" /><path {...p} d="M3 20c0-3.5 2.7-6 6-6s6 2.5 6 6" /><circle {...p} cx="17" cy="9" r="2.4" /><path {...p} d="M15.5 14.3c2.9-.4 5.5 1.8 5.5 5" /></>;
      break;
    case "chip":
      body = <><rect {...p} x="7" y="7" width="10" height="10" rx="1.5" /><rect {...p} x="10" y="10" width="4" height="4" /><path {...p} d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" /></>;
      break;
    default:
      body = <circle {...p} cx="12" cy="12" r="8" />;
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className="icon">{body}</svg>;
}

/** Four stages as a flow of connected nodes. `status` colours each node live / pending. */
export function ChainFlow({
  labels, status, active, onPick, compact = false, breakAt,
}: {
  labels: { id: string; label: string; icon: string }[];
  status?: Record<string, "live" | "pending">;
  active?: string | null;
  onPick?: (id: string) => void;
  compact?: boolean;
  breakAt?: number | null; // draw a break marker after this node index (illustrative)
}) {
  const w = compact ? 300 : 640;
  const h = compact ? 64 : 120;
  const r = compact ? 16 : 30;
  const gap = (w - 2 * r - 8) / (labels.length - 1);
  return (
    <svg className={`chain-flow${compact ? " compact" : ""}`} viewBox={`0 0 ${w} ${h}`} role="group"
         aria-label={labels.map((l) => l.label).join(" → ")}>
      {labels.slice(0, -1).map((_, i) => {
        const x1 = r + 4 + i * gap + r;
        const x2 = r + 4 + (i + 1) * gap - r;
        const y = compact ? 22 : 42;
        const broken = breakAt === i;
        return (
          <g key={`e${i}`} className={broken ? "edge broken" : "edge"}>
            {broken ? (
              <>
                <line x1={x1} y1={y} x2={(x1 + x2) / 2 - 6} y2={y} />
                <line x1={(x1 + x2) / 2 + 6} y1={y} x2={x2 - 6} y2={y} />
                <path d={`M${(x1 + x2) / 2 - 6} ${y - 8} l12 16`} className="break-mark" />
              </>
            ) : (
              <line x1={x1} y1={y} x2={x2 - 6} y2={y} />
            )}
            <path d={`M${x2 - 8} ${y - 5} L${x2} ${y} L${x2 - 8} ${y + 5}`} />
          </g>
        );
      })}
      {labels.map((l, i) => {
        const cx = r + 4 + i * gap;
        const cy = compact ? 22 : 42;
        const st = status?.[l.id] ?? "live";
        const on = active === l.id;
        const node = (
          <g className={`node ${st}${on ? " on" : ""}`}>
            <circle cx={cx} cy={cy} r={r} />
            <foreignObject x={cx - (compact ? 9 : 13)} y={cy - (compact ? 9 : 13)} width={compact ? 18 : 26} height={compact ? 18 : 26}>
              <div className="node-icon"><Icon name={l.icon} size={compact ? 18 : 26} /></div>
            </foreignObject>
            <text x={cx} y={cy + r + (compact ? 14 : 22)} textAnchor="middle">{l.label}</text>
          </g>
        );
        return onPick ? (
          <g key={l.id} role="button" tabIndex={0} aria-pressed={on} aria-label={l.label}
             onClick={() => onPick(l.id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(l.id); } }}
             className="node-btn">{node}</g>
        ) : <g key={l.id}>{node}</g>;
      })}
    </svg>
  );
}

/** Mini profile of a diagnosis: four stage bars with the "strong" line at 60 (illustrative). */
export function PatternBars({ shape, leak = false, label }: { shape: number[]; leak?: boolean; label: string }) {
  const W = 120, H = 64, bw = 20, base = H - 6;
  const y = (v: number) => base - (v / 100) * (H - 12);
  return (
    <svg className="pattern" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <line x1="2" x2={W - 2} y1={y(60)} y2={y(60)} className="strong-line" />
      {shape.map((v, i) => {
        const x = 8 + i * 28;
        const dropped = i > 0 && (shape[i - 1] ?? 0) > 50 && (shape[i - 1] ?? 0) - v >= 20;
        return <rect key={i} x={x} y={y(v)} width={bw} height={base - y(v)} rx="2"
                     className={`bar${v > 60 ? " strong" : ""}${dropped ? " dropped" : ""}`} />;
      })}
      {leak && <path d={`M${8 + 28 + bw / 2} ${y(shape[1] ?? 0) - 4} q 30 -14 44 -2`} className="leak-arrow" />}
    </svg>
  );
}

/** Base (x) against reach (y) with the five category zones of Track 2. */
export function ReachQuadrant({ active, onPick, labels }: {
  active?: string | null; onPick?: (id: string) => void; labels: Record<string, string>;
}) {
  const S = 220, pad = 30;
  const X = (v: number) => pad + (v / 100) * (S - pad - 8);
  const Y = (v: number) => S - pad - (v / 100) * (S - pad - 8);
  const zones: { id: string; d: string; lx: number; ly: number }[] = [
    { id: "Strong base, strong reach", d: `M${X(60)} ${Y(100)} H${X(100)} V${Y(60)} H${X(60)} Z`, lx: 80, ly: 82 },
    { id: "Base ahead of reach", d: `M${X(25)} ${Y(0)} L${X(100)} ${Y(75)} V${Y(0)} Z`, lx: 80, ly: 18 },
    { id: "Reach ahead of base", d: `M${X(0)} ${Y(25)} L${X(75)} ${Y(100)} H${X(0)} Z`, lx: 16, ly: 80 },
    { id: "Small base", d: `M${X(0)} ${Y(0)} H${X(40)} V${Y(25)} L${X(0)} ${Y(25)} Z`, lx: 14, ly: 10 },
  ];
  return (
    <svg className="quadrant" viewBox={`0 0 ${S} ${S}`} role="group" aria-label="Base / reach">
      <rect x={X(0)} y={Y(100)} width={X(100) - X(0)} height={Y(0) - Y(100)} className={`zone in-line${active === "In line" ? " on" : ""}`}
            onClick={() => onPick?.("In line")} />
      {zones.map((z) => (
        <path key={z.id} d={z.d} className={`zone${active === z.id ? " on" : ""}`} onClick={() => onPick?.(z.id)} />
      ))}
      <line x1={X(0)} y1={Y(0)} x2={X(100)} y2={Y(100)} className="diag" />
      <line x1={X(0)} y1={Y(0)} x2={X(100)} y2={Y(0)} className="axis" />
      <line x1={X(0)} y1={Y(0)} x2={X(0)} y2={Y(100)} className="axis" />
      <text x={X(50)} y={S - 8} textAnchor="middle" className="axis-label">{labels.base}</text>
      <text transform={`translate(11 ${Y(50)}) rotate(-90)`} textAnchor="middle" className="axis-label">{labels.reach}</text>
      {[0, 50, 100].map((v) => <text key={`x${v}`} x={X(v)} y={Y(0) + 12} textAnchor="middle" className="tick">{v}</text>)}
      {[50, 100].map((v) => <text key={`y${v}`} x={X(0) - 4} y={Y(v) + 3} textAnchor="end" className="tick">{v}</text>)}
    </svg>
  );
}

/** One equal-area hexagon with its area. */
export function HexArea({ km }: { km: string }) {
  const pts = Array.from({ length: 6 }, (_, k) => {
    const a = ((30 + 60 * k) * Math.PI) / 180;
    return `${40 + 26 * Math.cos(a)},${34 + 26 * Math.sin(a)}`;
  }).join(" ");
  return (
    <svg className="read-visual" viewBox="0 0 80 68" role="img" aria-label={km}>
      <polygon points={pts} className="hex" />
      <text x="40" y="38" textAnchor="middle" className="hex-label">{km}</text>
    </svg>
  );
}

/** 0–100 meter with the middle at 50 and the "strong" mark at 60. */
export function PercentileMeter() {
  return (
    <svg className="read-visual meter" viewBox="0 0 160 40" role="img" aria-label="0 – 50 – 60 – 100">
      <rect x="10" y="14" width="140" height="8" rx="4" className="track" />
      <rect x="94" y="14" width="56" height="8" rx="4" className="strong-zone" />
      <line x1="80" x2="80" y1="8" y2="28" className="mid" />
      {[["0", 10], ["50", 80], ["60", 94], ["100", 150]].map(([t, x]) => (
        <text key={t} x={x as number} y="38" textAnchor="middle" className="tick">{t}</text>
      ))}
    </svg>
  );
}

/** Stacked bar of statuses (published / ≈ / N/A / blocked) from real counts. */
export function StatusBar({ counts, total, labels }: {
  counts: { ok: number; estimated: number; na: number; blocked: number }; total: number; labels: Record<string, string>;
}) {
  const parts: [keyof typeof counts, string][] = [["ok", "ok"], ["estimated", "est"], ["na", "na"], ["blocked", "blocked"]];
  let x = 0;
  return (
    <svg className="status-bar" viewBox="0 0 200 12" preserveAspectRatio="none" role="img"
         aria-label={parts.filter(([k]) => counts[k]).map(([k]) => `${labels[k]} ${counts[k]}`).join(", ")}>
      {parts.map(([k, cls]) => {
        const w = total ? (counts[k] / total) * 200 : 0;
        const r = <rect key={k} x={x} y="0" width={w} height="12" className={`seg ${cls}`} />;
        x += w;
        return r;
      })}
    </svg>
  );
}
