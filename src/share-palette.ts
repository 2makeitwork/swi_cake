// swi_iceberg drawing library, Apache-2.0. See LICENSE-CODE.
/** Light-to-dark RGB triples, equally spaced along the square root of sample share. */
export type SharePalette = readonly (readonly number[])[];

const DEFAULT_PALETTE: SharePalette = [
  [215, 230, 235], [153, 191, 208], [81, 126, 156], [35, 80, 107], [10, 37, 62],
];

/** Validate once per plot. Both the SVG and external legends use these stops. */
export function shareScale(palette: SharePalette = DEFAULT_PALETTE) {
  const error = "palette must contain at least two RGB triples with integer channels from 0 to 255";
  if (!Array.isArray(palette) || palette.length < 2) throw new RangeError(error);
  // Keep the legend and lookups consistent if the caller later edits the input.
  const colours = Array.from(palette, rgb => {
    if (!Array.isArray(rgb) || rgb.length !== 3) throw new RangeError(error);
    const channels = [...rgb];
    if (!channels.every(v => Number.isInteger(v) && v >= 0 && v <= 255)) throw new RangeError(error);
    return channels;
  });
  const last = colours.length - 1;
  const stops = colours.map((rgb, i) => ({ offset: i / last, colour: `rgb(${rgb.join(",")})` }));
  function colour(share: number): string {
    const position = Math.sqrt(Math.max(0, Math.min(1, share))) * last;
    const index = Math.min(Math.floor(position), last - 1);
    const channels = colours[index].map((from, i) =>
      Math.round(from + (position - index) * (colours[index + 1][i] - from)));
    return `rgb(${channels.join(",")})`;
  }
  return { colour, stops };
}

/** Look up one share. For many lookups, reuse shareScale(palette). */
export function shareColour(share: number, palette?: SharePalette): string {
  return shareScale(palette).colour(share);
}
