/* MATHA STORES — animated 3D grocery hero.
   Lightweight procedural produce (no external models), optimised for desktop.
   Mobile / reduced-motion visitors get the styled image fallback instead. */
import * as THREE from "three";

const host = document.getElementById("hero-canvas");
const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const isSmall = window.matchMedia("(max-width: 980px)").matches;

if (!host || prefersReduced || isSmall) {
  document.body.classList.add("no-webgl");
} else {
  init().catch(() => document.body.classList.add("no-webgl"));
}

async function init() {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0, 0.2, 8.4);

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  host.appendChild(renderer.domElement);

  scene.add(new THREE.HemisphereLight(0xfff8e7, 0x24563c, 1.5));
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(5, 7, 6);
  scene.add(key);
  const rim = new THREE.PointLight(0x8fd6ae, 18, 20);
  rim.position.set(-4, -2, 4);
  scene.add(rim);
  const warm = new THREE.PointLight(0xffd58a, 12, 20);
  warm.position.set(4, -4, 2);
  scene.add(warm);

  const world = new THREE.Group();
  scene.add(world);

  const materials = {
    tomato: new THREE.MeshPhysicalMaterial({ color: 0xd93f2f, roughness: 0.34, clearcoat: 0.55, clearcoatRoughness: 0.3 }),
    orange: new THREE.MeshPhysicalMaterial({ color: 0xf39c12, roughness: 0.5, clearcoat: 0.3 }),
    carrot: new THREE.MeshPhysicalMaterial({ color: 0xe67e22, roughness: 0.55 }),
    leaf: new THREE.MeshStandardMaterial({ color: 0x2f8f4e, roughness: 0.6 }),
    leafDark: new THREE.MeshStandardMaterial({ color: 0x1f6b3a, roughness: 0.65 }),
    bottle: new THREE.MeshPhysicalMaterial({ color: 0xf5a623, roughness: 0.18, transparent: true, opacity: 0.92, clearcoat: 1 }),
    cap: new THREE.MeshStandardMaterial({ color: 0x14532d, roughness: 0.45 }),
    label: new THREE.MeshStandardMaterial({ color: 0xfdf8ec, roughness: 0.8 }),
    box: new THREE.MeshStandardMaterial({ color: 0x2f7d4f, roughness: 0.65 }),
    biscuit: new THREE.MeshStandardMaterial({ color: 0xc98a4b, roughness: 0.75 }),
    milk: new THREE.MeshStandardMaterial({ color: 0xf6f1e3, roughness: 0.5 }),
    apple: new THREE.MeshPhysicalMaterial({ color: 0xb52d2d, roughness: 0.3, clearcoat: 0.5 }),
    grape: new THREE.MeshPhysicalMaterial({ color: 0x6b3fa0, roughness: 0.35, clearcoat: 0.4 }),
    coconut: new THREE.MeshStandardMaterial({ color: 0x6b4a2f, roughness: 0.85 }),
  };

  function tomato() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.62, 40, 32), materials.tomato);
    body.scale.set(1, 0.9, 1);
    group.add(body);
    for (let i = 0; i < 5; i += 1) {
      const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.34, 4), materials.leaf);
      leaf.position.y = 0.56;
      leaf.rotation.z = Math.PI / 2.6;
      leaf.rotation.y = (i / 5) * Math.PI * 2;
      leaf.position.x = Math.cos((i / 5) * Math.PI * 2) * 0.17;
      leaf.position.z = Math.sin((i / 5) * Math.PI * 2) * 0.17;
      group.add(leaf);
    }
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.05, 0.22, 8), materials.leafDark);
    stem.position.y = 0.72;
    group.add(stem);
    return group;
  }

  function orangeFruit() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.56, 32, 26), materials.orange);
    group.add(body);
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 10), materials.leaf);
    leaf.scale.set(1.6, 0.18, 0.8);
    leaf.position.set(0.2, 0.52, 0);
    leaf.rotation.z = -0.4;
    group.add(leaf);
    return group;
  }

  function apple() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.5, 32, 26), materials.apple);
    body.scale.set(1, 0.92, 1);
    group.add(body);
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.035, 0.28, 6), materials.coconut);
    stem.position.y = 0.58;
    group.add(stem);
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.13, 12, 8), materials.leaf);
    leaf.scale.set(1.7, 0.16, 0.7);
    leaf.position.set(0.16, 0.6, 0);
    leaf.rotation.z = -0.5;
    group.add(leaf);
    return group;
  }

  function carrot() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.ConeGeometry(0.24, 1.3, 26), materials.carrot);
    body.rotation.z = 0.4;
    body.position.y = -0.1;
    group.add(body);
    for (let i = 0; i < 4; i += 1) {
      const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.5, 6), materials.leaf);
      leaf.position.set(-0.42 + i * 0.05, 0.62, (i - 1.5) * 0.09);
      leaf.rotation.z = -0.35 + i * 0.2;
      group.add(leaf);
    }
    return group;
  }

  function juiceBottle() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.34, 1.1, 28), materials.bottle);
    group.add(body);
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.22, 0.28, 24), materials.bottle);
    neck.position.y = 0.68;
    group.add(neck);
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.14, 24), materials.cap);
    cap.position.y = 0.88;
    group.add(cap);
    const label = new THREE.Mesh(new THREE.CylinderGeometry(0.345, 0.345, 0.42, 28, 1, true), materials.label);
    label.position.y = -0.06;
    group.add(label);
    const band = new THREE.Mesh(new THREE.TorusGeometry(0.33, 0.035, 10, 40), materials.leaf);
    band.rotation.x = Math.PI / 2;
    band.position.y = 0.2;
    group.add(band);
    return group;
  }

  function biscuitBox() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.95, 1.15, 0.34), materials.box);
    group.add(body);
    const label = new THREE.Mesh(new THREE.PlaneGeometry(0.72, 0.72), materials.label);
    label.position.z = 0.175;
    group.add(label);
    const biscuit = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.08, 24), materials.biscuit);
    biscuit.rotation.x = Math.PI / 2;
    biscuit.position.z = 0.22;
    group.add(biscuit);
    return group;
  }

  function milkCarton() {
    const group = new THREE.Group();
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.95, 0.62), materials.milk);
    group.add(body);
    const roof = new THREE.Mesh(new THREE.ConeGeometry(0.46, 0.36, 4), materials.milk);
    roof.position.y = 0.65;
    roof.rotation.y = Math.PI / 4;
    group.add(roof);
    const band = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.28, 0.68), materials.leaf);
    band.position.y = -0.05;
    group.add(band);
    return group;
  }

  function grapes() {
    const group = new THREE.Group();
    const positions = [
      [0, 0, 0], [0.22, -0.12, 0], [-0.22, -0.12, 0], [0, -0.26, 0.1],
      [0.14, -0.32, -0.12], [-0.14, -0.32, -0.12], [0, -0.42, 0], [0.1, -0.16, 0.18],
    ];
    positions.forEach(([x, y, z]) => {
      const grape = new THREE.Mesh(new THREE.SphereGeometry(0.16, 18, 14), materials.grape);
      grape.position.set(x, y, z);
      group.add(grape);
    });
    return group;
  }

  const spinners = [];
  const layout = [
    { make: tomato, position: [-2.15, 1.05, 0.2], scale: 1, spin: 0.22 },
    { make: orangeFruit, position: [2.25, 1.5, -0.5], scale: 1.05, spin: -0.18 },
    { make: carrot, position: [-2.5, -1.15, 0.6], scale: 0.95, spin: 0.16 },
    { make: juiceBottle, position: [1.85, -0.75, 0.5], scale: 1.05, spin: 0.2 },
    { make: biscuitBox, position: [-1.35, 2.1, -1.2], scale: 0.8, spin: -0.14 },
    { make: milkCarton, position: [2.7, -0.1, -1.1], scale: 0.78, spin: 0.12 },
    { make: apple, position: [0.75, 2.35, -0.8], scale: 0.82, spin: 0.26 },
    { make: grapes, position: [-0.55, -2.15, 0.1], scale: 0.95, spin: -0.2 },
  ];

  layout.forEach((item, index) => {
    const mesh = item.make();
    mesh.position.set(...item.position);
    mesh.scale.setScalar(item.scale);
    mesh.rotation.set(0.1 * index, 0.4 * index, 0.06 * index);
    mesh.userData.baseY = item.position[1];
    mesh.userData.phase = index * 0.85;
    mesh.userData.spin = item.spin;
    world.add(mesh);
    spinners.push(mesh);
  });

  const dust = new THREE.Group();
  const dustGeo = new THREE.SphereGeometry(0.035, 8, 8);
  const dustMat = new THREE.MeshBasicMaterial({ color: 0x8fd6ae, transparent: true, opacity: 0.65 });
  for (let i = 0; i < 22; i += 1) {
    const speck = new THREE.Mesh(dustGeo, dustMat);
    speck.position.set((Math.random() - 0.5) * 7, (Math.random() - 0.5) * 5.4, (Math.random() - 0.5) * 2.5);
    speck.userData.speed = 0.2 + Math.random() * 0.5;
    dust.add(speck);
  }
  world.add(dust);

  function resize() {
    const width = host.clientWidth || 480;
    const height = host.clientHeight || 480;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.fov = width < 640 ? 50 : 42;
    camera.updateProjectionMatrix();
    const scale = width < 700 ? 0.78 : width < 900 ? 0.9 : 1;
    world.scale.setScalar(scale);
  }
  resize();
  window.addEventListener("resize", resize);

  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  window.addEventListener("pointermove", (event) => {
    pointer.tx = (event.clientX / window.innerWidth) * 2 - 1;
    pointer.ty = (event.clientY / window.innerHeight) * 2 - 1;
  }, { passive: true });

  let scrollTilt = 0;
  const startGsap = () => {
    if (window.gsap && window.ScrollTrigger) {
      window.gsap.registerPlugin(window.ScrollTrigger);
      window.ScrollTrigger.create({
        trigger: "[data-hero]",
        start: "top top",
        end: "bottom top",
        scrub: true,
        onUpdate: (self) => { scrollTilt = self.progress; },
      });
      window.gsap.from("[data-hero] .hero-badge, [data-hero] .hero-title, [data-hero] .hero-sub, [data-hero] .hero-actions, [data-hero] .hero-stats", {
        y: 26,
        opacity: 0,
        duration: 0.9,
        stagger: 0.09,
        ease: "power3.out",
      });
    }
  };
  if (window.gsap) startGsap();
  else setTimeout(startGsap, 600);

  const clock = new THREE.Clock();
  let running = true;
  document.addEventListener("visibilitychange", () => { running = !document.hidden; });

  function animate() {
    requestAnimationFrame(animate);
    if (!running) return;
    const time = clock.getElapsedTime();

    pointer.x += (pointer.tx - pointer.x) * 0.045;
    pointer.y += (pointer.ty - pointer.y) * 0.045;

    world.rotation.y = pointer.x * 0.28 + Math.sin(time * 0.12) * 0.05;
    world.rotation.x = pointer.y * 0.12 + scrollTilt * 0.35;
    world.position.y = scrollTilt * 0.8;

    spinners.forEach((mesh) => {
      mesh.rotation.y += 0.0035 * (mesh.userData.spin > 0 ? 1 : -1) * 3;
      mesh.rotation.x = Math.sin(time * 0.4 + mesh.userData.phase) * 0.12;
      mesh.position.y = mesh.userData.baseY + Math.sin(time * 0.8 + mesh.userData.phase) * 0.13;
    });

    dust.children.forEach((speck) => {
      speck.position.y += 0.0025 * speck.userData.speed;
      if (speck.position.y > 2.8) speck.position.y = -2.8;
      speck.position.x += Math.sin(time * 0.3 + speck.position.y) * 0.0006;
    });

    camera.position.x = pointer.x * 0.25;
    camera.position.y = 0.2 - pointer.y * 0.18;
    camera.lookAt(0, 0, 0);
    renderer.render(scene, camera);
  }
  animate();
}
