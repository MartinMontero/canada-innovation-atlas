extends Node2D
## Atlas of Canadian Innovation — 4X view.
## Renders the same static bundle as the React app (web/public/data) as a Civilization-style
## hex map. Every number on screen comes from the bundle; lenses respect layers.json gating.

const PRESETS := [
	{"id": "national", "en": "Canada", "fr": "Canada"},
	{"id": "qc_windsor", "en": "Windsor–Québec", "fr": "Windsor–Québec", "inset": "qc_windsor"},
	{"id": "bc_coast", "en": "BC coast", "fr": "Côte de la C.-B.", "inset": "bc_coast"},
	{"id": "ab_corridor", "en": "Calgary–Edmonton", "fr": "Calgary–Edmonton", "inset": "ab_corridor"},
	{"id": "atlantic", "en": "Atlantic", "fr": "Atlantique", "pr": ["10", "11", "12", "13"]},
	{"id": "north", "en": "North", "fr": "Nord", "pr": ["60", "61", "62"]},
]
const INSPECTOR_W := 390.0
const TOP_H := 112.0

const TERRAIN_SHADER := preload("res://shaders/terrain.gdshader")
const BORDER_SHADER := preload("res://shaders/border.gdshader")
const SEA_SHADER := preload("res://shaders/sea.gdshader")

var data: AtlasData
var bundle: Dictionary = {}
var grid: HexGrid = null
var inset: HexGrid = null
var lang: String = "en"
var lens_id: String = "terrain"
var lens: Lens = null
var selection: Dictionary = {}
var compare_a: String = "" ## first place of a comparison (or of a pending pick)
var compare_b: String = ""
var compare_pick: bool = false ## waiting for the second city
var kiosk: bool = false ## exhibit screen: resets after a quiet minute, stores nothing
var _kiosk_lang: String = "en"
var _kiosk_motion: bool = false
var _idle: float = 0.0
const KIOSK_IDLE_S := 60.0
var motion_btn: Button
var preset_id: String = "national"

var cma_by_id: Dictionary = {}
var er_by_id: Dictionary = {}
var pr_by_id: Dictionary = {}
var city_by_id: Dictionary = {}
var score_cma: Dictionary = {}
var score_er: Dictionary = {}
var wonders_by_cma: Dictionary = {}

# scene
var cam: MapCamera
var world: Node2D
var sea_mat: ShaderMaterial
var fill_mi: MeshInstance2D
var inset_root: Node2D
var inset_fill_mi: MeshInstance2D
var zoom_materials: Array[ShaderMaterial] = []
var overlay: AtlasOverlay

# ui
var ui_root: Control
var title_l: Label
var subtitle_l: Label
var lens_l: Label
var lens_opt: OptionButton
var lang_btn: Button
var back_btn: Button
var sources_btn: Button
var sources_panel: PanelContainer
var sources_box: VBoxContainer
var preset_btns: Array[Button] = []
var detail_badge: Label
var inspector_panel: PanelContainer
var inspector_box: VBoxContainer
var hint_l: Label
var legend_box: VBoxContainer
var _legend_toggle: Button
var tooltip: PanelContainer
var tooltip_l: Label
var status_l: Label
var footer_l: Label
var zoom_in_btn: Button
var zoom_out_btn: Button
var zoom_box: VBoxContainer

var _js_callbacks: Array = []
var _qa_dir: String = ""
var _last_mouse: Vector2 = Vector2(-1, -1)


func _ready() -> void:
	kiosk = _flag("kiosk")
	lang = _initial_lang()
	_kiosk_lang = lang
	Style.reduced_motion = _initial_reduced_motion()
	_kiosk_motion = Style.reduced_motion
	_build_scene()
	_build_ui()
	_apply_motion()
	_apply_texts()
	_sync_page_lang()
	data = AtlasData.new()
	add_child(data)
	status_l.text = I18n.t("loading", lang)
	status_l.visible = true
	bundle = await data.load_bundle()
	if bundle.is_empty():
		status_l.text = I18n.t("loadError", lang) + "\n" + data.last_error
		push_error("Atlas 4X: " + data.last_error)
		return
	status_l.visible = false
	_index_bundle()
	grid = bundle["grid"]
	_set_lens(lens_id, true)
	_build_borders(grid, world, false)
	_refresh_lens_options()
	cam.fit_rect(grid.bounds(), true, 0.97, _free_rect())
	_on_view_changed()
	await _apply_url_params()
	_expose_js_api()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--qa-shots="):
			_qa_dir = a.substr("--qa-shots=".length())
	if _qa_dir != "":
		_run_qa_shots()


# ------------------------------------------------------------------ scene

func _build_scene() -> void:
	var sea_layer := CanvasLayer.new()
	sea_layer.layer = -1
	add_child(sea_layer)
	var sea := ColorRect.new()
	sea.set_anchors_preset(Control.PRESET_FULL_RECT)
	sea.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sea_mat = ShaderMaterial.new()
	sea_mat.shader = SEA_SHADER
	sea.material = sea_mat
	sea_layer.add_child(sea)

	world = Node2D.new()
	add_child(world)
	fill_mi = MeshInstance2D.new()
	fill_mi.material = _terrain_material(20000.0)
	world.add_child(fill_mi)
	inset_root = Node2D.new()
	inset_root.z_index = 5
	world.add_child(inset_root)

	cam = MapCamera.new()
	add_child(cam)
	cam.make_current()
	cam.view_changed.connect(_on_view_changed)
	cam.clicked.connect(_on_click)
	cam.hovered.connect(_on_hover)

	var ov_layer := CanvasLayer.new()
	ov_layer.layer = 1
	add_child(ov_layer)
	overlay = AtlasOverlay.new()
	overlay.main = self
	ov_layer.add_child(overlay)


func _terrain_material(spacing_m: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = TERRAIN_SHADER
	m.set_shader_parameter("hex_radius", HexGeo.side(spacing_m) * HexGeo.KM)
	zoom_materials.append(m)
	return m


func _line_layer(parent: Node, segs: PackedVector2Array, width: float, halo: float, col: Color, halo_col: Color, z: int, fade_px: float = 0.0) -> MeshInstance2D:
	var mi := MeshInstance2D.new()
	mi.mesh = MeshBuild.line_mesh(segs)
	var m := ShaderMaterial.new()
	m.shader = BORDER_SHADER
	m.set_shader_parameter("width_px", width)
	m.set_shader_parameter("halo_px", halo)
	m.set_shader_parameter("line_color", col)
	m.set_shader_parameter("halo_color", halo_col)
	m.set_shader_parameter("fade_below_px", fade_px)
	m.set_meta("spacing", grid.d if grid != null else 20000.0)
	mi.material = m
	mi.z_index = z
	zoom_materials.append(m)
	parent.add_child(mi)
	return mi


func _build_borders(g: HexGrid, parent: Node, is_inset: bool) -> void:
	var b := MeshBuild.border_segments(g)
	if is_inset:
		# The inset's outer edge marks the 10 km detail area.
		_line_layer(parent, b["coast"], 1.6, 3.0, Color("#e9c46a"), Color(0.91, 0.77, 0.42, 0.35), 3)
	else:
		_line_layer(parent, b["coast"], 1.3, 4.0, Color(0.86, 0.93, 0.97, 0.9), Color(0.55, 0.78, 0.9, 0.35), 1)
	_line_layer(parent, b["cma"], 1.0, 0.0, Color(0.1, 0.1, 0.1, 0.55), Color(0, 0, 0, 0), 2, 7.0 if not is_inset else 0.0)
	_line_layer(parent, b["province"], 2.2, 2.0, Color("#231a10"), Color(1.0, 0.93, 0.75, 0.38), 3)


func _set_lens(id: String, force: bool = false) -> void:
	# Defence in depth: never switch to a gated lens, even if a disabled item is bypassed.
	if id != "terrain" and not bool(bundle["layers"].get(id, {}).get("display", false)):
		_refresh_lens_options()
		return
	if id == lens_id and not force:
		return
	lens_id = id
	lens = Lens.build(bundle, id)
	fill_mi.mesh = MeshBuild.fill_mesh(grid, lens)
	if inset != null:
		inset_fill_mi.mesh = MeshBuild.fill_mesh(inset, lens)
	var detail := 0.0 if lens.is_data_lens else 1.0
	for m in zoom_materials:
		if m.shader == TERRAIN_SHADER:
			m.set_shader_parameter("detail", detail)
	_refresh_legend()
	_refresh_lens_options()
	_set_js_state()


# ------------------------------------------------------------------ data indexes

func _index_bundle() -> void:
	var regions: Dictionary = bundle["regions"]
	for c in regions.get("cma", []):
		cma_by_id[c["id"]] = c
	for e in regions.get("er", []):
		er_by_id[e["id"]] = e
	for p in regions.get("pr", []):
		pr_by_id[p["id"]] = p
	for c in bundle["features"].get("cities", []):
		city_by_id[c["id"]] = c
	for s in bundle["scores"].get("cma", {}).get("regions", []):
		score_cma[s["id"]] = s
	for s in bundle["scores"].get("er", {}).get("regions", []):
		score_er[s["id"]] = s
	var g: HexGrid = bundle["grid"]
	for w in bundle["features"].get("wonders", {}).get("items", []):
		var i: int = g.index.get(Vector2i(int(w["q"]), int(w["r"])), -1)
		var cma: String = g.cma[i] if i >= 0 else ""
		if cma != "":
			if not wonders_by_cma.has(cma):
				wonders_by_cma[cma] = []
			wonders_by_cma[cma].append(w)


# ------------------------------------------------------------------ view

func _on_view_changed() -> void:
	var z := cam.zoom.x
	for m in zoom_materials:
		m.set_shader_parameter("zoom", z)
		if m.shader == BORDER_SHADER:
			m.set_shader_parameter("hex_px", float(m.get_meta("spacing", 20000.0)) * HexGeo.KM * z)
	sea_mat.set_shader_parameter("zoom", z)
	sea_mat.set_shader_parameter("cam_pos", cam.position)
	sea_mat.set_shader_parameter("view_size", cam.view_size())
	overlay.queue_redraw()
	# The map moved under a still mouse: refresh the hover so the tooltip never describes the old spot.
	if _last_mouse.x >= 0.0 and tooltip != null:
		_refresh_hover.call_deferred()


func _refresh_hover() -> void:
	if _last_mouse.x < 0.0:
		return
	# Pointer is over a panel or button: no map tooltip.
	if get_viewport().gui_get_hovered_control() != null:
		tooltip.visible = false
		overlay.hover_row = -1
		return
	_on_hover(_last_mouse)


## Screen area not covered by the top bar, the inspector and (half of) the legend.
func _free_rect() -> Rect2:
	var vs := cam.view_size()
	var left := 0.0
	if legend_box.visible:
		left = (legend_box.get_parent().get_parent() as Control).size.x * 0.75
	var right := vs.x - (INSPECTOR_W if inspector_panel.visible else 0.0)
	return Rect2(Vector2(left, TOP_H), Vector2(maxf(200.0, right - left), maxf(200.0, vs.y - TOP_H - 30.0)))


func _fit(r: Rect2) -> void:
	cam.fit_rect(r, false, 0.94, _free_rect())


func go_preset(id: String) -> void:
	var p: Dictionary = {}
	for x in PRESETS:
		if x["id"] == id:
			p = x
	if p.is_empty() or grid == null:
		return
	preset_id = id
	for b in preset_btns:
		b.button_pressed = b.get_meta("id") == id
	if p.has("inset"):
		var g: HexGrid = await data.load_inset(p["inset"])
		if g == null:
			status_l.text = data.last_error
			status_l.visible = true
			return
		_set_inset(g)
		_fit(g.bounds())
	else:
		_set_inset(null)
		if p.has("pr"):
			var prs: Array = p["pr"]
			_fit(grid.bounds(func(i): return grid.pr[i] in prs))
		else:
			_fit(grid.bounds())
	detail_badge.visible = inset != null
	_update_selection_outline()
	if compare_b != "":
		overlay.cmp_a_segments = _outline_cma(compare_a)
		overlay.cmp_b_segments = _outline_cma(compare_b)
	_set_js_state()


func _set_inset(g: HexGrid) -> void:
	for ch in inset_root.get_children():
		if ch.material in zoom_materials:
			zoom_materials.erase(ch.material)
		ch.queue_free()
	inset = g
	inset_fill_mi = null
	if g == null:
		_on_view_changed()
		return
	inset_fill_mi = MeshInstance2D.new()
	inset_fill_mi.material = _terrain_material(g.d)
	inset_fill_mi.material.set_shader_parameter("detail", 0.0 if lens.is_data_lens else 1.0)
	inset_fill_mi.mesh = MeshBuild.fill_mesh(g, lens)
	inset_root.add_child(inset_fill_mi)
	var saved := grid
	grid = g # line layers record the spacing of the grid they belong to
	_build_borders(g, inset_root, true)
	grid = saved
	_on_view_changed()


# ------------------------------------------------------------------ interaction

func _row_at(sp: Vector2) -> Array:
	var w := cam.screen_to_world(sp)
	if inset != null:
		var j := inset.at_world(w)
		if j >= 0:
			return [inset, j]
	var i := grid.at_world(w) if grid != null else -1
	return [grid, i] if i >= 0 else [null, -1]


func _on_hover(sp: Vector2) -> void:
	_last_mouse = sp
	if grid == null:
		return
	var txt := ""
	overlay.hover_city = ""
	for h in overlay.wonder_hits:
		if (h[0] as Rect2).has_point(sp):
			var w: Dictionary = h[1]
			txt = "%s #%d\n%s\n%s %s" % [I18n.t("wonderRank", lang), int(w["rank"]), w["name"],
				I18n.num(float(w["citations_received_2021_2025"]), lang), I18n.t("citations", lang)]
			break
	if txt == "":
		for h in overlay.compute_hits:
			if (h[0] as Rect2).has_point(sp):
				txt = _compute_text(h[1]) + "\n" + I18n.t("aiComputeCredit", lang)
				break
	if txt == "":
		for h in overlay.beacon_hits:
			if (h[0] as Rect2).has_point(sp):
				var b: Dictionary = h[1]
				txt = "%s
%s (%s)
%s" % [b["name"], I18n.t("beacons", lang), b.get("postal_code", ""), I18n.t("beaconNote", lang)]
				break
	if txt == "":
		for h in overlay.banner_hits:
			if (h[0] as Rect2).has_point(sp):
				overlay.hover_city = h[1]
				txt = _city_tooltip(h[1])
				break
	var hit := _row_at(sp)
	overlay.hover_grid = hit[0]
	overlay.hover_row = hit[1] if txt == "" else -1
	if txt == "" and hit[1] >= 0:
		txt = _hex_tooltip(hit[0], hit[1])
	overlay.queue_redraw()
	if txt == "":
		tooltip.visible = false
		return
	tooltip_l.text = txt
	tooltip.visible = true
	tooltip.reset_size()
	var vs := cam.view_size()
	var pos := sp + Vector2(16, 16)
	pos.x = minf(pos.x, vs.x - tooltip.size.x - 8)
	pos.y = minf(pos.y, vs.y - tooltip.size.y - 8)
	tooltip.position = pos


func _hex_tooltip(g: HexGrid, i: int) -> String:
	var cma_id := g.cma[i]
	var lines := []
	var cma: Variant = cma_by_id.get(cma_id) if cma_id != "" else null
	var er: Variant = er_by_id.get(g.er[i])
	var pr: Variant = pr_by_id.get(g.pr[i])
	if cma != null:
		lines.append(str(cma["name"]))
	elif er != null:
		lines.append(I18n.region_name(str(er["name"]), lang))
	lines.append(I18n.province_name(pr, lang))
	if lens.metric != "" and lens.level == "cma" and cma != null:
		lines.append(I18n.pick(I18n.METRIC_LABELS, lens.metric, lang) + I18n.colon(lang) + " " + I18n.format_metric(lens.metric, cma["metrics"].get(lens.metric), lang))
	elif lens.metric != "" and lens.level == "pr" and pr != null:
		lines.append(I18n.pick(I18n.METRIC_LABELS, lens.metric, lang) + I18n.colon(lang) + " " + I18n.format_metric(lens.metric, pr["metrics"].get(lens.metric), lang))
	elif lens.metric == "":
		var order: Array = g.meta.get("biome_order", [])
		var b := g.biome[i]
		if b >= 0 and b < order.size():
			lines.append(I18n.pick(I18n.BIOME_LABELS, order[b], lang))
	return "\n".join(lines)


## One line per compute site: name · location (city-level location), checked <date>.
func _compute_text(site: Dictionary) -> String:
	var t := str(site.get("name", ""))
	if site.get("location") != null and str(site["location"]) != "":
		t += " · " + str(site["location"])
	if site.get("geo_precision") == "centroid":
		t += " (" + I18n.t("precisionCentroid", lang) + ")"
	if site.get("source_date") != null:
		t += ", " + I18n.t("checked", lang) + " " + str(site["source_date"])
	return t


func _city_tooltip(id: String) -> String:
	var c: Dictionary = city_by_id.get(id, {})
	var lines := [str(c.get("name", ""))]
	for kind in I18n.YIELD_ORDER:
		var yv := I18n.yield_view(kind, c["yields"].get(kind), bundle["layers"], lang)
		var v: String = yv["long"] if yv["state"] != "pending" else I18n.t("pending", lang)
		lines.append(I18n.YIELDS[kind][lang] + I18n.colon(lang) + " " + v)
	return "\n".join(lines)


func _on_click(sp: Vector2) -> void:
	if grid == null:
		return
	if compare_pick:
		var t := _click_target(sp)
		if t.get("level") == "cma" and t.get("id") != compare_a:
			show_compare(compare_a, t["id"])
		return
	select(_click_target(sp))


## What a click at screen point sp points at: a marker's city, a banner's city, or the hex's CMA/ER.
func _click_target(sp: Vector2) -> Dictionary:
	for h in overlay.compute_hits:
		if (h[0] as Rect2).has_point(sp):
			var site: Dictionary = h[1]
			if site.get("cma") != null and cma_by_id.has(str(site["cma"])):
				return {"level": "cma", "id": str(site["cma"])}
			return {"level": "er", "id": str(site.get("er", ""))}
	for h in overlay.beacon_hits:
		if (h[0] as Rect2).has_point(sp) and str(h[1].get("cma", "")) != "":
			return {"level": "cma", "id": str(h[1]["cma"])}
	for h in overlay.wonder_hits:
		if (h[0] as Rect2).has_point(sp):
			var w: Dictionary = h[1]
			var i: int = grid.index.get(Vector2i(int(w["q"]), int(w["r"])), -1)
			if i >= 0 and grid.cma[i] != "":
				return {"level": "cma", "id": grid.cma[i]}
	for h in overlay.banner_hits:
		if (h[0] as Rect2).has_point(sp):
			return {"level": "cma", "id": h[1]}
	var hit := _row_at(sp)
	if hit[1] < 0:
		return {}
	var g: HexGrid = hit[0]
	var i: int = hit[1]
	if g.cma[i] != "":
		return {"level": "cma", "id": g.cma[i]}
	if g.er[i] != "":
		return {"level": "er", "id": g.er[i]}
	return {}


func select(sel: Dictionary, fit: bool = false) -> void:
	# An empty or unknown id clears the selection (never an empty inspector).
	var lvl: String = str(sel.get("level", ""))
	var sid: String = str(sel.get("id", ""))
	if not ((lvl == "cma" and cma_by_id.has(sid)) or (lvl == "er" and er_by_id.has(sid))):
		sel = {}
	_end_compare()
	selection = sel
	if sel.is_empty():
		inspector_panel.visible = false
		hint_l.visible = true
		zoom_box.offset_left = -52
		zoom_box.offset_right = -12
	else:
		AtlasInspector.build(inspector_box, self, sel)
		inspector_panel.visible = true
		hint_l.visible = false
		zoom_box.offset_left = -52 - INSPECTOR_W
		zoom_box.offset_right = -12 - INSPECTOR_W
		if fit:
			_fit_selection()
	_update_selection_outline()
	_set_js_state()


func _end_compare() -> void:
	compare_a = ""
	compare_b = ""
	compare_pick = false
	overlay.cmp_a_segments = PackedVector2Array()
	overlay.cmp_b_segments = PackedVector2Array()
	hint_l.text = I18n.t("selectHint", lang)


## Waits for a second city; the inspector keeps showing the first.
func begin_compare_pick(a_id: String) -> void:
	if not cma_by_id.has(a_id):
		return
	compare_a = a_id
	compare_pick = true
	hint_l.text = I18n.t("pickSecond", lang)
	hint_l.visible = true
	_set_js_state()


func show_compare(a_id: String, b_id: String, fit: bool = true) -> void:
	if not cma_by_id.has(a_id) or not cma_by_id.has(b_id) or a_id == b_id:
		return
	selection = {}
	overlay.sel_segments = PackedVector2Array()
	compare_a = a_id
	compare_b = b_id
	compare_pick = false
	AtlasInspector.build_compare(inspector_box, self, a_id, b_id)
	inspector_panel.visible = true
	hint_l.visible = false
	hint_l.text = I18n.t("selectHint", lang)
	zoom_box.offset_left = -52 - INSPECTOR_W
	zoom_box.offset_right = -12 - INSPECTOR_W
	overlay.cmp_a_segments = _outline_cma(a_id)
	overlay.cmp_b_segments = _outline_cma(b_id)
	overlay.queue_redraw()
	if fit:
		var ra := grid.bounds(func(i): return grid.cma[i] == a_id)
		var rb := grid.bounds(func(i): return grid.cma[i] == b_id)
		var d := grid.d * HexGeo.KM * 3.0
		var u := ra if rb.size == Vector2.ZERO else (rb if ra.size == Vector2.ZERO else ra.merge(rb))
		if u.size != Vector2.ZERO:
			_fit(u.grow(d))
	_set_js_state()


func _outline_cma(id: String) -> PackedVector2Array:
	if inset != null and id in inset.cma:
		return inset.outline(func(i): return inset.cma[i] == id)
	var segs := grid.outline(func(i): return grid.cma[i] == id)
	if segs.is_empty() and city_by_id.has(id):
		# CMAs smaller than a hex: outline the hex of the city marker
		var c: Dictionary = city_by_id[id]
		var row: int = grid.index.get(Vector2i(int(c["q"]), int(c["r"])), -1)
		if row >= 0:
			segs = grid.outline(func(i): return i == row)
	return segs


func _fit_selection() -> void:
	var col: PackedStringArray = grid.cma if selection["level"] == "cma" else grid.er
	var id: String = selection["id"]
	var b := grid.bounds(func(i): return col[i] == id)
	var d := grid.d * HexGeo.KM
	if b.size == Vector2.ZERO:
		var city: Dictionary = city_by_id.get(id, {})
		if city.is_empty():
			return
		var c := HexGeo.center(int(city["q"]), int(city["r"]), grid.d)
		b = Rect2(c - Vector2(4 * d, 4 * d), Vector2(8 * d, 8 * d))
	var pad := maxf(0.0, 6 * d - b.size.x) / 2.0
	_fit(b.grow(pad))


func _update_selection_outline() -> void:
	overlay.sel_segments = PackedVector2Array()
	if selection.is_empty() or grid == null:
		overlay.queue_redraw()
		return
	var id: String = selection["id"]
	var level: String = selection["level"]
	# On a 10 km inset, outline CMAs on the inset grid so it matches the 10 km fills.
	if inset != null and level == "cma" and id in inset.cma:
		overlay.sel_segments = inset.outline(func(i): return inset.cma[i] == id)
	else:
		var col: PackedStringArray = grid.cma if level == "cma" else grid.er
		overlay.sel_segments = grid.outline(func(i): return col[i] == id)
	overlay.queue_redraw()


func set_lang(l: String) -> void:
	if l != "en" and l != "fr":
		return
	lang = l
	_apply_texts()
	if not bundle.is_empty():
		_refresh_legend()
		_refresh_lens_options()
		if not selection.is_empty():
			AtlasInspector.build(inspector_box, self, selection)
		elif compare_b != "":
			AtlasInspector.build_compare(inspector_box, self, compare_a, compare_b)
		hint_l.text = I18n.t("pickSecond" if compare_pick else "selectHint", lang)
		if sources_panel.visible:
			_build_sources()
	overlay.queue_redraw()
	_sync_page_lang()
	_set_js_state()


func _sync_page_lang() -> void:
	DisplayServer.window_set_title(I18n.t("title", lang) + " — 4X")
	if OS.has_feature("web"):
		if not kiosk:
			JavaScriptBridge.eval("try{localStorage.setItem('atlas-lang','%s')}catch(e){}" % lang)
		JavaScriptBridge.eval("document.documentElement.lang='%s';" % lang)


func _initial_lang() -> String:
	if OS.has_feature("web"):
		var q: Variant = JavaScriptBridge.eval("new URLSearchParams(window.location.search).get('lang') || (function(){try{return localStorage.getItem('atlas-lang')}catch(e){return null}})() || ((navigator.language||'').toLowerCase().startsWith('fr') ? 'fr' : 'en')", true)
		return "fr" if str(q) == "fr" else "en"
	for a in OS.get_cmdline_user_args():
		if a == "--lang=fr":
			return "fr"
		if a == "--lang=en":
			return "en"
	return "fr" if OS.get_locale_language() == "fr" else "en"


# ------------------------------------------------------------------ UI

func _theme() -> Theme:
	# Palette and type from Style (archival parchment and gold; contrast checked in tests/run_checks.gd).
	var th := Theme.new()
	th.default_font = Style.reading()
	th.default_font_size = 16
	var panel := StyleBoxFlat.new()
	panel.bg_color = Color(Style.SURFACE, 0.96)
	panel.border_color = Style.LINE
	panel.set_border_width_all(1)
	panel.set_corner_radius_all(1)
	panel.set_content_margin_all(12)
	th.set_stylebox("panel", "PanelContainer", panel)
	var btn := StyleBoxFlat.new()
	btn.bg_color = Style.SURFACE_2
	btn.border_color = Style.LINE
	btn.set_border_width_all(1)
	btn.set_corner_radius_all(1)
	btn.content_margin_left = 12
	btn.content_margin_right = 12
	btn.content_margin_top = 5
	btn.content_margin_bottom = 5
	var hov := btn.duplicate() as StyleBoxFlat
	hov.border_color = Style.GOLD
	var prs := btn.duplicate() as StyleBoxFlat
	prs.bg_color = Style.GOLD
	prs.border_color = Style.GOLD
	var dis := btn.duplicate() as StyleBoxFlat
	dis.bg_color = Style.SURFACE
	dis.border_color = Style.HAIR
	var focus := btn.duplicate() as StyleBoxFlat
	focus.draw_center = false
	focus.border_color = Style.GOLD
	focus.set_border_width_all(2)
	for t in ["Button", "OptionButton"]:
		th.set_stylebox("normal", t, btn)
		th.set_stylebox("hover", t, hov)
		th.set_stylebox("pressed", t, prs)
		th.set_stylebox("hover_pressed", t, prs)
		th.set_stylebox("disabled", t, dis)
		th.set_stylebox("focus", t, focus)
		th.set_font("font", t, Style.display())
		th.set_font_size("font_size", t, 14)
		th.set_color("font_color", t, Style.TEXT)
		th.set_color("font_hover_color", t, Style.GOLD)
		th.set_color("font_pressed_color", t, Style.INK)
		th.set_color("font_hover_pressed_color", t, Style.INK)
		th.set_color("font_focus_color", t, Style.TEXT)
		th.set_color("font_disabled_color", t, Style.LINE)
	th.set_color("font_color", "Label", Style.TEXT)
	th.set_color("font_color", "LinkButton", Style.GOLD)
	th.set_color("font_hover_color", "LinkButton", Style.TEXT)
	var pm := panel.duplicate() as StyleBoxFlat
	pm.set_content_margin_all(6)
	th.set_stylebox("panel", "PopupMenu", pm)
	th.set_color("font_color", "PopupMenu", Style.TEXT)
	th.set_color("font_disabled_color", "PopupMenu", Style.LINE)
	th.set_color("font_hover_color", "PopupMenu", Style.INK)
	th.set_font("font", "PopupMenu", Style.reading())
	th.set_font_size("font_size", "PopupMenu", 16)
	var pmh := btn.duplicate() as StyleBoxFlat
	pmh.bg_color = Style.GOLD
	th.set_stylebox("hover", "PopupMenu", pmh)
	var tip := panel.duplicate() as StyleBoxFlat
	tip.set_content_margin_all(8)
	th.set_stylebox("panel", "TooltipPanel", tip)
	th.set_color("font_color", "TooltipLabel", Style.TEXT)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Style.HAIR
	bg.set_corner_radius_all(1)
	th.set_stylebox("background", "ProgressBar", bg)
	var sep := StyleBoxLine.new()
	sep.color = Style.HAIR
	th.set_stylebox("separator", "HSeparator", sep)
	return th


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 2
	add_child(layer)
	ui_root = Control.new()
	ui_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui_root.theme = _theme()
	layer.add_child(ui_root)

	# Top bar
	var top := PanelContainer.new()
	top.set_anchors_preset(Control.PRESET_TOP_WIDE)
	top.offset_left = 8
	top.offset_right = -8
	top.offset_top = 8
	ui_root.add_child(top)
	overlay.block(top)
	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", 10)
	top.add_child(hb)
	var crest := Crest.new()
	hb.add_child(crest)
	var titles := VBoxContainer.new()
	titles.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titles.add_theme_constant_override("separation", 0)
	hb.add_child(titles)
	title_l = Label.new()
	title_l.add_theme_font_size_override("font_size", 20)
	title_l.add_theme_color_override("font_color", Style.GOLD)
	title_l.add_theme_font_override("font", Style.display(700))
	titles.add_child(title_l)
	subtitle_l = Label.new()
	subtitle_l.add_theme_font_size_override("font_size", 14)
	subtitle_l.add_theme_color_override("font_color", Style.MUTED)
	subtitle_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	subtitle_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titles.add_child(subtitle_l)
	lens_l = Label.new()
	hb.add_child(lens_l)
	lens_opt = OptionButton.new()
	lens_opt.custom_minimum_size = Vector2(250, 0)
	lens_opt.fit_to_longest_item = false
	lens_opt.item_selected.connect(func(idx): _set_lens(I18n.LENSES[idx]["id"]))
	hb.add_child(lens_opt)
	sources_btn = Button.new()
	sources_btn.pressed.connect(func(): _toggle_sources())
	hb.add_child(sources_btn)
	motion_btn = Button.new()
	motion_btn.toggle_mode = true
	motion_btn.toggled.connect(func(on: bool): set_reduced_motion(on))
	hb.add_child(motion_btn)
	lang_btn = Button.new()
	lang_btn.pressed.connect(func(): set_lang("fr" if lang == "en" else "en"))
	hb.add_child(lang_btn)
	back_btn = Button.new()
	back_btn.visible = OS.has_feature("web") and not kiosk
	back_btn.pressed.connect(func(): JavaScriptBridge.eval("window.location.href = new URL('../', window.location.href).href"))
	hb.add_child(back_btn)

	# Preset bar
	var presets := HBoxContainer.new()
	presets.position = Vector2(12, 70)
	presets.mouse_filter = Control.MOUSE_FILTER_IGNORE
	presets.add_theme_constant_override("separation", 6)
	ui_root.add_child(presets)
	overlay.block(presets)
	var group := ButtonGroup.new()
	for p in PRESETS:
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = group
		b.set_meta("id", p["id"])
		b.button_pressed = p["id"] == "national"
		var pid: String = p["id"]
		b.pressed.connect(func(): go_preset(pid))
		presets.add_child(b)
		preset_btns.append(b)
	detail_badge = Label.new()
	detail_badge.add_theme_color_override("font_color", Style.INK)
	detail_badge.add_theme_font_override("font", Style.display())
	var badge_sb := StyleBoxFlat.new()
	badge_sb.bg_color = Style.GOLD
	badge_sb.set_corner_radius_all(10)
	badge_sb.content_margin_left = 8
	badge_sb.content_margin_right = 8
	badge_sb.content_margin_top = 3
	badge_sb.content_margin_bottom = 3
	detail_badge.add_theme_stylebox_override("normal", badge_sb)
	detail_badge.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	detail_badge.visible = false
	presets.add_child(detail_badge)

	# Inspector
	inspector_panel = PanelContainer.new()
	inspector_panel.anchor_left = 1.0
	inspector_panel.anchor_right = 1.0
	inspector_panel.anchor_bottom = 1.0
	inspector_panel.offset_left = -INSPECTOR_W
	inspector_panel.offset_right = -8
	inspector_panel.offset_top = TOP_H
	inspector_panel.offset_bottom = -34
	inspector_panel.visible = false
	ui_root.add_child(inspector_panel)
	overlay.block(inspector_panel)
	var iv := VBoxContainer.new()
	inspector_panel.add_child(iv)
	var close_row := HBoxContainer.new()
	close_row.alignment = BoxContainer.ALIGNMENT_END
	iv.add_child(close_row)
	var close := Button.new()
	close.text = "×"
	close.pressed.connect(func(): select({}))
	close.set_meta("i18n_tip", "close")
	close_row.add_child(close)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	iv.add_child(scroll)
	inspector_box = VBoxContainer.new()
	inspector_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	inspector_box.add_theme_constant_override("separation", 4)
	scroll.add_child(inspector_box)

	# Hint (no selection)
	hint_l = Label.new()
	hint_l.anchor_left = 1.0
	hint_l.anchor_right = 1.0
	hint_l.offset_left = -330
	hint_l.offset_right = -14
	hint_l.offset_top = TOP_H
	hint_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	hint_l.add_theme_color_override("font_color", Style.TEXT)
	hint_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	hint_l.add_theme_constant_override("outline_size", 4)
	hint_l.add_theme_font_size_override("font_size", 15)
	ui_root.add_child(hint_l)
	overlay.block(hint_l)

	# Legend
	var legend := PanelContainer.new()
	legend.anchor_top = 1.0
	legend.anchor_bottom = 1.0
	legend.offset_left = 8
	legend.offset_bottom = -34
	legend.grow_vertical = Control.GROW_DIRECTION_BEGIN
	ui_root.add_child(legend)
	overlay.block(legend)
	var lv := VBoxContainer.new()
	legend.add_child(lv)
	_legend_toggle = Button.new()
	_legend_toggle.flat = true
	_legend_toggle.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_legend_toggle.add_theme_color_override("font_color", Style.GOLD)
	_legend_toggle.add_theme_font_size_override("font_size", 12)
	_legend_toggle.pressed.connect(func():
		legend_box.visible = not legend_box.visible
		_legend_toggle.text = ("− " if legend_box.visible else "+ ") + I18n.t("legend", lang)
		legend.reset_size()
		# Keep the panel pinned to the bottom-left corner at its new height.
		legend.offset_bottom = -34
		legend.offset_top = -34 - legend.get_combined_minimum_size().y)
	lv.add_child(_legend_toggle)
	legend_box = VBoxContainer.new()
	legend_box.add_theme_constant_override("separation", 2)
	lv.add_child(legend_box)

	# Zoom buttons
	var zb := VBoxContainer.new()
	zoom_box = zb
	zb.anchor_left = 1.0
	zb.anchor_right = 1.0
	zb.anchor_top = 1.0
	zb.anchor_bottom = 1.0
	zb.offset_left = -52
	zb.offset_right = -12
	zb.offset_top = -120
	zb.offset_bottom = -40
	ui_root.add_child(zb)
	zoom_in_btn = Button.new()
	zoom_in_btn.text = "+"
	zoom_in_btn.pressed.connect(func(): cam.zoom_by(1.4))
	zb.add_child(zoom_in_btn)
	zoom_out_btn = Button.new()
	zoom_out_btn.text = "−"
	zoom_out_btn.pressed.connect(func(): cam.zoom_by(1.0 / 1.4))
	zb.add_child(zoom_out_btn)

	# Footer
	footer_l = Label.new()
	footer_l.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	footer_l.offset_top = -26
	footer_l.offset_bottom = -6
	footer_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	footer_l.add_theme_font_size_override("font_size", 13)
	footer_l.add_theme_color_override("font_color", Style.TEXT)
	footer_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	footer_l.add_theme_constant_override("outline_size", 3)
	footer_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui_root.add_child(footer_l)

	# Tooltip
	tooltip = PanelContainer.new()
	tooltip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tooltip.visible = false
	tooltip.top_level = true
	tooltip_l = Label.new()
	tooltip_l.add_theme_font_size_override("font_size", 15)
	tooltip.add_child(tooltip_l)
	ui_root.add_child(tooltip)

	# Sources & known gaps (built from provenance.json and layers.json when opened)
	sources_panel = PanelContainer.new()
	sources_panel.set_anchors_preset(Control.PRESET_CENTER)
	sources_panel.custom_minimum_size = Vector2(760, 600)
	sources_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	sources_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	sources_panel.visible = false
	ui_root.add_child(sources_panel)
	overlay.block(sources_panel)
	var sv := VBoxContainer.new()
	sources_panel.add_child(sv)
	var srow := HBoxContainer.new()
	srow.alignment = BoxContainer.ALIGNMENT_END
	sv.add_child(srow)
	var sclose := Button.new()
	sclose.text = "×"
	sclose.pressed.connect(func(): sources_panel.visible = false)
	srow.add_child(sclose)
	var sscroll := ScrollContainer.new()
	sscroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	sscroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	sv.add_child(sscroll)
	sources_box = VBoxContainer.new()
	sources_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sources_box.add_theme_constant_override("separation", 4)
	sscroll.add_child(sources_box)

	# Status (loading / errors)
	status_l = Label.new()
	status_l.set_anchors_preset(Control.PRESET_CENTER)
	status_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	status_l.add_theme_font_size_override("font_size", 18)
	status_l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	status_l.grow_vertical = Control.GROW_DIRECTION_BOTH
	ui_root.add_child(status_l)


func _apply_texts() -> void:
	title_l.text = I18n.t("title", lang)
	subtitle_l.text = I18n.t("subtitle4x", lang)
	lens_l.text = I18n.t("lens", lang)
	lang_btn.text = I18n.t("language", lang)
	sources_btn.text = I18n.t("sources", lang)
	motion_btn.text = I18n.t("lessMotion", lang)
	motion_btn.set_pressed_no_signal(Style.reduced_motion)
	back_btn.text = I18n.t("view2d", lang)
	for i in preset_btns.size():
		var p: Dictionary = PRESETS[i]
		preset_btns[i].text = p[lang] + (" ·10" if p.has("inset") else "")
	detail_badge.text = I18n.t("detail10", lang)
	hint_l.text = I18n.t("selectHint", lang)
	footer_l.text = I18n.t("disclaimer", lang)
	zoom_in_btn.tooltip_text = I18n.t("zoomIn", lang)
	zoom_out_btn.tooltip_text = I18n.t("zoomOut", lang)


func _refresh_lens_options() -> void:
	if bundle.is_empty():
		return
	lens_opt.clear()
	var layers: Dictionary = bundle["layers"]
	for i in I18n.LENSES.size():
		var l: Dictionary = I18n.LENSES[i]
		var shown: bool = l["id"] == "terrain" or bool(layers.get(l["id"], {}).get("display", false))
		lens_opt.add_item(l[lang] + ("" if shown else " — " + I18n.t("hiddenLens", lang)), i)
		lens_opt.set_item_disabled(i, not shown)
		if not shown:
			lens_opt.set_item_tooltip(i, I18n.layer_reason(layers, l["id"], lang))
		if l["id"] == lens_id:
			lens_opt.select(i)


## Vintage and source of the current lens, read from the records it colours (most common
## year and source among published values), e.g. "2022 · 36-10-0468-01 / 17-10-0148-01".
func _lens_vintage() -> String:
	if lens == null or lens.metric == "":
		return ""
	var years := {}
	var sources := {}
	var recs: Array = bundle["regions"].get(lens.level, [])
	for r in recs:
		if lens.level == "cma" and r.get("cmatype") != "B":
			continue
		var m: Variant = r["metrics"].get(lens.metric)
		if typeof(m) != TYPE_DICTIONARY or m.get("status") != "ok":
			continue
		var y := str(m.get("year", ""))
		var s := str(m.get("source", ""))
		years[y] = int(years.get(y, 0)) + 1
		sources[s] = int(sources.get(s, 0)) + 1
	var top := func(d: Dictionary) -> String:
		var best := ""
		var n := -1
		for k in d:
			if int(d[k]) > n:
				best = k
				n = int(d[k])
		return best
	var y: String = top.call(years)
	var s: String = top.call(sources)
	if y == "" and s == "":
		return ""
	return I18n.period(y, lang) + (" · " + s if s != "" else "")


func _toggle_sources() -> void:
	if sources_panel.visible:
		sources_panel.visible = false
		return
	_build_sources()
	sources_panel.visible = true


## Sources and known gaps, from provenance.json and layers.json; nothing here is typed in.
func _build_sources() -> void:
	for ch in sources_box.get_children():
		ch.queue_free()
	if bundle.is_empty():
		return
	var head := func(t: String) -> void:
		var gap := Control.new()
		gap.custom_minimum_size = Vector2(0, 6)
		sources_box.add_child(gap)
		sources_box.add_child(AtlasInspector._label(t.to_upper(), 12, AtlasInspector.GOLD))
		sources_box.add_child(HSeparator.new())
	sources_box.add_child(AtlasInspector._label(I18n.t("sources", lang), 22, AtlasInspector.GOLD))
	sources_box.add_child(AtlasInspector._label(I18n.t("sourcesIntro", lang), 12, AtlasInspector.MUTED))
	var prov: Dictionary = bundle.get("provenance", {})
	sources_box.add_child(AtlasInspector._label(I18n.t("builtAt", lang) + " " + str(prov.get("built_at", "")).substr(0, 16).replace("T", " ") + " UTC", 11, AtlasInspector.MUTED))
	var groups := {}
	for inp in Provenance.inputs(bundle):
		var pub := str(inp.get("source", ""))
		if not groups.has(pub):
			groups[pub] = []
		groups[pub].append(inp)
	for pub in groups:
		head.call(pub)
		for inp in groups[pub]:
			sources_box.add_child(AtlasInspector._provenance_block(inp, lang))
	head.call(I18n.t("coverageTitle", lang))
	sources_box.add_child(AtlasInspector._label(I18n.t("coverageIntro", lang), 12, AtlasInspector.MUTED))
	sources_box.add_child(_coverage_grid())
	head.call(I18n.t("knownGaps", lang))
	sources_box.add_child(AtlasInspector._label(I18n.t("knownGapsIntro", lang), 12, AtlasInspector.MUTED))
	var layers: Dictionary = bundle["layers"]
	for id in layers:
		var l: Dictionary = layers[id]
		if bool(l.get("display", false)):
			continue
		sources_box.add_child(AtlasInspector._label(_layer_name(id), 13, AtlasInspector.INK))
		sources_box.add_child(AtlasInspector._label(I18n.layer_reason(layers, id, lang), 12, AtlasInspector.MUTED))
		var conds: Array = l.get("conditions", [])
		if conds.size() > 0:
			sources_box.add_child(AtlasInspector._label(I18n.t("conditions", lang) + I18n.colon(lang) + " " + ", ".join(conds), 11, AtlasInspector.MUTED))
	head.call(I18n.t("caveats", lang))
	for id in layers:
		var l: Dictionary = layers[id]
		if not bool(l.get("display", false)) or l.get("caveats", []).is_empty():
			continue
		sources_box.add_child(AtlasInspector._label(_layer_name(id) + I18n.t("sourceLanguage", lang), 13, AtlasInspector.INK))
		for c in l["caveats"]:
			sources_box.add_child(AtlasInspector._label("· " + str(c), 12, AtlasInspector.MUTED))


## Counts of ok / estimated / N/A / blocked per figure and kind of place, read from regions.json.
func _coverage_grid() -> GridContainer:
	var g := GridContainer.new()
	g.columns = 6
	g.add_theme_constant_override("h_separation", 14)
	var cell := func(t: String, col: Color, bold: bool = false) -> void:
		var l := Label.new()
		l.text = t
		l.add_theme_font_size_override("font_size", 13)
		l.add_theme_color_override("font_color", col)
		if bold:
			l.add_theme_font_override("font", Style.display())
		g.add_child(l)
	for k in ["col_figure", "col_where", "col_ok", "col_est", "col_na", "col_blocked"]:
		cell.call(I18n.t(k, lang), Style.GOLD, true)
	var groups := [
		["lvl_cma", bundle["regions"]["cma"].filter(func(c): return c.get("cmatype") == "B")],
		["lvl_ca", bundle["regions"]["cma"].filter(func(c): return c.get("cmatype") != "B")],
		["lvl_er", bundle["regions"]["er"]],
		["lvl_pr", bundle["regions"]["pr"]],
	]
	for metric in I18n.METRIC_LABELS:
		for grp in groups:
			var recs: Array = grp[1]
			var n := {"ok": 0, "estimated": 0, "na": 0, "blocked": 0}
			var any := false
			for r in recs:
				var m: Variant = r["metrics"].get(metric)
				if typeof(m) != TYPE_DICTIONARY:
					continue
				any = true
				var st := str(m.get("status", "na"))
				if st == "ok" and m.get("value") == null:
					st = "na"
				n[st] = int(n.get(st, 0)) + 1
			if not any:
				continue
			cell.call(I18n.pick(I18n.METRIC_LABELS, metric, lang), Style.TEXT)
			cell.call(I18n.t(grp[0], lang) + " (" + str(recs.size()) + ")", Style.MUTED)
			for k in ["ok", "estimated", "na", "blocked"]:
				cell.call(I18n.num(float(n[k]), lang), Style.TEXT if int(n[k]) > 0 else Style.LINE)
	return g


func _layer_name(id: String) -> String:
	for l in I18n.LENSES:
		if l["id"] == id:
			return l[lang]
	match id:
		"cluster_beacons":
			return I18n.t("beacons", lang)
		"ai_compute":
			return I18n.t("aiCompute", lang)
		"ai_talent":
			return I18n.t("aiTalent", lang)
	return id


func _refresh_legend() -> void:
	for ch in legend_box.get_children():
		ch.queue_free()
	_legend_toggle.text = ("− " if legend_box.visible else "+ ") + I18n.t("legend", lang)
	for it in lens.legend(lang):
		legend_box.add_child(_legend_row(Swatch.make_color(it[0]), it[1]))
	var vint := _lens_vintage()
	if vint != "":
		var vl := Label.new()
		vl.text = I18n.t("dataVintage", lang) + I18n.colon(lang) + " " + vint
		vl.add_theme_font_size_override("font_size", 13)
		vl.add_theme_color_override("font_color", Style.MUTED)
		legend_box.add_child(vl)
	legend_box.add_child(HSeparator.new())
	legend_box.add_child(_legend_row(Swatch.make_wonder(), I18n.t("wonders", lang)))
	if bool(bundle["layers"].get("cluster_beacons", {}).get("display", false)):
		legend_box.add_child(_legend_row(Swatch.make_beacon(), I18n.t("beacons", lang)))
	if bool(bundle["layers"].get("ai_compute", {}).get("display", false)):
		legend_box.add_child(_legend_row(Swatch.make_compute(), I18n.t("aiCompute", lang)))
		var credit := Label.new()
		credit.text = "    " + I18n.t("aiComputeCredit", lang)
		credit.add_theme_font_size_override("font_size", 13)
		credit.add_theme_color_override("font_color", Style.MUTED)
		legend_box.add_child(credit)
	var yrow := HBoxContainer.new()
	yrow.add_theme_constant_override("separation", 6)
	for kind in I18n.YIELD_ORDER:
		yrow.add_child(Swatch.make_yield(kind))
		var l := Label.new()
		l.text = I18n.YIELDS[kind][lang]
		l.add_theme_font_size_override("font_size", 14)
		yrow.add_child(l)
	legend_box.add_child(yrow)
	var key := Label.new()
	key.text = I18n.t("yieldKey", lang)
	key.add_theme_font_size_override("font_size", 13)
	key.add_theme_color_override("font_color", Style.MUTED)
	legend_box.add_child(key)


func _legend_row(sw: Control, text: String) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	row.add_child(sw)
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", 14)
	row.add_child(l)
	return row


# ------------------------------------------------------------------ web integration

func _apply_url_params() -> void:
	if not OS.has_feature("web"):
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--lens="):
				_set_lens(a.substr(7))
			elif a.begins_with("--preset="):
				await go_preset(a.substr(9))
		return
	var raw: Variant = JavaScriptBridge.eval("JSON.stringify(Object.fromEntries(new URLSearchParams(window.location.search)))", true)
	var q: Variant = JSON.parse_string(str(raw)) if raw != null else {}
	if typeof(q) != TYPE_DICTIONARY:
		return
	if q.has("lens"):
		_set_lens(str(q["lens"]))
	if q.has("preset"):
		await go_preset(str(q["preset"]))
	if q.has("compare"):
		var ids := str(q["compare"]).split(",")
		if ids.size() == 2:
			show_compare(ids[0].strip_edges(), ids[1].strip_edges())
	if q.has("select"):
		var id := str(q["select"])
		if cma_by_id.has(id):
			select({"level": "cma", "id": id}, true)
		elif er_by_id.has(id):
			select({"level": "er", "id": id}, true)


## window.atlas4x lets the page (and browser tests) drive the view:
## atlas4x.preset(id), .select(level, id), .lens(id), .lang(l); atlas4x.state() is JSON.
func _expose_js_api() -> void:
	if not OS.has_feature("web"):
		return
	var api: JavaScriptObject = JavaScriptBridge.create_object("Object")
	var cb_preset := JavaScriptBridge.create_callback(func(args): go_preset(str(args[0])))
	var cb_select := JavaScriptBridge.create_callback(func(args): select({"level": str(args[0]), "id": str(args[1])} if args.size() > 1 else {}, true))
	var cb_lens := JavaScriptBridge.create_callback(func(args): _set_lens(str(args[0])))
	var cb_lang := JavaScriptBridge.create_callback(func(args): set_lang(str(args[0])))
	var cb_debug := JavaScriptBridge.create_callback(func(_args): _write_debug())
	var cb_sources := JavaScriptBridge.create_callback(func(_args): _toggle_sources())
	var cb_compare := JavaScriptBridge.create_callback(func(args): show_compare(str(args[0]), str(args[1])) if args.size() > 1 else select({}))
	var cb_motion := JavaScriptBridge.create_callback(func(args): set_reduced_motion(bool(args[0])) if args.size() > 0 else null)
	_js_callbacks = [cb_preset, cb_select, cb_lens, cb_lang, cb_debug, cb_sources, cb_compare, cb_motion]
	api.compare = cb_compare
	api.motion = cb_motion
	api.debug = cb_debug
	api.sources = cb_sources
	api.preset = cb_preset
	api.select = cb_select
	api.lens = cb_lens
	api.lang = cb_lang
	var win := JavaScriptBridge.get_interface("window")
	win.atlas4x = api
	_set_js_state()


## Test hook: writes what is on screen to window.atlas4xDebug (CSS pixels), so browser tests
## can find beacons, Wonders and banners and read the inspector, legend and lens menu.
func _write_debug() -> void:
	var px: float = float(JavaScriptBridge.eval("window.devicePixelRatio || 1", true))
	var scale := 1.0 / px
	var rect := func(r: Rect2) -> Array: return [r.position.x * scale, r.position.y * scale, r.size.x * scale, r.size.y * scale]
	var hits := {"beacons": [], "wonders": [], "banners": []}
	for h in overlay.beacon_hits:
		hits["beacons"].append({"rect": rect.call(h[0]), "name": h[1]["name"], "cma": h[1].get("cma")})
	hits["compute"] = []
	for h in overlay.compute_hits:
		hits["compute"].append({"rect": rect.call(h[0]), "id": h[1]["id"], "name": h[1]["name"], "cma": h[1].get("cma"), "er": h[1].get("er")})
	for h in overlay.wonder_hits:
		hits["wonders"].append({"rect": rect.call(h[0]), "rank": h[1]["rank"], "name": h[1]["name"]})
	for h in overlay.banner_hits:
		hits["banners"].append({"rect": rect.call(h[0]), "id": h[1]})
	var texts := func(root: Node) -> Array:
		var out := []
		var stack: Array = [root]
		while stack.size() > 0:
			var n: Node = stack.pop_front()
			if n is Label and (n as Label).is_visible_in_tree():
				out.append((n as Label).text)
			elif n is Button and (n as Button).is_visible_in_tree():
				out.append((n as Button).text)
			stack.append_array(n.get_children())
		return out
	var items := []
	for i in lens_opt.item_count:
		items.append({"text": lens_opt.get_item_text(i), "disabled": lens_opt.is_item_disabled(i), "tooltip": lens_opt.get_item_tooltip(i)})
	var dbg := {
		"zoom": cam.zoom.x, "cam": [cam.position.x, cam.position.y], "devicePixelRatio": px,
		"hits": hits, "tooltip": tooltip_l.text if tooltip.visible else "",
		"inspector": texts.call(inspector_box) if inspector_panel.visible else [],
		"legend": texts.call(legend_box.get_parent()), "lensItems": items,
		"legendOpen": legend_box.visible,
		"sources": texts.call(sources_box) if sources_panel.visible else [],
		"cmpSegments": [overlay.cmp_a_segments.size(), overlay.cmp_b_segments.size()],
	}
	JavaScriptBridge.eval("window.atlas4xDebug = %s;" % JSON.stringify(dbg))


func _set_js_state() -> void:
	if not OS.has_feature("web") or bundle.is_empty():
		return
	var st := {"ready": true, "lang": lang, "lens": lens_id, "preset": preset_id, "inset": inset != null, "selection": selection,
		"compare": [compare_a, compare_b] if compare_b != "" else [], "picking": compare_pick, "reducedMotion": Style.reduced_motion, "kiosk": kiosk}
	JavaScriptBridge.eval("window.atlas4xState = %s;" % JSON.stringify(st))


# ------------------------------------------------------------------ desktop QA screenshots

func _shot(name: String) -> void:
	for i in 40:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var path := _qa_dir.path_join(name)
	img.save_png(path)
	print("saved ", path)


func _run_qa_shots() -> void:
	await _shot("godot_desktop_national.png")
	await go_preset("qc_windsor")
	await _shot("godot_desktop_corridor.png")
	var toronto := ""
	for c in bundle["regions"]["cma"]:
		if c["name"] == "Toronto":
			toronto = c["id"]
	select({"level": "cma", "id": toronto}, true)
	await _shot("godot_desktop_city.png")
	get_tree().quit()


# ------------------------------------------------------------------ small drawn widgets

class Swatch extends Control:
	var kind := "color"
	var col := Color.WHITE
	var yield_kind := ""

	static func make_color(c: Color) -> Swatch:
		var s := Swatch.new()
		s.col = c
		return s

	static func make_wonder() -> Swatch:
		var s := Swatch.new()
		s.kind = "wonder"
		return s

	static func make_beacon() -> Swatch:
		var s := Swatch.new()
		s.kind = "beacon"
		return s

	static func make_compute() -> Swatch:
		var s := Swatch.new()
		s.kind = "compute"
		return s

	static func make_yield(k: String) -> Swatch:
		var s := Swatch.new()
		s.kind = "yield"
		s.yield_kind = k
		return s

	func _init() -> void:
		custom_minimum_size = Vector2(16, 16)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var c := size * 0.5
		if kind == "color":
			var pts := PackedVector2Array()
			for k in 6:
				var a := deg_to_rad(30.0 + 60.0 * k)
				pts.append(c + Vector2(cos(a), sin(a)) * 7.0)
			draw_colored_polygon(pts, col)
			pts.append(pts[0])
			draw_polyline(pts, Color(0, 0, 0, 0.5), 1.0, true)
		elif kind == "wonder":
			var pts := PackedVector2Array([c + Vector2(0, -6), c + Vector2(6, 0), c + Vector2(0, 6), c + Vector2(-6, 0)])
			draw_colored_polygon(pts, Lens.WONDER)
			pts.append(pts[0])
			draw_polyline(pts, Style.GOLD, 1.2, true)
		elif kind == "beacon":
			AtlasOverlay.draw_beacon(self, c, 6.5)
		elif kind == "compute":
			AtlasOverlay.draw_compute(self, c, 10.0)
		else:
			AtlasOverlay.draw_yield_icon(self, yield_kind, c, 6.0, false)


class Crest extends Control:
	func _init() -> void:
		custom_minimum_size = Vector2(40, 40)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var c := size * 0.5
		var pts := PackedVector2Array()
		for k in 6:
			var a := deg_to_rad(30.0 + 60.0 * k)
			pts.append(c + Vector2(cos(a), sin(a)) * 18.0)
		draw_colored_polygon(pts, Color("#8a2f2a"))
		pts.append(pts[0])
		draw_polyline(pts, Style.GOLD, 2.0, true)
		var inner := PackedVector2Array()
		for k in 6:
			var a := deg_to_rad(30.0 + 60.0 * k)
			inner.append(c + Vector2(cos(a), sin(a)) * 9.0)
		draw_colored_polygon(inner, Color("#f3e6c4"))



# ------------------------------------------------------------------ motion, kiosk, keys

func _flag(name: String) -> bool:
	if OS.has_feature("web"):
		var v: Variant = JavaScriptBridge.eval("new URLSearchParams(window.location.search).get('%s')" % name, true)
		return v != null and str(v) in ["1", "true", "yes"]
	return ("--" + name) in OS.get_cmdline_user_args()


## Reduced motion: ?motion=reduced or --less-motion, else the saved choice (not in kiosk), else the
## system's prefers-reduced-motion.
func _initial_reduced_motion() -> bool:
	if OS.has_feature("web"):
		var v: Variant = JavaScriptBridge.eval("(function(){var q=new URLSearchParams(window.location.search).get('motion');if(q)return q;try{var s=localStorage.getItem('atlas-motion');if(s)return s;}catch(e){}return (window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)?'reduced':'full';})()", true)
		if kiosk:
			v = JavaScriptBridge.eval("(new URLSearchParams(window.location.search).get('motion'))||((window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)?'reduced':'full')", true)
		return str(v) == "reduced"
	return "--less-motion" in OS.get_cmdline_user_args()


func set_reduced_motion(on: bool) -> void:
	Style.reduced_motion = on
	_apply_motion()
	if motion_btn != null:
		motion_btn.set_pressed_no_signal(on)
	if OS.has_feature("web") and not kiosk:
		JavaScriptBridge.eval("try{localStorage.setItem('atlas-motion','%s')}catch(e){}" % ("reduced" if on else "full"))
	_set_js_state()


func _apply_motion() -> void:
	var m := 0.0 if Style.reduced_motion else 1.0
	for mat in zoom_materials:
		if mat.shader == TERRAIN_SHADER:
			mat.set_shader_parameter("motion", m)
	if sea_mat != null:
		sea_mat.set_shader_parameter("motion", m)
	if overlay != null:
		overlay.queue_redraw()


func _process(delta: float) -> void:
	if not kiosk or bundle.is_empty():
		return
	_idle += delta
	if _idle >= KIOSK_IDLE_S:
		_idle = 0.0
		_kiosk_reset()


func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton or event is InputEventKey or event is InputEventScreenTouch or event is InputEventMouseMotion:
		_idle = 0.0


## Kiosk: back to the opening view after a quiet minute; nothing is stored.
func _kiosk_reset() -> void:
	var dirty := not selection.is_empty() or compare_b != "" or compare_pick or sources_panel.visible \
			or preset_id != "national" or lens_id != "terrain" or lang != _kiosk_lang or Style.reduced_motion != _kiosk_motion
	if not dirty:
		return
	sources_panel.visible = false
	select({})
	if lang != _kiosk_lang:
		set_lang(_kiosk_lang)
	if Style.reduced_motion != _kiosk_motion:
		set_reduced_motion(_kiosk_motion)
	_set_lens("terrain")
	await go_preset("national")


func _unhandled_key_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed or k.keycode != KEY_ESCAPE:
		return
	if compare_pick:
		compare_pick = false
		hint_l.text = I18n.t("selectHint", lang)
		hint_l.visible = selection.is_empty()
		_set_js_state()
	elif sources_panel.visible:
		sources_panel.visible = false
	elif compare_b != "" or not selection.is_empty():
		select({})
	get_viewport().set_input_as_handled()



func _exit_tree() -> void:
	# Release cached font variations before the engine shuts down (avoids leak reports at exit).
	Style._cache.clear()
