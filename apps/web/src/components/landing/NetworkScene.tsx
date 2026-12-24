"use client";

// Panggung 3D hero. Merender hanya saat ada perubahan (putar, fokus, ubah ukuran).
import { useEffect, useImperativeHandle, useRef, type RefObject } from "react";
import * as THREE from "three";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

import styles from "./hero3d.module.css";
import { NODES, NODE_IDS, VIEWS, type NodeId, type SceneHandle, type SceneStatus, type Variant } from "./network";

const LIMIT = 25; // derajat putar ke kiri/kanan dari sudut awal
const HALF_FILM = 18 / 135; // sensor 36 mm, lensa 135 mm: sama dengan kamera poster

type Props = {
  variant: Variant;
  selected: NodeId;
  focused: boolean;
  onSelect: (id: NodeId) => void;
  onStatus: (status: SceneStatus) => void;
  handleRef: RefObject<SceneHandle | null>;
};

type Api = SceneHandle & { focus: (id: NodeId, on: boolean) => void };

export default function NetworkScene({ variant, selected, focused, onSelect, onStatus, handleRef }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const labelRefs = useRef<Partial<Record<NodeId, HTMLButtonElement>>>({});
  const apiRef = useRef<Api | null>(null);
  const callbacks = useRef({ onSelect, onStatus });
  const wanted = useRef({ selected, focused });
  callbacks.current = { onSelect, onStatus };
  wanted.current = { selected, focused };

  useImperativeHandle(handleRef, () => ({
    rotate: (degrees) => apiRef.current?.rotate(degrees),
    reset: () => apiRef.current?.reset(),
  }), []);

  useEffect(() => {
    apiRef.current?.focus(selected, focused);
  }, [selected, focused]);

  useEffect(() => {
    const host = hostRef.current!;
    const view = VIEWS[variant];
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      callbacks.current.onStatus("failed");
      return;
    }
    callbacks.current.onStatus("loading");
    const started = performance.now();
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
    const corners: THREE.Vector3[] = [];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let model: THREE.Object3D | null = null;
    let frame = 0;
    let last = 0;
    let disposed = false;

    function aim(target: THREE.Vector3, zoom: number) {
      const azimuth = THREE.MathUtils.degToRad(view.az + current.turn);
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

    // Canvas lebih lebar daripada panggung supaya model yang difokuskan tidak terpotong,
    // sementara bingkai panggungnya tetap persis sama dengan poster.
    const stage = host.closest<HTMLElement>("[data-stage]") ?? host;

    function applyCamera() {
      const width = Math.max(stage.clientWidth, 1);
      const height = Math.max(stage.clientHeight, 1);
      camera.clearViewOffset();
      camera.aspect = width / height;
      camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(HALF_FILM / camera.aspect));
      // bingkai mengikuti poster; mengecil hanya bila sudut putar membuat alas terpotong
      aim(home, 1);
      const point = new THREE.Vector3();
      let reach = 1;
      for (const corner of corners) reach = Math.max(reach, Math.abs(point.copy(corner).project(camera).x));
      const outer = stage.getBoundingClientRect();
      const inner = host.getBoundingClientRect();
      camera.setViewOffset(
        width, height, inner.left - outer.left, inner.top - outer.top, host.clientWidth, host.clientHeight,
      );
      aim(current.target, current.zoom / reach);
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
      const step = reduced.matches ? 1 : 1 - Math.exp(-Math.min(now - last, 50) / 140);
      last = now;
      current.turn += (goal.turn - current.turn) * step;
      current.zoom += (goal.zoom - current.zoom) * step;
      current.target.lerp(goal.target, step);
      const moving =
        Math.abs(goal.turn - current.turn) > 0.02 ||
        Math.abs(goal.zoom - current.zoom) > 0.001 ||
        current.target.distanceTo(goal.target) > 0.01;
      if (!moving) {
        current.turn = goal.turn;
        current.zoom = goal.zoom;
        current.target.copy(goal.target);
      }
      applyCamera();
      renderer.render(scene, camera);
      placeLabels();
      host.dataset.turn = current.turn.toFixed(1);
      host.dataset.drawCalls = String(renderer.info.render.calls);
      host.dataset.triangles = String(renderer.info.render.triangles);
      if (moving) request();
    }

    function request() {
      if (frame || disposed) return;
      last = Math.max(last, performance.now() - 16);
      frame = requestAnimationFrame(draw);
    }

    function focus(id: NodeId, on: boolean) {
      for (const [key, pad] of pads) pad.visible = key === id;
      const centre = centres.get(id);
      if (on && centre) {
        goal.target.copy(home).lerp(centre, 0.6);
        goal.zoom = 1.16;
      } else {
        goal.target.copy(home);
        goal.zoom = 1;
      }
      request();
    }

    apiRef.current = {
      focus,
      rotate(degrees) {
        goal.turn = THREE.MathUtils.clamp(goal.turn + degrees, -LIMIT, LIMIT);
        request();
      },
      reset() {
        goal.turn = 0;
        focus(wanted.current.selected, false);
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
            new THREE.MeshBasicMaterial({ color: node.tone, transparent: true, opacity: 0.85, toneMapped: false }),
          );
          pad.position.set(centre.x, 0.012, centre.z);
          scene.add(pad);
          pads.set(id, pad);
        }
        renderer.shadowMap.needsUpdate = true;
        focus(wanted.current.selected, wanted.current.focused);
        current.zoom = goal.zoom;
        current.target.copy(goal.target);
        host.dataset.readyMs = String(Math.round(performance.now() - started));
        request();
        callbacks.current.onStatus("ready");
      })
      .catch(() => {
        if (!disposed) callbacks.current.onStatus("failed");
      });

    const resize = new ResizeObserver(() => {
      renderer.setSize(host.clientWidth, host.clientHeight, false);
      request();
    });
    resize.observe(host);

    // Geser mendatar memutar; geser tegak tetap menggulir halaman (touch-action: pan-y).
    let drag: { id: number; x: number; y: number; turn: number; moved: boolean } | null = null;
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
        if (hit) return callbacks.current.onSelect(hit);
        object = object.parent;
      }
    }
    function cancel() {
      drag = null;
    }
    function lost(event: Event) {
      event.preventDefault();
      callbacks.current.onStatus("failed");
    }
    host.addEventListener("pointerdown", down);
    host.addEventListener("pointermove", move);
    host.addEventListener("pointerup", up);
    host.addEventListener("pointercancel", cancel);
    renderer.domElement.addEventListener("webglcontextlost", lost);

    return () => {
      disposed = true;
      cancelAnimationFrame(frame);
      resize.disconnect();
      host.removeEventListener("pointerdown", down);
      host.removeEventListener("pointermove", move);
      host.removeEventListener("pointerup", up);
      host.removeEventListener("pointercancel", cancel);
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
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
        <button
          key={id}
          type="button"
          ref={(element) => {
            if (element) labelRefs.current[id] = element;
          }}
          className={styles.pin}
          data-tone={NODES[id].status}
          aria-pressed={selected === id}
          style={{ visibility: "hidden" }}
          onClick={() => onSelect(id)}
        >
          {NODES[id].label}
        </button>
      ))}
    </div>
  );
}
