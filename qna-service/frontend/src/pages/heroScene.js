// 히어로 WebGL 씬 — 여신상 SVG 뒤에 깔리는 진짜 3D 층.
// 회전하는 아이기스 방패(금속 링)와 금색 부유 입자(박물관의 빛 먼지).
// 이 모듈은 LandingPage가 동적 import한다 — 모션 축소·WebGL 불가·jsdom에서는
// 아예 로드되지 않으므로 three가 테스트·앱 번들에 얹히지 않는다.
import {
  AmbientLight,
  BufferAttribute,
  BufferGeometry,
  DirectionalLight,
  Group,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Points,
  PointsMaterial,
  PointLight,
  RingGeometry,
  Scene,
  TorusGeometry,
  WebGLRenderer,
} from "three";

// landing.css --l-gold(#A16207, 앱의 --evidence-line)와 같은 값 — 색은 하나다.
// 라이트 지면 위 금속은 밝은 금보다 브론즈가 형태를 지킨다.
const GOLD = 0xa16207;

export function mountHeroScene(el) {
  let renderer;
  try {
    renderer = new WebGLRenderer({ alpha: true, antialias: true });
  } catch {
    return () => {}; // WebGL 없는 환경 — SVG 층만 남는다
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(el.clientWidth, el.clientHeight);
  el.appendChild(renderer.domElement);

  const scene = new Scene();
  const camera = new PerspectiveCamera(38, el.clientWidth / el.clientHeight, 0.1, 50);
  camera.position.set(0, 0, 9);

  scene.add(new AmbientLight(0xffffff, 0.25));
  const key = new DirectionalLight(0xffffff, 1.1);
  key.position.set(-4, 6, 8);
  scene.add(key);
  const rim = new PointLight(GOLD, 60, 30);
  rim.position.set(4, -2, 3);
  scene.add(rim);

  // 아이기스 — 동심 금속 링 셋 + 얇은 원반. 기계처럼 서로 반대로 돈다.
  const aegis = new Group();
  const metal = (roughness) =>
    new MeshStandardMaterial({ color: GOLD, metalness: 0.88, roughness });
  const ringOuter = new Mesh(new TorusGeometry(2.5, 0.055, 14, 90), metal(0.3));
  const ringMid = new Mesh(new TorusGeometry(1.9, 0.035, 12, 80), metal(0.4));
  const disc = new Mesh(new RingGeometry(0.55, 1.35, 64), metal(0.55));
  disc.material.transparent = true;
  disc.material.opacity = 0.35;
  const hub = new Mesh(new TorusGeometry(0.5, 0.05, 12, 60), metal(0.25));
  aegis.add(ringOuter, ringMid, disc, hub);
  aegis.position.set(1.5, 0.4, -2);
  aegis.rotation.set(0.35, -0.5, 0);
  scene.add(aegis);

  // 금색 먼지 — 전시실 조명 속을 떠오르는 입자
  const N = 320;
  const pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i += 1) {
    pos[i * 3] = (Math.random() - 0.5) * 12;
    pos[i * 3 + 1] = (Math.random() - 0.5) * 10;
    pos[i * 3 + 2] = -1 - Math.random() * 6;
  }
  const dust = new Points(
    new BufferGeometry().setAttribute("position", new BufferAttribute(pos, 3)),
    new PointsMaterial({
      color: GOLD,
      size: 0.035,
      transparent: true,
      opacity: 0.45, // 라이트 지면 — additive 블렌딩은 하얗게 날아가서 뺐다
      depthWrite: false,
    }),
  );
  scene.add(dust);

  let raf;
  const tick = () => {
    ringOuter.rotation.z += 0.0018;
    ringMid.rotation.z -= 0.0026;
    hub.rotation.z += 0.004;
    aegis.rotation.y += 0.0006;
    const p = dust.geometry.attributes.position;
    for (let i = 0; i < N; i += 1) {
      let y = p.getY(i) + 0.0035;
      if (y > 5) y = -5;
      p.setY(i, y);
    }
    p.needsUpdate = true;
    renderer.render(scene, camera);
    raf = requestAnimationFrame(tick);
  };
  raf = requestAnimationFrame(tick);

  const onResize = () => {
    camera.aspect = el.clientWidth / el.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(el.clientWidth, el.clientHeight);
  };
  const ro = new ResizeObserver(onResize);
  ro.observe(el);

  return () => {
    cancelAnimationFrame(raf);
    ro.disconnect();
    renderer.dispose();
    scene.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
    });
    if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement);
  };
}
