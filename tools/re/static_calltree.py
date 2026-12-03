#!/usr/bin/env python3
"""Grafo estatico de llamadas del C++ generado (solo lectura; no edita nada).

Lee config/functions.csv (nombre,inicio,fin,tamano) y los unit_*.cpp de la carpeta generada. Para cada funcion cuenta:
  - llamadas directas (cada `unit_XXXX(c, N, depth + 1u); else { c.pc = 0xDESTINO;` da el destino en `c.pc`),
  - saltos indirectos (`return dispatch(`): jalr/jr que no se resuelven en la unidad,
  - saltos hacia atras (`goto L_X` con X menor o igual a la etiqueta actual: bucles),
  - lineas de codigo generadas.
Luego imprime el arbol desde una raiz hasta una profundidad, marcando las direcciones que aparecen en un archivo de
entry-heat (--heat) con sus ms de pared. Limites: no sigue llamadas indirectas (no se sabe el destino), y una llamada
directa dentro de un bucle cuenta una vez (no se sabe cuantas veces corre). Es estructura, no tiempo.

Uso: python tools/re/static_calltree.py --gen C:/ss-exp/ps2-native-recomp/generated/saintseiya --funcs config/functions.csv
         --root 0x0031E630 [--root 0x00135B00] [--depth 3] [--heat C:/ss-exp/heat23_shun.txt]
"""
import argparse, bisect, csv, glob, os, re, sys

LABEL = re.compile(r'^L_([0-9A-F]{8}):')
CALL = re.compile(r'static_cast<std::int32_t>\(0x([0-9A-F]{8})u\);.*?unit_[0-9A-F]{4}\(c, \d+u, depth \+ 1u\); else \{ c\.pc = 0x([0-9A-F]{8})u;')
GOTO = re.compile(r'goto L_([0-9A-F]{8});')


def load_funcs(path):
    rows = []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.reader(f):
            if len(r) < 3 or not r[1].startswith('0x'):
                continue
            rows.append((int(r[1], 16), int(r[2], 16), r[0]))
    rows.sort()
    return rows


def load_heat(path):
    heat = {}
    if not path:
        return heat
    for line in open(path, encoding='utf-8', errors='replace'):
        p = line.split()
        if len(p) >= 7 and re.fullmatch(r'[0-9A-F]{8}', p[0]):
            heat.setdefault(int(p[0], 16), (float(p[4]), int(p[2])))
    return heat


def scan(gen, funcs):
    # las filas `entry_*` de functions.csv son puntos de entrada DENTRO de otra funcion: el dueno de una linea es la funcion
    # completa (fila que no empieza con entry_); solo si ninguna la cubre se usa una fila entry_
    full = [f for f in funcs if not f[2].startswith('entry_')]
    ents = [f for f in funcs if f[2].startswith('entry_')]
    fs, es = [f[0] for f in full], [f[0] for f in ents]
    info = {}  # inicio -> dict
    def find(rows, starts, addr):
        i = bisect.bisect_right(starts, addr) - 1
        return rows[i] if i >= 0 and rows[i][0] <= addr < rows[i][1] else None
    def owner(addr):
        return find(full, fs, addr) or find(ents, es, addr)
    for path in sorted(glob.glob(os.path.join(gen, 'unit_*.cpp'))):
        cur = None
        label = 0
        for line in open(path, encoding='utf-8', errors='replace'):
            m = LABEL.match(line)
            if m:
                label = int(m.group(1), 16)
                cur = owner(label)
            if cur is None:
                continue
            d = info.setdefault(cur[0], {'name': cur[2], 'end': cur[1], 'calls': [], 'indirect': 0, 'back': 0, 'lines': 0})
            d['lines'] += 1
            m = CALL.search(line)
            if m:
                d['calls'].append(int(m.group(2), 16))
            if 'return dispatch(' in line:
                d['indirect'] += 1
            for g in GOTO.findall(line):
                if int(g, 16) <= label:
                    d['back'] += 1
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--funcs', required=True)
    ap.add_argument('--root', action='append', required=True)
    ap.add_argument('--depth', type=int, default=3)
    ap.add_argument('--heat')
    a = ap.parse_args()
    funcs = load_funcs(a.funcs)
    info = scan(a.gen, funcs)
    heat = load_heat(a.heat)
    byaddr = {f[0]: f for f in funcs}
    for r in a.root:
        root = int(r, 16)
        print('== raiz 0x%08X' % root)
        seen = set()
        def walk(addr, depth):
            f = byaddr.get(addr)
            d = info.get(addr)
            pad = '  ' * depth
            if f is None or d is None:
                print('%s0x%08X (sin funcion en functions.csv)' % (pad, addr))
                return
            h = heat.get(addr)
            tag = ' ENTRY-HEAT %.1f ms (%d entradas)' % h if h else ''
            again = ' [ya visto]' if addr in seen else ''
            print('%s0x%08X %s tam=%d lineas=%d llamadas=%d indirectos=%d atras=%d%s%s' % (
                pad, addr, d['name'], f[1] - f[0], d['lines'], len(d['calls']), d['indirect'], d['back'], tag, again))
            if addr in seen or depth >= a.depth:
                return
            seen.add(addr)
            done = set()
            for c in d['calls']:
                if c not in done:
                    done.add(c)
                    walk(c, depth + 1)
        walk(root, 0)
        # alcance estatico total
        stack, reach = [root], set()
        while stack:
            x = stack.pop()
            if x in reach or x not in info:
                continue
            reach.add(x)
            stack.extend(info[x]['calls'])
        tot = sum(byaddr[x][1] - byaddr[x][0] for x in reach if x in byaddr)
        ind = sum(info[x]['indirect'] for x in reach)
        print('alcance estatico por llamadas directas: %d funciones, %d bytes, %d saltos indirectos sin seguir\n' % (len(reach), tot, ind))


if __name__ == '__main__':
    sys.exit(main())
