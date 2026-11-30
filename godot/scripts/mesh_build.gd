class_name MeshBuild
extends RefCounted
## Builds the GPU meshes for a hex grid: one fill mesh (7 vertices per hex) whose
## vertex colour carries the lens colour and, in alpha, the biome index the terrain
## shader reads; and screen-width line meshes for borders (extruded in border.gdshader).


static func fill_mesh(grid: HexGrid, lens: Lens) -> ArrayMesh:
	var n := grid.count
	var corners := HexGeo.vertices(grid.d)
	var radius := HexGeo.side(grid.d) * HexGeo.KM
	var unit := PackedVector2Array()
	for c in corners:
		unit.append(c / radius)
	var verts := PackedVector2Array()
	var cols := PackedColorArray()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	verts.resize(n * 7)
	cols.resize(n * 7)
	uvs.resize(n * 7)
	idx.resize(n * 18)
	for i in n:
		var c := grid.center(i)
		var col := lens.color_of(grid.cma[i], grid.pr[i], grid.biome[i])
		col.a = (grid.biome[i] + 2) / 16.0 # biome index for the shader; output alpha is forced to 1
		var b := i * 7
		verts[b] = c
		uvs[b] = Vector2.ZERO
		cols[b] = col
		for k in 6:
			verts[b + 1 + k] = c + corners[k]
			uvs[b + 1 + k] = unit[k]
			cols[b + 1 + k] = col
		var t := i * 18
		for k in 6:
			idx[t + 3 * k] = b
			idx[t + 3 * k + 1] = b + 1 + k
			idx[t + 3 * k + 2] = b + 1 + (k + 1) % 6
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


## Border segments of a grid, split by kind like buildPaths() in HexMap.tsx:
## coast = no neighbour hex, province = neighbour in another province,
## cma = neighbour outside this hex's CMA (same province). Shared edges are emitted once.
static func border_segments(grid: HexGrid) -> Dictionary:
	var edges := HexGeo.edge_offsets(grid.d)
	var coast := PackedVector2Array()
	var prov := PackedVector2Array()
	var cma := PackedVector2Array()
	for i in grid.count:
		var c := grid.center(i)
		for n in 6:
			var nb: Vector2i = HexGeo.NEIGHBOURS[n]
			var j: int = grid.index.get(Vector2i(grid.q[i] + nb.x, grid.r[i] + nb.y), -1)
			var a: Vector2 = c + edges[n][0]
			var b: Vector2 = c + edges[n][1]
			if j < 0:
				coast.append(a)
				coast.append(b)
			elif grid.pr[j] != grid.pr[i]:
				if i < j:
					prov.append(a)
					prov.append(b)
			elif grid.cma[i] != grid.cma[j] and (grid.cma[i] != "" or grid.cma[j] != ""):
				if i < j:
					cma.append(a)
					cma.append(b)
	return {"coast": coast, "province": prov, "cma": cma}


## Quads along each segment. UV = normal * side, COLOR.rg = tangent extension (mapped
## to 0..1) so joins overlap, COLOR.b = across-line coordinate (0..1) for anti-aliasing.
static func line_mesh(segs: PackedVector2Array) -> ArrayMesh:
	var m := segs.size() / 2
	var verts := PackedVector2Array()
	var uvs := PackedVector2Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	verts.resize(m * 4)
	uvs.resize(m * 4)
	cols.resize(m * 4)
	idx.resize(m * 6)
	for s in m:
		var a := segs[2 * s]
		var b := segs[2 * s + 1]
		var t := (b - a).normalized()
		var n := Vector2(-t.y, t.x)
		var v := 4 * s
		var tm := -t * 0.5 + Vector2(0.5, 0.5)
		var tp := t * 0.5 + Vector2(0.5, 0.5)
		verts[v] = a
		uvs[v] = -n
		cols[v] = Color(tm.x, tm.y, 0.0, 1.0)
		verts[v + 1] = a
		uvs[v + 1] = n
		cols[v + 1] = Color(tm.x, tm.y, 1.0, 1.0)
		verts[v + 2] = b
		uvs[v + 2] = n
		cols[v + 2] = Color(tp.x, tp.y, 1.0, 1.0)
		verts[v + 3] = b
		uvs[v + 3] = -n
		cols[v + 3] = Color(tp.x, tp.y, 0.0, 1.0)
		var k := 6 * s
		idx[k] = v
		idx[k + 1] = v + 1
		idx[k + 2] = v + 2
		idx[k + 3] = v
		idx[k + 4] = v + 2
		idx[k + 5] = v + 3
	var mesh := ArrayMesh.new()
	if m == 0:
		return mesh
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = idx
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
