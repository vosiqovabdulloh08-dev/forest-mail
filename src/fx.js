// Огонь и пыль: чёткий силуэт, такт вспышек, искры с хвостом, дым гаснет мягко.
const NOISE = `
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}`;

function puffs(THREE, max, { additive = false, fog = false } = {}) {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(max * 3), col = new Float32Array(max * 4), size = new Float32Array(max);
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('tint', new THREE.BufferAttribute(col, 4));
  geo.setAttribute('size', new THREE.BufferAttribute(size, 1));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
    uniforms: { uH: { value: 800 } },
    vertexShader: `attribute vec4 tint; attribute float size; varying vec4 vT; varying float vS; uniform float uH;
      void main(){ vT=tint; vS=position.x*3.+position.z; vec4 m=modelViewMatrix*vec4(position,1.);
      gl_PointSize=size*projectionMatrix[1][1]*uH*.5/max(-m.z,.1); gl_Position=projectionMatrix*m; }`,
    fragmentShader: `varying vec4 vT; varying float vS; ${NOISE}
      void main(){ vec2 p=gl_PointCoord-.5; float d=length(p)*2.;
      float e=d+(n(gl_PointCoord*4.+vS)-.5)*.5; float a=${additive ? 'smoothstep(1.,.1,d)' : 'smoothstep(1.,.45,e)'};
      if(a*vT.a<.01)discard; vec3 c=vT.rgb*(${additive ? '1.' : '1.12-.35*gl_PointCoord.y'});
      gl_FragColor=vec4(c,a*vT.a);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
      }`,
  });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  return {
    points, max,
    set(i, x, y, z, s, r, g, b, a) {
      pos.set([x, y, z], i * 3); col.set([r, g, b, a], i * 4); size[i] = s;
    },
    flush() {
      mat.uniforms.uH.value = innerHeight * Math.min(devicePixelRatio, 2);
      for (const k of ['position', 'tint', 'size']) geo.attributes[k].needsUpdate = true;
    },
  };
}

export function createFire(THREE) {
  const group = new THREE.Group();
  const flames = [];
  // Три языка: главный и два пониже. Карточка всегда повёрнута к камере.
  for (const [x, z, w, h, seed] of [[0, 0, 1.25, 1.95, 0], [-.24, .1, .85, 1.2, 3.7], [.26, -.05, .8, 1.05, 8.1]]) {
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      uniforms: { t: { value: 0 }, s: { value: seed }, wh: { value: new THREE.Vector2(w, h) } },
      vertexShader: `varying vec2 u; uniform vec2 wh; void main(){ u=uv; vec4 c=modelMatrix*vec4(0.,0.,0.,1.);
        vec3 r=normalize(vec3(viewMatrix[0][0],0.,viewMatrix[2][0]));
        vec3 p=c.xyz+r*(uv.x-.5)*wh.x+vec3(0.,uv.y*wh.y,0.); gl_Position=projectionMatrix*viewMatrix*vec4(p,1.); }`,
      fragmentShader: `varying vec2 u; uniform float t,s; ${NOISE}
        void main(){ float y=u.y; float w=(n(vec2(u.x*3.+s,y*2.6-t*2.4))-.5)*.75+(n(vec2(u.x*7.-s,y*6.-t*4.2))-.5)*.35;
        float x=(u.x-.5)*2.+w*y*1.1; float body=sqrt(clamp(y*5.,0.,1.))*pow(1.-y,.72)*.82;
        float f=body-abs(x)-w*.28*y; if(f<.02)discard;
        vec3 c=vec3(.78,.1,.02); c=mix(c,vec3(1.,.36,.03),step(.09,f)); c=mix(c,vec3(1.,.72,.12),step(.2,f+(.18-y*.3)));
        c=mix(c,vec3(1.,.95,.6),step(.42,f+(.2-y*.55)));
        gl_FragColor=vec4(c*1.6,smoothstep(.02,.05,f)*.96);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        }`,
    });
    const q = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), m);
    q.position.set(x, .05, z); q.frustumCulled = false; q.renderOrder = 2;
    group.add(q); flames.push(m);
  }
  const glow = new THREE.Mesh(new THREE.CircleGeometry(3.4, 32), new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { k: { value: 1 } },
    vertexShader: 'varying vec2 u; void main(){u=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying vec2 u; uniform float k; void main(){float d=length(u-.5)*2.; gl_FragColor=vec4(vec3(1.,.42,.1)*pow(max(1.-d,0.),2.)*.55*k,1.);}',
  }));
  glow.rotation.x = -Math.PI / 2; glow.position.y = .03; group.add(glow);
  const light = new THREE.PointLight(0xff8a3c, 30, 16, 1.8);
  light.position.y = 1.2; group.add(light);

  const sparks = puffs(THREE, 34 * 3, { additive: true }), S = [];
  for (let i = 0; i < 34; i++) S.push({ life: Math.random() * 2, max: 2, p: [0, -9, 0], v: [0, 0, 0] });
  const smoke = puffs(THREE, 16);
  const K = Array.from({ length: 16 }, (_, i) => ({ t: i / 16, a: i * 2.4 }));
  smoke.points.renderOrder = 1; sparks.points.renderOrder = 3;
  group.add(smoke.points, sparks.points);
  let time = 0;
  return {
    group,
    update(dt) {
      time += dt;
      for (const m of flames) m.uniforms.t.value = time;
      const k = 1 + .16 * Math.sin(time * 11) + .12 * Math.sin(time * 17.3) + .1 * Math.sin(time * 5.1);
      light.intensity = 30 * k; glow.material.uniforms.k.value = k;
      S.forEach((s, i) => {
        s.life += dt;
        if (s.life > s.max) {
          const a = Math.random() * 6.28, r = Math.random() * .35;
          s.life = 0; s.max = .9 + Math.random() * 1.5; s.p = [Math.cos(a) * r, .5, Math.sin(a) * r];
          s.v = [Math.cos(a) * .5, 1.7 + Math.random() * 1.9, Math.sin(a) * .5];
        }
        const w = Math.sin(time * 4 + i) * 1.1;
        s.p[0] += (s.v[0] + w * .5 + .25) * dt; s.p[1] += s.v[1] * dt; s.p[2] += (s.v[2] + Math.cos(time * 3 + i) * .5) * dt;
        const f = 1 - s.life / s.max;
        for (let j = 0; j < 3; j++) sparks.set(i * 3 + j, s.p[0] - s.v[0] * j * .03, s.p[1] - s.v[1] * j * .03, s.p[2] - s.v[2] * j * .03, (.1 - j * .025) * (.5 + f), 2.2, .9 * f + .2, .15 * f, f * (1 - j * .28));
      });
      K.forEach((s, i) => {
        s.t = (s.t + dt / 5.5) % 1;
        const u = s.t, o = Math.min(u * 6, 1) * (1 - u) * .34;
        smoke.set(i, Math.sin(s.a + u * 2) * .22 + u * u * 2.2, 1.5 + u * 5.2, Math.cos(s.a) * .2 + u * .4, .55 + u * 2.3, .34 + .25 * (1 - u) * .8, .31, .33, o);
      });
      sparks.flush(); smoke.flush();
    },
  };
}

export function createDust(THREE) {
  const group = new THREE.Group(), N = 150, P = puffs(THREE, N), D = Array.from({ length: N }, () => ({ t: 9, m: 1, p: [0, -99, 0], v: [0, 0, 0], s: 1, c: 0, a: 1 }));
  group.add(P.points);
  let i = 0;
  return {
    group,
    emit(pos, strength = 1) {
      const d = D[i++ % N];
      d.t = 0; d.m = .7 + Math.random() * .7; d.s = .28 + strength * .35; d.c = Math.random() * .12; d.a = .3 + .35 * Math.min(strength, 1);
      d.p = [pos.x + (Math.random() - .5) * .3, pos.y + .12, pos.z + (Math.random() - .5) * .3];
      d.v = [(Math.random() - .5) * 1.5, .5 + Math.random() * .9 * strength, (Math.random() - .5) * 1.5];
    },
    update(dt) {
      D.forEach((d, j) => {
        d.t += dt; const u = Math.min(d.t / d.m, 1);
        if (u >= 1) return P.set(j, 0, -99, 0, 0, 0, 0, 0, 0);
        for (let k = 0; k < 3; k++) { d.p[k] += d.v[k] * dt; d.v[k] *= 1 - 1.6 * dt; }
        P.set(j, ...d.p, d.s * (.7 + 2.4 * Math.sqrt(u)), .62 + d.c, .45 + d.c * .8, .28 + d.c * .6, d.a * (1 - u) * (1 - u));
      });
      P.flush();
    },
  };
}
