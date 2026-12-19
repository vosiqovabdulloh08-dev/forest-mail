import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import MODELS from './models.js';
import * as fx from './fx.js';
import { sound } from './sound.js';

const $ = (id) => document.getElementById(id);
const { clamp, lerp, smoothstep, damp } = THREE.MathUtils;
const TAU = Math.PI * 2;
const V = (x, y, z) => new THREE.Vector3(x, y, z);
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
const angle = (a) => Math.atan2(Math.sin(a), Math.cos(a));

// ---------- мир: один и тот же для обеих версий
const WORLD = 92, CAMP = 8.6, TOTAL = 6;
const hills = (x, z) => Math.sin(x * .045 + 1) * Math.cos(z * .038) * 2.6 + Math.sin(x * .11 + z * .07) * .7 + Math.cos(z * .13 - x * .05) * .5;
function height(x, z) {
  const r = Math.hypot(x, z);
  return hills(x, z) * smoothstep(r, 11, 30) + smoothstep(r, 84, 125) * 17;
}
const loop = new THREE.CatmullRomCurve3(Array.from({ length: 14 }, (_, i) => {
  const a = i / 14 * TAU, r = 50 + Math.sin(a * 3 + 1) * 13 + Math.cos(a * 5) * 5;
  return V(Math.sin(a) * r, 0, Math.cos(a) * r);
}), true);
const road = loop.getSpacedPoints(260);
const gate = loop.getPoint(0);
for (let i = 0; i <= 40; i++) road.push(V(Math.sin(i / 40 * Math.PI) * 4, 0, lerp(7, gate.z, i / 40)));
const roadDist = (x, z) => Math.sqrt(road.reduce((m, p) => Math.min(m, (p.x - x) ** 2 + (p.z - z) ** 2), 1e9));

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
document.body.prepend(renderer.domElement);
const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xe8b690, 45, 150);
const camera = new THREE.PerspectiveCamera(55, 1, .1, 600);
const SUN = V(-.62, .42, -.5).normalize();

const sky = new THREE.Mesh(new THREE.SphereGeometry(400, 32, 20), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { sun: { value: SUN }, t: { value: 0 } },
  vertexShader: 'varying vec3 d; void main(){ d=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  fragmentShader: `varying vec3 d; uniform vec3 sun; uniform float t;
  float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
  float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
  void main(){ vec3 v=normalize(d); float y=max(v.y,0.); float s=max(dot(v,sun),0.);
  vec3 c=mix(vec3(.82,.47,.28),vec3(.30,.47,.66),smoothstep(0.,.5,y)); c+=vec3(1.,.55,.2)*(pow(s,9.)*.4+pow(s,90.)*.8)+vec3(3.,2.2,1.2)*smoothstep(.9985,.9992,s);
  vec2 q=v.xz/(y+.16)*1.5+t*.006; float k=n(q)*.55+n(q*2.3)*.3+n(q*5.)*.15; k=smoothstep(.5,.68,k)*smoothstep(.02,.2,y);
  c=mix(c,vec3(1.,.74,.55)+s*.3,k*.75); gl_FragColor=vec4(c,1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  }`,
}));
const skyScene = new THREE.Scene();
skyScene.add(sky);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(skyScene, 0, .1, 600).texture;
scene.environmentIntensity = .45;
scene.add(sky);
scene.add(new THREE.HemisphereLight(0xbcd3ff, 0x6b5a35, 1));
const sun = new THREE.DirectionalLight(0xffd09a, 3.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -38, right: 38, top: 38, bottom: -38, near: 1, far: 170 });
sun.shadow.bias = -.0006; sun.shadow.normalBias = .05;
scene.add(sun, sun.target);

{ // земля: трава, тропа, утоптанный лагерь
  const g = new THREE.PlaneGeometry(260, 260, 260, 260).rotateX(-Math.PI / 2);
  const p = g.attributes.position, col = new Float32Array(p.count * 3);
  const A = new THREE.Color(0x59782f), B = new THREE.Color(0x86984a), D = new THREE.Color(0x9c7446), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i), r = Math.hypot(x, z);
    p.setY(i, height(x, z));
    c.copy(A).lerp(B, .5 + .5 * Math.sin(x * .21 + Math.sin(z * .17) * 2) * Math.cos(z * .19));
    const d = r < WORLD + 10 ? roadDist(x, z) : 99;
    c.lerp(D, Math.max(1 - smoothstep(d, 1.3, 2.9), 1 - smoothstep(r, 5.5, 8)));
    c.toArray(col, i * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1 }));
  m.receiveShadow = true;
  scene.add(m);
}

// ---------- расстановка: те же точки для обеих версий
const colliders = [{ x: 0, z: 0, r: 5.4 }];
const spots = { tree_a: [], tree_b: [], bush: [], rock: [], grass: [] };
const put = (k, x, z, s, sink = 0) => spots[k].push(new THREE.Matrix4().compose(V(x, height(x, z) - sink, z), new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), rnd() * TAU), V(s, s * (.9 + rnd() * .2), s)));
const scatter = (n, r0, r1, gap, road0, fn) => {
  for (let i = 0, t = 0; i < n && t < n * 30; t++) {
    const a = rnd() * TAU, r = Math.sqrt(lerp(r0 * r0, r1 * r1, rnd())), x = Math.sin(a) * r, z = Math.cos(a) * r;
    if (roadDist(x, z) < road0 || colliders.some((c) => (c.x - x) ** 2 + (c.z - z) ** 2 < (gap + c.r) ** 2)) continue;
    fn(x, z); i++;
  }
};
const parcelSpots = Array.from({ length: TOTAL }, (_, i) => {
  const u = (i + .55) / TOTAL, p = loop.getPointAt(u), t = loop.getTangentAt(u), side = i % 2 ? 1 : -1, off = 11 + i * 1.5;
  return V(p.x + t.z * off * side, 0, p.z - t.x * off * side);
});
parcelSpots.forEach((p) => { p.y = height(p.x, p.z); colliders.push({ x: p.x, z: p.z, r: 4, ghost: true }); });
scatter(330, 15, 98, 2.1, 4.2, (x, z) => { const s = .8 + rnd() * .55; put(rnd() < .58 ? 'tree_a' : 'tree_b', x, z, s, .1); colliders.push({ x, z, r: .55 * s }); });
scatter(110, 98, 118, 2.6, 4.2, (x, z) => put(rnd() < .7 ? 'tree_a' : 'tree_b', x, z, 1 + rnd() * .6, .2));
scatter(60, 14, 90, 1.3, 3.6, (x, z) => { const s = .6 + rnd() * .8; put('rock', x, z, s, .1); colliders.push({ x, z, r: .75 * s }); });
scatter(150, 11, 92, .5, 2.9, (x, z) => put('bush', x, z, .7 + rnd() * .7, .05));
{ const solid = colliders.filter((c) => !c.ghost); colliders.length = 0; colliders.push(...solid); }
for (let i = 0; i < 32000; i++) {
  const a = rnd() * TAU, r = Math.sqrt(lerp(7.4 ** 2, 88 ** 2, rnd())), x = Math.sin(a) * r, z = Math.cos(a) * r;
  if (roadDist(x, z) > 1.9 + rnd() * .8) put('grass', x, z, .75 + rnd() * .7);
}

// ---------- модели
const time = { value: 0 }, near = { value: 9 }, cut = { value: 0 };
function windy(m, kind, ghost = false) {
  m = m.clone();
  const tree = kind.startsWith('tree');
  m.onBeforeCompile = (s) => {
    s.uniforms.uT = time; s.uniforms.uN = near; s.uniforms.uC = cut;
    s.vertexShader = 'uniform float uT; varying float vTree;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      #ifdef USE_INSTANCING
      vTree = -(modelViewMatrix * instanceMatrix * vec4(0.,2.5,0.,1.)).z; // одно расстояние на всё дерево: тает целиком
      { float h=max(transformed.y,0.); float a=uT*${tree ? '1.1' : '1.9'}+instanceMatrix[3].x*.25+instanceMatrix[3].z*.18;
        float k=${tree ? 'h*h*.0022' : kind === 'bush' ? 'h*h*.03' : 'h*h*.55'}; transformed.x+=sin(a)*k; transformed.z+=cos(a*.8)*k*.7; }
      #endif`);
    // дерево ближе 9 м рисует не обычный материал, а прозрачный ghost
    if (tree) s.fragmentShader = 'uniform float uN, uC; varying float vTree;\n' + s.fragmentShader.replace('void main() {', `void main() {
      if(vViewPosition.z < uC) discard;
      ${ghost ? 'float fade=smoothstep(4.5,9.,vTree); if(vTree >= uN || fade < .02) discard;' : 'if(vTree < uN) discard;'}`);
    if (ghost) s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.a *= fade;');
  };
  m.customProgramCacheKey = () => kind + ghost;
  if (ghost) m.transparent = m.depthWrite = true;
  return m;
}
function flat(root) { // все части модели, сгруппированные по материалу
  root.updateMatrixWorld(true);
  const by = new Map();
  root.traverse((o) => {
    if (!o.isMesh) return;
    if (!by.has(o.material)) by.set(o.material, []);
    by.get(o.material).push(o.geometry.clone().applyMatrix4(o.matrixWorld));
  });
  return [...by].flatMap(([m, gs]) => {
    const one = gs.length > 1 ? mergeGeometries(gs) : gs[0];
    return one ? [[m, one]] : gs.map((g) => [m, g]);
  });
}
const ghosts = [];
function instanced(root, kind, list) {
  const group = new THREE.Group(), cells = new Map(), tree = kind.startsWith('tree');
  for (const m of list) { // клетки по 32 м: видеокарта пропускает то, что за кадром
    const k = Math.floor(m.elements[12] / 32) + ',' + Math.floor(m.elements[14] / 32);
    if (!cells.has(k)) cells.set(k, []);
    cells.get(k).push(m);
  }
  for (const [mat, geo] of flat(root)) {
    const material = kind === 'rock' ? mat : windy(mat, kind);
    // сначала только глубина, потом цвет: иначе сквозь листья видны внутренности кроны
    const fades = tree ? [windy(mat, kind, true), windy(mat, kind, true)] : [];
    if (tree) fades[0].colorWrite = false;
    for (const ms of cells.values()) {
      const im = new THREE.InstancedMesh(geo, material, ms.length);
      ms.forEach((m, i) => im.setMatrixAt(i, m));
      im.computeBoundingSphere();
      im.userData.all = kind === 'grass' ? ms.length : 0;
      im.castShadow = kind !== 'grass'; im.receiveShadow = true;
      group.add(im);
      fades.forEach((f, i) => {
        const g = new THREE.InstancedMesh(geo, f, ms.length);
        g.instanceMatrix = im.instanceMatrix; g.boundingSphere = im.boundingSphere;
        g.receiveShadow = true; g.renderOrder = 1 + i;
        ghosts.push(g); group.add(g);
      });
    }
  }
  return group;
}
const shadows = (o) => o.traverse((m) => { if (m.isMesh) m.castShadow = m.receiveShadow = true; });
const loader = new GLTFLoader();

async function makeSkin(files) {
  const G = {};
  await Promise.all(Object.entries(files).map(async ([k, b]) => { G[k] = (await loader.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), '')).scene; }));
  const root = new THREE.Group(), part = (o, n) => o.getObjectByName(n) ?? new THREE.Object3D();
  for (const k in spots) root.add(instanced(G[k], k, spots[k]));
  for (const k of ['truck', 'beast', 'ranger', 'parcel', 'camp']) shadows(G[k]);
  root.add(G.camp, G.truck, G.beast, G.ranger);
  const truck = { o: G.truck, body: part(G.truck, 'Body'), w: ['FL', 'FR', 'RL', 'RR'].map((n) => part(G.truck, 'Wheel_' + n)) };
  truck.y0 = truck.body.position.y;
  truck.w.forEach((w) => { w.rotation.order = 'YXZ'; });
  truck.radius = truck.w.map((w) => w.position.y || .46);
  G.truck.updateMatrixWorld(true);
  const ray = new THREE.Raycaster(), load = new THREE.Group();
  for (let i = 0; i < TOTAL; i++) { // пол кузова ищем лучом: у каждой версии он на своей высоте
    const x = i % 2 ? .3 : -.3, z = -.72 - Math.floor(i / 2) * .44;
    ray.set(V(x, 5, z), V(0, -1, 0));
    const y = ray.intersectObject(G.truck, true)[0]?.point.y ?? .9, p = G.parcel.clone();
    p.position.set(x, Math.min(y, 1.5) - truck.y0, z); p.scale.setScalar(.72); p.rotation.y = (i * 1.3 % .4) - .2; p.visible = false;
    load.add(p);
  }
  truck.body.add(load);
  const parcels = parcelSpots.map((p) => { const o = G.parcel.clone(); o.position.copy(p); o.scale.setScalar(1.5); root.add(o); return o; });
  const beast = { o: G.beast, body: part(G.beast, 'Body'), head: part(G.beast, 'Head'), tail: part(G.beast, 'Tail'), legs: ['FL', 'BR', 'FR', 'BL'].map((n) => part(G.beast, 'Leg_' + n)) };
  beast.y0 = beast.body.position.y;
  const arm = part(G.ranger, 'Arm_R');
  G.ranger.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(arm), mid = (box.min.y + box.max.y) / 2 - arm.getWorldPosition(V()).y;
  const fire = fx.createFire(THREE), dust = fx.createDust(THREE);
  fire.group.position.y = .06;
  root.add(fire.group, dust.group);
  scene.add(root);
  return { root, ranger: G.ranger, truck, load, parcels, beast, arm, armUp: mid > 0, fire, dust };
}

// ---------- состояние игры
const K = {}, S = { on: false, show: -1 };
let skins, time0 = 0;
const car = { x: 0, z: 17, h: 0, v: 0, steer: 0, roll: 0, pitch: 0, y: 0, lean: 0, nod: 0 };
const wolf = { x: 0, z: -60, h: 0, v: 0, st: 'roam', t: 0, goal: V(0, 0, -60), ph: 0 };
const cam = { p: V(0, 8, 30), l: V(0, 1, 0), shake: 0, stop: 0 };
const ring = new THREE.Mesh(new THREE.TorusGeometry(1.5, .06, 8, 40).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffd27a }));
const rings = parcelSpots.map((p) => { const r = ring.clone(); r.position.copy(p).y += .25; scene.add(r); return r; });

const left = () => parcelSpots.map((p, i) => i).filter((i) => !S.got[i]);
const count = () => S.got.filter(Boolean).length;
function reset() {
  Object.assign(car, { x: 0, z: 15, h: 0, v: 0, steer: 0, y: height(0, 15) });
  Object.assign(wolf, { x: 0, z: -58, h: 0, st: 'roam', t: 0 });
  Object.assign(S, { got: Array(TOTAL).fill(false), hp: 3, safe: 0, horn: 0, over: false });
  time0 = 0; cam.p.set(0, 6, 5);
  hud();
}
function hud() {
  $('cnt').textContent = `Посылки ${count()} / ${TOTAL}`;
  $('hearts').textContent = '♥'.repeat(S.hp) + '♡'.repeat(3 - S.hp);
  $('hint').textContent = count() < TOTAL ? 'Собери посылки, берегись зверя' : 'Вези посылки леснику, к костру!';
  rings.forEach((r, i) => { r.visible = !S.got[i]; });
  skins?.forEach((s) => { s.parcels.forEach((p, i) => { p.visible = !S.got[i]; }); s.load.children.forEach((p, i) => { p.visible = i < count(); }); });
}
let toastT;
function toast(s, ms = 1700) { $('toast').textContent = s; $('toast').style.opacity = 1; clearTimeout(toastT); toastT = setTimeout(() => { $('toast').style.opacity = 0; }, ms); }
function flash() { $('flash').animate([{ opacity: .45 }, { opacity: 0 }], 450); }

function finish(win) {
  S.on = false; S.over = true;
  const t = Math.round(time0), fmt = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  let best = t;
  try { best = Math.min(t, +localStorage.mailBest || t); if (win) localStorage.mailBest = best; } catch { /* рекорд не сохранится, игра работает */ }
  $('mt').textContent = win ? 'Почта доставлена!' : 'Зверь победил';
  $('mp').textContent = win ? `Все 6 посылок у лесника. Время ${fmt(t)}, рекорд ${fmt(best)}.` : `Посылок собрано: ${count()} из ${TOTAL}. Гуди пробелом, когда зверь рядом: он боится гудка.`;
  $('go').textContent = 'Ещё раз'; $('menu').style.display = 'grid'; $('go').focus();
  toast('', 0); keysText(); sound.play(win ? 'win' : 'lose');
}
function start() { sound.start(); reset(); S.on = true; S.show = -1; $('menu').style.display = 'none'; document.activeElement?.blur(); keysText(); }

// ---------- шаг игры
function push(o, r) { // не пускаем в деревья, камни и лагерь
  let hit = 0;
  for (const c of colliders) {
    const dx = o.x - c.x, dz = o.z - c.z, d = Math.hypot(dx, dz), m = c.r + r;
    if (d < m && d > 1e-4) { o.x += dx / d * (m - d); o.z += dz / d * (m - d); hit = Math.max(hit, Math.abs((Math.sin(car.h) * dx + Math.cos(car.h) * dz) / d)); }
  }
  return hit;
}
function drive(dt) {
  const gas = (K.KeyW || K.ArrowUp ? 1 : 0) - (K.KeyS || K.ArrowDown ? 1 : 0), turn = (K.KeyA || K.ArrowLeft ? 1 : 0) - (K.KeyD || K.ArrowRight ? 1 : 0);
  const off = roadDist(car.x, car.z) > 3, max = off ? 12.5 : 16;
  if (gas > 0) car.v += (car.v < 0 ? 24 : 10) * dt; else if (gas < 0) car.v -= (car.v > 0 ? 24 : 7) * dt; else car.v = damp(car.v, 0, .9, dt);
  if (car.v > max) car.v = damp(car.v, max, 2.5, dt);
  car.v = Math.max(car.v, -5);
  car.steer = damp(car.steer, turn, 8, dt);
  const yaw = car.steer * clamp(car.v / 5, -1, 1) * (2.1 - Math.abs(car.v) * .045);
  car.h += yaw * dt;
  car.x += Math.sin(car.h) * car.v * dt; car.z += Math.cos(car.h) * car.v * dt;
  for (const s of [1.1, -1.1]) {
    const q = { x: car.x + Math.sin(car.h) * s, z: car.z + Math.cos(car.h) * s }, x = q.x, z = q.z, hit = push(q, .95);
    car.x += q.x - x; car.z += q.z - z;
    if (hit > .35 && Math.abs(car.v) > 3) { if (Math.abs(car.v) > 6) { cam.shake = Math.max(cam.shake, .4); sound.play('bump'); } car.v *= 1 - hit * .8; }
  }
  const r = Math.hypot(car.x, car.z);
  if (r > WORLD) { car.x *= WORLD / r; car.z *= WORLD / r; car.v *= .95; }
  const at = (s, k) => height(car.x + Math.sin(car.h) * s + Math.cos(car.h) * k, car.z + Math.cos(car.h) * s - Math.sin(car.h) * k);
  const f = at(1.2, 0), b = at(-1.2, 0), l = at(0, .8), q = at(0, -.8);
  car.y = damp(car.y, (f + b + l + q) / 4, 18, dt);
  car.pitch = damp(car.pitch, Math.atan2(b - f, 2.4), 10, dt);
  car.roll = damp(car.roll, Math.atan2(l - q, 1.6), 10, dt);
  car.lean = damp(car.lean, yaw * car.v * .006, 6, dt);
  car.nod = damp(car.nod, -gas * .03, 5, dt);
  if (Math.abs(car.v) > 3 && rnd() < dt * Math.abs(car.v) * 2.4) {
    const s = rnd() < .5 ? .8 : -.8, p = V(car.x - Math.sin(car.h) * 1.4 + Math.cos(car.h) * s, car.y, car.z - Math.cos(car.h) * 1.4 - Math.sin(car.h) * s);
    skins.forEach((k) => k.dust.emit(p, clamp(Math.abs(car.v) / 14 * (off ? .55 : 1), 0, 1)));
  }
}
function hunt(dt) {
  const dx = car.x - wolf.x, dz = car.z - wolf.z, d = Math.hypot(dx, dz), atCamp = Math.hypot(car.x, car.z) < 17;
  wolf.t -= dt;
  if (wolf.st === 'flee' && wolf.t <= 0) wolf.st = 'roam';
  if (wolf.st === 'roam' && d < 38 && !atCamp) { wolf.st = 'chase'; toast('Зверь тебя заметил!'); sound.play('growl'); }
  if (wolf.st === 'chase' && (d > 52 || atCamp)) wolf.st = 'roam';
  let want, v;
  if (wolf.st === 'chase') { want = Math.atan2(dx, dz); v = 11.6 + count() * .4; }
  else if (wolf.st === 'flee') { want = Math.atan2(-dx, -dz); v = 12; }
  else {
    if (Math.hypot(wolf.goal.x - wolf.x, wolf.goal.z - wolf.z) < 5 || wolf.t < -14) { // бродит рядом с одной из посылок
      const i = left()[Math.floor(rnd() * left().length)], p = i === undefined ? V(0, 0, -50) : parcelSpots[i];
      wolf.goal.set(p.x + (rnd() - .5) * 18, 0, p.z + (rnd() - .5) * 18); wolf.t = 0;
    }
    want = Math.atan2(wolf.goal.x - wolf.x, wolf.goal.z - wolf.z); v = 4;
  }
  wolf.v = damp(wolf.v, v, 3, dt);
  wolf.h += clamp(angle(want - wolf.h), -2.6 * dt, 2.6 * dt);
  wolf.x += Math.sin(wolf.h) * wolf.v * dt; wolf.z += Math.cos(wolf.h) * wolf.v * dt;
  push(wolf, .9);
  const r = Math.hypot(wolf.x, wolf.z), k = clamp(r, 14, WORLD) / r;
  wolf.x *= k; wolf.z *= k;
  S.safe -= dt;
  if (wolf.st === 'chase' && d < 3 && S.safe <= 0) {
    S.hp--; S.safe = 3; wolf.st = 'flee'; wolf.t = 5; car.v *= .3; cam.shake = 1; cam.stop = .1;
    sound.play('hit'); flash(); hud(); toast(S.hp ? 'Зверь ударил грузовик!' : '');
    if (!S.hp) finish(false);
  }
}
function rules(dt) {
  S.horn -= dt;
  if (K.Space && S.horn <= 0) {
    S.horn = 8; sound.play('horn');
    if (Math.hypot(car.x - wolf.x, car.z - wolf.z) < 18) { wolf.st = 'flee'; wolf.t = 3.5; toast('Зверь испугался гудка!'); }
  }
  for (const i of left()) {
    const p = parcelSpots[i];
    if (Math.hypot(p.x - car.x, p.z - car.z) < 3) {
      S.got[i] = true; hud(); sound.play('pick', count()); cam.shake = Math.max(cam.shake, .15);
      for (let k = 0; k < 12; k++) skins.forEach((s) => s.dust.emit(p, 1));
      toast(count() < TOTAL ? `Посылка ${count()} из ${TOTAL}` : 'Все посылки в кузове! К костру!', 2200);
    }
  }
  if (count() === TOTAL && Math.hypot(car.x, car.z) < CAMP) finish(true);
}

// ---------- картинка
// Сцена витрины: самое свободное место на дороге, лицом к солнцу. Деревья берём те, что стоят отдельно.
const room = (x, z) => colliders.reduce((m, c) => { const d = Math.hypot(c.x - x, c.z - z); return d > .1 ? Math.min(m, d - c.r) : m; }, 99);
const lone = (list) => list.filter((m) => Math.hypot(m.elements[12], m.elements[14]) < 78).sort((a, b) => room(b.elements[12], b.elements[14]) - room(a.elements[12], a.elements[14]))[0];
const free = road.reduce((a, b) => (room(b.x, b.z) > room(a.x, a.z) ? b : a));
const stage = { x: free.x, z: free.z, y: height(free.x, free.z), h: -1.9, pitch: 0, roll: 0 };
const best = { a: lone(spots.tree_a), b: lone(spots.tree_b), bush: lone(spots.bush), rock: lone(spots.rock) };
const onStage = (up) => V(stage.x, stage.y + up, stage.z);
const above = (m, up) => V(m.elements[12], m.elements[13] + up, m.elements[14]);
const SHOWS = [
  ['Грузовик', () => onStage(1), 5.4, () => stage.h],
  ['Зверь', () => onStage(1.2), 5.4, () => stage.h],
  ['Лесник', () => onStage(1), 3, () => stage.h],
  ['Лагерь', () => V(0, .5, 0), 16],
  ['Ель', () => above(best.a, 3.4), 12],
  ['Дерево', () => above(best.b, 3.2), 12],
  ['Куст и трава', () => above(best.bush, .5), 3.6],
  ['Камень', () => above(best.rock, .5), 4.6],
  ['Посылка', () => { const p = parcelSpots[left()[0]]; return p ? V(p.x, p.y + .4, p.z) : V(car.x, car.y + 1, car.z); }, 2.6],
];
function pose(dt, t) {
  time.value = t; sky.material.uniforms.t.value = t;
  const shown = S.show >= 0;
  near.value = shown ? 0 : 9;
  cut.value = shown && SHOWS[S.show][0] === 'Лагерь' ? 7 : 0; // деревья не закрывают лагерь
  wolf.ph += dt * (shown ? 0 : S.on ? 3 + wolf.v * .85 : 2);
  const run = shown ? 0 : clamp(wolf.v / 10, .25, 1), W = S.show === 1 ? stage : wolf, C = S.show === 0 ? stage : car, wy = height(W.x, W.z), wf = height(W.x + Math.sin(W.h), W.z + Math.cos(W.h));
  for (const s of skins) {
    const T = s.truck;
    T.o.position.set(C.x, C.y, C.z); T.o.rotation.set(C.pitch, C.h, -C.roll, 'YXZ');
    T.body.rotation.z = car.lean; T.body.rotation.x = car.nod;
    T.body.position.y = T.y0 + Math.sin(t * 34) * .004 + Math.sin(t * 9 + car.x) * .0024 * Math.min(Math.abs(car.v), 8);
    T.w.forEach((w, i) => { w.rotation.x += car.v * dt / T.radius[i]; if (i < 2) w.rotation.y = car.steer * .45; });
    const B = s.beast;
    B.o.position.set(W.x, wy, W.z); B.o.rotation.set(Math.atan2(wy - wf, 1), W.h, 0, 'YXZ');
    if (S.show === 2) { s.ranger.position.set(stage.x, stage.y, stage.z); s.ranger.rotation.y = stage.h; } else { s.ranger.position.set(1.9, .05, 4.4); s.ranger.rotation.y = 0; }
    B.legs.forEach((l, i) => { l.rotation.x = Math.sin(wolf.ph + (i > 1 ? Math.PI : 0) + (i % 2) * .4) * .75 * run; });
    B.body.position.y = B.y0 + Math.abs(Math.sin(wolf.ph)) * .12 * run; B.body.rotation.x = Math.sin(wolf.ph * 2) * .05 * run;
    B.head.rotation.x = Math.sin(wolf.ph * 2 + 1) * .08 * run; B.head.rotation.y = wolf.st === 'roam' ? Math.sin(t * .9) * .35 : 0;
    B.tail.rotation.y = Math.sin(t * 3) * .3;
    s.arm.rotation.z = s.armUp ? Math.sin(t * 5) * .28 : -2.5 + Math.sin(t * 5) * .35;
    s.parcels.forEach((p, i) => { p.position.y = parcelSpots[i].y + (shown ? .02 : .35 + Math.sin(t * 2 + i) * .15); p.rotation.y = shown ? .5 : t * .8 + i; });
    s.fire.update(dt, t); s.dust.update(dt, t);
  }
  rings.forEach((r) => r.scale.setScalar(1 + Math.sin(t * 3) * .08));
  if (shown) {
    const [, f, k, face] = SHOWS[S.show], d = k, c = f(), a = (face?.() ?? 0) + .55 + Math.sin(t * .45) * .75;
    cam.l.copy(c); cam.p.set(c.x + Math.sin(a) * d, 0, c.z + Math.cos(a) * d);
    cam.p.y = Math.max(c.y + d * .33, height(cam.p.x, cam.p.z) + .5);
    camera.fov = 42;
  } else if (!S.on) {
    const a = -.12 + Math.sin(t * .12) * .22;
    cam.p.set(Math.sin(a) * 15, 5.2, Math.cos(a) * 15); cam.l.set(-3.2 * Math.cos(a), 1.5, 3.2 * Math.sin(a)); camera.fov = 48;
  } else {
    const px = car.x - Math.sin(car.h) * 7.5, pz = car.z - Math.cos(car.h) * 7.5, e = 1 - Math.exp(-5 * dt);
    cam.p.x = lerp(cam.p.x, px, e); cam.p.z = lerp(cam.p.z, pz, e);
    cam.p.y = lerp(cam.p.y, Math.max(car.y + 3.8, height(cam.p.x, cam.p.z) + 1.6), e);
    cam.l.lerp(V(car.x + Math.sin(car.h) * 4, car.y + 1.4, car.z + Math.cos(car.h) * 4), 1 - Math.exp(-9 * dt));
    camera.fov = damp(camera.fov, 55 + Math.abs(car.v) * .55, 4, dt);
  }
  cam.shake = Math.max(0, cam.shake - dt * 1.7);
  const k = cam.shake ** 2 * .5;
  camera.position.copy(cam.p).add(V(Math.sin(t * 51) * k, Math.sin(t * 69) * k, 0));
  camera.lookAt(cam.l);
  camera.updateProjectionMatrix();
  sky.position.copy(camera.position);
  for (const g of ghosts) g.visible = !shown && g.boundingSphere.distanceToPoint(camera.position) < 10; // прозрачные копии нужны только рядом с камерой
  const c = shown || !S.on ? cam.l : V(car.x + Math.sin(car.h) * 14, car.y, car.z + Math.cos(car.h) * 14);
  sun.target.position.set(Math.round(c.x), c.y, Math.round(c.z)); sun.position.copy(sun.target.position).addScaledVector(SUN, 80);
}
// Если кадров мало, снижаем чёткость и густоту травы
const LEVELS = [[1.5, 1], [1, 1], [1, .6], [.75, .5], [.6, .35]], perf = { level: 0, n: 0, t: 0 };
function quality(k) {
  perf.level = k;
  renderer.setPixelRatio(Math.min(devicePixelRatio, LEVELS[k][0]));
  skins.forEach((s) => s.root.traverse((o) => { if (o.userData.all) o.count = Math.ceil(o.userData.all * LEVELS[k][1]); }));
}
function watchFps(real) {
  if (real > .25) return; // вкладка была свёрнута
  perf.t += real; perf.n++;
  if (perf.t < 1.5) return;
  if (perf.n / perf.t < 42 && perf.level < LEVELS.length - 1) quality(perf.level + 1);
  perf.t = perf.n = 0;
}
const mv = V();
function marker() {
  const el = $('mark');
  if (!S.on || S.show >= 0) { el.style.display = 'none'; return; }
  const far = (p) => Math.hypot(p.x - car.x, p.z - car.z), p = left().map((i) => parcelSpots[i]).sort((a, b) => far(a) - far(b))[0] ?? V(0, 1, 0);
  mv.copy(p).setY(p.y + 2.6).project(camera);
  if (mv.z > 1) { mv.x *= -1; mv.y = -1; }
  const x = clamp((mv.x + 1) / 2, .05, .95) * innerWidth, y = clamp((1 - mv.y) / 2, .16, .84) * innerHeight;
  el.style.display = 'block'; el.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%)`;
  el.lastElementChild.textContent = Math.round(far(p)) + ' м';
}

// ---------- управление
function keysText() {
  $('hud').style.display = S.on && S.show < 0 ? 'block' : 'none'; $('keys').style.display = S.on || S.show >= 0 ? 'block' : 'none';
  $('keys').textContent = S.show >= 0 ? `Витрина: ${SHOWS[S.show][0]} (${S.show + 1} из ${SHOWS.length})   G – дальше   Esc – назад` : 'WASD или стрелки – ехать   Пробел – гудок   G – витрина моделей   R – заново   M – звук';
}
$('go').onclick = start;
function gallery() {
  S.show = (S.show + 1) % SHOWS.length;
  $('menu').style.display = 'none'; keysText();
}
addEventListener('keydown', (e) => {
  if (e.code === 'Space' && document.activeElement?.tagName === 'BUTTON') return;
  if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
  if (e.repeat || !skins) return;
  K[e.code] = true;
  if (e.code === 'KeyG') gallery();
  if (e.code === 'Escape' && S.show >= 0) { S.show = -1; keysText(); if (!S.on) $('menu').style.display = 'grid'; else cam.p.set(car.x - Math.sin(car.h) * 8, car.y + 5, car.z - Math.cos(car.h) * 8); }
  if (e.code === 'KeyR' && (S.on || S.over)) start();
  if (e.code === 'KeyM') sound.mute();
});
addEventListener('keyup', (e) => { K[e.code] = false; });
addEventListener('blur', () => { for (const k in K) K[k] = false; });
const size = () => { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; };
addEventListener('resize', size); size();

(async () => {
  $('go').disabled = true; $('mp').textContent = 'Загружаю лес…';
  try {
    skins = [await makeSkin(MODELS)];
  } catch (e) { console.error(e); $('mp').textContent = 'Не получилось загрузить модели: ' + e.message; return; }
  reset(); keysText();
  $('mp').textContent = 'Собери 6 посылок в лесу и привези их леснику к костру. За тобой бегает лесной зверь: спасает скорость и гудок. Клавиша G открывает витрину моделей.';
  $('go').disabled = false;
  const timer = new THREE.Timer();
  timer.connect(document);
  renderer.setAnimationLoop(() => {
    timer.update();
    const dt = Math.min(timer.getDelta(), .05);
    watchFps(timer.getDelta());
    if (S.on && S.show < 0) {
      if (cam.stop > 0) cam.stop -= dt; else { time0 += dt; drive(dt); hunt(dt); if (S.on) rules(dt); }
    }
    sound.engine(S.on && S.show < 0, Math.abs(car.v), K.KeyW || K.ArrowUp);
    pose(dt, timer.getElapsed());
    renderer.render(scene, camera); marker();
  });
  if (location.hash === '#test') window.game = { S, car, wolf, parcelSpots, skins, colliders, renderer, scene, count, left, perf };
})();
