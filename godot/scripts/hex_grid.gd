class_name HexGrid
extends RefCounted
## Column-oriented hex grid as emitted by pipeline/builders/emit.py (hex20.json, hex10_*.json).

var d: float = 20000.0
var count: int = 0
var meta: Dictionary = {}
var q := PackedInt32Array()
var r := PackedInt32Array()
var biome := PackedInt32Array()
var pr := PackedStringArray()
var er := PackedStringArray()
var cma := PackedStringArray() ## "" where the JSON has null
var index: Dictionary = {} ## Vector2i(q, r) -> row


static func from_json(j: Dictionary) -> HexGrid:
	var g := HexGrid.new()
	g.meta = j.get("meta", {})
	g.d = float(g.meta.get("spacing_m", 20000.0))
	var c: Dictionary = j.get("columns", {})
	var cq: Array = c.get("q", [])
	g.count = cq.size()
	g.q.resize(g.count)
	g.r.resize(g.count)
	g.biome.resize(g.count)
	g.pr.resize(g.count)
	g.er.resize(g.count)
	g.cma.resize(g.count)
	var cr: Array = c.get("r", [])
	var cb: Array = c.get("biome", [])
	var cp: Array = c.get("pr", [])
	var ce: Array = c.get("er", [])
	var cc: Array = c.get("cma", [])
	for i in g.count:
		g.q[i] = int(cq[i])
		g.r[i] = int(cr[i])
		g.biome[i] = int(cb[i]) if cb[i] != null else -1
		g.pr[i] = str(cp[i]) if cp[i] != null else ""
		g.er[i] = str(ce[i]) if ce[i] != null else ""
		g.cma[i] = str(cc[i]) if cc[i] != null else ""
		g.index[Vector2i(g.q[i], g.r[i])] = i
	return g


func center(i: int) -> Vector2:
	return HexGeo.center(q[i], r[i], d)


func at_world(p: Vector2) -> int:
	return index.get(HexGeo.point_to_hex(p, d), -1)


## Bounds of the hex centres passing `keep` (all when invalid), padded by one spacing,
## as gridBounds in HexMap.tsx. Returns an empty Rect2 when nothing matches.
func bounds(keep: Callable = Callable()) -> Rect2:
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	for i in count:
		if keep.is_valid() and not keep.call(i):
			continue
		var c := center(i)
		lo = lo.min(c)
		hi = hi.max(c)
	if lo.x == INF:
		return Rect2()
	var pad := d * HexGeo.KM
	return Rect2(lo - Vector2(pad, pad), hi - lo + Vector2(2 * pad, 2 * pad))


## Outline segments (pairs of world points) of the set of rows passing `in_set`.
func outline(in_set: Callable) -> PackedVector2Array:
	var edges := HexGeo.edge_offsets(d)
	var out := PackedVector2Array()
	for i in count:
		if not in_set.call(i):
			continue
		var c := center(i)
		for n in 6:
			var nb: Vector2i = HexGeo.NEIGHBOURS[n]
			var j: int = index.get(Vector2i(q[i] + nb.x, r[i] + nb.y), -1)
			if j < 0 or not in_set.call(j):
				out.append(c + edges[n][0])
				out.append(c + edges[n][1])
	return out
