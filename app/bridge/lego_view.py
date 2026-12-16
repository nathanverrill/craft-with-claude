"""A LEGO model as a viewer shows it: real parts, studs, lighting (`bridge lego-view`).

    python3 -m bridge lego-view app/out/<name>.ldr [--port 8770]

Serves, on this computer only (127.0.0.1), a page that renders the model with three.js's
LDraw loader from a local LDraw parts library: BrickLink Studio's (`/Applications/Studio 2.0/ldraw`)
by default, or the folder in LDRAW_DIR. Open the printed address in a browser; `?view=front`,
`?view=side`, `?view=top` or `?view=iso` (the default) set the camera, and `?spin=1` turns it.
The page sets `window.renderDone` when the model is drawn, for screenshots.
"""
import http.server
import os
import socketserver
import urllib.parse
from pathlib import Path

LDRAW = Path(os.environ.get("LDRAW_DIR") or "/Applications/Studio 2.0/ldraw")

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>{title}</title>
<style>html,body{{margin:0;height:100%;background:#e9ecf1;overflow:hidden;font:14px system-ui}}
#msg{{position:fixed;left:12px;bottom:10px;color:#556}}</style>
<script type="importmap">{{"imports":{{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
"three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}}}</script></head>
<body><div id="msg">Loading parts...</div><script type="module">
import * as THREE from 'three';
import {{ LDrawLoader }} from 'three/addons/loaders/LDrawLoader.js';
import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';
import {{ RoomEnvironment }} from 'three/addons/environments/RoomEnvironment.js';
const q = new URLSearchParams(location.search), view = q.get('view') || 'iso';
const r = new THREE.WebGLRenderer({{antialias: true, preserveDrawingBuffer: true}});
r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.setSize(innerWidth, innerHeight);
r.toneMapping = THREE.ACESFilmicToneMapping; r.shadowMap.enabled = true; document.body.appendChild(r.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xe9ecf1);
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
const sun = new THREE.DirectionalLight(0xffffff, 2.2); sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); scene.add(sun);
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 1, 1e6);
const ctl = new OrbitControls(cam, r.domElement);
const loader = new LDrawLoader(); loader.setPartsLibraryPath('/ldraw/');
await loader.preloadMaterials('/ldraw/LDConfig.ldr');
loader.load('/model/{model}', g => {{
  g.rotation.x = Math.PI; g.traverse(o => {{ if (o.isMesh) {{ o.castShadow = o.receiveShadow = true; }} }});
  scene.add(g);
  const box = new THREE.Box3().setFromObject(g), c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
  const d = Math.max(s.x, s.y, s.z) * 1.9;
  const dirs = {{iso: [1, 0.85, 1.25], front: [0, 0.25, 1], side: [1, 0.25, 0], top: [0, 1, 0.001]}};
  const v = new THREE.Vector3(...(dirs[view] || dirs.iso)).normalize().multiplyScalar(d);
  cam.position.copy(c).add(v); ctl.target.copy(c); ctl.update();
  sun.position.copy(c).add(new THREE.Vector3(-0.6, 1, 0.5).multiplyScalar(d));
  sun.target.position.copy(c); scene.add(sun.target);
  const sc = sun.shadow.camera, e = Math.max(s.x, s.z) * 0.8; sc.left = sc.bottom = -e; sc.right = sc.top = e; sc.far = d * 4; sc.updateProjectionMatrix();
  document.getElementById('msg').textContent = '{title}';
  const spin = q.get('spin'); ctl.autoRotate = !!spin;
  (function loop() {{ ctl.update(); r.render(scene, cam); requestAnimationFrame(loop); }})();
  setTimeout(() => window.renderDone = true, 800);
}}, undefined, e => document.getElementById('msg').textContent = 'Could not load: ' + e);
</script></body></html>"""


def serve(model: Path, port: int = 8770) -> None:
    if not LDRAW.exists():
        raise SystemExit(f"No LDraw parts library at {LDRAW}: install BrickLink Studio or set LDRAW_DIR")
    model = model.resolve()
    page = PAGE.format(title=model.stem, model=urllib.parse.quote(model.name)).encode()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def translate_path(self, path):
            path = urllib.parse.unquote(urllib.parse.urlparse(path).path)
            if path.startswith("/ldraw/"):
                return str(LDRAW / path[len("/ldraw/"):])
            if path.startswith("/model/"):
                return str(model.parent / Path(path[len("/model/"):]).name)
            return ""

        def do_GET(self):
            if urllib.parse.urlparse(self.path).path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(page)
                return
            p = self.translate_path(self.path)
            if not p or not os.path.isfile(p):
                # LDraw loaders try several folders for each part: answer the misses quietly
                self.send_response(404)
                self.end_headers()
                return
            super().do_GET()

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler) as httpd:
        print(f"Viewing {model.name} at http://127.0.0.1:{port}/  (?view=front|side|top|iso, ?spin=1); Ctrl-C to stop",
              flush=True)
        httpd.serve_forever()


def cmd_lego_view(args) -> None:
    serve(Path(args.file), args.port)
