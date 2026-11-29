import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from flare.achievements import BADGES

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "flare" / "web" / "i18n.js"
COACHING = ROOT / "flare" / "coaching.py"


def tip_ids():
    """The template id is the third argument of every _tip(...) call in coaching.py."""
    import ast
    tree = ast.parse(COACHING.read_text(encoding="utf-8"))
    return {n.args[2].value for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_tip" and len(n.args) >= 3}


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_every_tip_and_badge_is_translated():
    script = I18N.read_text(encoding="utf-8") + """
;console.log(JSON.stringify({tips: Object.fromEntries(Object.entries(I18N_TIPS).map(([k, v]) => [k, Object.keys(v)])),
  badges: Object.fromEntries(Object.entries(I18N_BADGES).map(([k, v]) => [k, Object.keys(v)])),
  langs: Object.keys(FLARE_LANGS)}));"""
    out = subprocess.run(["node", "-e", "global.navigator={language:'en'};global.document={documentElement:{}};" + script],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    data = json.loads(out)
    assert data["langs"] == ["en", "de", "fr", "es"]
    ids = tip_ids()
    assert len(ids) == 33
    for lang in ("de", "fr", "es"):
        assert ids <= set(data["tips"][lang]), (lang, ids - set(data["tips"][lang]))
        assert {b.id for b in BADGES} <= set(data["badges"][lang]), lang


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_templates_fill_all_placeholders():
    script = I18N.read_text(encoding="utf-8") + """
;const bad = [];
for (const [lang, tips] of Object.entries(I18N_TIPS)) for (const [id, tpl] of Object.entries(tips)) {
  LANG = lang;
  const params = {}; (tpl.match(/\\{(\\w+)\\}/g) || []).forEach((m) => params[m.slice(1, -1)] = 1);
  const out = tTip({id, text: "x", p: params});
  if (/\\{\\w+\\}/.test(out)) bad.push(lang + ":" + id);
}
console.log(JSON.stringify(bad));"""
    out = subprocess.run(["node", "-e", "global.navigator={language:'en'};global.document={documentElement:{}};" + script],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == []
