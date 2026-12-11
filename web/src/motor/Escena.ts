import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {ANCLA, SEPARA, ZONAS, type Zona} from './perfil';
import {CENTRO, MODS, construirMotor, type Motor3D} from './construir';
import {crearFlujo, crearLlamas, crearPolvo} from './particulas';
import {tinte} from '../lib/color';

const G = Math.PI / 180, FOV = 24;
export type Encuadre = {x: number; y: number; w: number; h: number};
export type Ancla = {zona: Zona; x: number; y: number};

const hacia = (a: number, b: number, l: number, dt: number) => b + (a - b) * Math.exp(-l * dt);
const suave = (t: number) => { const x = Math.min(1, Math.max(0, t)); return x * x * (3 - 2 * x); };

export class EscenaMotor {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camara = new THREE.PerspectiveCamera(FOV, 1, 1, 120);
  private composer: EffectComposer;
  private bloom: UnrealBloomPass;
  private m: Motor3D;
  private meta = {} as Record<Zona, {c: THREE.Color; k: number}>;
  private uReveal = {value: -3.4};
  private uT = {value: 0};
  private uExp = {value: 0};
  private uPolvo = {uForma: {value: 0}, uEsc: {value: 1}, uSuelto: {value: 0}, uAlfa: {value: 1}};
  private uAire = {value: 0};
  private polvo: THREE.Points;
  private luzCamara = new THREE.PointLight(0xffe2c4, 0, 1.5, 1.6);
  private desecha: {dispose(): void}[] = [];
  private w = 1; private h = 1; private ratio = 1;
  private enc: Encuadre = {x: 0, y: 0, w: 1, h: 1};
  private cam = {yaw: -0.62, pitch: 0.2, d: 40, cx: 0, cy: 0, tx: 0.45};
  private giro = {yaw: 0, pitch: 0};
  private primero = true;
  private exp = 0; private expMeta = 0;
  private rpm = 0; private rpmMeta = 1;
  private sel: Zona | null = null; private sobre: Zona | null = null;
  private fase: 'nube' | 'forma' | 'barrido' | 'listo' | 'deshace' = 'nube';
  private tFase = 0;
  private visible = true; private vivo = true;
  private antes = 0;
  private coste: number[] = []; private calidad = 2;
  private limpia: (() => void)[] = [];
  private v3 = new THREE.Vector3();
  /** Milisegundos por fotograma y carga de dibujo; lo usa la comprobación de rendimiento. */
  medida = {ms: 0, n: 0, llamadas: 0, triangulos: 0, calidad: 2};

  constructor(private caja: HTMLElement, private op: {
    movil: boolean; onSobre: (z: Zona | null) => void; onElige: (z: Zona | null) => void;
    onAnclas: (a: Ancla[]) => void; onListo: () => void;
  }) {
    const {movil} = op;
    this.renderer = new THREE.WebGLRenderer({antialias: false, powerPreference: 'high-performance'});
    this.ratio = Math.min(devicePixelRatio, movil ? 1.6 : 1.75);
    this.renderer.setPixelRatio(this.ratio);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    this.renderer.info.autoReset = false;
    this.renderer.shadowMap.enabled = !movil;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.domElement.setAttribute('aria-hidden', 'true');
    caja.appendChild(this.renderer.domElement);

    this.luces();
    this.m = construirMotor(!movil, this.uReveal);
    for (const z of ZONAS) this.meta[z] = {c: new THREE.Color(0xf5a300), k: 0};
    this.polvo = crearPolvo(this.m.grupo, movil ? 9000 : 26000, this.uPolvo, this.uReveal, this.uT);
    const aire = crearFlujo(movil ? 1100 : 3600, this.uAire, this.uT, this.uExp);
    this.desecha.push(aire.tex);
    this.luzCamara.position.set(1.5, 0.46 * Math.cos(CENTRO), 0.46 * Math.sin(CENTRO));
    this.m.mods.comb.add(crearLlamas(this.uAire, this.uT, this.uPolvo.uEsc), this.luzCamara);
    this.m.grupo.add(this.polvo, aire.o);
    this.scene.add(this.m.grupo);

    this.composer = new EffectComposer(this.renderer, new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType, samples: movil ? 2 : 4}));
    this.composer.addPass(new RenderPass(this.scene, this.camara));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), movil ? 0.18 : 0.22, 0.5, 1.25);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());

    this.eventos();
    this.renderer.setAnimationLoop(this.cuadro);
  }

  // ── Iluminación de estudio: cajas de luz que se reflejan en el metal
  private luces() {
    const cuarto = new THREE.Scene();
    cuarto.background = new THREE.Color(0x15181a);
    const caja = (c: number, i: number, sx: number, sy: number, x: number, y: number, z: number) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(sx, sy), new THREE.MeshBasicMaterial({color: new THREE.Color(c).multiplyScalar(i), side: THREE.DoubleSide}));
      m.position.set(x, y, z); m.lookAt(0, 0, 0); cuarto.add(m);
    };
    caja(0xffffff, 7, 14, 2.4, 0, 9, 3);
    caja(0xfff4e6, 3.4, 3, 7, -10, 3, 6);
    caja(0xdfeaf0, 3.2, 12, 1.1, 3, 1.4, 11);
    caja(0xcfdde2, 2.6, 2.2, 8, 11, 2, -3);
    caja(0xffffff, 1.4, 16, 2, 0, -8, 5);
    caja(0xe9f0f2, 3, 16, 1.6, 0, 4, -10);
    const pm = new THREE.PMREMGenerator(this.renderer), env = pm.fromScene(cuarto, 0.025);
    this.scene.environment = env.texture;
    this.scene.environmentIntensity = 0.72;
    this.desecha.push(env, pm);

    const clave = new THREE.DirectionalLight(0xfff6ea, 2.6);
    clave.position.set(-4.5, 8, 7);
    if (!this.op.movil) {
      clave.castShadow = true;
      clave.shadow.mapSize.set(2048, 2048);
      Object.assign(clave.shadow.camera, {left: -7, right: 8, top: 3.5, bottom: -3.5, near: 1, far: 24});
      clave.shadow.bias = -0.0006; clave.shadow.normalBias = 0.012; clave.shadow.intensity = 0.8;
    }
    const contra = new THREE.DirectionalLight(0xcfe4ea, 1.7);
    contra.position.set(5, 4, -8);

    // fondo: pared de la celda de ensayo, con un charco de luz detrás del motor
    const fondo = new THREE.Mesh(new THREE.SphereGeometry(60, 32, 16), new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, toneMapped: false,
      vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `varying vec3 vP;
        float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        void main(){
          vec3 c = mix(vec3(0.0052, 0.0062, 0.0064), vec3(0.0125, 0.0148, 0.015), smoothstep(-0.45, 0.5, vP.y));
          float d = length(vec2(vP.x * 0.8 - 0.25, vP.y * 1.5 + 0.12));
          c += vec3(0.030, 0.035, 0.036) * exp(-d * d * 5.0) * step(vP.z, 0.2);
          c += (h(gl_FragCoord.xy) - 0.5) * 0.0022;
          gl_FragColor = vec4(max(c, 0.0), 1.0);
        }`,
    }));
    this.scene.add(clave, contra, fondo);
  }

  // ── Interacción
  private eventos() {
    const el = this.renderer.domElement, ray = new THREE.Raycaster(), p = new THREE.Vector2();
    const oye = <K extends keyof HTMLElementEventMap>(t: K, f: (e: HTMLElementEventMap[K]) => void) => {
      el.addEventListener(t, f); this.limpia.push(() => el.removeEventListener(t, f));
    };
    const zonaEn = (e: PointerEvent): Zona | null => {
      const b = el.getBoundingClientRect();
      p.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
      ray.setFromCamera(p, this.camara);
      return (ray.intersectObjects(this.m.proxies, false)[0]?.object.userData.zona as Zona) ?? null;
    };
    let toque: {x: number; y: number; gx: number; gy: number; movido: boolean} | null = null;
    oye('pointerdown', (e) => { toque = {x: e.clientX, y: e.clientY, gx: this.giro.yaw, gy: this.giro.pitch, movido: false}; });
    oye('pointermove', (e) => {
      if (toque && e.buttons) {
        const dx = e.clientX - toque.x, dy = e.clientY - toque.y;
        if (!toque.movido && Math.hypot(dx, dy) > 5) { toque.movido = true; try { el.setPointerCapture(e.pointerId); } catch { /* el puntero ya se ha soltado */ } }
        if (toque.movido) {
          this.giro.yaw = Math.min(1.5, Math.max(-0.85, toque.gx - dx * 0.006));
          if (e.pointerType === 'mouse') this.giro.pitch = Math.min(0.75, Math.max(-0.4, toque.gy + dy * 0.004));
        }
        return;
      }
      if (e.pointerType === 'mouse' && this.fase === 'listo') this.ponSobre(zonaEn(e));
    });
    oye('pointerup', (e) => { if (toque && !toque.movido && this.fase === 'listo') this.op.onElige(zonaEn(e)); toque = null; });
    oye('pointercancel', () => { toque = null; });
    oye('pointerleave', () => this.ponSobre(null));
    const ro = new ResizeObserver(() => this.medir()); ro.observe(this.caja);
    const io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; this.pausa(); }); io.observe(this.caja);
    const vis = () => this.pausa(); document.addEventListener('visibilitychange', vis);
    this.limpia.push(() => ro.disconnect(), () => io.disconnect(), () => document.removeEventListener('visibilitychange', vis));
    this.medir();
  }
  private pausa() {
    this.antes = 0;
    this.renderer.setAnimationLoop(this.vivo && this.visible && !document.hidden ? this.cuadro : null);
  }
  private ponSobre(z: Zona | null) {
    if (z === this.sobre) return;
    this.sobre = z; this.renderer.domElement.style.cursor = z ? 'pointer' : ''; this.op.onSobre(z);
  }
  private medir() {
    this.w = Math.max(1, this.caja.clientWidth); this.h = Math.max(1, this.caja.clientHeight);
    this.camara.aspect = this.w / this.h;
    this.renderer.setPixelRatio(this.ratio); this.renderer.setSize(this.w, this.h);
    this.composer.setPixelRatio(this.ratio); this.composer.setSize(this.w, this.h);
    this.uPolvo.uEsc.value = (this.h * this.ratio) / (2 * Math.tan((FOV * G) / 2));
  }

  // ── Órdenes desde la interfaz
  desviacion(z: Partial<Record<Zona, number | null>>) {
    for (const k of ZONAS) {
      const t = tinte(z[k]);
      this.meta[k].k = t.k; this.meta[k].c.setRGB(t.rgb[0] / 255, t.rgb[1] / 255, t.rgb[2] / 255, THREE.SRGBColorSpace);
    }
  }
  elegir(z: Zona | null) { this.sel = z; }
  realzar(z: Zona | null) { this.sobre = z; }
  explotar(si: boolean) { this.expMeta = si ? 1 : 0; }
  encuadrar(e: Encuadre) { this.enc = e; }
  regimen(v: number) { this.rpmMeta = v; }
  /** Al cambiar de máquina, el motor se deshace en partículas y se vuelve a formar. */
  rearmar() { if (this.fase === 'listo') { this.fase = 'deshace'; this.tFase = 0; this.polvo.visible = true; } }

  private cuadro = (ahora: number) => {
    const dt = this.antes ? Math.min(0.05, (ahora - this.antes) / 1000) : 0.016;
    if (this.antes) this.vigilaCoste(ahora - this.antes);
    this.antes = ahora;
    this.uT.value += dt; this.tFase += dt;
    this.entrada(dt);

    // Giro de los dos ejes, cada uno a su régimen
    const {m} = this;
    this.rpm = hacia(this.rpm, this.rpmMeta, 0.9, dt);
    for (const g of m.lp) g.rotation.x += dt * 0.85 * this.rpm;
    for (const g of m.hp) g.rotation.x += dt * 1.9 * this.rpm;

    // Vista explosionada: primero se retira la góndola, después se separan los módulos
    this.exp = hacia(this.exp, this.expMeta, 3.4, dt);
    if (Math.abs(this.exp - this.expMeta) < 0.0005) this.exp = this.expMeta;
    const e1 = suave(this.exp * 1.45), e2 = suave((this.exp - 0.12) / 0.88);
    this.uExp.value = e2;
    for (const k of MODS) { const [x, y, z] = SEPARA[k], e = k === 'bypass' ? e1 : e2; m.mods[k].position.set(x * e, y * e, z * e); }
    m.ejeLP.scale.x = 1 + 0.62 * e2; m.ejeLP.position.x = 0.1 * e2;

    // Tinte, realce y atenuación
    const foco = this.sobre ?? this.sel;
    for (const z of [...ZONAS, 'neutra'] as const) {
      const q = m.uni[z];
      if (z !== 'neutra') { q.uTint.value.lerp(this.meta[z].c, 1 - Math.exp(-5 * dt)); q.uTintK.value = hacia(q.uTintK.value, this.meta[z].k, 5, dt); }
      q.uHi.value = hacia(q.uHi.value, z === this.sobre ? 1 : z === this.sel ? 0.7 : 0, 10, dt);
      q.uDim.value = hacia(q.uDim.value, !foco || z === foco ? 1 : this.sel ? 0.2 : 0.55, 8, dt);
    }
    this.moverCamara(dt, e2);
    this.renderer.info.reset();
    this.composer.render();
    this.medida.llamadas = this.renderer.info.render.calls; this.medida.triangulos = this.renderer.info.render.triangles;
    this.anclas();
  };

  /** Fases de la entrada: nube, motor de partículas y barrido que lo vuelve sólido. */
  private entrada(dt: number) {
    const u = this.uPolvo, X0 = -3.2, X1 = 4.6, t = this.tFase;
    const pasa = (f: typeof this.fase) => { this.fase = f; this.tFase = 0; };
    if (this.fase === 'nube') { if (t > 0.2) pasa('forma'); }
    else if (this.fase === 'forma') { u.uForma.value = Math.min(1, t / 1.9); if (t > 1.35) pasa('barrido'); }
    else if (this.fase === 'barrido') {
      u.uForma.value = Math.max(u.uForma.value, Math.min(1, (1.35 + t) / 1.9));
      u.uSuelto.value = hacia(u.uSuelto.value, 0, 9, dt);
      this.uReveal.value = X0 + (X1 - X0) * suave(t / 1.5);
      if (t > 1.5) { pasa('listo'); this.uReveal.value = 99; this.polvo.visible = false; this.op.onListo(); }
    } else if (this.fase === 'deshace') {
      this.uReveal.value = X1 - (X1 - X0) * suave(t / 0.5);
      u.uSuelto.value = suave((t - 0.12) / 0.5) * 0.8;
      if (t > 0.62) pasa('barrido');
    }
    const solido = this.fase === 'listo' ? 1 : this.fase === 'barrido' ? suave(this.tFase / 1.5) : 0;
    this.uAire.value = hacia(this.uAire.value, solido * (0.25 + 0.75 * this.rpm), 4, dt);
    this.luzCamara.intensity = 1.5 * this.uAire.value * (0.94 + 0.06 * Math.sin(this.uT.value * 19));
  }

  private moverCamara(dt: number, e: number) {
    const c = this.cam, l = this.primero ? 1e3 : 4.2; this.primero = false;
    const vaiven = Math.sin(this.uT.value * 0.22) * 0.05;
    c.yaw = hacia(c.yaw, -0.62 + 0.2 * e + this.giro.yaw + vaiven, 6, dt);
    c.pitch = hacia(c.pitch, 0.2 + 0.06 * e + this.giro.pitch, 6, dt);
    // distancia a la que el motor, visto desde ese ángulo, cabe en el hueco que deja la interfaz
    const L = 6.9 + 4.6 * e, R = 1.95 + 0.35 * e, ay = Math.abs(c.yaw);
    const ancho = L * Math.cos(ay) + 2 * R * Math.sin(ay) * 0.92, alto = 2 * R + L * Math.sin(ay) * Math.sin(Math.abs(c.pitch)) * 0.5;
    const px = Math.max(1, Math.min(this.enc.w / ancho, this.enc.h / alto)), d = this.h / (2 * Math.tan((FOV * G) / 2) * px) + 1.2;
    c.d = hacia(c.d, d, l, dt);
    c.cx = hacia(c.cx, this.enc.x + this.enc.w / 2 - this.w / 2, l, dt);
    c.cy = hacia(c.cy, this.enc.y + this.enc.h / 2 - this.h / 2, l, dt);
    c.tx = hacia(c.tx, 0.5 + 0.4 * e, l, dt);
    this.camara.position.set(c.tx + c.d * Math.sin(c.yaw) * Math.cos(c.pitch), c.d * Math.sin(c.pitch), c.d * Math.cos(c.yaw) * Math.cos(c.pitch));
    this.camara.lookAt(c.tx, 0, 0);
    this.camara.setViewOffset(this.w, this.h, -c.cx, -c.cy, this.w, this.h);
    this.camara.updateMatrixWorld();
  }

  private anclas() {
    const out: Ancla[] = [];
    for (const z of ZONAS) {
      const [x, r] = ANCLA[z], f = CENTRO + (z === 'bypass' ? 97 : z === 'fan' ? 40 : 30) * G;
      this.v3.set(x, r * Math.cos(f), r * Math.sin(f)).add(this.m.mods[z].position).project(this.camara);
      out.push({zona: z, x: ((this.v3.x + 1) / 2) * this.w, y: ((1 - this.v3.y) / 2) * this.h});
    }
    this.op.onAnclas(out);
  }

  /** Si el equipo no llega, baja la resolución y después quita el resplandor. */
  private vigilaCoste(ms: number) {
    if (ms > 250) return;
    this.coste.push(ms);
    if (this.coste.length < 50) return;
    const m = [...this.coste].sort((a, b) => a - b)[25]; this.coste = [];
    this.medida.ms = m; this.medida.n++;
    if (m > 26 && this.calidad > 0 && this.medida.n > 1) {
      this.medida.calidad = --this.calidad;
      if (this.calidad === 1) { this.ratio = Math.max(1, this.ratio * 0.72); this.medir(); }
      else { this.bloom.enabled = false; this.renderer.shadowMap.autoUpdate = false; }
    }
  }

  destruir() {
    this.vivo = false;
    this.renderer.setAnimationLoop(null);
    this.limpia.forEach((f) => f());
    this.scene.traverse((o) => { const m = o as THREE.InstancedMesh; m.geometry?.dispose?.(); if (m.isInstancedMesh) m.dispose(); });
    [...this.desecha, ...this.m.desecha].forEach((d) => d.dispose());
    this.composer.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}
