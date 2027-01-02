"""The file of the turning poster, with the template's own code run in Node."""
import re, shutil, struct, subprocess
from pathlib import Path
import pytest

APP = Path(__file__).resolve().parent.parent / "app"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_video_lists_each_frame_where_it_is(tmp_path):
    src = (APP / "template.html").read_text()
    mp4 = re.search(r"^function mp4\(.*?(?=^/\*)", src, re.M | re.S)[0]
    js, out = tmp_path / "mp4.js", tmp_path / "out.mp4"
    js.write_text(mp4 + f"""
const parts=[[7,0],[5,2],[6,1]].map(([n,at],i)=>({{b:new Uint8Array(n).fill(65+i),key:!i,at}}));
mp4(parts,new Uint8Array([1,2,3]),1080,1350,25).arrayBuffer().then(b=>require('fs').writeFileSync({str(out)!r},Buffer.from(b)));""")
    subprocess.run(["node", str(js)], check=True)
    film, at, top = out.read_bytes(), 0, []
    while at < len(film):
        size, kind = struct.unpack(">I4s", film[at:at + 8])
        top.append(kind)
        at += size
    assert at == len(film) and top == [b"ftyp", b"moov", b"mdat"]
    field = lambda box, skip, n: struct.unpack(f">{n}i", film[film.index(box) + 4 + skip:][:4 * n])
    assert field(b"stsz", 8, 4) == (3, 7, 5, 6)
    start, = field(b"stco", 8, 1)
    assert film[start:] == b"A" * 7 + b"B" * 5 + b"C" * 6
    assert field(b"ctts", 8, 6) == (1, 0, 1, 1000, 1, -1000)
