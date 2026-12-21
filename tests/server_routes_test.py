"""Route-layer regression tests for server_routes.py.

Run without a ComfyUI install: python tests/server_routes_test.py
(needs aiohttp, which the pack itself requires at runtime; dev-venv has it)

The rest of the suite never imports server_routes, which is how the P2-1
NameError (bare VIDEO_EXTS in browse_video_folders, server_routes.py:198)
survived: the populated-folder check below reproduces it on unfixed code.
"""
import asyncio
import importlib
import json
import os
import sys
import tempfile
import types
from pathlib import Path

root = Path(__file__).resolve().parents[1]
pkg = types.ModuleType('mvl_test'); pkg.__path__ = [str(root)]; sys.modules[pkg.__name__] = pkg

# Stub the two ComfyUI core modules server_routes imports at top level; the
# fake router captures every registered handler for direct invocation.
fp = types.ModuleType('folder_paths')
server = types.ModuleType('server')
routes = {}

class _Router:
    def _add(self, method, path):
        def deco(fn):
            routes[(method, path)] = fn
            return fn
        return deco
    def get(self, path): return self._add("GET", path)
    def post(self, path): return self._add("POST", path)

server.PromptServer = types.SimpleNamespace(
    instance=types.SimpleNamespace(routes=_Router(), send_sync=lambda *a: None))
sys.modules['folder_paths'] = fp
sys.modules['server'] = server

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    input_dir = base / 'input'; input_dir.mkdir()
    fp.get_input_directory = lambda: str(input_dir)

    importlib.import_module('mvl_test.server_routes')
    folders = routes[("GET", "/magik_video_loader/api/folders")]
    upload = routes[("POST", "/magik_video_loader/api/load_video/upload")]
    assert len(routes) == 6, f"expected 6 registered routes, got {len(routes)}"

    class FakeField:
        def __init__(self, name, filename=None, content=b""):
            self.name = name; self.filename = filename; self._content = content; self.reads = 0
        async def text(self): return self._content.decode()
        async def read_chunk(self, size=None):
            self.reads += 1
            return self._content if self.reads == 1 else b""

    class MockRequest:
        def __init__(self, query=None, fields=()):
            self.query = query if query is not None else {}
            self._fields = list(fields)
        async def multipart(self):
            fields = self._fields
            class _Reader:
                async def next(self): return fields.pop(0) if fields else None
            return _Reader()

    # 1. Folders: empty dir -> 200 with the expected shape (positive control).
    empty = base / 'empty'; empty.mkdir()
    resp = asyncio.run(folders(MockRequest({"path": str(empty)})))
    assert resp.status == 200
    data = json.loads(resp.body)
    assert data["path"] == os.path.realpath(str(empty))
    assert data["folders"] == [] and data["videos"] == []

    # 2. Folders: dir WITH FILES -> 200, video listed, non-video ignored.
    #    P2-1 regression guard: unfixed code raises NameError here.
    pop = base / 'pop'; pop.mkdir()
    (pop / 'clip.mp4').write_bytes(b'x'); (pop / 'notes.txt').write_text('hi'); (pop / 'sub').mkdir()
    try:
        resp = asyncio.run(folders(MockRequest({"path": str(pop)})))
    except NameError as e:
        raise AssertionError(
            f"P2-1 regression: browse_video_folders raised {e!r} "
            f"(server_routes.py:198 uses bare VIDEO_EXTS, imported only as "
            f"_LOAD_VIDEO_UPLOAD_EXTS at line 7)") from e
    assert resp.status == 200
    data = json.loads(resp.body)
    assert data["videos"] == ["clip.mp4"], data
    assert data["folders"] == ["sub"], data

    # 3. Folders: dir with ONLY subdirectories -> 200 (the undefined name is
    #    evaluated only on the non-directory branch; documents the blast radius).
    od = base / 'od'; (od / 'a').mkdir(parents=True)
    resp = asyncio.run(folders(MockRequest({"path": str(od)})))
    assert resp.status == 200

    # 4. Folders: missing dir -> 400 JSON error (OSError contract), not a crash.
    resp = asyncio.run(folders(MockRequest({"path": str(base / 'nope')})))
    assert resp.status == 400 and "error" in json.loads(resp.body)

    # 5. Folders: no path -> scans the input directory.
    (input_dir / 'from_input.mp4').write_bytes(b'x')
    data = json.loads(asyncio.run(folders(MockRequest())).body)
    assert data["videos"] == ["from_input.mp4"], data

    # 6. Upload: bad extension rejected BEFORE the body is read (validation
    #    ordering: the size/type check must bound what is consumed).
    field = FakeField("file", filename="notes.txt", content=b"data")
    resp = asyncio.run(upload(MockRequest(fields=[field])))
    assert resp.status == 400 and "not allowed" in json.loads(resp.body)["error"]
    assert field.reads == 0, "body was read before the extension check"

    # 7. Upload: no file field -> 400.
    resp = asyncio.run(upload(MockRequest(fields=[FakeField("folder", content=b"x")])))
    assert resp.status == 400 and "missing" in json.loads(resp.body)["error"]

    # 8. Upload: happy path lands in input/ with a sanitized name; a second
    #    upload of the same name gets a free suffix (atomic O_EXCL claim).
    resp = asyncio.run(upload(MockRequest(fields=[FakeField("file", filename="My Clip.mp4", content=b"x")])))
    assert resp.status == 200
    assert json.loads(resp.body)["filename"] == "My Clip.mp4"
    assert (input_dir / "My Clip.mp4").is_file()
    resp = asyncio.run(upload(MockRequest(fields=[FakeField("file", filename="My Clip.mp4", content=b"y")])))
    assert json.loads(resp.body)["filename"] == "My Clip_1.mp4"

    # 9. Upload: empty body -> 400 and no half-written file left behind.
    resp = asyncio.run(upload(MockRequest(fields=[FakeField("file", filename="e.mp4", content=b"")])))
    assert resp.status == 400 and "empty" in json.loads(resp.body)["error"]
    assert not (input_dir / "e.mp4").exists()

    # 10. Upload: folder param escaping input/ falls back to the input root
    #     (realpath containment re-check).
    resp = asyncio.run(upload(MockRequest(fields=[
        FakeField("folder", content=b".."), FakeField("file", filename="f.mp4", content=b"x")])))
    assert resp.status == 200 and json.loads(resp.body)["name"] == "f.mp4"
    assert (input_dir / "f.mp4").is_file()

print("server_routes_test: all checks passed")