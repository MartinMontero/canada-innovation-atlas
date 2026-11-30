class_name AtlasData
extends Node
## Loads the static bundle the 2D atlas uses (web/public/data/*.json). Nothing is copied
## into the Godot project: on the web it is fetched from ../data/ next to the React app,
## on desktop it is read from disk (see candidate_dirs()).

const FILES := {
	"grid": "hex20.json",
	"regions": "regions.json",
	"scores": "scores.json",
	"features": "map_features.json",
	"layers": "layers.json",
	"findings": "findings.json",
	"provenance": "provenance.json",
	"science": "science_context.json",
}

var base_url: String = ""
var data_dir: String = ""
var last_error: String = ""
var _inset_cache: Dictionary = {}


func _init() -> void:
	if OS.has_feature("web"):
		var href: Variant = JavaScriptBridge.eval("new URL('../data/', window.location.href).href", true)
		base_url = str(href) if href != null else "../data/"
	else:
		data_dir = _find_data_dir()


static func candidate_dirs() -> PackedStringArray:
	var out := PackedStringArray()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--data-dir="):
			out.append(a.substr("--data-dir=".length()))
	out.append(OS.get_executable_path().get_base_dir().path_join("data"))
	out.append(ProjectSettings.globalize_path("res://").path_join("../web/public/data").simplify_path())
	return out


func _find_data_dir() -> String:
	for d in candidate_dirs():
		if FileAccess.file_exists(d.path_join("hex20.json")):
			return d
	return ""


func fetch_json(name: String) -> Variant:
	if OS.has_feature("web"):
		var http := HTTPRequest.new()
		# The browser already decompresses; a gzip request makes Godot decompress twice (result 8).
		http.accept_gzip = false
		add_child(http)
		var err := http.request(base_url + name)
		if err != OK:
			http.queue_free()
			last_error = "%s: request error %d" % [name, err]
			return null
		var res: Array = await http.request_completed
		http.queue_free()
		if int(res[0]) != HTTPRequest.RESULT_SUCCESS or int(res[1]) != 200:
			last_error = "%s: HTTP %d (result %d)" % [name, int(res[1]), int(res[0])]
			return null
		var body: PackedByteArray = res[3]
		return _parse(name, body.get_string_from_utf8())
	if data_dir == "":
		last_error = "bundle not found; looked in: " + ", ".join(candidate_dirs())
		return null
	var path := data_dir.path_join(name)
	if not FileAccess.file_exists(path):
		last_error = "%s: not found in %s" % [name, data_dir]
		return null
	return _parse(name, FileAccess.get_file_as_string(path))


func _parse(name: String, text: String) -> Variant:
	var j := JSON.new()
	if j.parse(text) != OK:
		last_error = "%s: JSON error at line %d: %s" % [name, j.get_error_line(), j.get_error_message()]
		return null
	return j.data


## Loads all seven files; returns {} and sets last_error on any failure.
func load_bundle() -> Dictionary:
	var out := {}
	for k in FILES:
		var v: Variant = await fetch_json(FILES[k])
		if v == null:
			return {}
		out[k] = v
	out["grid"] = HexGrid.from_json(out["grid"])
	return out


## 10 km corridor insets load on demand, cached (as loadInset in data.ts).
func load_inset(id: String) -> HexGrid:
	if _inset_cache.has(id):
		return _inset_cache[id]
	var v: Variant = await fetch_json("hex10_%s.json" % id)
	if v == null:
		return null
	var g := HexGrid.from_json(v)
	_inset_cache[id] = g
	return g
