import json
import shutil
import subprocess
from pathlib import Path

import pytest

from flare.achievements import BADGES, EVENTS, MILESTONES

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "flare" / "web" / "i18n.js"
COACHING = ROOT / "flare" / "coaching.py"
OVERWEIGHT = ROOT / "flare" / "overweight.py"


def tip_ids(path=COACHING):
    """The template id is the third argument of every _tip(...) call in coaching.py."""
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.args[2].value for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_tip" and len(n.args) >= 3}


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def run_node(tmp_path, script: str) -> str:
    # via a file: Windows limits command lines to ~32k characters
    f = tmp_path / "check.js"
    f.write_text("global.navigator={language:'en'};global.document={documentElement:{}};" + script, encoding="utf-8")
    return subprocess.run(["node", str(f)], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def test_every_tip_and_badge_is_translated(tmp_path):
    script = I18N.read_text(encoding="utf-8") + """
;console.log(JSON.stringify({tips: Object.fromEntries(Object.entries(I18N_TIPS).map(([k, v]) => [k, Object.keys(v)])),
  badges: Object.fromEntries(Object.entries(I18N_BADGES).map(([k, v]) => [k, Object.keys(v)])),
  langs: Object.keys(FLARE_LANGS)}));"""
    out = run_node(tmp_path, script)
    data = json.loads(out)
    assert data["langs"] == ["en", "de", "fr", "es"]
    ids = tip_ids()
    assert len(ids) == 38
    ids |= tip_ids(OVERWEIGHT)
    for lang in ("de", "fr", "es"):
        assert ids <= set(data["tips"][lang]), (lang, ids - set(data["tips"][lang]))
        assert {b.id for b in BADGES} | {m.id for m in MILESTONES} | {e.id for e in EVENTS} <= set(data["badges"][lang]), lang


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_templates_fill_all_placeholders(tmp_path):
    script = I18N.read_text(encoding="utf-8") + """
;const bad = [];
for (const [lang, tips] of Object.entries(I18N_TIPS)) for (const [id, tpl] of Object.entries(tips)) {
  LANG = lang;
  const params = {}; (tpl.match(/\\{(\\w+)\\}/g) || []).forEach((m) => params[m.slice(1, -1)] = 1);
  const out = tTip({id, text: "x", p: params});
  if (/\\{\\w+\\}/.test(out)) bad.push(lang + ":" + id);
}
console.log(JSON.stringify(bad));"""
    out = run_node(tmp_path, script)
    assert json.loads(out) == []
