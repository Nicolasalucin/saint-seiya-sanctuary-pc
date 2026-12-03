"""Lector ISO9660 mínimo y de solo lectura (sin dependencias).

Soporta imágenes de sectores de 2048 bytes (formato .iso estándar), que es el de los discos de PS2.
No soporta Joliet, Rock Ridge ni archivos con varias extensiones (los detecta y falla con un error claro).
Ante una imagen corrupta o maliciosa falla con ValueError en vez de devolver datos truncados.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

SECTOR = 2048
MIN_RECORD = 34  # 33 bytes fijos + al menos 1 de nombre


@dataclass(frozen=True)
class Entry:
    path: str  # ruta con "/" como separador, sin ";1"
    lba: int
    size: int
    is_dir: bool


class Iso:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._f = open(self.path, "rb")
        try:
            self.total_bytes = self.path.stat().st_size
            if self.total_bytes % SECTOR != 0:
                raise ValueError(f"{self.path}: el tamaño ({self.total_bytes}) no es múltiplo de {SECTOR}; no es una .iso de 2048 B/sector")
            self.total_sectors = self.total_bytes // SECTOR
            pvd = self.read(16 * SECTOR, SECTOR)
            if pvd[0] != 1 or pvd[1:6] != b"CD001":
                raise ValueError(f"{self.path}: no se encontró un descriptor ISO9660 válido en el sector 16")
            self.volume_id = pvd[40:72].decode("ascii", "replace").strip()
            self.volume_sectors = struct.unpack_from("<I", pvd, 80)[0]
            root = pvd[156:190]
            self._root = (struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0])
        except Exception:
            self._f.close()
            raise

    def close(self) -> None:
        self._f.close()

    def __enter__(self) -> "Iso":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def read(self, offset: int, length: int) -> bytes:
        if offset < 0 or length < 0 or offset + length > self.total_bytes:
            raise ValueError(f"lectura fuera de la imagen: offset={offset} longitud={length} (imagen de {self.total_bytes} B)")
        self._f.seek(offset)
        data = self._f.read(length)
        if len(data) != length:
            raise ValueError(f"lectura corta: se pidieron {length} B y llegaron {len(data)} B")
        return data

    def _parse_dir(self, lba: int, size: int, prefix: str) -> list[Entry]:
        data = self.read(lba * SECTOR, ((size + SECTOR - 1) // SECTOR) * SECTOR)[:size]
        out: list[Entry] = []
        i = 0
        while i < len(data):
            rec_len = data[i]
            if rec_len == 0:  # relleno hasta el final del sector
                i = (i // SECTOR + 1) * SECTOR
                continue
            if rec_len < MIN_RECORD or i + rec_len > len(data):
                raise ValueError(f"registro de directorio corrupto en {prefix or '/'} (offset {i}, longitud {rec_len})")
            rec = data[i : i + rec_len]
            i += rec_len
            name_len = rec[32]
            if 33 + name_len > rec_len:
                raise ValueError(f"nombre fuera del registro en {prefix or '/'}")
            raw = rec[33 : 33 + name_len]
            if raw in (b"\x00", b"\x01"):  # "." y ".."
                continue
            flags = rec[25]
            name = raw.decode("latin-1").split(";")[0]
            if flags & 0x80:
                raise ValueError(f"{prefix}{name}: archivo con varias extensiones (multi-extent), no soportado")
            out.append(
                Entry(
                    path=prefix + name,
                    lba=struct.unpack_from("<I", rec, 2)[0],
                    size=struct.unpack_from("<I", rec, 10)[0],
                    is_dir=bool(flags & 2),
                )
            )
        return out

    def files(self) -> Iterator[Entry]:
        """Todos los archivos (no directorios), ordenados por ruta. Falla ante ciclos o rutas duplicadas."""
        found: list[Entry] = []
        seen_dirs = {self._root[0]}
        stack = [self._parse_dir(self._root[0], self._root[1], "")]
        while stack:
            for e in stack.pop():
                if e.is_dir:
                    if e.lba in seen_dirs:
                        raise ValueError(f"ciclo o directorio repetido en la imagen: {e.path} (LBA {e.lba})")
                    seen_dirs.add(e.lba)
                    stack.append(self._parse_dir(e.lba, e.size, e.path + "/"))
                else:
                    found.append(e)
        found.sort(key=lambda e: e.path)
        for a, b in zip(found, found[1:]):
            if a.path == b.path:
                raise ValueError(f"ruta duplicada en la imagen: {a.path}")
        yield from found

    def find(self, path: str) -> Entry:
        for e in self.files():
            if e.path.upper() == path.upper():
                return e
        raise FileNotFoundError(path)

    def read_chunks(self, entry: Entry, chunk: int = 1 << 22) -> Iterator[bytes]:
        pos, end = entry.lba * SECTOR, entry.lba * SECTOR + entry.size
        while pos < end:
            n = min(chunk, end - pos)
            yield self.read(pos, n)
            pos += n

    def read_all(self, entry: Entry) -> bytes:
        return b"".join(self.read_chunks(entry))
