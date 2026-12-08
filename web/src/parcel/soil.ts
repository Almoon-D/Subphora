// Copyright (c) 2026 Almoon-D. All rights reserved.
// The soil profile drawn: each property's six layers as a bar from the surface to 2 m, the
// shade of a layer by its value; and in 3D, the profile as a column stood on the tapped
// point, its 2 m stretched to be seen, with the geological unit under it (decision 0047).
import type { Feature, FeatureCollection, Polygon } from "geojson";

import type { ParcelRelief, SoilLayer, SoilProfile, SoilProperty } from "../api.ts";

/** The value at which a property's shade is darkest, in its unit: a drawing scale only. */
export const SHADE_AT: Readonly<Record<SoilProperty, number>> = {
  clay: 60,
  sand: 100,
  silt: 100,
  soc: 40,
  bdod: 1.8,
  cfvo: 60,
};

/** How dark a layer is drawn for a property: 0.1 to 1, by its median against SHADE_AT. */
export function shade(prop: SoilProperty, value: number): number {
  return Math.max(0.1, Math.min(1, value / SHADE_AT[prop]));
}

/** A layer's share of the bar: its thickness over the profile's. */
export function share(layer: SoilLayer, bottomCm: number): number {
  return (layer.bottom_cm - layer.top_cm) / bottomCm;
}

/** The plant-available water of a layer per metre of soil (mm/m), or null without soil. */
export function waterPerMetre(layer: SoilLayer): number | null {
  if (!layer.water) {
    return null;
  }
  return layer.water.mm / ((layer.bottom_cm - layer.top_cm) / 100);
}

// The column's layers coloured by water per metre: drier (brown) to wetter (teal).
const WATER_BREAKS = [50, 100, 150, 200];
const WATER_COLOURS = ["#8c510a", "#d8b365", "#f6e8c3", "#5ab4ac", "#01665e"];
export const NO_SOIL_COLOUR = "#bdbdbd";
export const ROCK_COLOUR = "#7b6f63";

export function waterColour(perMetre: number | null): string {
  if (perMetre === null) {
    return NO_SOIL_COLOUR;
  }
  const index = WATER_BREAKS.findIndex((b) => perMetre < b);
  return WATER_COLOURS[index === -1 ? WATER_COLOURS.length - 1 : index] ?? NO_SOIL_COLOUR;
}

function square(lon: number, lat: number, sideM: number): Polygon {
  const half = sideM / 2;
  const dLat = half / 111_320;
  const dLon = half / (111_320 * Math.cos((lat * Math.PI) / 180));
  return {
    type: "Polygon",
    coordinates: [
      [
        [lon - dLon, lat - dLat],
        [lon + dLon, lat - dLat],
        [lon + dLon, lat + dLat],
        [lon - dLon, lat + dLat],
        [lon - dLon, lat - dLat],
      ],
    ],
  };
}

/** The 3D column at the tapped point: the geological unit at the bottom (`part: rock`),
 * then the soil from 2 m up to the surface on top, each part with its base and height in
 * metres above the ground. */
export function columnFeatures(profile: SoilProfile, relief: ParcelRelief): FeatureCollection {
  const { height_per_m: perM, side_m: side, rock_m: rockM } = relief.column;
  const geometry = square(profile.longitude, profile.latitude, side);
  const bottom = profile.layers.at(-1)?.bottom_cm ?? 0;
  const rockTop = rockM * perM;
  const features: Feature[] = [];
  if (profile.below) {
    features.push({
      type: "Feature",
      properties: { part: "rock", base: 0, height: rockTop, colour: ROCK_COLOUR },
      geometry,
    });
  }
  for (const layer of profile.layers) {
    features.push({
      type: "Feature",
      properties: {
        part: "soil",
        base: rockTop + ((bottom - layer.bottom_cm) / 100) * perM,
        height: rockTop + ((bottom - layer.top_cm) / 100) * perM,
        colour: waterColour(waterPerMetre(layer)),
      },
      geometry,
    });
  }
  return { type: "FeatureCollection", features };
}

/** Whether the browser can draw the 3D view (MapLibre's terrain needs WebGL2). */
export function hasWebGl2(doc: Document = document): boolean {
  try {
    return doc.createElement("canvas").getContext("webgl2") !== null;
  } catch {
    return false;
  }
}
