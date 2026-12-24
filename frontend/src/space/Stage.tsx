import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { api, fileName, thumb, type Found, type Photo, type SpaceData, type Subject } from "../lib/api";
import { setOrigin } from "../lib/origin";
import { gelColor } from "../ui/Gel";
import { rove } from "../ui/roving";
import { CAMERA, FEATURED, FOV, Scene, viewHeight, type Box, type Placed, type Shown } from "./scene";

const HOUSE = "#0e082a"; // the same as --color-house
const BACK = 14; // how far behind the front plane the beams are
const SHARP = 40; // pictures shown with their own, larger image

type Walk = (from: number | null, x: number, y: number) => Placed | null;
const STEPS: Record<string, [number, number] | undefined> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, 1],
  ArrowDown: [0, -1],
};
const EMPTY: Shown = { placed: [], maybe: null };

type Props = {
  photos: Photo[];
  version: string; // changes when the library has changed enough to arrange it again
  found: Found | null;
  people: Subject[]; // whose lights are on
  still: boolean; // reduced motion
  onOpen: (id: number) => void;
  onFail: () => void;
};

export default function Stage({ photos, version, found, people, still, onOpen, onFail }: Props) {
  const [space, setSpace] = useState<SpaceData | null>(null);
  const [{ placed, maybe }, setShown] = useState(EMPTY);
  const names = useMemo(() => new Map(photos.map((p) => [p.id, fileName(p.path)])), [photos]);
  const highlight = useRef<(id: number | null) => void>(() => {});
  const walk = useRef<Walk>(() => null);
  const [visit, setVisit] = useState<Placed | null>(null); // the picture reached by arrow keys
  const [tab, setTab] = useState(0);
  useEffect(() => setTab(0), [placed]);

  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const leaveVisit = useCallback(() => setVisit(null), []);

  // A sheet can be gone when the library changes between two requests: ask again, a few times.
  const [retry, setRetry] = useState(0);
  const waiting = useRef(0);
  const onStale = useCallback(() => {
    window.clearTimeout(waiting.current);
    waiting.current = window.setTimeout(() => setRetry((n) => Math.min(n + 1, 5)), 1500);
  }, []);
  useEffect(() => () => window.clearTimeout(waiting.current), []);
  useEffect(() => {
    let current = true;
    api.space().then((s) => current && setSpace(s), () => current && onFail());
    return () => {
      current = false;
    };
  }, [version, retry, onFail]);

  return (
    <div className="fixed inset-0">
      <Canvas
        aria-hidden="true"
        frameloop="demand"
        flat
        dpr={[1, 1.5]}
        camera={{ fov: FOV, position: [0, 0, CAMERA], near: 0.1, far: 120 }}
        gl={{ antialias: false, powerPreference: "high-performance", stencil: false }}
        onCreated={({ gl }) => {
          gl.setClearColor(HOUSE);
          // Leaving the stage releases the graphics context too; that is not a failure.
          gl.domElement.addEventListener("webglcontextlost", () => mounted.current && onFail());
        }}
      >
        {space && (
          <Pictures
            space={space}
            photos={photos}
            found={found}
            people={people}
            still={still}
            onOpen={onOpen}
            onPlaced={setShown}
            highlight={highlight}
            walk={walk}
            onLeave={leaveVisit}
            onStale={onStale}
          />
        )}
      </Canvas>
      {!found && space && (
        <button
          type="button"
          className={visit ? "pointer-events-none absolute" : "sr-only"}
          style={visit?.box}
          aria-label={visit ? names.get(visit.id) : "Your pictures. Use the arrow keys to walk through them"}
          onFocus={() => setVisit((v) => v ?? walk.current(null, 0, 0))}
          onBlur={() => {
            setVisit(null);
            highlight.current(null);
          }}
          onKeyDown={(e) => {
            const step = STEPS[e.key];
            if (!step) return;
            e.preventDefault();
            setVisit((v) => walk.current(v?.id ?? null, ...step) ?? v);
          }}
          onClick={() => {
            if (!visit) return setVisit(walk.current(null, 0, 0));
            setOrigin(new DOMRect(visit.box.left, visit.box.top, visit.box.width, visit.box.height));
            onOpen(visit.id);
          }}
        />
      )}
      {found && maybe !== null && (
        <h2 className="appear-late pointer-events-none absolute left-4 text-2xl sm:left-8" style={{ top: maybe }}>
          These might also fit
        </h2>
      )}
      {found && (
        <ul aria-label={found.results.length ? "Matches" : "Closest pictures"} onKeyDown={rove}>
          {placed.map(({ id, box }, i) => (
            <li key={id}>
              <button
                type="button"
                className="absolute"
                tabIndex={i === tab ? 0 : -1}
                style={box}
                aria-label={names.get(id)}
                onPointerEnter={() => highlight.current(id)}
                onPointerLeave={() => highlight.current(null)}
                onFocus={() => {
                  setTab(i);
                  highlight.current(id);
                }}
                onBlur={() => highlight.current(null)}
                onClick={(e) => {
                  setOrigin(e.currentTarget.getBoundingClientRect());
                  onOpen(id);
                }}
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const VERTEX = /* glsl */ `
  attribute vec4 aPlace;
  attribute vec2 aLook;
  attribute vec2 aCell;
  uniform float uCell;
  varying vec2 vUv;
  varying float vLight;
  void main() {
    vUv = (aCell + mix(vec2(0.01), vec2(0.99), uv)) * uCell;
    vLight = aLook.y;
    vec3 p = vec3(position.x * aPlace.w * aLook.x, position.y * aPlace.w, 0.0) + aPlace.xyz;
    gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
  }
`;
const SHARP_VERTEX = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;
const paint = (light: string) => /* glsl */ `
  uniform sampler2D uMap;
  uniform vec3 uHouse;
  varying vec2 vUv;
  ${light}
  void main() {
    gl_FragColor = vec4(mix(uHouse, texture2D(uMap, vUv).rgb, LIGHT), 1.0);
    #include <colorspace_fragment>
  }
`;
const FRAGMENT = paint("varying float vLight;\n#define LIGHT vLight");
const SHARP_FRAGMENT = paint("uniform float uLight;\n#define LIGHT uLight");
const BEAM_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform float uPower;
  uniform float uAim;
  uniform float uMeet; // how far down the beams cross
  varying vec2 vUv;
  void main() {
    float fall = 1.0 - vUv.y;
    float middle = 0.5 - uAim * (1.0 - fall / uMeet);
    float reach = mix(0.015, 0.2, fall);
    float across = abs(vUv.x - middle) / reach;
    float beam = smoothstep(1.0, 0.55, across) * (0.35 + 0.65 * exp(-fall * 1.6));
    gl_FragColor = vec4(uColor * beam * uPower, 1.0);
    #include <colorspace_fragment>
  }
`;

const houseColor = new THREE.Color(HOUSE);

async function loadTexture(url: string) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not load ${url}`);
  const bitmap = await createImageBitmap(await response.blob(), { imageOrientation: "flipY" });
  const texture = new THREE.Texture(bitmap);
  texture.flipY = false;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.anisotropy = 2;
  texture.needsUpdate = true;
  texture.addEventListener("dispose", () => bitmap.close());
  return texture;
}

/** A CSS color as numbers the graphics chip understands. */
function cssColor(value: string) {
  const probe = document.createElement("span");
  probe.style.color = value;
  document.body.append(probe);
  const context = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  context.fillStyle = getComputedStyle(probe).color;
  probe.remove();
  context.fillRect(0, 0, 1, 1);
  const [r, g, b] = context.getImageData(0, 0, 1, 1).data;
  return new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
}

type SharpPicture = { mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>; used: number };

type InnerProps = {
  space: SpaceData;
  photos: Photo[];
  found: Found | null;
  people: Subject[];
  still: boolean;
  onOpen: (id: number) => void;
  onPlaced: (shown: Shown) => void;
  highlight: { current: (id: number | null) => void };
  walk: { current: Walk };
  onLeave: () => void;
  onStale: () => void;
};

function Pictures({ space, photos, found, people, still, onOpen, onPlaced, highlight, walk, onLeave, onStale }: InnerProps) {
  const { scene, camera, gl, size, invalidate, setDpr } = useThree();
  const view = camera as THREE.PerspectiveCamera;
  const previous = useRef<Scene | null>(null);
  const world = useMemo(() => {
    const next = new Scene(space, photos, previous.current);
    previous.current = next;
    return next;
    // Built from `space`; `photos` only adds the proportions that arrive with it.
  }, [space]);

  const sheets = useRef<{ geometry: THREE.InstancedBufferGeometry; index: number[] }[]>([]);
  const sharp = useRef(new Map<number, SharpPicture>());
  const loading = useRef(new Set<number>());
  const beams = useRef(new Map<number, { mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>; goal: number }>());
  const featured = useRef<number[]>([]);
  const plane = useMemo(() => new THREE.PlaneGeometry(1, 1), []);
  // `goal` is where the camera heads; `rest` remembers where the user was before searching.
  const eye = useRef({ goal: new THREE.Vector3(0, 0, CAMERA), rest: new THREE.Vector3(0, 0, CAMERA) });
  const lean = useRef({ x: 0, y: 0, toX: 0, toY: 0 });
  const pace = useRef({ last: 0, frames: 0, total: 0, dpr: Math.min(1.5, window.devicePixelRatio) });
  const meet = useRef(0.55);
  const searching = found !== null;

  // One mesh per thumbnail sheet, so the whole library takes a handful of draw calls.
  useEffect(() => {
    let current = true;
    const across = space.size / space.cell;
    const made: THREE.Mesh[] = [];
    sheets.current = [];
    for (const sheet of space.sheets) {
      const cells = sheet.photos.flatMap((id, cell) => {
        const index = world.at.get(id);
        return index === undefined ? [] : [{ index, cell }];
      });
      const geometry = new THREE.InstancedBufferGeometry();
      geometry.index = plane.index;
      geometry.setAttribute("position", plane.attributes.position);
      geometry.setAttribute("uv", plane.attributes.uv);
      geometry.instanceCount = cells.length;
      const attribute = (width: number) =>
        new THREE.InstancedBufferAttribute(new Float32Array(cells.length * width), width);
      geometry.setAttribute("aPlace", attribute(4).setUsage(THREE.DynamicDrawUsage));
      geometry.setAttribute("aLook", attribute(2).setUsage(THREE.DynamicDrawUsage));
      const corner = attribute(2);
      cells.forEach(({ cell }, i) =>
        corner.setXY(i, cell % across, across - 1 - Math.floor(cell / across)),
      );
      geometry.setAttribute("aCell", corner);
      loadTexture(`/api/space/sheets/${sheet.key}`).then(
        (map) => {
          if (!current) return map.dispose();
          const material = new THREE.ShaderMaterial({
            vertexShader: VERTEX,
            fragmentShader: FRAGMENT,
            uniforms: {
              uMap: { value: map },
              uHouse: { value: houseColor },
              uCell: { value: 1 / across },
            },
          });
          const mesh = new THREE.Mesh(geometry, material);
          mesh.frustumCulled = false;
          made.push(mesh);
          scene.add(mesh);
          sheets.current.push({ geometry, index: cells.map((c) => c.index) });
          invalidate();
        },
        () => current && onStale(),
      );
    }
    return () => {
      current = false;
      for (const mesh of made) {
        scene.remove(mesh);
        const material = mesh.material as THREE.ShaderMaterial;
        material.uniforms.uMap.value.dispose();
        material.dispose();
        mesh.geometry.dispose();
      }
    };
  }, [world, space, plane, scene, onStale, invalidate]);

  // The lighting cue.
  useLayoutEffect(() => {
    const time = performance.now();
    if (found) {
      const title = (
        document.getElementById("result-note") ?? document.getElementById("result-title")
      )?.getBoundingClientRect();
      const dock = document.getElementById("dock")?.getBoundingClientRect();
      const side = size.width < 640 ? 16 : 32;
      const top = (title?.bottom ?? 80) + 20;
      const area: Box = {
        left: side,
        top,
        width: size.width - side * 2,
        height: Math.max(60, (dock?.top ?? size.height) - top - 12),
      };
      const shown = world.show(found, area, size, time, people.length > 0);
      const last = Math.max(...shown.placed.map((p) => p.box.top + p.box.height));
      meet.current = 0.5 + ((top + last) / 2 / size.height - 0.5) / 1.1;
      featured.current = shown.placed.map((p) => p.id);
      onPlaced(shown);
      eye.current.goal.set(0, 0, CAMERA);
    } else {
      featured.current = [];
      onPlaced(EMPTY);
      world.goHome(time);
      eye.current.goal.copy(eye.current.rest);
    }
    if (still) {
      world.finish();
      view.position.copy(eye.current.goal);
    }
    pace.current.last = 0;
    invalidate();
  }, [world, found, size.width, size.height, still, onPlaced, view, invalidate]);

  // One beam for each person whose light is on. Beams overlap where people are searched together.
  const lights = people.map((p) => `${p.id}-${p.color}`).join(",");
  useEffect(() => {
    people.forEach((person, i) => {
      const { id } = person;
      let beam = beams.current.get(id);
      if (!beam) {
        const material = new THREE.ShaderMaterial({
          vertexShader: SHARP_VERTEX,
          fragmentShader: BEAM_FRAGMENT,
          uniforms: {
            uColor: { value: cssColor(gelColor(person)) },
            uPower: { value: 0 },
            uAim: { value: 0 },
            uMeet: { value: 0.55 },
          },
          blending: THREE.AdditiveBlending,
          depthWrite: false,
          transparent: true,
        });
        beam = { mesh: new THREE.Mesh(plane, material), goal: 0 };
        beam.mesh.renderOrder = -1;
        scene.add(beam.mesh);
        beams.current.set(id, beam);
      }
      beam.mesh.material.uniforms.uAim.value = people.length > 1 ? 0.3 * (0.5 - i / (people.length - 1)) * 2 : 0.12;
      beam.goal = searching ? 0.5 : 0.85;
    });
    for (const [id, beam] of beams.current) if (!people.some((p) => p.id === id)) beam.goal = 0;
    invalidate();
  }, [lights, searching, plane, scene, invalidate]);

  // Everything this component put on the graphics chip goes away with it.
  useEffect(
    () => () => {
      for (const { mesh } of [...sharp.current.values(), ...beams.current.values()]) {
        scene.remove(mesh);
        mesh.material.uniforms.uMap?.value.dispose();
        mesh.material.dispose();
      }
      sharp.current.clear();
      beams.current.clear();
      plane.dispose();
    },
    [scene, plane],
  );

  useEffect(() => {
    highlight.current = (id) => {
      if (world.hover(id)) invalidate();
    };
    walk.current = (from, x, y) => {
      const { goal, rest } = eye.current;
      const next = world.walk(from, { x, y }, goal);
      if (!next) return null;
      goal.set(next.x, next.y, Math.max(goal.z > 12 ? CAMERA : goal.z, next.z + 6));
      rest.copy(goal);
      world.hover(next.id);
      invalidate();
      const pixels = size.height / viewHeight(goal.z - next.z - 0.35);
      const width = next.width * pixels;
      const height = next.height * pixels;
      const box = { left: (size.width - width) / 2, top: (size.height - height) / 2, width, height };
      return { id: next.id, box };
    };
  }, [world, highlight, walk, size.width, size.height, invalidate]);

  // Dragging moves through the library, the wheel goes deeper, a click opens.
  useEffect(() => {
    const canvas = gl.domElement;
    let grip: { x: number; y: number; moved: number } | null = null;
    const unit = () => viewHeight(1) / canvas.clientHeight;
    const point = (e: { clientX: number; clientY: number }) => ({
      x: (e.clientX - canvas.clientWidth / 2) * unit(),
      y: (canvas.clientHeight / 2 - e.clientY) * unit(),
    });
    const pick = (e: PointerEvent) => {
      const p = point(e);
      return world.pick(p.x, p.y, view.position);
    };
    const limit = () => {
      const { goal, rest } = eye.current;
      const far = Math.max(CAMERA, (world.height / viewHeight(1)) * 1.05 + 2);
      goal.z = THREE.MathUtils.clamp(goal.z, -3, far);
      goal.x = THREE.MathUtils.clamp(goal.x, -world.width / 2, world.width / 2);
      goal.y = THREE.MathUtils.clamp(goal.y, -world.height / 2, world.height / 2);
      rest.copy(goal);
      onLeave();
      invalidate();
    };
    const down = (e: PointerEvent) => {
      if (e.button) return;
      grip = { x: e.clientX, y: e.clientY, moved: 0 };
      canvas.setPointerCapture(e.pointerId);
    };
    const move = (e: PointerEvent) => {
      if (!still) {
        lean.current.toX = (e.clientX / canvas.clientWidth - 0.5) * 0.7;
        lean.current.toY = (0.5 - e.clientY / canvas.clientHeight) * 0.4;
        invalidate();
      }
      if (!grip) {
        const over = searching ? null : pick(e);
        canvas.style.cursor = searching ? "default" : over === null ? "grab" : "pointer";
        if (!searching && world.hover(over)) invalidate();
        return;
      }
      const dx = e.clientX - grip.x;
      const dy = e.clientY - grip.y;
      grip = { x: e.clientX, y: e.clientY, moved: grip.moved + Math.abs(dx) + Math.abs(dy) };
      if (searching || grip.moved < 5) return;
      canvas.style.cursor = "grabbing";
      const reach = Math.max(2, view.position.z + 2) * unit();
      eye.current.goal.x -= dx * reach;
      eye.current.goal.y += dy * reach;
      limit();
    };
    const up = (e: PointerEvent) => {
      const click = grip && grip.moved < 5;
      grip = null;
      if (!click || searching) return;
      const id = pick(e);
      if (id === null) return;
      setOrigin(rectOf(world, id, view.position, canvas));
      onOpen(id);
    };
    const leave = () => {
      lean.current.toX = lean.current.toY = 0;
      world.hover(null);
      invalidate();
    };
    const wheel = (e: WheelEvent) => {
      e.preventDefault();
      if (searching) return;
      const p = point(e);
      const { goal } = eye.current;
      const before = goal.z;
      const pixels = e.deltaY * (e.deltaMode === 1 ? 30 : 1);
      goal.z = THREE.MathUtils.clamp(goal.z + pixels * 0.009, -3, 60);
      goal.x += p.x * (before - goal.z);
      goal.y += p.y * (before - goal.z);
      limit();
    };
    canvas.addEventListener("pointerdown", down);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", leave);
    canvas.addEventListener("pointerleave", leave);
    canvas.addEventListener("wheel", wheel, { passive: false });
    canvas.style.touchAction = "none";
    return () => {
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", up);
      canvas.removeEventListener("pointercancel", leave);
      canvas.removeEventListener("pointerleave", leave);
      canvas.removeEventListener("wheel", wheel);
    };
  }, [world, gl, view, searching, still, onOpen, onLeave, invalidate]);

  function wantSharp(): number[] {
    if (searching) return featured.current;
    const { x, y, z } = view.position;
    const near: { id: number; size: number }[] = [];
    for (let i = 0; i < world.ids.length; i++) {
      const o = i * 5;
      const distance = z - world.now[o + 2];
      if (distance < 0.5) continue;
      const half = viewHeight(distance) / 2 + 1;
      if (Math.abs(world.now[o + 1] - y) > half) continue;
      if (Math.abs(world.now[o] - x) > half * view.aspect + 1) continue;
      const pixels = (world.now[o + 3] / viewHeight(distance)) * size.height;
      if (pixels > space.cell * 0.75) near.push({ id: world.ids[i], size: pixels });
    }
    return near.sort((a, b) => b.size - a.size).slice(0, SHARP).map((n) => n.id);
  }

  function sharpen() {
    const time = performance.now();
    for (const id of wantSharp()) {
      const have = sharp.current.get(id);
      if (have) {
        have.used = time;
        continue;
      }
      if (loading.current.has(id) || loading.current.size >= 6) continue;
      loading.current.add(id);
      loadTexture(thumb(id))
        .then((map) => {
          if (!plane.attributes.position || !world.at.has(id)) return map.dispose();
          const material = new THREE.ShaderMaterial({
            vertexShader: SHARP_VERTEX,
            fragmentShader: SHARP_FRAGMENT,
            uniforms: { uMap: { value: map }, uHouse: { value: houseColor }, uLight: { value: 0 } },
          });
          const mesh = new THREE.Mesh(plane, material);
          mesh.visible = false;
          scene.add(mesh);
          sharp.current.set(id, { mesh, used: performance.now() });
        })
        .catch(() => {})
        .finally(() => {
          loading.current.delete(id);
          invalidate();
        });
    }
    const extra = sharp.current.size - (SHARP + FEATURED);
    if (extra > 0) {
      const oldest = [...sharp.current].sort((a, b) => a[1].used - b[1].used).slice(0, extra);
      for (const [id, { mesh }] of oldest) {
        scene.remove(mesh);
        mesh.material.uniforms.uMap.value.dispose();
        mesh.material.dispose();
        sharp.current.delete(id);
      }
    }
  }

  useFrame(() => {
    const time = performance.now();
    const p = pace.current;
    const gap = p.last ? time - p.last : 16;
    const delta = Math.min(50, gap);
    let busy = world.step(time, delta, still);

    // The camera glides to its goal.
    const { goal } = eye.current;
    const follow = still ? 1 : 1 - Math.exp(-delta / 120);
    if (view.position.distanceToSquared(goal) > 1e-6) {
      view.position.lerp(goal, follow);
      busy = true;
    }
    // Leaning looks past the front plane like through a window: the front stays, depth shifts.
    const l = lean.current;
    if (Math.abs(l.toX - l.x) + Math.abs(l.toY - l.y) > 0.002) {
      l.x += (l.toX - l.x) * (1 - Math.exp(-delta / 160));
      l.y += (l.toY - l.y) * (1 - Math.exp(-delta / 160));
      busy = true;
    }
    const pixels = size.height / viewHeight(Math.max(1, view.position.z));
    const back = view.position.clone();
    view.position.x += l.x;
    view.position.y += l.y;
    view.setViewOffset(size.width, size.height, -l.x * pixels, l.y * pixels, size.width, size.height);
    view.updateMatrixWorld();

    for (const beam of beams.current.values()) {
      const power = beam.mesh.material.uniforms.uPower;
      const left = beam.goal - power.value;
      if (Math.abs(left) > 0.003) {
        power.value += left * (still ? 1 : 1 - Math.exp(-delta / 140));
        busy = true;
      } else power.value = beam.goal;
      // Behind the whole library, or just behind the matches once the rest is in the dark:
      // either way the color never touches a picture that is lit.
      const back = searching ? 1.2 : BACK;
      const height = viewHeight(CAMERA + back) * 1.1;
      beam.mesh.position.z = -back;
      beam.mesh.scale.set(height * 2.2, height, 1);
      beam.mesh.material.uniforms.uMeet.value = searching ? meet.current : 0.55;
      beam.mesh.visible = power.value > 0.003;
    }

    const { now, ratio } = world;
    for (const { geometry, index } of sheets.current) {
      const place = geometry.attributes.aPlace as THREE.InstancedBufferAttribute;
      const look = geometry.attributes.aLook as THREE.InstancedBufferAttribute;
      const a = place.array as Float32Array;
      const b = look.array as Float32Array;
      for (let k = 0; k < index.length; k++) {
        const o = index[k] * 5;
        a[k * 4] = now[o];
        a[k * 4 + 1] = now[o + 1];
        a[k * 4 + 2] = now[o + 2];
        a[k * 4 + 3] = now[o + 3];
        b[k * 2] = ratio[index[k]];
        b[k * 2 + 1] = now[o + 4];
      }
      place.needsUpdate = true;
      look.needsUpdate = true;
    }
    for (const [id, { mesh }] of sharp.current) {
      const i = world.at.get(id);
      mesh.visible = i !== undefined;
      if (i === undefined) continue;
      const o = i * 5;
      mesh.position.set(now[o], now[o + 1], now[o + 2] + 0.004);
      mesh.scale.set(now[o + 3] * ratio[i], now[o + 3], 1);
      mesh.material.uniforms.uLight.value = now[o + 4];
    }

    gl.render(scene, view);
    view.position.copy(back);

    sharpen();
    if (busy) {
      if (p.last && gap < 250) {
        p.frames++;
        p.total += gap;
      }
      p.last = time;
      if (p.frames >= 24) {
        const average = p.total / p.frames;
        gl.domElement.dataset.frameMs = average.toFixed(1);
        p.frames = p.total = 0;
        if (average > 22 && p.dpr > 0.75) {
          p.dpr = Math.max(0.75, p.dpr * 0.8);
          setDpr(p.dpr);
        }
      }
      invalidate();
    } else p.last = 0;
  }, 1); // a priority above zero means this callback does the drawing

  return null;
}

function rectOf(world: Scene, id: number, camera: THREE.Vector3, canvas: HTMLCanvasElement) {
  const i = world.at.get(id)!;
  const [x, y, z, h] = world.now.subarray(i * 5, i * 5 + 4);
  const pixels = canvas.clientHeight / viewHeight(camera.z - z);
  const height = h * pixels;
  const width = height * world.ratio[i];
  return new DOMRect(
    canvas.clientWidth / 2 + (x - camera.x) * pixels - width / 2,
    canvas.clientHeight / 2 - (y - camera.y) * pixels - height / 2,
    width,
    height,
  );
}
