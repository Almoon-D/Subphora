// Copyright (c) 2026 Almoon-D. All rights reserved.
// The icons, drawn here as strokes on a 24-unit square: no icon font and no request, so they
// are there with no coverage. Always beside words, or in a button that has a label.
const PATHS = {
  back: "M15 5l-7 7 7 7",
  close: "M6 6l12 12M18 6L6 18",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16.2 16.2L20.5 20.5",
  menu: "M4 7h16M4 12h16M4 17h16",
  layers: "M12 3.5l8.5 4.7-8.5 4.7-8.5-4.7zM3.5 12.4l8.5 4.7 8.5-4.7M3.5 16.4l8.5 4.7 8.5-4.7",
  locate: "M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9zM12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3",
  next: "M9 5l7 7-7 7",
  parcel: "M4 8l7-4 9 3-2 12-12 1zM11 4l1.5 15.6",
  farm: "M4 20V10l8-6 8 6v10M4 20h16M10 20v-6h4v6",
  well: "M6 10h12M7.5 10v10h9V10M12 3v9M9 3h6M7.5 15h9",
  boot: "M12 21s6.5-6.3 6.5-11.2A6.5 6.5 0 0 0 5.5 9.8C5.5 14.7 12 21 12 21zM12 7.5a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6z",
  offline: "M12 4v11M7.5 10.8L12 15.3l4.5-4.5M4.5 19.5h15",
  draw: "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5",
  section: "M3.5 5.5h17v13h-17zM3.5 10c4-1.8 7 1.8 11 0 2.5-1 4-.8 6 0M3.5 14.5c4-1.8 7 1.8 11 0 2.5-1 4-.8 6 0",
  block: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
  report: "M6 3.5h8.5L18.5 7.5v13H6zM9 12h6.5M9 16h6.5",
  lands: "M4 6.5h3M4 12h3M4 17.5h3M10.5 6.5H20M10.5 12H20M10.5 17.5H20",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d={PATHS[name]} fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
