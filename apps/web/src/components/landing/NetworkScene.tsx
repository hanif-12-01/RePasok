"use client";

// Panggung 3D. Merender hanya bila ada yang berubah: putar, fokus, stok, jadwal, atau gerak ringan.
// Hanya satu yang terpasang pada satu waktu (lihat useStage); modelnya dipakai bersama.
import { useEffect, useImperativeHandle, useRef, type RefObject } from "react";
import * as THREE from "three";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import { Line2 } from "three/addons/lines/Line2.js";
import { LineGeometry } from "three/addons/lines/LineGeometry.js";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";

import { Pin } from "./Pin";
import { HALF_FILM, NODES, NODE_IDS, VAN_ROUTE, VAN_START, VIEWS, cartons } from "./network";
import type { Chips, NodeId, Pose, SceneHandle, SceneStatus, Stock, Trip, Variant } from "./network";
import styles from "./stage.module.css";

const LIMIT = 25; // derajat putar ke kiri/kanan dari sudut awal
const SWAY = 3; // ayunan diam, derajat
const ZOOM = { min: 0.9, max: 1.25 }; // batas zoom yang dipilih pengguna
const TRIP_MS = 2600;
const SHOPS = ["A", "B", "C"] as const;
const WHEEL_RADIUS = 0.3;
const LIME = 0xb8ed90;
const AMBER = 0xf5ba70;

type Props = {
  variant: Variant;
  pose: Pose;
  chips: Chips;
  pins: NodeId[];
  /** Toko yang alasnya disorot. */
  marks: NodeId[];
  /** Tujuan garis informasi jadwal dari gudang. */
  routes: NodeId[];
  /** Tanpa ini rak memakai isi bawaan hero. */
  stock?: Stock;
  trip: Trip;
  onTripEnd?: () => void;
  paused: boolean;
  selected?: NodeId;
  onSelect?: (id: NodeId) => void;
  onStatus: (status: SceneStatus) => void;
  handleRef?: RefObject<SceneHandle | null>;
  /** Putaran dan zoom pilihan pengguna, bertahan selama panggung lain sedang dipakai. */
  memory: RefObject<{ turn: number; zoom: number }>;
};

type Api = SceneHandle & { sync: () => void };
type Slot = [x: number, y: number, z: number, w: number, d: number, h: number, turn: number, shade: number];
type Rack = { meshes: THREE.InstancedMesh[]; base: number; shelf: number; total: number };

type Assets = { model: THREE.Group; sky: THREE.DataTexture };
let shared: Promise<Assets> | null = null;

/** Model, peta bayangan sudut, dan cahaya langit. Asal asetnya: docs/landing-aset.md. */
function loadAssets(): Promise<Assets> {
  shared ??= (async () => {
    const draco = new DRACOLoader();
    try {
      const [{ scene: model }, corners, sky] = await Promise.all([
        new GLTFLoader().setDRACOLoader(draco).loadAsync("/landing/v3/network.glb"),
        new THREE.TextureLoader().loadAsync("/landing/v3/ao.webp"),
        new HDRLoader().loadAsync("/landing/v3/langit.hdr"),
      ]);
      corners.flipY = false;
      corners.channel = 1;
      sky.mapping = THREE.EquirectangularReflectionMapping;
      model.traverse((part) => {
        if (!(part instanceof THREE.Mesh)) return;
        const material = part.material as THREE.MeshStandardMaterial;
        if (part.geometry.hasAttribute("uv1")) material.aoMap = corners;
        if (material.map) material.map.anisotropy = 8;
        if (material.transparent) {
          // daun: tepi dipotong, jadi tidak perlu diurutkan dan ikut berbayang
          material.transparent = false;
          material.alphaTest = 0.45;
          material.depthWrite = true;
        }
      });
      return { model, sky };
    } finally {
      draco.dispose();
    }
  })().catch((error) => {
    shared = null; // boleh dicoba lagi
    throw error;
  });
  return shared;
}

/** Kardus tiap toko dari daftar di GLB, satu instanced mesh per material. */
function buildRack(model: THREE.Object3D, id: NodeId): Rack {
  const data = model.getObjectByName(`STOCK_${id}`)!.userData as { slots: string; base: number; shelf: number };
  const slots = JSON.parse(data.slots) as Slot[];
  const matrix = new THREE.Matrix4();
  const turn = new THREE.Quaternion();
  const up = new THREE.Vector3(0, 1, 0);
  const tints = [new THREE.Color(1, 1, 1), new THREE.Color(0.9, 0.86, 0.82)];
  const meshes: THREE.InstancedMesh[] = [];
  model.getObjectByName("CARTON")!.traverse((part) => {
    if (!(part instanceof THREE.Mesh)) return;
    const mesh = new THREE.InstancedMesh(part.geometry, part.material, slots.length);
    slots.forEach(([x, y, z, w, d, h, angle, shade], index) => {
      // sumbu Blender (x, y, z) menjadi (x, z, -y)
      matrix.compose(new THREE.Vector3(x, z, -y), turn.setFromAxisAngle(up, angle), new THREE.Vector3(w, h, d));
      mesh.setMatrixAt(index, matrix);
      mesh.setColorAt(index, tints[shade]);
    });
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    meshes.push(mesh);
  });
  return { meshes, base: data.base, shelf: data.shelf, total: slots.length };
}

function vanPath(): THREE.Path {
  const path = new THREE.Path().moveTo(...VAN_START);
  for (const { to, via } of VAN_ROUTE) {
    if (via) path.quadraticCurveTo(...via, ...to);
    else path.lineTo(...to);
  }
  return path;
}

export default function NetworkScene(props: Props) {
  const { variant, pose, chips, pins, marks, routes, stock, trip, paused, selected, onSelect, handleRef } = props;
  const hostRef = useRef<HTMLDivElement>(null);
  const labelRefs = useRef<Partial<Record<NodeId, HTMLElement>>>({});
  const apiRef = useRef<Api | null>(null);
  const latest = useRef(props);
  latest.current = props;

  useImperativeHandle(handleRef, () => ({
    rotate: (degrees) => apiRef.current?.rotate(degrees),
    zoom: (step) => apiRef.current?.zoom(step),
    reset: () => apiRef.current?.reset(),
  }), []);

  useEffect(() => {
    apiRef.current?.sync();
  }, [pose, pins, marks, routes, stock, trip, paused]);

  useEffect(() => {
    const host = hostRef.current!;
    const view = VIEWS[variant];
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      latest.current.onStatus("failed");
      return;
    }
    latest.current.onStatus("loading");
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.shadowMap.autoUpdate = false; // model dan lampu diam: bayangan cukup dihitung sekali
    renderer.domElement.setAttribute("aria-hidden", "true");
    host.prepend(renderer.domElement);

    const scene = new THREE.Scene();
    scene.environmentIntensity = 1.2;
    const sun = new THREE.DirectionalLight(0xffe6c2, 4.8);
    sun.position.set(-26, 25, 18);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = sun.shadow.camera.bottom = -18;
    sun.shadow.camera.right = sun.shadow.camera.top = 18;
    sun.shadow.camera.far = 90;
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.03;
    scene.add(sun);

    const camera = new THREE.PerspectiveCamera(10, 1, 20, 300);
    const home = new THREE.Vector3(...view.target);
    const saved = latest.current.memory.current;
    const current = { turn: saved.turn, zoom: 1, target: home.clone() };
    const goal = { turn: saved.turn, zoom: 1, target: home.clone() };
    const anchors = new Map<NodeId, THREE.Vector3>();
    const pads = new Map<NodeId, THREE.Mesh>();
    const lines = new Map<NodeId, Line2>();
    const racks = new Map<NodeId, Rack>();
    const path = vanPath();
    const wheels: THREE.Object3D[] = [];
    const corners: THREE.Vector3[] = [];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    // Canvas lebih lebar daripada panggung supaya model yang difokuskan tidak terpotong,
    // sementara bingkai panggungnya tetap persis sama dengan poster.
    const stage = host.closest<HTMLElement>("[data-stage]") ?? host;

    let model: THREE.Object3D | null = null;
    let light: THREE.WebGLRenderTarget | null = null;
    let drag: { id: number; x: number; y: number; turn: number; moved: boolean } | null = null;
    let poseTurn = 0;
    let travelled = latest.current.trip === "arrived" ? 1 : 0; // 0 di dok, 1 di depan Toko A
    let swayTime = 0;
    let pulseTime = 0;
    let onScreen = true;
    let frame = 0;
    let last = 0;
    let disposed = false;

    const visible = () => onScreen && document.visibilityState === "visible";
    const swaying = () => !latest.current.paused && !latest.current.pose.at && !drag && visible();
    const pulsing = () => !latest.current.paused && latest.current.routes.length > 0 && visible();
    const driving = () => latest.current.trip === "go" && travelled < 1 && model !== null && visible();
    const sway = () => SWAY * Math.sin((swayTime / 12000) * Math.PI * 2);
    const heading = () => THREE.MathUtils.clamp(current.turn + sway(), -LIMIT, LIMIT);

    function aim(target: THREE.Vector3, zoom: number, turn: number) {
      const azimuth = THREE.MathUtils.degToRad(view.az + turn);
      const elevation = THREE.MathUtils.degToRad(view.el);
      camera.position.set(
        Math.cos(elevation) * Math.sin(azimuth),
        Math.sin(elevation),
        Math.cos(elevation) * Math.cos(azimuth),
      ).multiplyScalar(view.width / (2 * HALF_FILM)).add(target);
      camera.lookAt(target);
      camera.zoom = zoom;
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
    }

    function applyCamera() {
      const width = Math.max(stage.clientWidth, 1);
      const height = Math.max(stage.clientHeight, 1);
      camera.clearViewOffset();
      camera.aspect = width / height;
      camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(HALF_FILM / camera.aspect));
      // bingkai mengikuti poster; mengecil hanya bila sudut putar membuat alas terpotong
      // (dihitung tanpa ayunan supaya ukuran model tidak ikut berdenyut)
      aim(home, 1, current.turn);
      const point = new THREE.Vector3();
      let reach = 1;
      for (const corner of corners) reach = Math.max(reach, Math.abs(point.copy(corner).project(camera).x));
      const outer = stage.getBoundingClientRect();
      const inner = host.getBoundingClientRect();
      camera.setViewOffset(
        width, height, inner.left - outer.left, inner.top - outer.top, host.clientWidth, host.clientHeight,
      );
      aim(current.target, current.zoom / reach, heading());
    }

    function placeLabels() {
      const point = new THREE.Vector3();
      for (const [id, anchor] of anchors) {
        const label = labelRefs.current[id];
        if (!label) continue;
        point.copy(anchor).project(camera);
        const x = (point.x + 1) / 2;
        const y = (1 - point.y) / 2;
        label.style.left = `${x * 100}%`;
        label.style.top = `${y * 100}%`;
        label.style.visibility = x > 0.02 && x < 0.98 && y > 0.04 && y < 1 ? "visible" : "hidden";
      }
    }

    /** Kendaraan menghadap arah jalan dan rodanya berputar sejauh jarak tempuh. */
    function placeVan() {
      const van = model?.getObjectByName("VAN");
      if (!van) return;
      const eased = travelled < 0.5 ? 2 * travelled ** 2 : 1 - (-2 * travelled + 2) ** 2 / 2;
      const spot = path.getPointAt(eased);
      const ahead = path.getTangentAt(eased);
      van.position.set(spot.x, van.position.y, spot.y);
      van.rotation.set(0, Math.atan2(-ahead.y, ahead.x), 0);
      for (const wheel of wheels) wheel.rotation.z = -(eased * path.getLength()) / WHEEL_RADIUS;
      renderer.shadowMap.needsUpdate = true;
    }

    function draw(now: number) {
      frame = 0;
      const elapsed = Math.max(0, Math.min(now - last, 100));
      const settled =
        Math.abs(goal.turn - current.turn) <= 0.02 &&
        Math.abs(goal.zoom - current.zoom) <= 0.001 &&
        current.target.distanceTo(goal.target) <= 0.01;
      // gerak diam cukup 30 fps supaya hemat baterai
      if (settled && !driving() && (swaying() || pulsing()) && elapsed < 30) return request();
      last = now;

      // sekitar 750 ms sampai diam; langsung bila pengguna meminta gerak dikurangi
      const step = reduced.matches || settled ? 1 : 1 - Math.exp(-Math.min(elapsed, 50) / 160);
      current.turn += (goal.turn - current.turn) * step;
      current.zoom += (goal.zoom - current.zoom) * step;
      current.target.lerp(goal.target, step);
      if (swaying()) swayTime += elapsed;
      if (pulsing()) pulseTime += elapsed;
      if (driving()) {
        travelled = reduced.matches ? 1 : Math.min(1, travelled + elapsed / TRIP_MS);
        placeVan();
        if (travelled === 1) latest.current.onTripEnd?.();
      }
      for (const { material } of lines.values()) {
        material.dashOffset = -(pulseTime / 1200) * (material.dashSize + material.gapSize);
        material.opacity = 0.82 + 0.18 * Math.cos((pulseTime / 2400) * Math.PI * 2);
      }

      applyCamera();
      renderer.render(scene, camera);
      placeLabels();
      host.dataset.turn = current.turn.toFixed(1);
      host.dataset.zoom = current.zoom.toFixed(2);
      host.dataset.heading = heading().toFixed(2);
      host.dataset.routes = String([...lines.values()].filter((line) => line.visible).length);
      // dipakai tes: kendaraan tidak boleh berpindah hanya karena tampilan diganti
      const van = model?.getObjectByName("VAN")?.getWorldPosition(new THREE.Vector3());
      if (van) host.dataset.van = van.toArray().map((value) => value.toFixed(2)).join(" ");
      if (!settled || swaying() || pulsing() || driving()) request();
    }

    function request() {
      if (frame || disposed) return;
      last = Math.max(last, performance.now() - 34);
      frame = requestAnimationFrame(draw);
    }

    function sync() {
      const now = latest.current;
      for (const [id, pad] of pads) pad.visible = now.marks.includes(id);
      for (const [id, line] of lines) line.visible = now.routes.includes(id);

      const drawn: string[] = [];
      for (const [id, rack] of racks) {
        const held = now.stock?.[id];
        const count = held ? cartons(held.units, held.capacity, rack.shelf, rack.total) : rack.base;
        drawn.push(`${id}:${count}`);
        for (const mesh of rack.meshes) {
          if (mesh.count !== count) renderer.shadowMap.needsUpdate = true;
          mesh.count = count;
        }
      }
      host.dataset.cartons = drawn.join(" ");

      if (now.trip !== "go" && travelled !== Number(now.trip === "arrived")) {
        travelled = Number(now.trip === "arrived");
        placeVan();
      }

      const { at, blend, zoom, turn = 0 } = now.pose;
      if (turn !== poseTurn) {
        goal.turn = turn; // ganti bab menggantikan putaran pengguna; reset kembali ke sudut bab
        poseTurn = turn;
      }
      goal.target.copy(home);
      if (at) goal.target.lerp(new THREE.Vector3(...NODES[at].centre), blend);
      goal.zoom = Math.min(Math.max(ZOOM.max, zoom), saved.zoom * zoom);
      saved.turn = goal.turn;
      request();
    }

    apiRef.current = {
      sync,
      rotate(degrees) {
        saved.turn = goal.turn = THREE.MathUtils.clamp(goal.turn + degrees, -LIMIT, LIMIT);
        request();
      },
      zoom(amount) {
        saved.zoom = THREE.MathUtils.clamp(saved.zoom + amount, ZOOM.min, ZOOM.max);
        sync();
      },
      reset() {
        goal.turn = poseTurn;
        saved.zoom = 1;
        swayTime = 0;
        sync();
      },
    };

    loadAssets()
      .then(({ model: loaded, sky }) => {
        if (disposed) return;
        const blur = new THREE.PMREMGenerator(renderer);
        light = blur.fromEquirectangular(sky);
        blur.dispose();
        scene.environment = light.texture;
        model = loaded;
        model.updateMatrixWorld(true);
        model.traverse((object) => {
          if (object instanceof THREE.Mesh) object.castShadow = object.receiveShadow = true;
        });
        const carton = model.getObjectByName("CARTON");
        if (carton) carton.visible = false;
        for (const child of model.children) {
          if (child === carton) continue;
          const box = new THREE.Box3().setFromObject(child);
          if (box.isEmpty()) continue;
          for (const x of [box.min.x, box.max.x])
            for (const z of [box.min.z, box.max.z]) corners.push(new THREE.Vector3(x, 0, z));
        }
        scene.add(model);
        for (const id of NODE_IDS) {
          const node = NODES[id];
          const anchor = model.getObjectByName(node.anchor);
          if (!anchor || !model.getObjectByName(node.group)) throw new Error(`Node ${node.group} tidak ada di GLB`);
          anchors.set(id, anchor.getWorldPosition(new THREE.Vector3()));
          const pad = new THREE.Mesh(
            new THREE.PlaneGeometry(...node.pad).rotateX(-Math.PI / 2),
            new THREE.MeshBasicMaterial({
              color: node.risk ? AMBER : LIME, transparent: true, opacity: 0.42, toneMapped: false,
            }),
          );
          pad.position.set(node.centre[0], 0.012, node.centre[2] + 0.12);
          scene.add(pad);
          pads.set(id, pad);
        }
        for (const id of SHOPS) {
          const rack = buildRack(model, id);
          model.getObjectByName(NODES[id].group)!.add(...rack.meshes);
          racks.set(id, rack);
        }
        for (const name of ["WHEEL_F", "WHEEL_R"]) wheels.push(model.getObjectByName(name)!);
        // Alur informasi jadwal (bukan rute barang): busur dari gudang ke toko.
        const origin = anchors.get("warehouse")!;
        for (const id of SHOPS) {
          const end = anchors.get(id)!;
          const control = origin.clone().add(end).multiplyScalar(0.5);
          control.y += 4;
          const points = new THREE.QuadraticBezierCurve3(origin, control, end).getPoints(48);
          const line = new Line2(
            new LineGeometry().setPositions(points.flatMap((point) => [point.x, point.y, point.z])),
            new LineMaterial({
              color: LIME, linewidth: 3, dashed: true, dashSize: 0.55, gapSize: 0.4,
              transparent: true, depthTest: false, toneMapped: false,
            }),
          );
          line.computeLineDistances();
          line.renderOrder = 1;
          scene.add(line);
          lines.set(id, line);
        }
        placeVan();
        sync();
        current.zoom = goal.zoom;
        current.turn = goal.turn;
        current.target.copy(goal.target);
        latest.current.onStatus("ready");
      })
      .catch((error) => {
        if (disposed) return;
        console.warn("Panggung 3D tidak dapat dimuat:", error);
        latest.current.onStatus("failed");
      });

    const resize = new ResizeObserver(() => {
      renderer.setSize(host.clientWidth, host.clientHeight, false);
      request();
    });
    resize.observe(host);
    // di luar layar atau tab tersembunyi: berhenti merender
    const watch = new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      host.dataset.onscreen = String(onScreen);
      request();
    });
    watch.observe(stage);

    // Geser mendatar memutar; geser tegak tetap menggulir halaman (touch-action: pan-y).
    function down(event: PointerEvent) {
      if (event.button !== 0 || (event.target as HTMLElement).closest("button")) return;
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY, turn: current.turn, moved: false };
      host.setPointerCapture(event.pointerId);
    }
    function move(event: PointerEvent) {
      if (!drag || event.pointerId !== drag.id) return;
      const dx = event.clientX - drag.x;
      if (Math.abs(dx) > 6 || Math.abs(event.clientY - drag.y) > 6) drag.moved = true;
      if (!drag.moved) return;
      goal.turn = current.turn = THREE.MathUtils.clamp(drag.turn - dx * 0.18, -LIMIT, LIMIT);
      request();
    }
    function up(event: PointerEvent) {
      if (!drag || event.pointerId !== drag.id) return;
      const clicked = !drag.moved;
      saved.turn = goal.turn;
      drag = null;
      request();
      if (!clicked || !model || !latest.current.onSelect) return;
      const rect = host.getBoundingClientRect();
      const ray = new THREE.Raycaster();
      ray.setFromCamera(
        new THREE.Vector2(
          ((event.clientX - rect.left) / rect.width) * 2 - 1,
          1 - ((event.clientY - rect.top) / rect.height) * 2,
        ),
        camera,
      );
      let object: THREE.Object3D | null = ray.intersectObject(model, true)[0]?.object ?? null;
      while (object) {
        const hit = NODE_IDS.find((id) => NODES[id].group === object!.name);
        if (hit) return latest.current.onSelect(hit);
        object = object.parent;
      }
    }
    function cancel() {
      drag = null;
      request();
    }
    function lost(event: Event) {
      event.preventDefault();
      latest.current.onStatus("failed");
    }
    host.addEventListener("pointerdown", down);
    host.addEventListener("pointermove", move);
    host.addEventListener("pointerup", up);
    host.addEventListener("pointercancel", cancel);
    renderer.domElement.addEventListener("webglcontextlost", lost);
    document.addEventListener("visibilitychange", request);

    return () => {
      disposed = true;
      cancelAnimationFrame(frame);
      resize.disconnect();
      watch.disconnect();
      document.removeEventListener("visibilitychange", request);
      host.removeEventListener("pointerdown", down);
      host.removeEventListener("pointermove", move);
      host.removeEventListener("pointerup", up);
      host.removeEventListener("pointercancel", cancel);
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      for (const { meshes } of racks.values()) {
        for (const mesh of meshes) mesh.removeFromParent().dispose();
      }
      // geometri model dipakai lagi oleh panggung berikutnya; dispose hanya melepas salinan di GPU ini
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return; // termasuk garis (Line2 turunan Mesh)
        object.geometry.dispose();
        for (const material of [object.material].flat()) material.dispose();
      });
      sun.shadow.map?.dispose();
      light?.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
      apiRef.current = null;
      latest.current.onStatus("loading");
    };
  }, [variant]);

  return (
    <div ref={hostRef} className={styles.canvas}>
      {pins.map((id) => (
        <Pin
          key={id}
          id={id}
          chip={chips[id]}
          selected={selected === id}
          onSelect={onSelect}
          ref={(element: HTMLElement | null) => {
            if (element) labelRefs.current[id] = element;
            else delete labelRefs.current[id];
          }}
          style={{ visibility: "hidden" }}
        />
      ))}
    </div>
  );
}
