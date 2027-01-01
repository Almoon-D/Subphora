// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground drawn in 3D with three.js (decision 0051), loaded only when it is
// opened. What was chosen (everything, the water or one material) is drawn nearly solid; the
// ground around it as one faint veil, however many cells lie behind each other (decision
// 0075). What was chosen is whole where the estimate holds well, a net of lines where it does
// so-so, lines one way where it is doubtful (decision 0077). The water table is a blue plate per column seen through the rock, now or "if the
// trend continues"; wells, public boreholes (what they crossed in colour) and constructions
// are always whole, drawn over everything once something is chosen; the area's outline lies on
// the ground. One finger (or the mouse) turns it, two pinch and move it; a tap picks a cell,
// first of what was chosen. It draws on demand, not in a loop, to spare the phone.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

import type { SubsurfaceBlock } from "../api.ts";
import { CHOSEN_OPACITY, CONSTRUCTION_COLOURS, REST_OPACITY, SURENESS, WATER_COLOUR, WELL_COLOUR, BOREHOLE_COLOUR, columnAt, elevationRange, outlineAtGround, pieces, visibleCells, waterLevel } from "./block.ts";
import type { Cell, ColourBy, Cut, Focus, Piece, Sureness, When } from "./block.ts";
import { groupColour } from "../section/composition.ts";

export interface BlockViewProps {
  block: SubsurfaceBlock;
  cut: Cut;
  colourBy: ColourBy;
  focus: Focus;
  hideDoubtful: boolean;
  exaggeration: number;
  /** Which water table is drawn. */
  when: When;
  showWater: boolean;
  showWells: boolean;
  showConstructions: boolean;
  onPick: (cell: Cell | null) => void;
}

interface Stage {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  content: THREE.Group;
  picked: { meshes: THREE.InstancedMesh[]; cells: Cell[][] };
  render: () => void;
}

const TAP_PX = 6;
/** The map gives no heights: every construction stands this tall, in metres. */
const CONSTRUCTION_M = { building: 5, tank: 5, pond: 1 } as const;
/** How far a well's head stands out of the ground, in column widths. */
const HEAD = 0.4;

function dispose(group: THREE.Group): void {
  group.traverse((object) => {
    if (object instanceof THREE.Mesh || object instanceof THREE.Line) {
      const drawn = object as THREE.Mesh;
      drawn.geometry.dispose();
      const material = drawn.material;
      (Array.isArray(material) ? material : [material]).forEach((m) => {
        m.dispose();
      });
    }
  });
  group.clear();
}

/** The scene's coordinates: east, up (exaggerated, the top ground at 0), south. */
function placer(block: SubsurfaceBlock, exaggeration: number) {
  const [west, south, east, north] = block.bounds;
  const cx = (west + east) / 2;
  const cy = (south + north) / 2;
  const { top } = elevationRange(block);
  return (x: number, y: number, z: number) => new THREE.Vector3(x - cx, (z - top) * exaggeration, -(y - cy));
}

function boxes(drawn: Piece[], material: THREE.Material, size: { x: number; y: number }, at: ReturnType<typeof placer>, exaggeration: number): THREE.InstancedMesh {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, Math.max(1, drawn.length));
  mesh.count = drawn.length;
  const matrix = new THREE.Matrix4();
  const colourValue = new THREE.Color();
  drawn.forEach(({ cell, top, bottom, colour }, i) => {
    matrix.compose(at(cell.x, cell.y, (top + bottom) / 2), new THREE.Quaternion(), new THREE.Vector3(size.x, (top - bottom) * exaggeration, size.y));
    mesh.setMatrixAt(i, matrix);
    mesh.setColorAt(i, colourValue.set(colour));
  });
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) {
    mesh.instanceColor.needsUpdate = true;
  }
  return mesh;
}

/** The lines of a hatch, in CSS pixels: from one to the next, and how wide, thin where the
 * estimate is doubtful and thicker in the net. They lie on the screen, not on the ground, so
 * that they stay as legible, and as wide, near, far or aslant. */
const HATCH = { every: 7, thin: 1.5, thick: 3 } as const;
/** How much of the colour is left between the lines. */
const HATCH_GAP = 0.42;

/** Makes a mesh of boxes draw each piece whole, as a net or as lines, by its sureness. */
function hatch(mesh: THREE.InstancedMesh, drawn: Piece[], material: THREE.Material, pixelRatio: number): void {
  const level = (sureness: Sureness) => SURENESS.indexOf(sureness);
  mesh.geometry.setAttribute("sureness", new THREE.InstancedBufferAttribute(new Float32Array(drawn.map((p) => level(p.sureness))), 1));
  material.onBeforeCompile = (shader) => {
    shader.uniforms.hatch = { value: new THREE.Vector4(HATCH.every * pixelRatio, HATCH.thin * pixelRatio, HATCH.thick * pixelRatio, HATCH_GAP) };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nattribute float sureness;\nflat varying float vSureness;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvSureness = sureness;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
flat varying float vSureness;
uniform vec4 hatch;
float hatchLine(float along, float wide) {
  float off = abs(mod(along, hatch.x) - hatch.x * 0.5);
  return 1.0 - smoothstep(wide * 0.5 - 0.5, wide * 0.5 + 0.5, off);
}`,
      )
      .replace(
        "#include <color_fragment>",
        `#include <color_fragment>
float drawnWhole = step(${(level("sure") - 0.5).toFixed(1)}, vSureness);
float net = step(${(level("between") - 0.5).toFixed(1)}, vSureness);
float wide = mix(hatch.y, hatch.z, net);
float oneWay = hatchLine((gl_FragCoord.x + gl_FragCoord.y) * 0.70710678, wide);
float otherWay = hatchLine((gl_FragCoord.x - gl_FragCoord.y) * 0.70710678, wide) * net;
float ink = max(drawnWhole, max(oneWay, otherWay));
diffuseColor.rgb = mix(mix(vec3(1.0), diffuseColor.rgb, hatch.w), diffuseColor.rgb, ink);`,
      );
  };
}

/** The order things are drawn in: what was chosen, the faint ground over it, then the rest. */
const ORDER = { chosen: 0, veilDepth: 1, veil: 2, plate: 3, standing: 4 } as const;

/** The wells, boreholes and constructions the cut leaves: whole, but of the see-through kind
 * so that they are drawn after the veil. */
function standing(props: BlockViewProps, at: ReturnType<typeof placer>, width: number): THREE.Group {
  const { block, cut, exaggeration, showWells, showConstructions } = props;
  const group = new THREE.Group();
  const stick = (x: number, y: number, top: number, bottom: number, radius: number, colour: string) => {
    const height = top - bottom;
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(width * radius, width * radius, height, 8), new THREE.MeshLambertMaterial({ color: colour, transparent: true }));
    mesh.position.copy(at(x, y, 0)).setY(bottom + height / 2);
    group.add(mesh);
  };
  if (showWells) {
    const well = (place: { x: number; y: number }, depth: number, colour: string) => {
      const column = columnAt(block, cut, place.x, place.y);
      if (column === null) {
        return null;
      }
      const ground = at(0, 0, column.ground_m).y;
      stick(place.x, place.y, ground + HEAD * width, ground - depth * exaggeration, 0.08, colour);
      return ground;
    };
    for (const hole of block.boreholes) {
      const ground = well(hole, hole.depth_m, BOREHOLE_COLOUR);
      for (const crossed of ground === null ? [] : hole.log) {
        if (ground !== null && crossed.groups[0] !== undefined) {
          const colour = groupColour(block.composition.groups[crossed.groups[0]]?.id);
          stick(hole.x, hole.y, ground - crossed.top_m * exaggeration, ground - crossed.bottom_m * exaggeration, 0.16, colour);
        }
      }
    }
    for (const place of block.wells) {
      well(place, Math.max(0, place.depth_m ?? place.level_m ?? 0), WELL_COLOUR);
    }
  }
  if (showConstructions) {
    for (const kind of ["building", "tank", "pond"] as const) {
      const solids = block.constructions.flatMap((c) => {
        const [outer, ...holes] = c.rings;
        const first = outer?.[0];
        const column = c.kind === kind && first ? columnAt(block, cut, first[0], first[1]) : null;
        if (!outer || column === null) {
          return [];
        }
        const ring = (points: [number, number][]) => points.map(([x, y]) => { const p = at(x, y, 0); return new THREE.Vector2(p.x, -p.z); });
        const shape = new THREE.Shape(ring(outer));
        shape.holes = holes.map((hole) => new THREE.Path(ring(hole)));
        const solid = new THREE.ExtrudeGeometry(shape, { depth: CONSTRUCTION_M[kind] * exaggeration, bevelEnabled: false });
        return [solid.rotateX(-Math.PI / 2).translate(0, at(0, 0, column.ground_m).y, 0)];
      });
      if (solids.length > 0) {
        group.add(new THREE.Mesh(mergeGeometries(solids), new THREE.MeshLambertMaterial({ color: CONSTRUCTION_COLOURS[kind], transparent: true })));
        solids.forEach((solid) => {
          solid.dispose();
        });
      }
    }
  }
  return group;
}

/** Draws the block; how many pieces were chosen and how many are the rest. */
function build(stage: Stage, props: BlockViewProps): { chosen: number; rest: number } {
  const { block, cut, colourBy, focus, hideDoubtful, exaggeration, when, showWater } = props;
  dispose(stage.content);
  const at = placer(block, exaggeration);
  const [, south, , north] = block.bounds;
  const size = { x: block.spacing_m, y: (north - south) / block.rows_y };
  const cells = visibleCells(block, cut);
  const { chosen, rest } = pieces(block, cells, focus, colourBy, when, hideDoubtful);
  const whole = focus === "all" && !hideDoubtful;
  const solidMaterial = new THREE.MeshLambertMaterial({ transparent: !whole, opacity: whole ? 1 : CHOSEN_OPACITY });
  const solid = boxes(chosen, solidMaterial, size, at, exaggeration);
  hatch(solid, chosen, solidMaterial, stage.renderer.getPixelRatio());
  solid.renderOrder = ORDER.chosen;
  // The rest as one veil: first only its depth, then only its nearest faces, so cells behind
  // each other do not add up to something solid.
  const veilDepth = boxes(rest, new THREE.MeshLambertMaterial({ colorWrite: false, transparent: true }), size, at, exaggeration);
  veilDepth.renderOrder = ORDER.veilDepth;
  const veil = boxes(rest, new THREE.MeshLambertMaterial({ transparent: true, opacity: REST_OPACITY, depthWrite: false }), size, at, exaggeration);
  veil.renderOrder = ORDER.veil;
  stage.content.add(solid, veilDepth, veil);
  stage.picked = { meshes: [solid, veil], cells: [chosen.map((p) => p.cell), rest.map((p) => p.cell)] };

  // Over one material it would only tint it; the water chosen has its own surface.
  if (showWater && focus === "all") {
    const columns = block.columns.filter(
      (c) => c.row <= cut.north && c.column <= cut.east && c.ground_m !== null && (!cut.insideOnly || c.inside),
    );
    const levels = columns.flatMap((c) => {
      const level = waterLevel(c, when);
      return level === null ? [] : [{ c, level }];
    });
    const plate = new THREE.InstancedMesh(
      new THREE.BoxGeometry(1, 1, 1),
      // Seen through the rock: the table lies inside the block, where nothing else shows it.
      new THREE.MeshBasicMaterial({ color: WATER_COLOUR, transparent: true, opacity: 0.3, depthTest: false, depthWrite: false }),
      Math.max(1, levels.length),
    );
    plate.count = levels.length;
    const matrix = new THREE.Matrix4();
    levels.forEach(({ c, level }, i) => {
      matrix.compose(at(c.x, c.y, level.elevation), new THREE.Quaternion(), new THREE.Vector3(size.x, 0.6, size.y));
      plate.setMatrixAt(i, matrix);
    });
    plate.instanceMatrix.needsUpdate = true;
    plate.renderOrder = ORDER.plate;
    stage.content.add(plate);
  }

  const stands = standing(props, at, size.x);
  stands.children.forEach((child, i) => {
    // The first one alone, so that what it does to the depth comes before all the others.
    child.renderOrder = i === 0 ? ORDER.standing : ORDER.standing + 1;
    if (i === 0 && !whole) {
      // Whole over all the ground, near or far, and still one before another.
      child.onBeforeRender = (renderer) => {
        renderer.clearDepth();
      };
    }
  });
  stage.content.add(stands);

  const edges = outlineAtGround(block, cut).flatMap((edge) => edge.map(([x, y, z]) => at(x, y, z).add(new THREE.Vector3(0, 1.5, 0))));
  if (edges.length > 0) {
    stage.content.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(edges), new THREE.LineBasicMaterial({ color: "#e53935" })));
  }
  stage.render();
  return { chosen: chosen.length, rest: rest.length };
}

function frame(stage: Stage, block: SubsurfaceBlock, exaggeration: number): void {
  const [west, south, east, north] = block.bounds;
  const { top, bottom } = elevationRange(block);
  const width = Math.max(east - west, north - south);
  const height = (top - bottom) * exaggeration;
  const target = new THREE.Vector3(0, -height / 2, 0);
  // A tall, narrow screen (a phone) needs the camera farther back to fit the width.
  const distance = Math.max(width, height) * 1.6 * Math.max(1, 1 / stage.camera.aspect);
  stage.camera.near = distance / 100;
  stage.camera.far = distance * 20;
  stage.camera.position.set(target.x + distance * 0.6, target.y + distance * 0.55, target.z + distance * 0.75);
  stage.camera.updateProjectionMatrix();
  stage.controls.target.copy(target);
  stage.controls.update();
}

export default function BlockView(props: BlockViewProps) {
  const host = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const latest = useRef(props);
  useEffect(() => {
    latest.current = props;
  });

  useEffect(() => {
    const element = host.current;
    if (!element) {
      return;
    }
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setClearColor("#eef1f4");
    element.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight("#ffffff", "#8a8070", 2.2));
    const sun = new THREE.DirectionalLight("#ffffff", 1.6);
    sun.position.set(1, 2, 1.5);
    scene.add(sun);
    const camera = new THREE.PerspectiveCamera(45, 1, 1, 10000);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.maxPolarAngle = Math.PI * 0.95;
    const content = new THREE.Group();
    scene.add(content);
    const current: Stage = {
      renderer,
      scene,
      camera,
      controls,
      content,
      picked: { meshes: [], cells: [] },
      render: () => {
        renderer.render(scene, camera);
      },
    };
    stage.current = current;
    controls.addEventListener("change", current.render);

    const resize = () => {
      const width = element.clientWidth || 1;
      const height = element.clientHeight || 1;
      renderer.setSize(width, height);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      current.render();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    resize();

    let down: { x: number; y: number } | null = null;
    const canvas = renderer.domElement;
    const onDown = (event: PointerEvent) => {
      down = { x: event.clientX, y: event.clientY };
    };
    const onUp = (event: PointerEvent) => {
      if (!down || Math.hypot(event.clientX - down.x, event.clientY - down.y) > TAP_PX) {
        return;
      }
      const box = canvas.getBoundingClientRect();
      const pointer = new THREE.Vector2(((event.clientX - box.left) / box.width) * 2 - 1, -((event.clientY - box.top) / box.height) * 2 + 1);
      const ray = new THREE.Raycaster();
      ray.setFromCamera(pointer, camera);
      // What was chosen is picked through the faint ground before it.
      const cell = current.picked.meshes.reduce<Cell | null>((found, mesh, which) => {
        const [hit] = found ? [] : ray.intersectObject(mesh, false);
        return found ?? (hit?.instanceId === undefined ? null : (current.picked.cells[which]?.[hit.instanceId] ?? null));
      }, null);
      latest.current.onPick(cell);
    };
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointerup", onUp);
    return () => {
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointerup", onUp);
      observer.disconnect();
      controls.dispose();
      dispose(content);
      renderer.dispose();
      canvas.remove();
      stage.current = null;
    };
  }, []);

  const { block, exaggeration } = props;
  useEffect(() => {
    if (stage.current) {
      frame(stage.current, block, exaggeration);
    }
  }, [block, exaggeration]);

  const { cut, colourBy, focus, hideDoubtful, when, showWater, showWells, showConstructions } = props;
  useEffect(() => {
    const current = stage.current;
    if (current && host.current) {
      const count = build(current, { ...latest.current, block, cut, colourBy, focus, hideDoubtful, exaggeration, when, showWater, showWells, showConstructions });
      host.current.dataset.blockCells = String(count.chosen);
      host.current.dataset.blockRest = String(count.rest);
    }
  }, [block, cut, colourBy, focus, hideDoubtful, exaggeration, when, showWater, showWells, showConstructions]);

  return <div ref={host} className="block-canvas" data-block-view="drawn" />;
}
