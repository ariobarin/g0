"""Cache the public G0 Studio Explorer assets used by the local P300 build."""

import base64
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / "_cache"
SITE = "https://g0.ariobarin.com"


def asset(path):
    if not re.fullmatch(r"/[a-zA-Z0-9_./-]+(?:\?v=\d+)?", path) or ".." in path or "//" in path:
        raise ValueError(path)
    target = CACHE / path.split("?")[0].lstrip("/")
    if target.is_file():
        return target.read_bytes()
    with urlopen(
        Request(SITE + path, headers={"User-Agent": "G0-Explorer/1.0 (local CAD viewer)"}), timeout=40
    ) as reply:
        blob = reply.read()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(blob)
    return blob


def fetch():
    d = json.loads(asset("/assets/data/site_data.json?v=8"))
    paths = [
        "/studio/index.html",
        "/studio/styles.css?v=4",
        "/studio/viewer.js?v=4",
        "/studio/explorer.js?v=3",
        "/studio/lib.js?v=5",
        "/fonts.css?v=3",
        "/assets/fonts/inter.woff2",
        "/assets/fonts/jetbrains-mono.woff2",
        d["poster"],
    ]
    paths.extend(d["modelBase"] + s["file"] for s in d["subsystems"])
    paths.extend(
        "/vendor/three/" + name
        for name in [
            "three.module.min.js",
            "controls/OrbitControls.js",
            "loaders/GLTFLoader.js",
            "libs/meshopt_decoder.module.js",
            "environments/RoomEnvironment.js",
            "utils/BufferGeometryUtils.js",
        ]
    )
    with ThreadPoolExecutor(max_workers=5) as pool:
        for path, result in zip(paths, pool.map(asset, paths)):
            if not result:
                raise ValueError(path)
    return d


def uri(blob, mime):
    return "data:" + mime + ";base64," + base64.b64encode(blob).decode("ascii")


def module(code):
    return uri(code.encode(), "text/javascript")


def build():
    data = fetch()
    # Load Studio from the local cache. Part cards and release files retain their public links.
    motion = json.loads((HERE.parents[1] / "cad/exports/wired/motion.json").read_text(encoding="utf-8"))
    # Add hardware absent from the cached release meshes to the searchable
    # mechanical tree, including isolation, explosion and visibility.
    by_name = {p["name"]: p for p in data["parts"]}
    for mesh in motion["mounts"]:
        name = mesh["name"]
        if not name.startswith(("front_tensioner_nut_", "klicky_probe_screw_")):
            continue
        mesh["mechanical"] = True
        gantry = name.startswith("front_")
        key = "XY_Gantry" if gantry else "Toolhead"
        if name not in by_name:
            part = dict(name=name, sub=key, mat="steel", printed=False, bom="FAS-08" if gantry else "FAS-28", step="—")
            data["parts"].append(part)
            by_name[name] = part
            next(s for s in data["subsystems"] if s["key"] == key)["parts"] += 1
    for name, mesh in {**motion["replacements"], "toolhead_backplate": motion["plate"],
                       **{m["name"]: m for m in motion["mounts"] if m.get("mechanical")}}.items():
        coords = [mesh["xyz"][i::3] for i in range(3)]
        by_name[name]["size"] = [round(max(v) - min(v), 2) for v in coords]
    for sub in data["subsystems"]:
        sub["file"] = uri(asset(data["modelBase"] + sub["file"]), "model/gltf-binary")
    data["modelBase"] = ""
    data["poster"] = uri(asset(data["poster"]), "image/webp")
    for item in data["downloads"]:
        if item["path"].startswith("/"):
            item["path"] = SITE + item["path"]

    def source(name):
        return (CACHE / name).read_text(encoding="utf-8")

    imports = {}
    for file in sorted((CACHE / "vendor/three").rglob("*.js")):
        key = (
            "three"
            if file.name == "three.module.min.js"
            else "three/addons/" + file.relative_to(CACHE / "vendor/three").as_posix()
        )
        imports[key] = module(
            file.read_text(encoding="utf-8").replace(
                "../utils/BufferGeometryUtils.js", "three/addons/utils/BufferGeometryUtils.js"
            )
        )
    imports["g0-lib"] = module(source("studio/lib.js"))
    imports["g0-flex"] = module((HERE / "flex.mjs").read_text(encoding="utf-8"))
    imports["g0-motion"] = module((HERE / "motion.js").read_text(encoding="utf-8"))
    viewer = source("studio/viewer.js")
    marker = "  scene.updateMatrixWorld(true);"
    if marker not in viewer:
        raise RuntimeError("Studio scene initialization changed")
    viewer = viewer.replace(marker, """  for(const record of data.motion.mounts.filter(m=>m.mechanical)) {
    if(meshes.some(m=>m.userData.part.name===record.name)) continue;
    const part=info.get(record.name), group=subs.get(part.sub);
    const o=new THREE.Mesh(cadMesh(record),new THREE.MeshStandardMaterial({color:0x95a4b3,metalness:.55,roughness:.4}));
    o.userData={part,home:o.position.clone(),offset:group.userData.offset.clone()};
    o.castShadow=o.receiveShadow=true;
    group.add(o);
    meshes.push(o);
  }
""" + marker, 1)
    viewer = viewer.replace("faded = only &&", "faded = tracing || only &&")
    viewer = viewer.replace("edgesOn && !(only", "edgesOn && !tracing && !(only")
    viewer = viewer.replace("^(leadscrew|", "^(belt_[ab]_|leadscrew|")
    viewer = viewer.replace("0.18", "0.155").replace("0xffffff, 1.1", "0xc5ecff, 1.55")
    viewer = viewer.replace("canvas.style.touchAction = 'pan-y'", "canvas.style.touchAction = 'none'")
    anchor = "  const mats = () =>"
    if viewer.count(anchor) != 1:
        raise RuntimeError("Studio viewer changed. Review the motion integration before rebuilding.")
    viewer = viewer.replace("let explode = 0,", "let tracing = false, explode = 0,")
    install = """  const syncMotion = installMotion({ canvas, camera, controls, renderer, scene, meshes, subs, ray, hit, select,
    cursor: fn => { const original = onHover; onHover = (p,e) => { fn(p); original?.(p,e); }; },
    frame: (lo,hi,dir) => {
      const pts=[];
      for(let i=0;i<8;i++) pts.push(cad(...lo.map((v,j)=>(i & (1<<j)) ? hi[j] : v)).multiplyScalar(MM));
      moveTo(fit(pts,cad(...dir),0.21));
    },
    trace: on => { tracing = on; for (const m of meshes) paint(m); renderer.shadowMap.needsUpdate = true; invalidate(); },
    invalidate, onHover, isolated: () => only, exploded: () => explode,
    pause: () => { tween = null; hoverEvt = null; onHover?.(null); } }, data.motion);
"""
    for marker in (
        "    const pts1 = bounds();",
        "    g.userData.on = g.visible = on;",
        "    only = names ? new Set(names) : null;",
    ):
        if viewer.count(marker) != 1:
            raise RuntimeError(f"Studio hook missing: {marker}")
        viewer = viewer.replace(marker, marker + "\n    syncMotion();")
    imports["g0-viewer"] = module(
        "import { installMotion, cadMesh } from 'g0-motion';\n" + viewer.replace(anchor, install + anchor)
    )
    explorer = source("studio/explorer.js").replace("./lib.js", "g0-lib").replace("./viewer.js", "g0-viewer")
    explorer = explorer.replace('href="#${D.id}/parts/', 'href="' + SITE + "/studio/#${D.id}/parts/")
    imports["g0-explorer"] = module(explorer)
    fonts = source("fonts.css")
    for name in ("inter", "jetbrains-mono"):
        path = f"/assets/fonts/{name}.woff2"
        fonts = fonts.replace(path, uri(asset(path), "font/woff2"))
    header = f"""<div class="mast">
    <div class="brand"><svg width="30" height="30" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round">
    <path d="M16 2 29 9v14l-13 7-13-7V9zM3 9l13 7 13-7M16 16v14M9.5 5.5l13 7v7"/></svg>
    G0 <span>Studio</span></div>
    <div class="machine">G0-300 <span>CoreXY</span></div>
    <div class="local" title="Unverified heater protection. Keep unpowered.">Build on hold</div>
    <a href="{SITE}/studio/#p300/explorer" target="_blank" rel="noopener">Open Studio ↗</a></div>"""
    data["motion"] = motion
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>G0-300 · Motion explorer</title>
<style>{fonts}{source("studio/styles.css")}{(HERE / "motion.css").read_text(encoding="utf-8")}</style>
<script type="importmap">{json.dumps({"imports": imports})}</script></head>
<body class="app">{header}<main id="main"><div class="view explorer"></div></main>
<script type="module">
import {{ initExplorer }} from 'g0-explorer';
const data = {payload};
const app = initExplorer(document.querySelector('.explorer'), data);
app.enter();
</script></body></html>"""
    out = HERE.parents[1] / "cad/exports/wired/P300_Explorer.html"
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    build()
