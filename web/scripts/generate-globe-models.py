#!/usr/bin/env python3
"""Generate original, low-poly, Y-up GLB globe markers. Standard library only; CC0."""
from __future__ import annotations
import json, math, struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "public" / "models"


def rgb(hex_color: str):
    return tuple(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)


class Mesh:
    def __init__(self):
        self.parts: dict[str, tuple[list[float], list[float], list[int]]] = {}

    def tri(self, material: str, a, b, c):
        p, n, idx = self.parts.setdefault(material, ([], [], []))
        ab = tuple(b[i] - a[i] for i in range(3))
        ac = tuple(c[i] - a[i] for i in range(3))
        normal = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
        length = math.sqrt(sum(x * x for x in normal)) or 1
        normal = tuple(x / length for x in normal)
        base = len(p) // 3
        for vertex in (a, b, c):
            p.extend(vertex)
            n.extend(normal)
        idx.extend((base, base + 1, base + 2))

    def box(self, material: str, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float):
        x0, x1 = cx - sx / 2, cx + sx / 2
        y0, y1 = cy - sy / 2, cy + sy / 2
        z0, z1 = cz - sz / 2, cz + sz / 2
        v = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for a,b,c,d in [(0,3,2,1),(4,5,6,7),(0,4,7,3),(1,2,6,5),(0,1,5,4),(3,7,6,2)]:
            self.tri(material, v[a], v[b], v[c]); self.tri(material, v[a], v[c], v[d])

    def cylinder(self, material: str, cx: float, y0: float, cz: float, radius: float, height: float, sides: int = 8):
        bottom = [(cx + radius * math.cos(2*math.pi*i/sides), y0, cz + radius * math.sin(2*math.pi*i/sides)) for i in range(sides)]
        top = [(x, y0 + height, z) for x, _, z in bottom]
        for i in range(sides):
            j = (i + 1) % sides
            self.tri(material, bottom[i], top[i], top[j]); self.tri(material, bottom[i], top[j], bottom[j])
            self.tri(material, (cx,y0+height,cz), top[i], top[j])
            self.tri(material, (cx,y0,cz), bottom[j], bottom[i])

    def octahedron(self, material: str, cx: float, cy: float, cz: float, radius: float, half_height: float):
        top, bottom = (cx,cy+half_height,cz), (cx,cy-half_height,cz)
        ring = [(cx + radius*math.cos(math.pi*i/2),cy,cz + radius*math.sin(math.pi*i/2)) for i in range(4)]
        for i in range(4):
            a,b = ring[i],ring[(i+1)%4]
            self.tri(material, top, a, b); self.tri(material, bottom, b, a)

    def roof(self, material: str, width: float, depth: float, y0: float, rise: float):
        a,b,c,d = (-width/2,y0,-depth/2),(width/2,y0,-depth/2),(width/2,y0,depth/2),(-width/2,y0,depth/2)
        e,f = (0,y0+rise,-depth/2),(0,y0+rise,depth/2)
        for tri in [(a,b,e),(d,f,c),(a,e,f),(a,f,d),(b,c,f),(b,f,e),(a,d,c),(a,c,b)]: self.tri(material, *tri)

    def write(self, path: Path, name: str, colors: dict[str, str]):
        binary = bytearray()
        buffer_views, accessors, primitives = [], [], []
        for material, (positions, normals, indices) in self.parts.items():
            attrs = {}
            for semantic, values, comps, target in [('POSITION',positions,3,34962),('NORMAL',normals,3,34962),('INDICES',indices,1,34963)]:
                while len(binary) % 4: binary.append(0)
                offset = len(binary)
                if semantic == 'INDICES':
                    binary.extend(struct.pack('<' + 'H'*len(values), *values)); component = 5123; kind = 'SCALAR'
                else:
                    binary.extend(struct.pack('<' + 'f'*len(values), *values)); component = 5126; kind = 'VEC3'
                view = len(buffer_views)
                buffer_views.append({'buffer':0,'byteOffset':offset,'byteLength':len(binary)-offset,**({'target':target} if target else {})})
                accessor = {'bufferView':view,'componentType':component,'count':len(values)//comps,'type':kind}
                if semantic == 'POSITION':
                    accessor['min'] = [min(values[i::3]) for i in range(3)]; accessor['max'] = [max(values[i::3]) for i in range(3)]
                accessor_id = len(accessors); accessors.append(accessor)
                if semantic == 'INDICES': primitive_indices = accessor_id
                else: attrs[semantic] = accessor_id
            primitives.append({'attributes':attrs,'indices':primitive_indices,'material':list(colors).index(material),'mode':4})
        while len(binary) % 4: binary.append(0)
        gltf = {
            'asset': {'version':'2.0','generator':'Atlas original low-poly marker generator','copyright':'CC0 1.0'},
            'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':name}],
            'meshes':[{'name':name,'primitives':primitives}],
            'materials':[{'name':key,'pbrMetallicRoughness':{'baseColorFactor':rgb(value),'metallicFactor':0.0,'roughnessFactor':0.82}} for key,value in colors.items()],
            'buffers':[{'byteLength':len(binary)}],'bufferViews':buffer_views,'accessors':accessors,
        }
        doc = json.dumps(gltf,separators=(',',':')).encode()
        doc += b' ' * ((-len(doc)) % 4)
        total = 12 + 8 + len(doc) + 8 + len(binary)
        path.write_bytes(struct.pack('<4sII',b'glTF',2,total)+struct.pack('<II',len(doc),0x4E4F534A)+doc+struct.pack('<II',len(binary),0x004E4942)+binary)
        print(path.name, path.stat().st_size, 'bytes', sum(len(p[2])//3 for p in self.parts.values()), 'triangles')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    temple = Mesh()
    temple.box('gold',0,0.035,0,0.82,0.07,0.62)
    temple.box('purple',0,0.10,0,0.72,0.06,0.54)
    for x in (-0.25,0.25):
        for z in (-0.18,0.18):
            temple.cylinder('gold',x,0.13,z,0.07,0.08)
            temple.cylinder('purple',x,0.21,z,0.052,0.52)
            temple.cylinder('gold',x,0.73,z,0.072,0.06)
    temple.box('gold',0,0.80,0,0.72,0.06,0.54)
    temple.roof('purple',0.76,0.58,0.83,0.17)
    temple.write(OUT/'university-wonder.glb','University Wonder',{'purple':'#7b3fa0','gold':'#e3c06a'})

    beacon = Mesh()
    beacon.box('plinth',0,0.07,0,0.48,0.14,0.48)
    beacon.box('gold',0,0.16,0,0.34,0.04,0.34)
    beacon.octahedron('blue',0,0.60,0,0.30,0.42)
    beacon.write(OUT/'cluster-beacon.glb','Cluster beacon',{'blue':'#1f78b4','gold':'#e3c06a','plinth':'#34505c'})

    server = Mesh()
    server.box('orange',0,0.47,0,0.62,0.86,0.48)
    server.box('gold',0,0.93,0,0.68,0.06,0.54)
    for y in (0.24,0.47,0.70): server.box('vent',0,y,0.247,0.46,0.09,0.018)
    server.write(OUT/'ai-compute.glb','AI compute site',{'orange':'#e66101','gold':'#e3c06a','vent':'#0f222d'})


if __name__ == '__main__': main()
