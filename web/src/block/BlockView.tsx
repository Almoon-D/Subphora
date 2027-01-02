// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground drawn in 3D with three.js (decision 0051), loaded only when it is
// opened. What was chosen (everything, the water or one material) is drawn nearly solid; the
// ground around it as one faint veil, however many cells lie behind each other (decision
// 0075). What was chosen is whole where the estimate holds well, a net of lines where it does
// so-so, lines one way where it is doubtful (decision 0077): sheets that cross the ground. The water table is a blue plate per column seen through the rock, now or "if the
// trend continues"; wells, public boreholes (what they crossed in colour) and constructions
// are always whole, drawn over everything once something is chosen; the area's outline lies on
// the ground. One finger (or the mouse) turns it, two pinch and move it; a tap picks a cell,
// first of what was chosen. It draws on demand, not in a loop, to spare the phone.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

import type { SubsurfaceBlock } from "../api.ts";
import { CHOSEN_OPACITY, CONSTRUCTION_COLOURS, REST_OPACITY, SURENESS, WATER_COLOUR, WELL_COLOUR, BOREHOLE_COLOUR, cellAt, columnAt, elevationRange, footprint, outlineAtGround, pieces, runs, visibleCells, waterLevel } from "./block.ts";
import type { Cell, ColourBy, Cut, Focus, Patch, Piece, Run, Sureness, When } from "./block.ts";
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
  picked: { meshes: THREE.InstancedMesh[]; runs: Run[][]; elevation: (y: number) => number };
  /** Draws the nearest boxes first, so that the hidden ones cost nothing. */
  arrange: (force?: boolean) => void;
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

/** What one box draws: a run of cells over a patch of their column's ground. */
interface Box {
  run: Run;
  patch: Patch;
}

function boxes(drawn: Box[], material: THREE.Material, at: ReturnType<typeof placer>, exaggeration: number): THREE.InstancedMesh {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, Math.max(1, drawn.length));
  mesh.count = drawn.length;
  const matrix = new THREE.Matrix4();
  const turn = new THREE.Quaternion();
  const colourValue = new THREE.Color();
  drawn.forEach(({ run, patch }, i) => {
    matrix.compose(at(patch.x, patch.y, (run.top + run.bottom) / 2), turn, new THREE.Vector3(patch.width, (run.top - run.bottom) * exaggeration, patch.height));
    mesh.setMatrixAt(i, matrix);
    mesh.setColorAt(i, colourValue.set(run.colour));
  });
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) {
    mesh.instanceColor.needsUpdate = true;
  }
  return mesh;
}

/** How many directions around the block the boxes are put in order for. */
const SECTORS = 8;

/** Puts a mesh's boxes, and the runs they draw, in the order of `order`. */
function reorder(mesh: THREE.InstancedMesh, runsDrawn: Run[], order: number[]): Run[] {
  const attributes = [mesh.instanceMatrix, mesh.instanceColor, mesh.geometry.getAttribute("sureness"), mesh.geometry.getAttribute("around")];
  for (const attribute of attributes) {
    if (attribute instanceof THREE.InstancedBufferAttribute) {
      const { itemSize } = attribute;
      const before = attribute.array.slice();
      order.forEach((from, to) => {
        for (let i = 0; i < itemSize; i++) {
          attribute.array[to * itemSize + i] = before[from * itemSize + i] ?? 0;
        }
      });
      attribute.needsUpdate = true;
    }
  }
  return order.flatMap((from) => runsDrawn[from] ?? []);
}

/** The sheets that cross what is not sure, one family of them where it is doubtful and two,
 * thicker, in between. They lie in the ground, as wide as so many across the block: where
 * one is not, one sees on to the next. Their directions draw slanted lines on every face. */
const SHEETS = { across: 48, thin: 0.26, thick: 0.42 } as const;
const SHEET_NORMALS = [new THREE.Vector3(1, 0.6, -1).normalize(), new THREE.Vector3(0.8, -1, 0.35).normalize()] as const;
/** How much of its colour keeps a sheet seen inside the ground: paler than its edge, which is
 * the line seen on a face. */
const INSIDE_COLOUR = 0.4;

/** Makes a mesh of boxes draw each one whole or as the sheets that cross it, by its
 * sureness. Each box works out where the line of sight meets its first sheet; where it meets
 * none the box is not there, and what lies behind is seen (a sure one, paler). */
function sheets(mesh: THREE.InstancedMesh, drawn: Box[], material: THREE.Material, width: number): void {
  const level = (sureness: Sureness) => SURENESS.indexOf(sureness);
  mesh.geometry.setAttribute("sureness", new THREE.InstancedBufferAttribute(new Float32Array(drawn.map(({ run }) => level(run.sureness))), 1));
  mesh.geometry.setAttribute("around", new THREE.InstancedBufferAttribute(new Float32Array(drawn.map(({ run }) => run.around)), 1));
  material.onBeforeCompile = (shader) => {
    shader.uniforms.sheet = { value: new THREE.Vector4(width / SHEETS.across, SHEETS.thin, SHEETS.thick, INSIDE_COLOUR) };
    shader.uniforms.sheetNormals = { value: SHEET_NORMALS };
    shader.vertexShader = shader.vertexShader
      .replace(
        "#include <common>",
        `#include <common>
attribute float sureness;
attribute float around;
flat varying float vSureness;
flat varying float vAround;
flat varying vec3 vCentre;
flat varying vec3 vHalf;
varying vec3 vPlace;`,
      )
      .replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
vSureness = sureness;
vAround = around;
vCentre = instanceMatrix[3].xyz;
vHalf = 0.5 * vec3(instanceMatrix[0][0], instanceMatrix[1][1], instanceMatrix[2][2]);
vPlace = (instanceMatrix * vec4(position, 1.0)).xyz;`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
flat varying float vSureness;
flat varying float vAround;
flat varying vec3 vCentre;
flat varying vec3 vHalf;
varying vec3 vPlace;
uniform vec4 sheet;
uniform vec3 sheetNormals[2];
// How far along the sight the next sheet of a family is, 0 inside one.
float toSheet(vec3 across, vec3 sight, float wide) {
  float at = fract(dot(across, vPlace) / sheet.x);
  float pace = dot(across, sight) / sheet.x;
  return at < wide ? 0.0 : (pace > 0.0 ? 1.0 - at : at - wide) / max(abs(pace), 1e-6);
}`,
      )
      .replace(
        "#include <color_fragment>",
        `#include <color_fragment>
vec3 sheetFace = vec3(0.0);
if (vSureness < ${(level("sure") - 0.5).toFixed(1)}) {
  bool net = vSureness > ${(level("between") - 0.5).toFixed(1)};
  vec3 sight = normalize(vPlace - cameraPosition);
  vec3 sideways = step(0.0, sight) * 2.0 - 1.0;
  vec3 out3 = (vCentre + sideways * vHalf - vPlace) * sideways / max(abs(sight), vec3(1e-6));
  float wide = net ? sheet.z : sheet.y;
  float hit = toSheet(sheetNormals[0], sight, wide);
  vec3 across = sheetNormals[0];
  if (net) {
    float other = toSheet(sheetNormals[1], sight, wide);
    if (other < hit) {
      hit = other;
      across = sheetNormals[1];
    }
  }
  float leaves = min(out3.x, min(out3.y, out3.z));
  if (hit > leaves) {
    // Out through a side: another piece is drawn there, unless it is a sure one.
    int axis = out3.x == leaves ? 0 : out3.y == leaves ? 1 : 2;
    vec3 side = vec3(axis == 0, axis == 1, axis == 2) * sideways;
    int bit = axis * 2 + (sideways[axis] > 0.0 ? 0 : 1);
    if (((int(vAround + 0.5) >> bit) & 1) == 0) {
      discard;
    }
    across = side;
  }
  if (hit > 0.0) {
    sheetFace = dot(across, sight) > 0.0 ? -across : across;
    diffuseColor.rgb = mix(vec3(1.0), diffuseColor.rgb, sheet.w);
  }
}`,
      )
      .replace(
        "#include <normal_fragment_begin>",
        `#include <normal_fragment_begin>
if (dot(sheetFace, sheetFace) > 0.0) {
  // Lit half from above too: one turned from the sun would look like another colour.
  normal = normalize((viewMatrix * vec4(sheetFace + vec3(0.0, 1.5, 0.0), 0.0)).xyz);
}`,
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
  const ground = footprint(block, cut);
  const boxed = (drawn: Piece[]): Box[] => runs(block, drawn).flatMap((run) => (ground.get(run.pieces[0]?.cell.index ?? -1) ?? []).map((patch) => ({ run, patch })));
  const [chosenBoxes, restBoxes] = [boxed(chosen), boxed(rest)];
  const solidMaterial = new THREE.MeshLambertMaterial({ transparent: !whole, opacity: whole ? 1 : CHOSEN_OPACITY });
  const solid = boxes(chosenBoxes, solidMaterial, at, exaggeration);
  const [west, , east] = block.bounds;
  sheets(solid, chosenBoxes, solidMaterial, Math.max(east - west, north - south));
  solid.renderOrder = ORDER.chosen;
  // The rest as one veil: first only its depth, then only its nearest faces, so cells behind
  // each other do not add up to something solid.
  const veilDepth = boxes(restBoxes, new THREE.MeshLambertMaterial({ colorWrite: false, transparent: true }), at, exaggeration);
  veilDepth.renderOrder = ORDER.veilDepth;
  const veil = boxes(restBoxes, new THREE.MeshLambertMaterial({ transparent: true, opacity: REST_OPACITY, depthWrite: false }), at, exaggeration);
  veil.renderOrder = ORDER.veil;
  stage.content.add(solid, veilDepth, veil);
  stage.picked = {
    meshes: [solid, veilDepth, veil],
    runs: [chosenBoxes.map((b) => b.run), restBoxes.map((b) => b.run), restBoxes.map((b) => b.run)],
    elevation: (y) => elevationRange(block).top + y / exaggeration,
  };

  // Over one material it would only tint it; the water chosen has its own surface.
  if (showWater && focus === "all") {
    const levels = [...ground].flatMap(([index, patches]) => {
      const column = block.columns[index];
      const level = column ? waterLevel(column, when) : null;
      return level === null ? [] : patches.map((patch) => ({ patch, level }));
    });
    const plate = new THREE.InstancedMesh(
      new THREE.BoxGeometry(1, 1, 1),
      // Seen through the rock: the table lies inside the block, where nothing else shows it.
      new THREE.MeshBasicMaterial({ color: WATER_COLOUR, transparent: true, opacity: 0.3, depthTest: false, depthWrite: false }),
      Math.max(1, levels.length),
    );
    plate.count = levels.length;
    const matrix = new THREE.Matrix4();
    levels.forEach(({ patch, level }, i) => {
      matrix.compose(at(patch.x, patch.y, level.elevation), new THREE.Quaternion(), new THREE.Vector3(patch.width, 0.6, patch.height));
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
  stage.arrange(true);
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
    let sector = 0;
    const current: Stage = {
      renderer,
      scene,
      camera,
      controls,
      content,
      picked: { meshes: [], runs: [], elevation: (y) => y },
      arrange: (force = false) => {
        const { x, z } = camera.position.clone().sub(controls.target);
        const turn = (Math.PI * 2) / SECTORS;
        const now = Math.round(Math.atan2(z, x) / turn);
        if (now === sector && !force) {
          return;
        }
        sector = now;
        const [east, south] = [Math.cos(now * turn), Math.sin(now * turn)];
        current.picked.meshes.forEach((mesh, which) => {
          const matrices = mesh.instanceMatrix.array;
          const near = Array.from({ length: mesh.count }, (_, i) => (matrices[i * 16 + 12] ?? 0) * east + (matrices[i * 16 + 14] ?? 0) * south);
          const order = near.map((_, i) => i).sort((a, b) => (near[b] ?? 0) - (near[a] ?? 0));
          current.picked.runs[which] = reorder(mesh, current.picked.runs[which] ?? [], order);
        });
      },
      render: () => {
        current.arrange();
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
        const run = hit?.instanceId === undefined ? undefined : current.picked.runs[which]?.[hit.instanceId];
        return found ?? (hit && run ? cellAt(run, current.picked.elevation(hit.point.y)) : null);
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
