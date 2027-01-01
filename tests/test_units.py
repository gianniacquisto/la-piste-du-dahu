"""Distances, heights and temperatures in the visitor's units, with the template's own code run in Node."""
import json, re, shutil, subprocess
import pytest
from skigraph.export import APP

SRC = (APP / "template.html").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_units(tmp_path):
    line = lambda start: re.search(rf"^{re.escape(start)}.*$", SRC, re.M)[0]
    js = tmp_path / "u.js"
    js.write_text("\n".join(["let lang='en',feet=false,fahr=false;const KIND={};"] + [line(s) for s in (
        "const FT=", "const LOCAL=", "const tr=", "const mins=", "const high=", "const inFeet=", "const nm=", "const deg=")]) + """
const all=()=>[ht(1850),km(12345),dist(147),dist(1200),metres(147),nm('Furgg, 1894 m'),deg(-10),cm(20),kmh(70)],out=[all()];
feet=fahr=true;out.push(all());lang='fr';out.push([ht(1850),nm('Junction, 1894 m')].map(s=>s.replace(/\\s/g,' ')));console.log(JSON.stringify(out))""")
    metric, feet, french = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert metric == ["1,850 m", "12.3 km", "147 m", "1.2 km", "150 m", "Furgg, 1894 m", "−10°", "20 cm", "70 km/h"]
    assert feet == ["6,070 ft", "7.7 mi", "480 ft", "0.7 mi", "480 ft", "Furgg, 6,214 ft", "14°", "8 in", "45 mph"]
    assert french == ["6 070 pi", "Jonction, 6 214 pi"]


def test_no_unit_is_written_by_hand():
    """A number followed by a fixed " m" or " km" would stay metric for someone who picked miles and feet."""
    words = SRC.replace(re.search(r"^.*kms=\(v.*$", SRC, re.M)[0], "")  # all but the helper itself
    found = re.findall(r"num\([^`{}]*\)\}[ \u00a0]k?m(?![\w/])|num\([^`{}]*\)\+' k?m'", words)
    assert not found
