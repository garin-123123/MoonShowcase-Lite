# SPDX-License-Identifier: GPL-3.0-or-later
"""Remove Blender's project filename without re-encoding the PNG."""
import os
import stat
import tempfile
from pathlib import Path
from zlib import crc32


_SIGNATURE = b'\x89PNG\r\n\x1a\n'
_TEXT = {b'tEXt', b'zTXt', b'iTXt'}
_BLOCK = 1024 * 1024


def _read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('PNG 数据不完整')
    return data


def _filter(src, dst):
    if _read(src, 8) != _SIGNATURE:
        raise ValueError('文件不是有效 PNG')
    dst.write(_SIGNATURE)
    first = True
    has_image = False
    removed = 0
    while True:
        header = _read(src, 8)
        size = int.from_bytes(header[:4], 'big')
        tag = header[4:]
        if size > 0x7fffffff or first != (tag == b'IHDR') or (first and size != 13):
            raise ValueError('PNG 数据块无效')
        first = False
        has_image |= tag == b'IDAT' and size > 0
        # All three text formats start with a 1–79 byte keyword and NUL.
        # The value may be compressed. No decompression is needed.
        prefix = _read(src, min(80, size)) if tag in _TEXT else b''
        if tag in _TEXT and b'\0' not in prefix:
            raise ValueError('PNG 文本块缺少关键字分隔符')
        drop = prefix.partition(b'\0')[0].lower() == b'file'
        if drop:
            removed += 1
        else:
            dst.write(header)
            dst.write(prefix)
        checksum = crc32(prefix, crc32(tag))
        remaining = size - len(prefix)
        while remaining:
            data = _read(src, min(remaining, _BLOCK))
            checksum = crc32(data, checksum)
            if not drop:
                dst.write(data)
            remaining -= len(data)
        trailer = _read(src, 4)
        if int.from_bytes(trailer, 'big') != checksum:
            raise ValueError('PNG 数据校验失败')
        if not drop:
            dst.write(trailer)
        if tag == b'IEND':
            if size or not has_image or src.read(1):
                raise ValueError('PNG 文件结尾异常')
            return removed


def strip_path(path):
    """Atomically remove File chunks. Return their count, or raise on failure."""
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('只能处理普通 PNG 文件')
    temp = None
    try:
        with path.open('rb') as src, tempfile.NamedTemporaryFile(
                dir=path.parent, prefix='.moon-', suffix='.tmp', delete=False) as dst:
            temp = Path(dst.name)
            count = _filter(src, dst)
            if not count:
                return 0
            dst.flush()
            os.fsync(dst.fileno())
        after = path.lstat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            raise OSError('PNG 文件在处理期间发生了变化')
        if os.name != 'nt':
            temp.chmod(before.st_mode & 0o777)
        os.replace(temp, path)
        temp = None
        return count
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
