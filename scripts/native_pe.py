"""Read PE architecture and DLL imports without running the binary."""

import struct
from pathlib import Path


def inspect_pe(path):
    data = path if isinstance(path, bytes) else Path(path).read_bytes()
    if data[:2] != b'MZ':
        raise ValueError(f'Not a PE binary: {path}')
    header = struct.unpack_from('<I', data, 0x3c)[0]
    if data[header:header + 4] != b'PE\0\0':
        raise ValueError(f'Invalid PE header: {path}')
    machine, count = struct.unpack_from('<HH', data, header + 4)
    size = struct.unpack_from('<H', data, header + 20)[0]
    optional = header + 24
    magic = struct.unpack_from('<H', data, optional)[0]
    if magic != 0x20b or machine != 0x8664:
        raise ValueError(f'Not Windows x64 PE32+: {path}')
    sections = []
    for n in range(count):
        offset = optional + size + n * 40
        virtual_size, rva, raw_size, raw = struct.unpack_from('<IIII', data, offset + 8)
        sections.append((rva, max(virtual_size, raw_size), raw))

    def file_offset(rva):
        for start, length, raw in sections:
            if start <= rva < start + length:
                return raw + rva - start
        raise ValueError(f'Invalid PE RVA: {rva}')

    imports = []
    import_rva = struct.unpack_from('<I', data, optional + 112 + 8)[0]
    if import_rva:
        offset = file_offset(import_rva)
        while any(data[offset:offset + 20]):
            name = file_offset(struct.unpack_from('<I', data, offset + 12)[0])
            imports.append(data[name:data.index(b'\0', name)].decode('ascii'))
            offset += 20
    return {'architecture': 'PE AMD64', 'transitive_dlls': sorted(set(imports))}
