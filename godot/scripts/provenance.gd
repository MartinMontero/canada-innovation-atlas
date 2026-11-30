class_name Provenance
extends RefCounted
## Resolves the `source` string of a metric record to the raw inputs listed in provenance.json,
## so every figure in the 4X view can be traced to its publisher, table, vintage, fetch time and
## SHA-256 (the "anyone can check the figure" principle). Nothing here is typed in: the inputs
## come from the bundle and the matching is by StatCan table id or by publisher keyword.

const KEYWORDS := {
	"OpenAlex": "OpenAlex",
	"CVCA": "CVCA",
	"BC AI Ecosystem Compass": "BC AI Ecosystem Compass",
}


static func inputs(bundle: Dictionary) -> Array:
	return bundle.get("provenance", {}).get("inputs", [])


## The provenance inputs a metric's source string refers to (deduplicated, in bundle order).
static func resolve(bundle: Dictionary, source: Variant) -> Array:
	if source == null:
		return []
	var s := str(source)
	var ids := {}
	var re := RegEx.create_from_string("\\d{2}-\\d{2}-\\d{4}-\\d{2}")
	for m in re.search_all(s):
		ids[m.get_string()] = true
	var out := []
	for inp in inputs(bundle):
		var tid := str(inp.get("table_id", ""))
		var pub := str(inp.get("source", ""))
		var hit := ids.has(tid)
		for k in KEYWORDS:
			if s.contains(k) and pub.contains(KEYWORDS[k]):
				hit = true
		if hit and not out.has(inp):
			out.append(inp)
	return out


static func short_sha(inp: Dictionary) -> String:
	var h := str(inp.get("sha256", ""))
	return h.substr(0, 12) + "…" if h.length() > 12 else h


static func fetched_date(inp: Dictionary) -> String:
	return str(inp.get("fetched_at", "")).substr(0, 10)
