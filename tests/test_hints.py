"""The three hints a first visitor sees on the real map."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "app" / "template.html").read_text()


def test_there_are_three_short_hints_that_end_by_themselves():
    hints = re.search(r"^const HINTS=.*?\];$", SRC, re.M | re.S)[0]
    assert len(re.findall(r"\(\)=>(?:S\.summer\?(?:opens\(.*?\)==='trail'\?)?)?tr\(", hints)) == 3
    assert all(len(t) < 110 for t in re.findall(r"tr\(['`](.+?)['`],", hints))
    shown = re.search(r"^function hint\(\).*?^  const n=", SRC, re.M | re.S)[0]
    assert all(f"hinted({n})" in shown for n in range(3))


def test_each_hint_ends_once_it_is_followed():
    """Runs the page's own hint() on a stand-in for the card."""
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    code = "\n".join([*(re.search(rf"^const {k}=.*$", SRC, re.M)[0] for k in ("opens", "told1", "first1")), re.search(r"^function hint\(\)\{.*?\}\}$", SRC, re.M | re.S)[0]])
    run = """const kept={},chose=k=>kept[k]??null,choose1=(k,v)=>{kept[k]=v},card={dataset:{}},$=()=>card,lang='en',ALL={resorts:{a:{summer:{routes:0}}}},tr=a=>a,icon=()=>'',HINTS=()=>[0,1,2].map(n=>()=>'#'+n);
let S={all:2};%s
const at=s=>{S=s;hint();return card.hidden?'-':card.innerHTML.match(/#(\\d)/)[1]},out=[at({all:2})];kept.hint=0;
out.push(at({all:2}),at({all:1}),at({key:'a',q:'level'}),at({key:'a',q:'it'}),at({key:'a',q:'level'}),at({all:2}),at({key:'a',q:'weather'}),at({key:'a',q:'level'}));
kept.hint=0;out.push(at({key:'a',q:'hike',summer:1}),at({key:'a',q:'hike',summer:1,taps:1}),at({key:'a',q:'hike',summer:1,taps:2}));
ALL.resorts.a.summer.routes=9;kept.hint=0;out.push(at({key:'a',q:'trail',summer:1,trail:null}),at({key:'a',q:'hike',summer:1,trail:null}));
kept.hint=1;out.push(at({key:'a',q:'trail',summer:1,trail:0}),at({key:'a',q:'trail',summer:1,trail:null}),at({key:'a',q:'hike',summer:1,trail:null}),at({key:'a',q:'trail',summer:1,trail:null}));
console.log(out.join(' '))""" % code
    out = subprocess.run([node, "-e", run], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["-", "0", "-", "1", "2", "2", "-", "-", "-", "1", "1", "2", "1", "-", "2", "2", "-", "-"]
