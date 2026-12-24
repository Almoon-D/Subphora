// Copyright (c) 2026 Almoon-D. All rights reserved.
// The block of ground drawn in 3D with three.js (decision 0051), loaded only when it is
// opened. One box per visible cell (instanced): coloured by its most probable composition, by unit or by
// confidence, grey and see-through where a unit's evidence does not reach ("unknown"); the water table as a blue
// plate per column seen through the rock, now or "if the trend continues"; public boreholes as dark sticks, what they
// crossed in colour; the
// area's outline on the ground. One finger (or the mouse) turns it, two pinch and move it;
// a tap on a cell picks it. It draws on demand, not in a loop, to spare the phone.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

import type { SubsurfaceBlock } from "../api.ts";
import { UNKNOWN_COLOUR, WATER_COLOUR, cellColour, elevationRange, isSolid, outlineAtGround, visibleCells, waterLevel } from "./block.ts";
import type { Cell, ColourBy, Cut } from "./block.ts";
import { groupColour } from "../section/composition.ts";

export interface BlockViewProps {
  block: SubsurfaceBlock;
  cut: Cut;
  colourBy: ColourBy;
  exaggeration: number;
  /** 0: the water table now; otherwise the horizon of its scenario. */
  years: number;
  showWater: boolean;
  showBoreholes: boolean;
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

function boxes(cells: Cell[], colour: (cell: Cell) => string, material: THREE.Material, size: { x: number; y: number }, at: ReturnType<typeof placer>, exaggeration: number): THREE.InstancedMesh {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, Math.max(1, cells.length));
  mesh.count = cells.length;
  const matrix = new THREE.Matrix4();
  const colourValue = new THREE.Color();
  cells.forEach((cell, i) => {
    const centre = at(cell.x, cell.y, (cell.top + cell.bottom) / 2);
    matrix.compose(centre, new THREE.Quaternion(), new THREE.Vector3(size.x, (cell.top - cell.bottom) * exaggeration, size.y));
    mesh.setMatrixAt(i, matrix);
    mesh.setColorAt(i, colourValue.set(colour(cell)));
  });
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) {
    mesh.instanceColor.needsUpdate = true;
  }
  return mesh;
}

function build(stage: Stage, props: BlockViewProps): number {
  const { block, cut, colourBy, exaggeration, years, showWater, showBoreholes } = props;
  dispose(stage.content);
  const at = placer(block, exaggeration);
  const [, south, , north] = block.bounds;
  const size = { x: block.spacing_m, y: (north - south) / block.rows_y };
  const cells = visibleCells(block, cut);
  const known = cells.filter((c) => isSolid(c, colourBy));
  const unknown = cells.filter((c) => !isSolid(c, colourBy));
  const solid = boxes(known, (c) => cellColour(c, colourBy, block), new THREE.MeshLambertMaterial(), size, at, exaggeration);
  const ghost = boxes(
    unknown,
    () => UNKNOWN_COLOUR,
    new THREE.MeshLambertMaterial({ transparent: true, opacity: 0.22, depthWrite: false }),
    size,
    at,
    exaggeration,
  );
  stage.content.add(solid, ghost);
  stage.picked = { meshes: [solid, ghost], cells: [known, unknown] };

  if (showWater) {
    const columns = block.columns.filter(
      (c) => c.row <= cut.north && c.column <= cut.east && c.ground_m !== null && (!cut.insideOnly || c.inside),
    );
    const levels = columns.flatMap((c) => {
      const level = waterLevel(c, years);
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
    plate.renderOrder = 2;
    stage.content.add(plate);
  }

  if (showBoreholes) {
    for (const hole of block.boreholes) {
      if (hole.ground_m === null) {
        continue;
      }
      const stick = (top: number, bottom: number, radius: number, colour: string) => {
        const height = (bottom - top) * exaggeration;
        const mesh = new THREE.Mesh(
          new THREE.CylinderGeometry(size.x * radius, size.x * radius, height, 8),
          new THREE.MeshLambertMaterial({ color: colour }),
        );
        mesh.position.copy(at(hole.x, hole.y, hole.ground_m ?? 0)).add(new THREE.Vector3(0, 1 - top * exaggeration - height / 2, 0));
        stage.content.add(mesh);
      };
      stick(0, hole.depth_m, 0.08, "#222222");
      for (const crossed of hole.log) {
        if (crossed.groups[0] !== undefined) {
          stick(crossed.top_m, crossed.bottom_m, 0.16, groupColour(block.composition.groups[crossed.groups[0]]?.id));
        }
      }
    }
  }

  const edges = outlineAtGround(block, cut).flatMap((edge) => edge.map(([x, y, z]) => at(x, y, z).add(new THREE.Vector3(0, 1.5, 0))));
  if (edges.length > 0) {
    stage.content.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(edges), new THREE.LineBasicMaterial({ color: "#e53935" })));
  }
  stage.render();
  return cells.length;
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
      const [hit] = ray.intersectObjects(current.picked.meshes, false);
      const which = hit ? current.picked.meshes.findIndex((mesh) => mesh === hit.object) : -1;
      const cell = hit?.instanceId !== undefined && which >= 0 ? current.picked.cells[which]?.[hit.instanceId] : undefined;
      latest.current.onPick(cell ?? null);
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

  const { cut, colourBy, years, showWater, showBoreholes } = props;
  useEffect(() => {
    const current = stage.current;
    if (current && host.current) {
      const count = build(current, { ...latest.current, block, cut, colourBy, exaggeration, years, showWater, showBoreholes });
      host.current.dataset.blockCells = String(count);
    }
  }, [block, cut, colourBy, exaggeration, years, showWater, showBoreholes]);

  return <div ref={host} className="block-canvas" data-block-view="drawn" />;
}
