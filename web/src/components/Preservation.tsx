// Preservation record: what was done to every file, and a fixity check the reader can run.
//
// Adapted from digital-archive practice (Archivematica, PREMIS, BagIt): checksums taken when the
// official files were downloaded are checked again at build time, and every published data file has a
// SHA-256 that this panel re-computes in the browser. Numbers shown here are counts read from
// preservation.json; nothing is estimated.
import { useEffect, useState } from "react";
import { loadPreservation } from "../data";
import { num } from "../i18n";
import type { Lang, Preservation, PreservationEvent } from "../types";

const T = {
  title: { en: "Preservation record", fr: "Dossier de préservation" },
  lead: {
    en: "Like a digital archive, the atlas logs every check made on its files. Each official download is hashed again and compared with the checksum taken when it was fetched, and every map data file has its own SHA-256, so you can confirm that what you received is what was built.",
    fr: "Comme une archive numérique, l'atlas consigne chaque contrôle fait sur ses fichiers. Chaque téléchargement officiel est haché de nouveau et comparé à l'empreinte prise lors de sa récupération, et chaque fichier de données de la carte a son propre SHA-256 : vous pouvez vérifier que ce que vous avez reçu est bien ce qui a été produit.",
  },
  loading: { en: "Loading the record…", fr: "Chargement du dossier…" },
  failed: { en: "The preservation record could not be loaded.", fr: "Le dossier de préservation n'a pas pu être chargé." },
  summary: {
    en: "{p} of {n} source files unchanged since download · {b} map data files · record made {d}",
    fr: "{p} fichiers sources sur {n} inchangés depuis le téléchargement · {b} fichiers de données · dossier créé le {d}",
  },
  events: { en: "What was done, in order", fr: "Ce qui a été fait, dans l'ordre" },
  check: { en: "Check the map data in your browser", fr: "Vérifier les données dans votre navigateur" },
  checking: { en: "Checking…", fr: "Vérification…" },
  checked: { en: "{m} of {n} files match their SHA-256.", fr: "{m} fichiers sur {n} correspondent à leur SHA-256." },
  noCrypto: {
    en: "This browser cannot compute SHA-256 here (it needs a secure https page).",
    fr: "Ce navigateur ne peut pas calculer le SHA-256 ici (il faut une page https sécurisée).",
  },
  file: { en: "File", fr: "Fichier" },
  size: { en: "Size", fr: "Taille" },
  result: { en: "In your browser", fr: "Dans votre navigateur" },
  match: { en: "matches", fr: "correspond" },
  differs: { en: "differs", fr: "diffère" },
  unreachable: { en: "not loaded", fr: "non chargé" },
  manifestNote: {
    en: "Standards: PREMIS 3 event types; a BagIt-style SHA-256 manifest (RFC 8493). Full record, including every source file:",
    fr: "Normes : types d'événements PREMIS 3 ; manifeste SHA-256 de type BagIt (RFC 8493). Dossier complet, y compris chaque fichier source :",
  },
  ok: { en: "done", fr: "fait" },
  notOk: { en: "failed", fr: "échec" },
} as const;

const TYPE: Record<string, { en: string; fr: string }> = {
  "ingestion": { en: "Ingestion", fr: "Ingestion" },
  "message digest calculation": { en: "Checksum", fr: "Calcul d'empreinte" },
  "fixity check": { en: "Fixity check", fr: "Contrôle d'intégrité" },
  "format identification": { en: "Format identification", fr: "Identification du format" },
  "validation": { en: "Validation", fr: "Validation" },
  "normalization": { en: "Normalization", fr: "Normalisation" },
  "information package creation": { en: "Package", fr: "Paquet d'information" },
};

/** Plain-language line per event, built from the record's own counts. */
function describe(e: PreservationEvent, r: Preservation, lang: Lang): string {
  const s = r.summary;
  const n = (v: number) => num(v, lang);
  const lines: Record<string, { en: string; fr: string }> = {
    "ev-ingestion": { en: `${n(s.sources)} official files downloaded`, fr: `${n(s.sources)} fichiers officiels téléchargés` },
    "ev-digest-sources": { en: "a SHA-256 noted for each at download", fr: "un SHA-256 noté pour chacun au téléchargement" },
    "ev-fixity": {
      en: `${n(s.fixity_pass)} of ${n(s.sources)} still match that checksum`,
      fr: `${n(s.fixity_pass)} sur ${n(s.sources)} correspondent encore à cette empreinte`,
    },
    "ev-format": { en: "each file identified by its first bytes", fr: "chaque fichier identifié par ses premiers octets" },
    "ev-validation-sources": {
      en: `${n(s.format_valid)} of ${n(s.sources)} are well-formed for their format`,
      fr: `${n(s.format_valid)} sur ${n(s.sources)} sont bien formés selon leur format`,
    },
    "ev-normalization": {
      en: `${n(s.sources_feeding_map)} of them turned into ${n(s.bundle_files)} map data files`,
      fr: `${n(s.sources_feeding_map)} d'entre eux transformés en ${n(s.bundle_files)} fichiers de données`,
    },
    "ev-validation-bundle": {
      en: "map data checked: N/A is never a number, estimates are flagged, every place joins a known region",
      fr: "données vérifiées : N/D n'est jamais un nombre, les estimations sont signalées, chaque lieu se rattache à une région connue",
    },
    "ev-digest-bundle": { en: "a SHA-256 for each map data file (below)", fr: "un SHA-256 pour chaque fichier de données (ci-dessous)" },
    "ev-package": { en: "this record", fr: "ce dossier" },
  };
  return lines[e.id]?.[lang] ?? e.detail;
}

function when(d: PreservationEvent["date"]): string {
  if (!d) return "";
  if (typeof d === "string") return d.slice(0, 10);
  const a = d.from.slice(0, 10);
  const b = d.to.slice(0, 10);
  return a === b ? a : `${a} – ${b}`;
}

const kb = (bytes: number, lang: Lang) => `${num(bytes / 1024, lang, bytes < 10240 ? 1 : 0)} kB`;

async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  const hash = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join("");
}

type Result = "match" | "differs" | "unreachable";

export function PreservationRecord({ lang, active }: { lang: Lang; active: boolean }) {
  const [rec, setRec] = useState<Preservation | null>(null);
  const [error, setError] = useState(false);
  const [results, setResults] = useState<Record<string, Result>>({});
  const [running, setRunning] = useState(false);
  const canHash = typeof crypto !== "undefined" && !!crypto.subtle;

  useEffect(() => {
    if (!active || rec) return;
    let alive = true;
    loadPreservation().then((r) => { if (alive) setRec(r); }).catch(() => { if (alive) setError(true); });
    return () => { alive = false; };
  }, [active, rec]);

  if (error) return <p>{T.failed[lang]}</p>;
  if (!rec) return <p className="small">{T.loading[lang]}</p>;

  const s = rec.summary;
  const runCheck = async () => {
    setRunning(true);
    setResults({});
    for (const f of rec.bundle) {
      let res: Result;
      try {
        const r = await fetch(f.path, { cache: "no-store" });
        res = r.ok ? ((await sha256Hex(await r.arrayBuffer())) === f.sha256 ? "match" : "differs") : "unreachable";
      } catch {
        res = "unreachable";
      }
      setResults((prev) => ({ ...prev, [f.path]: res }));
    }
    setRunning(false);
  };
  const done = Object.values(results);
  const matched = done.filter((x) => x === "match").length;

  return (
    <div className="preservation">
      <p>{T.lead[lang]}</p>
      <p className="small">
        {T.summary[lang].replace("{p}", num(s.fixity_pass, lang)).replace("{n}", num(s.sources, lang))
          .replace("{b}", num(s.bundle_files, lang)).replace("{d}", rec.created.slice(0, 10))}
      </p>
      <h4>{T.events[lang]}</h4>
      <ol className="premis-events">
        {rec.events.map((e) => (
          <li key={e.id}>
            <span className={e.outcome === "success" ? "ev-ok" : "ev-fail"} aria-hidden="true">{e.outcome === "success" ? "✓" : "✗"}</span>
            <span className="visually-hidden">{e.outcome === "success" ? T.ok[lang] : T.notOk[lang]}: </span>
            <strong>{TYPE[e.type]?.[lang] ?? e.type}</strong> — {describe(e, rec, lang)}
            {when(e.date) && <span className="ev-date"> · {when(e.date)}</span>}
          </li>
        ))}
      </ol>
      {canHash
        ? <button type="button" className="fixity-btn" onClick={runCheck} disabled={running}>
            {running ? T.checking[lang] : T.check[lang]}
          </button>
        : <p className="small">{T.noCrypto[lang]}</p>}
      {done.length === rec.bundle.length && (
        <p className={matched === done.length ? "fixity-ok" : "fixity-bad"} role="status">
          {T.checked[lang].replace("{m}", num(matched, lang)).replace("{n}", num(done.length, lang))}
        </p>
      )}
      <div className="table-scroll">
        <table className="fixity">
          <thead>
            <tr><th scope="col">{T.file[lang]}</th><th scope="col">{T.size[lang]}</th><th scope="col">SHA-256</th><th scope="col">{T.result[lang]}</th></tr>
          </thead>
          <tbody>
            {rec.bundle.map((f) => {
              const r = results[f.path];
              return (
                <tr key={f.path}>
                  <th scope="row">{f.path.replace(/^data\//, "")}</th>
                  <td>{kb(f.bytes, lang)}</td>
                  <td><code title={f.sha256}>{f.sha256.slice(0, 12)}…</code></td>
                  <td className={r === "match" ? "fixity-ok" : r ? "fixity-bad" : ""}>
                    {r ? (r === "match" ? `✓ ${T.match[lang]}` : r === "differs" ? `✗ ${T.differs[lang]}` : T.unreachable[lang]) : ""}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="small">{T.manifestNote[lang]} <a href="data/preservation.json" target="_blank" rel="noreferrer">preservation.json</a></p>
    </div>
  );
}

export const PRESERVATION_TITLE = T.title;
