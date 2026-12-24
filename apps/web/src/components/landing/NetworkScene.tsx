"use client";

// Panggung 3D hero. Merender hanya bila ada yang berubah: putar, fokus, ganti mode, atau gerak ringan.
import { useEffect, useImperativeHandle, useRef, type RefObject } from "react";
import * as THREE from "three";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Line2 } from "three/addons/lines/Line2.js";
import { LineGeometry } from "three/addons/lines/LineGeometry.js";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";

import { Pin } from "./Pin";
import styles from "./hero.module.css";
import { NODES, NODE_IDS, SWAPPED, VIEWS } from "./network";
import type { Mode, NodeId, SceneHandle, SceneStatus, Variant } from "./network";

const LIMIT = 25; // derajat putar ke kiri/kanan dari sudut awal
const SWAY = 3; // ayunan diam, derajat
const ZOOM = { min: 0.9, max: 1.25, focus: 1.16 };
const HALF_FILM = 18 / 135; // sensor 36 mm, lensa 135 mm: sama dengan kamera poster
const LIME = 0xb8ed90;
const AMBER = 0xf5ba70;

type Props = {
  variant: Variant;
  mode: Mode;
  paused: boolean;
  selected: NodeId;
  focused: boolean;
  onSelect: (id: NodeId) => void;
  onStatus: (status: SceneStatus) => void;
  handleRef: RefObject<SceneHandle | null>;
};

type Api = SceneHandle & { sync: () => void };

export default function NetworkScene(props: Props) {
  const { variant, mode, paused, selected, focused, onSelect, handleRef } = props;
  const hostRef = useRef<HTMLDivElement>(null);
  const labelRefs = useRef<Partial<Record<NodeId, HTMLButtonElement>>>({});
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
  }, [mode, paused, selected, focused]);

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
    renderer.toneMapping = THREE.LinearToneMapping;
    renderer.toneMappingExposure = 1.33; // disamakan dengan terang poster
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.shadowMap.autoUpdate = false; // model dan lampu diam: bayangan cukup dihitung sekali
    renderer.domElement.setAttribute("aria-hidden", "true");
    host.prepend(renderer.domElement);

    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xf1f7f4, 0x56675c, 1.75));
    const sun = new THREE.DirectionalLight(0xffedd2, 1.75);
    sun.position.set(-20, 26, 22);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = sun.shadow.camera.bottom = -18;
    sun.shadow.camera.right = sun.shadow.camera.top = 18;
    sun.shadow.camera.far = 90;
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.03;
    const fill = new THREE.DirectionalLight(0xdcebff, 0.55);
    fill.position.set(24, 14, 14);
    scene.add(sun, fill);

    const camera = new THREE.PerspectiveCamera(10, 1, 20, 300);
    const home = new THREE.Vector3(...view.target);
    const current = { turn: 0, zoom: 1, target: home.clone() };
    const goal = { turn: 0, zoom: 1, target: home.clone() };
    const anchors = new Map<NodeId, THREE.Vector3>();
    const centres = new Map<NodeId, THREE.Vector3>();
    const pads = new Map<NodeId, THREE.Mesh>();
    const routes: Line2[] = [];
    const corners: THREE.Vector3[] = [];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    // Canvas lebih lebar daripada panggung supaya model yang difokuskan tidak terpotong,
    // sementara bingkai panggungnya tetap persis sama dengan poster.
    const stage = host.closest<HTMLElement>("[data-stage]") ?? host;

    let model: THREE.Object3D | null = null;
    let drag: { id: number; x: number; y: number; turn: number; moved: boolean } | null = null;
    let userZoom = 1;
    let swayTime = 0;
    let pulseTime = 0;
    let onScreen = true;
    let frame = 0;
    let last = 0;
    let disposed = false;

    const visible = () => onScreen && document.visibilityState === "visible";
    const swaying = () => !latest.current.paused && !latest.current.focused && !drag && visible();
    const pulsing = () => !latest.current.paused && latest.current.mode === "usulan" && visible();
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

    function draw(now: number) {
      frame = 0;
      const elapsed = Math.max(0, Math.min(now - last, 100));
      const settled =
        Math.abs(goal.turn - current.turn) <= 0.02 &&
        Math.abs(goal.zoom - current.zoom) <= 0.001 &&
        current.target.distanceTo(goal.target) <= 0.01;
      // gerak diam cukup 30 fps supaya hemat baterai
      if (settled && (swaying() || pulsing()) && elapsed < 30) return request();
      last = now;

      // sekitar 750 ms sampai diam; langsung bila pengguna meminta gerak dikurangi
      const step = reduced.matches || settled ? 1 : 1 - Math.exp(-Math.min(elapsed, 50) / 160);
      current.turn += (goal.turn - current.turn) * step;
      current.zoom += (goal.zoom - current.zoom) * step;
      current.target.lerp(goal.target, step);
      if (swaying()) swayTime += elapsed;
      if (pulsing()) pulseTime += elapsed;
      for (const route of routes) {
        const material = route.material;
        material.dashOffset = -(pulseTime / 1200) * (material.dashSize + material.gapSize);
        material.opacity = 0.82 + 0.18 * Math.cos((pulseTime / 2400) * Math.PI * 2);
      }

      applyCamera();
      renderer.render(scene, camera);
      placeLabels();
      host.dataset.turn = current.turn.toFixed(1);
      host.dataset.zoom = current.zoom.toFixed(2);
      host.dataset.heading = heading().toFixed(2);
      host.dataset.routes = String(routes.filter((route) => route.visible).length);
      // dipakai tes: kendaraan tidak boleh berpindah hanya karena tampilan diganti
      const van = model?.getObjectByName("VAN")?.getWorldPosition(new THREE.Vector3());
      if (van) host.dataset.van = van.toArray().map((value) => value.toFixed(2)).join(" ");
      if (!settled || swaying() || pulsing()) request();
    }

    function request() {
      if (frame || disposed) return;
      last = Math.max(last, performance.now() - 34);
      frame = requestAnimationFrame(draw);
    }

    function sync() {
      const { selected: id, focused: on, mode: shown } = latest.current;
      for (const [key, pad] of pads) pad.visible = key === id;
      for (const route of routes) route.visible = shown === "usulan";
      const centre = centres.get(id);
      if (on && centre) {
        goal.target.copy(home).lerp(centre, 0.6);
        goal.zoom = Math.min(ZOOM.max, userZoom * ZOOM.focus);
      } else {
        goal.target.copy(home);
        goal.zoom = userZoom;
      }
      request();
    }

    apiRef.current = {
      sync,
      rotate(degrees) {
        goal.turn = THREE.MathUtils.clamp(goal.turn + degrees, -LIMIT, LIMIT);
        request();
      },
      zoom(amount) {
        userZoom = THREE.MathUtils.clamp(userZoom + amount, ZOOM.min, ZOOM.max);
        sync();
      },
      reset() {
        goal.turn = 0;
        userZoom = 1;
        swayTime = 0;
        sync();
      },
    };

    const draco = new DRACOLoader();
    new GLTFLoader()
      .setDRACOLoader(draco)
      .loadAsync("/landing/v3/network.glb")
      .then((gltf) => {
        if (disposed) return;
        model = gltf.scene;
        model.updateMatrixWorld(true);
        model.traverse((object) => {
          if (object instanceof THREE.Mesh) object.castShadow = object.receiveShadow = true;
        });
        for (const child of model.children) {
          const box = new THREE.Box3().setFromObject(child);
          if (box.isEmpty()) continue;
          for (const x of [box.min.x, box.max.x])
            for (const z of [box.min.z, box.max.z]) corners.push(new THREE.Vector3(x, 0, z));
        }
        scene.add(model);
        for (const id of NODE_IDS) {
          const node = NODES[id];
          const anchor = model.getObjectByName(node.anchor);
          const group = model.getObjectByName(node.group);
          if (!anchor || !group) throw new Error(`Node ${node.group} tidak ada di GLB`);
          anchors.set(id, anchor.getWorldPosition(new THREE.Vector3()));
          const centre = new THREE.Box3().setFromObject(group).getCenter(new THREE.Vector3());
          centres.set(id, centre);
          const pad = new THREE.Mesh(
            new THREE.PlaneGeometry(...node.pad).rotateX(-Math.PI / 2),
            new THREE.MeshBasicMaterial({
              color: node.risk ? AMBER : LIME, transparent: true, opacity: 0.85, toneMapped: false,
            }),
          );
          pad.position.set(centre.x, 0.012, centre.z);
          scene.add(pad);
          pads.set(id, pad);
        }
        // Alur informasi jadwal (bukan rute barang): busur dari gudang ke toko yang ditukar.
        const origin = anchors.get("warehouse")!;
        for (const id of SWAPPED) {
          const end = anchors.get(id)!;
          const control = origin.clone().add(end).multiplyScalar(0.5);
          control.y += 4;
          const points = new THREE.QuadraticBezierCurve3(origin, control, end).getPoints(48);
          const route = new Line2(
            new LineGeometry().setPositions(points.flatMap((point) => [point.x, point.y, point.z])),
            new LineMaterial({
              color: LIME, linewidth: 3, dashed: true, dashSize: 0.55, gapSize: 0.4,
              transparent: true, depthTest: false, toneMapped: false,
            }),
          );
          route.computeLineDistances();
          route.renderOrder = 1;
          scene.add(route);
          routes.push(route);
        }
        renderer.shadowMap.needsUpdate = true;
        sync();
        current.zoom = goal.zoom;
        current.target.copy(goal.target);
        latest.current.onStatus("ready");
      })
      .catch(() => {
        if (!disposed) latest.current.onStatus("failed");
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
      drag = null;
      request();
      if (!clicked || !model) return;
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
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return; // termasuk garis (Line2 turunan Mesh)
        object.geometry.dispose();
        for (const material of [object.material].flat()) material.dispose();
      });
      sun.shadow.map?.dispose();
      draco.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
      apiRef.current = null;
    };
  }, [variant]);

  return (
    <div ref={hostRef} className={styles.canvas}>
      {NODE_IDS.map((id) => (
        <Pin
          key={id}
          id={id}
          mode={mode}
          selected={selected === id}
          onSelect={onSelect}
          ref={(element) => {
            if (element) labelRefs.current[id] = element;
          }}
          style={{ visibility: "hidden" }}
        />
      ))}
    </div>
  );
}
