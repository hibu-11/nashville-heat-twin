"""
【中文】把 v2 页面组装到 site/v2/（不改动原有页面）：地图页（数据仍读 ../data/，去掉机场距平、透析、养老院图层）、
结果页、逐时浏览页、关系图谱。发布时把 site/v2/ 整个目录放到网站根目录下即可。
    .venv/bin/python scripts/build_v2_site.py

Assembles the v2 pages into site/v2/ without touching the original pages. The map reuses ../data/.
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE, OUT = ROOT / "site", ROOT / "site/v2"
DROP_LAYERS = ("airport", "Dialysis", "Nursing")   # not part of the v2 core / no airport data


def main():
    (OUT / "js").mkdir(parents=True, exist_ok=True)
    (OUT / "architecture").mkdir(parents=True, exist_ok=True)
    idx = (SITE / "index.html").read_text(encoding="utf-8")
    for a, b in [('href="vendor/', 'href="../vendor/'), ('src="vendor/', 'src="../vendor/'), ('href="css/', 'href="../css/'),
                 ('<a class="link-btn" href="cascade.html">Cascade model</a>', '<a class="link-btn" href="explorer.html">Hourly explorer</a>'),
                 ('<a class="link-btn" href="architecture/relation-atlas.html">Architecture</a>',
                  '<a class="link-btn" href="architecture/relation-atlas-en.html">Architecture</a>'),
                 ("time to care · historical prototype", "time to care · v2 core · historical prototype")]:
        assert a in idx, a
        idx = idx.replace(a, b)
    (OUT / "index.html").write_text(idx, encoding="utf-8")
    js = (SITE / "js/app.js").read_text(encoding="utf-8")
    a = 'const DATA = "data/";'
    assert js.count(a) == 1
    js = js.replace(a, 'const DATA = "../data/";')
    a = "  state.layers = [ONLINE_BASEMAP, ...(manifest?.layers ?? [])];"
    assert js.count(a) == 1
    js = js.replace(a, "  state.layers = [ONLINE_BASEMAP, ...(manifest?.layers ?? []).filter((l) => !/"
                    + "|".join(DROP_LAYERS) + "/.test(l.title || \"\"))];   // v2: layers outside the core")
    (OUT / "js/app.js").write_text(js, encoding="utf-8")
    for f in ("results.html", "explorer.html"):
        shutil.copy2(SITE / f, OUT / f)
    for f in ("relation-atlas.html", "relation-atlas-en.html"):
        shutil.copy2(SITE / "architecture" / f, OUT / "architecture" / f)
    print("wrote site/v2/ (index, js/app.js, results, explorer, architecture)")


if __name__ == "__main__":
    main()
