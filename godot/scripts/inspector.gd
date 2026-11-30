class_name AtlasInspector
extends RefCounted
## Builds the inspector panel for a selection, mirroring web/src/components/Inspector.tsx:
## same sections, same gating (science hidden while layers.science.display is false),
## same N/A / Not available / ≈ rules. Adds the city's 4X yields at the top.

const GOLD := Style.GOLD
const MUTED := Style.MUTED
const INK := Style.TEXT

static var _bundle: Dictionary = {}


static func _label(text: String, size: int = 14, col: Color = INK, wrap: bool = true) -> Label:
	var l := Label.new()
	l.text = text
	# Crimson Text has a small x-height: read one or two points larger than the nominal size.
	l.add_theme_font_size_override("font_size", size + (2 if size < 18 else 0))
	l.add_theme_color_override("font_color", col)
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


static func _section(box: VBoxContainer, title: String) -> void:
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 6)
	box.add_child(gap)
	var t := _label(title.to_upper(), 12, GOLD)
	t.add_theme_font_override("font", Style.display())
	box.add_child(t)
	var sep := HSeparator.new()
	box.add_child(sep)


static func _metric_row(box: VBoxContainer, k: String, m: Variant, lang: String) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	var name := _label(I18n.pick(I18n.METRIC_LABELS, k, lang), 13, MUTED)
	name.custom_minimum_size = Vector2(150, 0)
	row.add_child(name)
	var status: String = str(m.get("status", "na")) if typeof(m) == TYPE_DICTIONARY else "na"
	var val := _label(I18n.format_metric(k, m, lang), 14, INK if status in ["ok", "estimated"] else MUTED, false)
	val.size_flags_horizontal = Control.SIZE_SHRINK_END
	val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(val)
	box.add_child(row)
	if typeof(m) == TYPE_DICTIONARY:
		var badges := []
		if m.get("year") != null and status != "blocked":
			badges.append(I18n.period(m.get("year"), lang))
		if status == "estimated":
			badges.append(I18n.t("estimated", lang))
		var foot := HBoxContainer.new()
		var b := _label(" · ".join(badges), 11, MUTED)
		b.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		foot.add_child(b)
		if m.get("source") != null and status != "blocked":
			row.tooltip_text = I18n.t("source", lang) + I18n.colon(lang) + " " + str(m["source"])
			row.mouse_filter = Control.MOUSE_FILTER_PASS
			var details := _trace(str(m["source"]), lang)
			var btn := Button.new()
			btn.flat = true
			btn.text = "+ " + I18n.t("sourceShow", lang)
			btn.add_theme_font_size_override("font_size", 11)
			btn.add_theme_color_override("font_color", GOLD)
			btn.tooltip_text = I18n.t("sourceTitle", lang)
			btn.pressed.connect(func():
				details.visible = not details.visible
				btn.text = ("− " if details.visible else "+ ") + I18n.t("sourceShow", lang))
			foot.add_child(btn)
			box.add_child(foot)
			box.add_child(details)
		elif badges.size() > 0:
			box.add_child(foot)
		if status in ["blocked", "na"] and m.get("note") != null:
			box.add_child(_label(str(m["note"]), 11, MUTED))


## Disclosures from the science re-audits (Inspector.tsx ScienceNotes): government research
## headquartered here and not credited, and the top-N coverage note.
static func _science_notes(box: VBoxContainer, ctx: Variant, lang: String, region: bool) -> void:
	if typeof(ctx) != TYPE_DICTIONARY:
		return
	if float(ctx.get("government_records", 0)) > 0:
		var txt := I18n.t("govHqRegion" if region else "govHq", lang)
		txt = txt.replace("{n}", I18n.num(float(ctx["government_records"]), lang)).replace("{w}", I18n.num(float(ctx.get("government_own_works", 0)), lang))
		box.add_child(_label(txt, 11, Style.NOTE))
	var cov: Variant = ctx.get("coverage_pct")
	if I18n.is_number(cov) and float(cov) < 100.0:
		var t2 := I18n.t("coverage", lang)
		t2 = t2.replace("{q}", I18n.num(float(ctx.get("institutions_queried", 0)), lang)).replace("{i}", I18n.num(float(ctx.get("institutions", 0)), lang)).replace("{c}", I18n.num(float(cov), lang, 1))
		box.add_child(_label(t2, 11, MUTED))


## AI compute & infrastructure sites in this area (Inspector.tsx ComputeSites), with source and date.
static func _compute_sites(box: VBoxContainer, main: Node, key: String, id: String, lang: String) -> void:
	var bundle: Dictionary = main.bundle
	if not bool(bundle["layers"].get("ai_compute", {}).get("display", false)):
		return
	var sites := []
	for site in bundle["features"].get("ai_compute", {}).get("items", []):
		if str(site.get(key, "")) == id:
			sites.append(site)
	if sites.is_empty():
		return
	_section(box, I18n.t("aiCompute", lang))
	for site in sites:
		var row := HBoxContainer.new()
		row.add_child(ComputeIcon.new())
		var l := _label(main._compute_text(site), 12, INK)
		if site.get("source_url") != null:
			l.tooltip_text = I18n.t("source", lang) + I18n.colon(lang) + " " + str(site["source_url"])
			l.mouse_filter = Control.MOUSE_FILTER_PASS
		row.add_child(l)
		box.add_child(row)
	box.add_child(_label(I18n.t("aiComputeCredit", lang), 11, MUTED))


## The provenance chain of one metric: publisher, table, vintage, fetch date, SHA-256, link.
static func _trace(source: String, lang: String) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.visible = false
	v.add_theme_constant_override("separation", 1)
	var inputs := Provenance.resolve(_bundle, source)
	v.add_child(_label(I18n.t("source", lang) + I18n.colon(lang) + " " + source, 11, MUTED))
	if inputs.is_empty():
		v.add_child(_label(I18n.t("noProvenance", lang), 11, MUTED))
	for inp in inputs:
		v.add_child(_provenance_block(inp, lang))
	return v


static func _provenance_block(inp: Dictionary, lang: String) -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	var head := str(inp.get("source", ""))
	if inp.get("table_id") != null:
		head += " · " + str(inp["table_id"])
	v.add_child(_label(head, 12, INK))
	var parts := []
	if inp.get("data_year") != null:
		parts.append(I18n.t("vintage", lang) + " " + I18n.period(str(inp["data_year"]), lang))
	parts.append(I18n.t("fetched", lang) + " " + Provenance.fetched_date(inp))
	parts.append("SHA-256 " + Provenance.short_sha(inp))
	v.add_child(_label(" · ".join(parts), 11, MUTED))
	if inp.get("source_url") != null and str(inp["source_url"]).begins_with("http"):
		var link := LinkButton.new()
		link.text = I18n.t("openSource", lang)
		link.uri = str(inp["source_url"])
		link.tooltip_text = str(inp["source_url"])
		link.add_theme_font_size_override("font_size", 11)
		link.add_theme_color_override("font_color", Style.GOLD)
		v.add_child(link)
	return v


## Peer comparison: this CMA against the median of CMAs in its population band.
static func _peers(box: VBoxContainer, cma: Dictionary, layers: Dictionary, lang: String) -> void:
	var rows := []
	var band_label := ""
	for metric in Peers.METRICS:
		if not bool(layers.get(Peers.METRICS[metric], {}).get("display", false)):
			continue
		var r := Peers.compare(_bundle, cma, metric, lang)
		if r.is_empty():
			continue
		band_label = r["label"]
		rows.append([metric, r])
	if rows.is_empty():
		return
	_section(box, I18n.t("peers", lang))
	box.add_child(_label(I18n.t("peersIntro", lang).replace("{band}", band_label), 11, MUTED))
	for item in rows:
		var metric: String = item[0]
		var r: Dictionary = item[1]
		var d := I18n.decimals_for(metric)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		var nm := _label(I18n.pick(I18n.METRIC_LABELS, metric, lang), 12, MUTED)
		nm.custom_minimum_size = Vector2(150, 0)
		row.add_child(nm)
		var bar := PeerBar.new()
		bar.value = r["value"]
		bar.median = r["median"]
		row.add_child(bar)
		box.add_child(row)
		var rel: String
		if is_equal_approx(r["value"], r["median"]):
			rel = I18n.t("atMedian", lang)
		elif r["value"] > r["median"]:
			rel = I18n.t("aboveMedian", lang)
		else:
			rel = I18n.t("belowMedian", lang)
		var txt := "%s · %s %s (n = %d) · %s" % [I18n.num(r["value"], lang, d), I18n.t("median", lang), I18n.num(r["median"], lang, d), int(r["n"]), rel]
		var l := _label(txt, 11, INK)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		box.add_child(l)


static func _pending(box: VBoxContainer, layer: String, layers: Dictionary, lang: String) -> void:
	var l := _label(I18n.t("pending", lang) + ". " + I18n.layer_reason(layers, layer, lang), 12, Style.NOTE)
	box.add_child(l)


static func _yields(box: VBoxContainer, city: Dictionary, layers: Dictionary, lang: String) -> void:
	_section(box, I18n.t("yields", lang))
	for kind in I18n.YIELD_ORDER:
		var y: Variant = city["yields"].get(kind)
		var yv := I18n.yield_view(kind, y, layers, lang)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		var icon := YieldIcon.new()
		icon.kind = kind
		icon.dim = yv["state"] in ["na", "blocked", "pending"]
		row.add_child(icon)
		var metric: String = str(y.get("metric", "")) if typeof(y) == TYPE_DICTIONARY else ""
		var nm: String = I18n.YIELDS[kind][lang]
		if metric != "":
			nm += " · " + I18n.pick(I18n.METRIC_LABELS, metric, lang)
		var name := _label(nm, 13, MUTED)
		row.add_child(name)
		var val := _label(yv["long"] if yv["state"] != "pending" else I18n.t("pending", lang), 13, INK if not icon.dim else MUTED)
		val.size_flags_horizontal = Control.SIZE_SHRINK_END
		val.custom_minimum_size = Vector2(110, 0)
		val.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		row.add_child(val)
		box.add_child(row)
		if yv["state"] == "pending":
			box.add_child(_label(yv["long"], 11, Style.NOTE))


static func _chain(box: VBoxContainer, s: Variant, layers: Dictionary, lang: String) -> void:
	if typeof(s) != TYPE_DICTIONARY:
		return
	_section(box, I18n.t("chain", lang))
	box.add_child(_label(I18n.t("stageScores", lang), 11, MUTED))
	var science_shown: bool = bool(layers.get("science", {}).get("display", false))
	for st in ["science", "patents", "startups", "scaleup"]:
		var sc: Variant = s["stages"][st].get("score")
		var hidden: bool = st == "science" and not science_shown
		var row := HBoxContainer.new()
		var nm := _label(I18n.pick(I18n.STAGES, st, lang), 12, MUTED, false)
		nm.custom_minimum_size = Vector2(120, 0)
		nm.size_flags_horizontal = Control.SIZE_FILL
		row.add_child(nm)
		var bar := ProgressBar.new()
		bar.show_percentage = false
		bar.min_value = 0
		bar.max_value = 100
		bar.custom_minimum_size = Vector2(90, 10)
		bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var shown_val: bool = not hidden and I18n.is_number(sc)
		bar.value = float(sc) if shown_val else 0.0
		var fill := StyleBoxFlat.new()
		fill.bg_color = Style.MUTED if not (shown_val and float(sc) > 60.0) else Style.GOLD
		fill.set_corner_radius_all(3)
		bar.add_theme_stylebox_override("fill", fill)
		row.add_child(bar)
		var txt: String
		if hidden:
			txt = I18n.t("pending", lang)
		elif not I18n.is_number(sc):
			txt = I18n.t("notAvailable", lang)
		else:
			txt = I18n.num(float(sc), lang)
		var v := _label(txt, 12, INK if shown_val else MUTED, false)
		v.size_flags_horizontal = Control.SIZE_SHRINK_END
		v.custom_minimum_size = Vector2(70, 0)
		v.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		row.add_child(v)
		box.add_child(row)
	var outcome: Dictionary = s["track1"]["outcome"]
	var txt2: String
	if outcome.get("label") == "not computable":
		var miss := []
		for m in outcome.get("missing_stages", []):
			miss.append(I18n.pick(I18n.STAGES, m, lang))
		txt2 = I18n.t("notComputable", lang) + " " + ", ".join(miss)
	else:
		txt2 = I18n.pick(I18n.OUTCOMES, str(outcome.get("label")), lang)
	box.add_child(_label(I18n.t("outcome", lang) + I18n.colon(lang) + " " + txt2, 13, INK))


static func build(box: VBoxContainer, main: Node, sel: Dictionary) -> void:
	for ch in box.get_children():
		ch.queue_free()
	var lang: String = main.lang
	var bundle: Dictionary = main.bundle
	_bundle = bundle
	var layers: Dictionary = bundle["layers"]
	var science_shown: bool = bool(layers.get("science", {}).get("display", false))
	var level: String = sel.get("level", "")
	var id: String = sel.get("id", "")
	if level == "cma":
		var c: Variant = main.cma_by_id.get(id)
		if c == null:
			return
		var m: Dictionary = c["metrics"]
		var provs := []
		for p in c.get("pruids", []):
			provs.append(I18n.province_name(main.pr_by_id.get(p), lang))
		box.add_child(_label(str(c["name"]), 22, GOLD))
		box.add_child(_label(I18n.t("cma" if c.get("cmatype") == "B" else "ca", lang) + " · " + " / ".join(provs), 12, MUTED))
		var cmp := Button.new()
		cmp.text = I18n.t("compareWith", lang)
		cmp.pressed.connect(func(): main.begin_compare_pick(id))
		box.add_child(cmp)
		var city: Variant = main.city_by_id.get(id)
		if city != null:
			_yields(box, city, layers, lang)
		_section(box, I18n.t("economy", lang))
		for k in ["population", "gdp_musd", "gdp_per_capita"]:
			_metric_row(box, k, m.get(k), lang)
		if m.get("gdp_boundary_flag", {}).get("value") == true:
			box.add_child(_label(I18n.t("boundaryFlag", lang), 11, Style.NOTE))
		_section(box, I18n.t("business", lang))
		for k in ["business_locations_per_1k", "ki_business_locations_per_1k"]:
			_metric_row(box, k, m.get(k), lang)
		if bool(layers.get("cluster_beacons", {}).get("display", false)):
			for b in bundle["features"].get("beacons", {}).get("items", []):
				if str(b.get("cma", "")) != id:
					continue
				var row := HBoxContainer.new()
				row.add_child(BeaconIcon.new())
				var bl := _label("%s%s %s (%s). %s" % [I18n.t("beacons", lang), I18n.colon(lang), b["name"], b.get("postal_code", ""), I18n.t("beaconNote", lang)], 12, INK)
				if b.get("source_url") != null:
					bl.tooltip_text = str(b["source_url"])
					bl.mouse_filter = Control.MOUSE_FILTER_PASS
				row.add_child(bl)
				box.add_child(row)
		_section(box, I18n.t("science", lang))
		if science_shown:
			for k in ["science_works_per_100k", "science_top10_share_pct"]:
				_metric_row(box, k, m.get(k), lang)
			_science_notes(box, bundle.get("science", {}).get("by_cma", {}).get(id), lang, false)
		else:
			_pending(box, "science", layers, lang)
		for w in main.wonders_by_cma.get(id, []):
			var row := HBoxContainer.new()
			var ic := WonderIcon.new()
			row.add_child(ic)
			row.add_child(_label("%s #%d: %s — %s %s" % [I18n.t("wonderRank", lang), int(w["rank"]), w["name"],
				I18n.num(float(w["citations_received_2021_2025"]), lang), I18n.t("citations", lang)], 12, INK))
			box.add_child(row)
		_compute_sites(box, main, "cma", id, lang)
		_peers(box, c, layers, lang)
		if c.get("cmatype") == "B":
			_chain(box, main.score_cma.get(id), layers, lang)
		_section(box, I18n.t("unavailableData", lang))
		for k in ["patents_per_100k", "ip_retention_pct", "vc_per_capita", "federal_reach"]:
			_metric_row(box, k, m.get(k), lang)
	elif level == "er":
		var e: Variant = main.er_by_id.get(id)
		if e == null:
			return
		box.add_child(_label(I18n.region_name(str(e["name"]), lang), 22, GOLD))
		var pr0: String = e.get("pruids", [""])[0]
		box.add_child(_label(I18n.t("er", lang) + " · " + I18n.province_name(main.pr_by_id.get(pr0), lang), 12, MUTED))
		_section(box, I18n.t("economy", lang))
		_metric_row(box, "population", e["metrics"].get("population"), lang)
		_section(box, I18n.t("science", lang))
		if science_shown:
			for k in ["science_works_per_100k", "science_top10_share_pct"]:
				_metric_row(box, k, e["metrics"].get(k), lang)
			_science_notes(box, bundle.get("science", {}).get("by_er", {}).get(id), lang, true)
		else:
			_pending(box, "science", layers, lang)
		_compute_sites(box, main, "er", id, lang)
		_chain(box, main.score_er.get(id), layers, lang)


class YieldIcon extends Control:
	var kind := "gold"
	var dim := false

	func _init() -> void:
		custom_minimum_size = Vector2(16, 16)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		AtlasOverlay.draw_yield_icon(self, kind, size * 0.5, 6.5, dim)


class WonderIcon extends Control:
	func _init() -> void:
		custom_minimum_size = Vector2(16, 16)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var c := size * 0.5
		var r := 6.0
		var pts := PackedVector2Array([c + Vector2(0, -r), c + Vector2(r, 0), c + Vector2(0, r), c + Vector2(-r, 0)])
		draw_colored_polygon(pts, Lens.WONDER)
		pts.append(pts[0])
		draw_polyline(pts, Style.GOLD, 1.2, true)


class BeaconIcon extends Control:
	func _init() -> void:
		custom_minimum_size = Vector2(16, 16)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		AtlasOverlay.draw_beacon(self, size * 0.5, 6.5)


class ComputeIcon extends Control:
	func _init() -> void:
		custom_minimum_size = Vector2(16, 16)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		AtlasOverlay.draw_compute(self, size * 0.5, 10.0)


## Where this CMA sits against its peers' median: a track, a median tick and a dot.
class PeerBar extends Control:
	var value := 0.0
	var median := 0.0

	func _init() -> void:
		custom_minimum_size = Vector2(90, 14)
		size_flags_horizontal = Control.SIZE_EXPAND_FILL
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var w := size.x
		var y := size.y * 0.5
		var hi := maxf(value, median) * 1.25
		if hi <= 0.0:
			return
		draw_line(Vector2(0, y), Vector2(w, y), Style.HAIR, 4.0)
		var mx := w * median / hi
		draw_line(Vector2(mx, y - 6), Vector2(mx, y + 6), Style.MUTED, 2.0)
		var vx := w * value / hi
		draw_circle(Vector2(vx, y), 5.0, Style.GOLD if value >= median else Style.SPLIT_A)


## Two places side by side with a verdict per figure (scripts/compare.gd).
static func build_compare(box: VBoxContainer, main: Node, a_id: String, b_id: String) -> void:
	for ch in box.get_children():
		ch.queue_free()
	var lang: String = main.lang
	_bundle = main.bundle
	var a: Dictionary = main.cma_by_id[a_id]
	var b: Dictionary = main.cma_by_id[b_id]
	var title := _label(I18n.t("compareTitle", lang).to_upper(), 20, GOLD)
	title.add_theme_font_override("font", Style.display(700))
	box.add_child(title)
	for pair in [[a, Style.SPLIT_A], [b, Style.SPLIT_B]]:
		var r: Dictionary = pair[0]
		var provs := []
		for p in r.get("pruids", []):
			provs.append(I18n.province_name(main.pr_by_id.get(p), lang))
		var nm := _label(str(r["name"]), 18, pair[1])
		nm.add_theme_font_override("font", Style.display())
		box.add_child(nm)
		box.add_child(_label(I18n.t("cma" if r.get("cmatype") == "B" else "ca", lang) + " · " + " / ".join(provs), 12, MUTED))
	var rs := Compare.rows(_bundle, a, b)
	var v := Compare.verdict(rs)
	var vl := _label(I18n.t("verdict_" + v, lang), 14, {"ok": Style.SPLIT_A, "care": Style.NOTE, "cannot": MUTED}[v])
	vl.add_theme_font_override("font", Style.reading(600))
	box.add_child(vl)
	box.add_child(_label(I18n.t("compareIntro", lang), 12, MUTED))
	for r in rs:
		var metric: String = r["metric"]
		var gap := Control.new()
		gap.custom_minimum_size = Vector2(0, 4)
		box.add_child(gap)
		box.add_child(HSeparator.new())
		var head := HBoxContainer.new()
		var ml := _label(I18n.pick(I18n.METRIC_LABELS, metric, lang), 13, MUTED)
		head.add_child(ml)
		var chip := _label(I18n.t("state_" + r["state"], lang), 12, {"ok": Style.SPLIT_A, "care": Style.NOTE, "cannot": MUTED}[r["state"]], false)
		chip.size_flags_horizontal = Control.SIZE_SHRINK_END
		head.add_child(chip)
		box.add_child(head)
		var vals := HBoxContainer.new()
		for side in [["a", Style.SPLIT_A], ["b", Style.SPLIT_B]]:
			var m: Variant = r[side[0]]
			var txt := I18n.format_metric(metric, m, lang)
			if typeof(m) == TYPE_DICTIONARY and m.get("year") != null and m.get("status") != "blocked":
				txt += "  (" + I18n.period(m["year"], lang) + ")"
			var l := _label(txt, 15, side[1])
			l.add_theme_font_override("font", Style.reading(600))
			vals.add_child(l)
		box.add_child(vals)
		for reason in r["reasons"]:
			var t := I18n.t(reason[0], lang)
			if reason[0] == "reasonMissing":
				t = t.replace("{x}", reason[1])
			elif reason[0] == "reasonYears":
				t = t.replace("{a}", I18n.period(reason[1], lang)).replace("{b}", I18n.period(reason[2], lang))
			box.add_child(_label("· " + t, 11, Style.NOTE))
	var end := Button.new()
	end.text = I18n.t("endCompare", lang)
	end.pressed.connect(func(): main.select({}))
	var gap2 := Control.new()
	gap2.custom_minimum_size = Vector2(0, 8)
	box.add_child(gap2)
	box.add_child(end)
