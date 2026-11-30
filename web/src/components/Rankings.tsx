import { useMemo, useState } from "react";
import { METRIC_LABELS, formatMetric, num, provinceName, t } from "../i18n";
import type { Bundle, Lang, Metrics, Selection } from "../types";

interface Props {
  bundle: Bundle;
  lang: Lang;
  selection: Selection;
  onSelect: (s: Selection) => void;
}

const CMA_COLS = ["population", "gdp_musd", "gdp_per_capita", "business_locations_per_1k", "ki_business_locations_per_1k"];
const PR_COLS = ["population", "gdp_musd", "gerd_pct_gdp", "vc_musd", "vc_deals", "vc_per_capita"];

interface Row {
  id: string;
  name: string;
  sub: string;
  metrics: Metrics;
  flag: boolean;
}

function sortValue(m: Metrics, k: string): number {
  const v = m[k];
  // Unavailable values always sort last, whatever the direction.
  return v && (v.status === "ok" || v.status === "estimated") && typeof v.value === "number" ? v.value : NaN;
}

export function Rankings({ bundle, lang, selection, onSelect }: Props) {
  const [tab, setTab] = useState<"cma" | "pr">("cma");
  const [sortKey, setSortKey] = useState("population");
  const [desc, setDesc] = useState(true);
  const prById = useMemo(() => new Map(bundle.regions.pr.map((p) => [p.id, p])), [bundle]);

  const rows: Row[] = useMemo(() => {
    if (tab === "cma") {
      return bundle.regions.cma
        .filter((c) => c.cmatype === "B")
        .map((c) => ({ id: c.id, name: c.name, sub: c.pruids.map((p) => provinceName(prById.get(p), lang)).join(" / "),
          metrics: c.metrics, flag: c.metrics.gdp_boundary_flag?.value === true }));
    }
    return bundle.regions.pr.map((p) => ({ id: p.id, name: provinceName(p, lang), sub: "", metrics: p.metrics, flag: false }));
  }, [tab, bundle, lang, prById]);

  const cols = tab === "cma" ? CMA_COLS : PR_COLS;
  const key = cols.includes(sortKey) || sortKey === "name" ? sortKey : "population";
  const sorted = [...rows].sort((a, b) => {
    if (key === "name") return (desc ? -1 : 1) * a.name.localeCompare(b.name, lang);
    const va = sortValue(a.metrics, key);
    const vb = sortValue(b.metrics, key);
    if (Number.isNaN(va) && Number.isNaN(vb)) return 0;
    if (Number.isNaN(va)) return 1;
    if (Number.isNaN(vb)) return -1;
    return desc ? vb - va : va - vb;
  });

  const header = (k: string, label: string) => {
    const active = key === k;
    return (
      <th key={k} scope="col" aria-sort={active ? (desc ? "descending" : "ascending") : "none"}>
        <button type="button" onClick={() => (active ? setDesc(!desc) : (setSortKey(k), setDesc(k !== "name")))}>
          {label} {active ? (desc ? "▼" : "▲") : ""}
        </button>
      </th>
    );
  };

  return (
    <div className="rankings">
      <div className="tabs" role="tablist">
        <button type="button" role="tab" aria-selected={tab === "cma"} onClick={() => setTab("cma")}>
          {num(bundle.regions.cma.filter((c) => c.cmatype === "B").length, lang)} {t("cmasN", lang)}
        </button>
        <button type="button" role="tab" aria-selected={tab === "pr"} onClick={() => setTab("pr")}>{t("provinces", lang)}</button>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {header("name", t("name", lang))}
              {cols.map((c) => header(c, METRIC_LABELS[c]?.[lang] ?? c))}
            </tr>
          </thead>
          <tbody>
            {sorted.map((r) => {
              const sel = selection && selection.level === tab && selection.id === r.id;
              return (
                <tr key={r.id} className={sel ? "selected" : ""} onClick={() => onSelect({ level: tab, id: r.id })}>
                  <th scope="row">
                    <button type="button" className="row-link" onClick={(e) => { e.stopPropagation(); onSelect({ level: tab, id: r.id }); }}>
                      {r.name}
                    </button>
                    {r.sub && <span className="small"> · {r.sub}</span>}
                  </th>
                  {cols.map((c) => (
                    <td key={c} className={c === "gdp_per_capita" && r.flag ? "flagged" : ""}
                        title={c === "gdp_per_capita" && r.flag ? t("boundaryFlag", lang) : undefined}>
                      {formatMetric(c, r.metrics[c], lang)}{c === "gdp_per_capita" && r.flag ? " †" : ""}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {tab === "cma" && <p className="small">† {t("boundaryFlag", lang)}</p>}
    </div>
  );
}
