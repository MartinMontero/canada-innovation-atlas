class_name Compare
extends RefCounted
## Two places side by side, with an honest verdict per figure (the comparability idea of "Archive
## Argues With Itself": two records are shown together only with a statement of whether they can be
## compared). Values come straight from regions.json; nothing is computed except the verdict.
##   ok      both published (status ok), same year and same source
##   care    both have a value, but one is an estimate (≈), the years or sources differ, or GDP uses
##           older CMA boundaries (gdp_boundary_flag)
##   cannot  one of them has no value (N/A or Not available): never compared with a zero

const METRICS := [
	"population", "gdp_musd", "gdp_per_capita", "business_locations_per_1k",
	"ki_business_locations_per_1k", "science_works_per_100k", "science_top10_share_pct",
]
## metric -> layer that must be displayed for the row to show
const LAYER := {
	"gdp_musd": "economy_gdp", "gdp_per_capita": "economy_gdp",
	"business_locations_per_1k": "business_density", "ki_business_locations_per_1k": "business_density",
	"science_works_per_100k": "science", "science_top10_share_pct": "science",
}
const GDP_METRICS := ["gdp_musd", "gdp_per_capita"]


static func _has_value(m: Variant) -> bool:
	return typeof(m) == TYPE_DICTIONARY and m.get("status") in ["ok", "estimated"] and I18n.is_number(m.get("value"))


## {metric, state, reasons: [[key, args...]], a, b} for one figure of two CMA/CA records.
static func row(a: Dictionary, b: Dictionary, metric: String) -> Dictionary:
	var ma: Variant = a["metrics"].get(metric)
	var mb: Variant = b["metrics"].get(metric)
	var out := {"metric": metric, "a": ma, "b": mb, "reasons": []}
	var missing := []
	if not _has_value(ma):
		missing.append(a["name"])
	if not _has_value(mb):
		missing.append(b["name"])
	if missing.size() > 0:
		out["state"] = "cannot"
		out["reasons"].append(["reasonMissing", " / ".join(missing)])
		return out
	if ma.get("status") == "estimated" or mb.get("status") == "estimated" or ma.get("is_estimated", false) or mb.get("is_estimated", false):
		out["reasons"].append(["reasonEstimated"])
	if str(ma.get("year", "")) != str(mb.get("year", "")):
		out["reasons"].append(["reasonYears", str(ma.get("year", "")), str(mb.get("year", ""))])
	if str(ma.get("source", "")) != str(mb.get("source", "")):
		out["reasons"].append(["reasonSource"])
	if metric in GDP_METRICS:
		var fa: Variant = a["metrics"].get("gdp_boundary_flag", {}).get("value")
		var fb: Variant = b["metrics"].get("gdp_boundary_flag", {}).get("value")
		if fa == true or fb == true:
			out["reasons"].append(["reasonBoundary"])
	out["state"] = "care" if out["reasons"].size() > 0 else "ok"
	return out


static func rows(bundle: Dictionary, a: Dictionary, b: Dictionary) -> Array:
	var layers: Dictionary = bundle["layers"]
	var out := []
	for m in METRICS:
		if LAYER.has(m) and not bool(layers.get(LAYER[m], {}).get("display", false)):
			continue
		out.append(row(a, b, m))
	return out


## Overall: "ok" when every figure compares cleanly, "cannot" when none does, else "care".
static func verdict(rs: Array) -> String:
	var n_ok := 0
	var n_cannot := 0
	for r in rs:
		if r["state"] == "ok":
			n_ok += 1
		elif r["state"] == "cannot":
			n_cannot += 1
	if rs.size() > 0 and n_ok == rs.size():
		return "ok"
	if n_cannot == rs.size():
		return "cannot"
	return "care"
