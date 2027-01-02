# swi_iceberg — Visual Specification 1.5

## A Normative Rendering and Interaction Contract for the Iceberg Fleet

Sven Pauline · Sheer Will Industry (SWI) · First published in 2026

This edition removes triangles at the roof and basement. A number gives
the extreme value and a carpet shows the share beyond the limit. A short
tick outside the plot is needed only when neither can be shown (§9.2).
The [previous edition](specification_swi_iceberg_visual_v1.4.md) remains
available for software using display version 1.4.

[Statistical specification 1.1](specification_swi_iceberg.md) ·
[Software user manual](docs/swi_iceberg_User_Manual.md) ·
[CC BY 4.0](LICENSE-SPEC)

---

## 0. Scope, and why this document exists

This document describes how to draw a distribution from its statistical
summary and the counts at the display limits. The renderer uses the smallest and largest samples
in each band (`band_lo` and `band_hi`) to determine the band’s height.
It uses the two tail counts (`bottoming` and `topping`) to show the shares
of samples outside the outer boundaries.

For each object, the **roof carpet** shows the share of its samples
above the shared display limit. For example, a one-second roof lets
readers compare how often each device took longer than one second to
reply. The **basement carpet** shows the share below the shared
lower limit. The topping and seat pad still use the object’s own upper
and lower boundaries. [Section 9](#9-roof-and-basement-carpets) defines
the counts and shows a worked example.

| Component | Responsibility | Specification |
|---|---|---|
| Statistical model | Calculate the median, band boundaries, observed ranges, counts and shares. | [Statistical specification](specification_swi_iceberg.md) |
| JSON summary | Supply those results and the sample minimum and maximum to the renderer. | §2 and §2.1 |
| Display counts | Count samples strictly above the roof and strictly below the basement for each object. | §2.2 and §9 |
| Display model | Draw the distributions on a shared scale and define how readers can inspect them. | This document |

Version 1.1 moved the drawing rules from the statistical specification
(§§5–11 of version 1.0) into this document. It also added the display
requirements of the fleet view in the supervisory control and data
acquisition (SCADA) application. The statistical calculations stayed the same.

### 0.1 Normative language

The words **SHALL**, **SHOULD**, and **MAY** carry their usual meaning. A v1.5
renderer SHALL support both display profiles and apply the rules for the selected
profile together with the rules common to both. Section 17 identifies the display
edition implemented by the reference software.

### 0.2 Display profiles

| | Population by width (default) | Population by colour |
|---|---|---|
| How to read an occupied band | A wider band contains a larger share of this object's samples. Colour identifies the interval relative to the median. | All bands have the same horizontal width at a given zoom. A darker shade means a larger share of this object's samples. |
| When to use it | Compare the widths of bands when there is enough space to distinguish them. | Use the heat map to compare shares by shade when several different shares would produce the same minimum band width. |
| Pooled reference | Faint distribution across the plot. | Separate column labelled **Pooled**, using the same percentage legend as the objects. |

Both profiles place each band at its observed values on the fleet's shared axis.
Use **Population by width** when no profile has been selected. The number of
objects and the pixels available per object SHALL NOT override the reader's choice.
Applications define their own acceptance limits for the measured quantity.

The example uses **371,650 latency samples** from 72 array controllers at
a 250 MW photovoltaic (PV) plant. Latency is the time from sending a command
to receiving the controller’s matching reply. The labels C01 through C72
identify the controllers. C19 has the highest median latency (1.1545 ms)
and C64 the lowest (0.633 ms).

The following figure shows both profiles in display version 1.5.
See §9 for a diagram of a version 1.5 roof carpet.

![The top panel shows latency samples of at least 11.545 ms. The two charts below compare the same 72 controllers by band width and by colour.](docs/figures/swi_iceberg_display_profiles_v15.png)

The top panel uses a separate scale. Each dot marks a latency sample of
at least **11.545 ms**, ten times C19’s median. Three red dots belong to
C19 and 55 blue dots belong to 26 other controllers. This example uses
one cutoff for all dots. The upper caps in the two charts below use each
controller’s own median and normalized median absolute deviation (MADN).
Each cap shows the share of latency samples above the median plus three MADN.

In the [fleet viewer](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5),
each dot shares its column’s horizontal centre in both profiles. The
vertical position of each dot gives the recorded latency.
Filtering or collapsing columns keeps the dots aligned. The **Pooled**
column adds no dots because each selected sample already appears above its controller.

Both charts keep the same controller order. The dashed line marks the
median of all 371,650 latency samples, **0.856 ms**. The interactive viewer
also marks the maxima. The [measurement notes](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time)
describe sample selection and the limits of clock alignment.

For C64, the band immediately below the median contains 2,576 of 5,168
latency samples (49.85%). The band immediately above it contains 352 (6.81%).
The first band is wider in the middle panel and darker in the bottom panel.
The percentage legend uses square-root spacing. The **Pooled** column uses
all 371,650 measurements as its denominator. [Counts and percentages](docs/figures/swi_iceberg_display_profiles.csv)

---

## 1. Coordinate system and the shared axis

- **Horizontal position** identifies a group of samples, called an *object*.
  An object can represent a device, a cohort, a region or a service. The
  application chooses the order of objects from left to right.
- **Vertical position** gives the measured value in the same unit for every
  object. Each boundary lies at `median + z·MADN` by default or at
  `median + offset` for a distance in measurement units (§2.1).
- The renderer SHALL use one vertical scale for the entire fleet so that
  values at the same height can be compared directly.

---

## 2. Statistical summaries and display inputs

The Python function `to_json(glyph)` returns the statistical summary. A conforming
renderer SHALL read the following fields for schema 1.1 and SHALL NOT
recalculate a statistic that the summary already contains.

| Field | Meaning |
|---|---|
| `mode` | `"normal"` or `"collapsed"` (zero MADN) |
| `n` | sample count |
| `median`, `madn` | robust center and scale |
| `resolution`, `z_min`, `z_max` | band width and envelope in MADN units |
| `lower`, `upper` | absolute ±envelope (`median + z_min·madn`, `median + z_max·madn`) |
| `edges` | band edges in MADN units, length = bands + 1 |
| `population` | per-band counts, low → high |
| `normalized` | `population / n` |
| `band_lo`, `band_hi` | observed value range inside each band, `null` when empty — the **height** encoding |
| `topping`, `bottoming` | retained counts beyond the upper / lower envelope. When MADN is zero, counts strictly above / below the median |
| `value` | collapsed-mode single value (equals `median`) |
| `min`, `max` | Smallest and largest samples in the group, added in schema 1.1 to identify values beyond the display limits (§9) |
| `spec_version` | Version of the JSON schema (`"1.1"` for MADN bands) |
| `display_version` | Version of the drawing rules (`"1.5"` for this edition) |

In schema 1.1, `"normal"` means the normalized median absolute deviation
(MADN) is positive. A zero MADN gives `"collapsed"` even if some samples
differ from the median. Neither mode makes an assumption about the shape
of the distribution. The boundaries at 1, 2 and 3 MADN on each side of
the median specify distances. The share in each interval depends on the
observed samples (statistical §3.3).

A renderer SHALL reject a summary with an unsupported `spec_version`. It
SHALL also check `display_version` and either reject the summary or show
a visible warning if the drawing rules differ. The two versions change
independently. Both display profiles read the same fields. The reader can
switch profiles without changing the summary (§12.2).

### 2.1 Optional boundaries in measurement units

The [optional partition in statistical §4.1](specification_swi_iceberg.md#41-optional-boundaries-in-measurement-units)
uses JSON schema 1.2. MADN bands remain the default and use schema 1.1.
A reader that supports only 1.1 must reject 1.2. Both use the same display
geometry, share scales and clipping rules.

For manual ranges, supply six finite offsets in the measurement unit with
`d1 < d2 < d3 < 0 < d4 < d5 < d6`. Insert zero between `d3` and `d4`.
Add these seven values to each object's own median and, separately, to
the pooled median. The intervals may have different lengths. A sample on
an internal boundary belongs to the higher band. Both outer boundaries
belong to the body.

For example, with 500 ms intervals the offsets are
`−1500, −1000, −500, +500, +1000, +1500` ms. For a median of 190 ms the
first band above the median covers 190 ms up to, but excluding, 690 ms.
The topping counts samples above 1,690 ms. Setting the roof to 1,000 ms
leaves the band and topping counts unchanged. The roof carpet counts
every sample above 1,000 ms, including those inside a body band.

- The fleet, pooled summary and every device carry `spec_version: "1.2"`,
  `edge_unit: "sample"` and `display_version: "1.5"`. The MADN settings
  `resolution`, `z_min` and `z_max` are null.
- Each distribution carries the same seven increasing `edges` in the
  measurement unit, with zero at index 3. Its seven `band_limits` give
  the corresponding absolute values, including `lower`, `median` and
  `upper` at indices 0, 3 and 6. The reference implementation uses decimal
  addition for the limits so a recorded 0.578 ms stays on the boundary
  0.5 ms below 1.078 ms.
- Use the stored limits for pooled ticks and filters, and the observed
  `band_lo` and `band_hi` for drawing. Label the intervals and pointer
  distances in the measurement unit. Colours follow the six positions
  from lowest to highest (§4.1). The outer limits determine the tails.
  A distribution with fixed offsets stays in `"normal"` mode even when
  `madn` is zero.

### 2.2 Exact counts at display limits

A display limit can cut through a band or a tail. The band counts and
observed ranges in a schema 1.1 or 1.2 summary generally cannot tell how
many samples fell on each side of that limit.

To draw a carpet (§9), the renderer SHALL obtain the exact count for the
object, sample selection, measurement unit and current limit. It can count
the observations, query an exact cumulative count or use a count supplied
for that limit. A summary suffices when it determines the exact answer.
For example, a maximum at or below the roof establishes a zero count.

If an exact count is unavailable, omit the affected carpet and mark
its share as unavailable with a question mark. If the extreme crosses
the limit, follow §9.2 for its numeric label or fallback tick.
Never estimate a count from the height of a clipped band,
substitute a tail count, reuse a count for a different limit or present
missing data as zero. A supplied count SHALL be an integer from zero
through `n`, consistent with the recorded minimum and maximum.

Display counts are inputs to the view. The statistical schemas and the
meaning of their existing fields remain unchanged. Preserve the original
`display_version` of a saved summary. Apply the version check in §2 when
reading an earlier edition.

---

## 3. Band geometry (relocated from statistical §5–§6)

The default partition uses six equal intervals over ±3 MADN. Section 2.1
allows intervals of different sizes in the measurement unit.

- **Horizontal width.** Centre each band on its object's x-coordinate. In **Population
  by width**, width SHALL be proportional to `normalized[k]` on one shared width scale,
  subject to the renderer's minimum visible width for an occupied band.
  In **Population by colour**, every occupied band of every object SHALL use the same
  horizontal width at the current horizontal zoom, regardless of sample count.
- **Height** of a band SHALL span the **observed value range** of the samples inside it,
  from `band_lo[k]` to `band_hi[k]`, mapped through the shared y-scale.
- An **empty band** (`population[k] == 0`, `band_lo`/`band_hi` null) SHALL NOT be drawn.
  Two occupied bands can also have space between their observed ranges. A renderer MAY
  draw an explicit gap marker.
- If an occupied band lacks its observed range, a renderer MAY use the interval
  boundaries. Schema 1.1 uses `median + edges[k]·madn` and `median + edges[k+1]·madn`.
  Schema 1.2 supplies `band_limits[k]` and `band_limits[k+1]`. The reference
  implementation records the observed range for every occupied band.

**Reading a gap.** A renderer SHALL leave empty intervals blank.
A gap can also separate two populated bands. In the
[100 MW example](docs/swi_iceberg_User_Manual.md#25-reading-a-gap-between-bands),
the two intervals at `.16` meet at 690.078 ms. The orange band ends at
674.432 ms and the red band starts at 729.190 ms. Drawing each band to
the shared boundary would hide the gap. Both views below use the same
sample counts and width scale.

![Controller .16. The same 73 and 3 replies drawn over full bins and over observed ranges. The latter reveal a gap of 54.758 ms.](docs/figures/visual_v14_band_gap.svg)

---

## 4. Colour (relocated from statistical §9)

### 4.1 Population by width

Colour identifies the interval relative to the median. The reference
renderer uses the following six colours in order of increasing value.

| Band | Lower outer | Lower middle | Lower inner | Upper inner | Upper middle | Upper outer |
|---|---|---|---|---|---|---|
| Default colour | `#166534` | `#15803d` | `#65a30d` | `#ca8a04` | `#ea580c` | `#dc2626` |

A renderer MAY choose its own palette and let readers set each of the
six colours. It SHALL apply the colours in this order to every object and to
the pooled reference, with the pooled opacity described in §10. An empty
band keeps its position in the sequence. The next occupied band keeps its
own colour. The same rule applies to MADN and manual ranges.

The reference colours are `#14532d` for the seat pad and basement carpet
and `#7f1d1d` for the topping and roof carpet. Position identifies which
limit a mark refers to (§9).
Changing a band colour leaves the counts, geometry and tail colours
unchanged. **Population by colour** retains its percentage scale (§4.2).
The six colours are display settings and are independent of the statistical summary.

### 4.2 Population by colour

The renderer SHALL map each percentage to a sequential light-to-dark
scale. Use `100 × normalized[k]` for a band, §6 for cap shares and §9 for
carpet shares. Larger shares SHALL be darker. The legend SHALL identify the denominator
(**Share of each object's samples**) and label percentages on the scale. A linear
or nonlinear scale MAY be used. For example, the figure in §0.2 places 25% halfway
along its ramp using `sqrt(0.25) = 0.5`. Legend positions SHALL match the mapping.

One mapping SHALL cover 0–100% for all objects, tail caps, carpets and the
pooled column. A 15% band SHALL have the same shade after filtering, hiding bands,
panning or zooming. An empty band SHALL be a gap. The lightest occupied shade SHALL
be distinguishable from the plot background.

Readers SHALL be able to obtain each displayed region's count and percentage
without judging its shade. Interactive views SHALL expose both by pointer and
keyboard, identifying the object (or pooled sample) and region. Static figures
SHALL provide equivalent text, for example an accompanying data table.

---

## 5. Medians (relocated from statistical §8)

- The **object median** is a solid horizontal line across its column.
  Its width is independent of sample count.
- The **pooled median** is a dashed line across the plot. Show its
  value at the matching axis tick.

When `mode` is `"collapsed"`, both profiles show the object median as a line.
There are no body bands. The counts above and below the median retain their
meaning under §2.

---

## 6. Display clipping and the tail caps (relocated from statistical §7)

The body extends from `lower` to `upper`. These boundaries are three MADN
on either side of the median by default. With explicit offsets (§2.1), the
smallest and largest offsets set them. The **topping** counts samples strictly
above `upper`. The **seat pad** (field `bottoming`) counts samples strictly
below `lower`.

Each **cap** uses the object's own band boundary. Each **carpet** uses
a fleet display limit (§9). Moving the roof or basement can change the
carpets without changing any band or tail count. Changing band boundaries
at fixed display limits leaves the carpet counts unchanged.

In normal mode, each object and the pooled reference SHALL use the **same fixed
cap height**. The reference viewer draws a 4-pixel cap with a 1-pixel gap above
the upper boundary or below the lower boundary. Cap height stays constant as the
value axis changes. It carries no information about sample count or range.

- Draw a cap only for a nonempty tail whose boundary is in the visible window.
  Use each distribution's own boundaries (by default, its median ±3 MADN).
  A collapsed distribution has no caps.
- The upper cap represents `topping / n` and the lower cap represents `bottoming / n`.
  For an object, `n` counts all its samples. For the pooled reference, `n` counts
  all samples in the fleet. Both totals include the tails.
- In **Population by width**, the cap width SHALL use the same percentage scale
  as the body bands of that distribution. Use the dedicated tail colours (§4.1).
  In **Population by colour**, caps SHALL use the common band width and the
  shared percentage-to-colour mapping (§4.2).

The separate marks at the plot edges show when raw extrema exceed the display
limits (§9). Their position is independent of the tail boundaries.

---

## 7. The roof/basement clip (v1.2)

The **pooled reference** and the unzoomed **visible value axis** use a paired roof and
basement. Both sides use the same positive pooled reference magnitude `S` and the same
`clipMultiple`. Calculate both limits from all pooled samples.

```
S = |pooled_median|, if pooled_median ≠ 0
    pooled_MADN, if pooled_median = 0 and pooled_MADN > 0
    max(|pooled_min|, |pooled_max|), otherwise
roof     = min( clipMultiple × S, pooled_max )
basement = max(−clipMultiple × S, pooled_min )
```

- **Default and control.** The display-model default is `clipMultiple = 3`. A renderer MAY
  expose a positive multiplier control and MAY choose an explicitly documented application
  default, for example 2. Raising it moves both clip thresholds away from zero until
  each reaches its own observed extreme. The control SHALL affect both sides together.
- **Signed values.** Use the magnitude of the pooled median, even when
  it is negative. If the median is zero, use the pooled MADN. If both
  are zero, use the largest absolute observation. When every value is
  zero the two limits coincide. Centre a small symmetric display window
  on zero and draw the collapsed line without breach markers. Use the
  same approach for any other constant value.
- Each limit stops at its own observed extreme. Negative observations
  alone SHALL NOT disable clipping.

- The unzoomed numeric axis SHALL run from **basement to roof**, not to padded values or
  the union of object envelopes. Reserve pixel margins *outside* the axis for breach
  markers and labels (§9). Zooming and panning MAY show a narrower value window.
  The roof and basement remain the limits calculated above. Only a change
  to the limits or the underlying sample selection requires new carpet counts.

---

## 8. Overlay curves and values beyond the visible range (v1.2.2)

The optional median, maximum and minimum curves connect the respective statistics
of the visible objects in display order. Each point belongs to one object. The
space between objects is not a continuous time series and does not contain additional
observations.

1. Each curve SHALL use a **step-after** path. Starting at an object's actual
   value, draw a horizontal segment to the next object's x-position, then a
   vertical segment to that object's actual value. Equal adjacent values therefore
   form a flat segment. A curve changes value only at an object position. No curve
   SHALL add an interpolated peak or dip between objects.
2. Each point SHALL use the **unclamped** value-to-y mapping. A value outside the
   visible window takes the step beyond the roof or basement. The line SHALL NOT
   be pinned to an axis edge. Clip horizontally to the object plotting extent while
   leaving both value ends open.
3. A median outside the visible window SHALL be marked with a dot at its true
   position. A renderer MAY show its numeric value. Labels that would overlap
   SHOULD be staggered or deferred to a tooltip.
4. The maximum and minimum curves SHALL NOT add duplicate breach values or dots.
   The object's raw extrema are already marked and labelled under §9.

A run of consecutive median values above the roof stays above the roof between
those objects. When the next object's value is below the roof, the line returns at
that object's position. If the last value is outside the window, the end remains
open. The same rule applies at the basement and to maximum and minimum curves.

In this [example](docs/fleet/overshoot.json), subtract the full fleet median
of 0.856 ms from every latency sample for controllers C14 through C21 (§0.2).
The pooled median of the resulting differences is 0.082 ms. The default display limits are therefore
−0.246 and +0.246 ms. The median curve steps up to +0.2985 ms at C19 and
returns to −0.066 ms at C20. The red labels show the extremes of the offsets.

The figure below shows the median curve and all eight basement carpets.
Section 9.3 gives the counts for C19.

![The blue median curve rises above the upper display limit at C19 and steps down at C20.](docs/figures/visual_v15_overshoot.svg)

---

## 9. Roof and basement carpets

### 9.1 Counts and limits

Let `n` be the number of samples for one object, including both tails.
Let `R` and `B` be the shared roof and basement from §7. For that object,
`upper` and `lower` are the outer band boundaries from §6. Count each
observation with its recorded multiplicity.

| Mark | Count | Share |
|---|---|---|
| Roof carpet | Samples with `value > R` | `count(value > R) / n` |
| Topping | Samples with `value > upper` | `topping / n` |
| Seat pad | Samples with `value < lower` | `bottoming / n` |
| Basement carpet | Samples with `value < B` | `count(value < B) / n` |

Compare the unrounded values and limits. Samples exactly at the roof or
basement remain inside the displayed range. For a sorted array `x` of
length `n`, the following zero-based searches handle ties. A search with
no match returns `n`.

```text
above_roof     = n − first index i with x[i] > R
below_basement =     first index i with x[i] ≥ B
```

A carpet can include part of a band, part of a tail, or both. A carpet
can be present even when the corresponding tail is empty. If the roof
equals `upper`, the roof carpet and topping have the same count. The same
holds for the basement and `lower`. The band and tail counts still partition
the samples. Never add a carpet count to that total. Clipping a band
leaves its full count and share intact.

### 9.2 Drawing the marks

- When `max > R`, print the observed maximum above the roof. When
  `min < B`, print the observed minimum below the basement. Use the
  unrounded observations for the comparisons. A renderer MAY omit
  individual labels to avoid overlap in narrow columns.
- Do not draw triangles at either limit. A carpet or a numeric extreme
  already shows that samples crossed the limit. A mark inside the plot
  could cover an observation close to that limit.
- For each column and each crossed limit, draw a short tick **only if
  both the carpet and the numeric extreme are absent**. Place the tick
  outside the numeric plotting area, aligned with the column. A question
  mark indicates an unknown share (§2.2) and does not replace the tick.
  Draw no tick for an observation exactly on the limit.
- With glyphs visible, the renderer SHALL draw a strip above the roof for
  a positive roof count and below the basement for a positive basement
  count. Leave a zero count blank. This applies to collapsed distributions
  as well. Follow §2.2 when an exact count is unavailable.
- **Population by width** uses the same proportional width scale and
  minimum visible width as the object bands. The scale SHALL accommodate
  the largest share, including carpets. A carpet can cover all of an
  object's samples. Its colour identifies the side (§4.1).
- **Population by colour** uses the common region width and the same
  percentage-to-colour mapping as the bands (§4.2).
- Carpet height is fixed in screen units. A reference height is 8 pixels.
  Each strip is centred on its column outside the value axis. Keep
  the cap at its own boundary whenever that boundary is visible (§6).
- In curves-only mode omit both carpets. Keep the numeric extrema,
  using a tick only where a number is suppressed. Overlay curves SHALL
  NOT duplicate the labels.
- When a display limit changes, update its label or tick, count, share and
  tooltip together. Pan, zoom and profile switches at unchanged limits
  preserve the counts. Filtering columns leaves the pooled limits and
  each remaining object's denominator unchanged.

### 9.3 Worked examples

The [six-controller example](specification_swi_iceberg.md#131-six-pv-array-controllers)
has a roof of 2.631 ms. Of C64's 5,168 replies, 1,773 exceed the upper
band boundary of 2.0296092 ms. Only 1,455 exceed the roof. The two
observations exactly at 2.631 ms count towards the topping alone.

![C64 has 1,455 samples above the roof (28.15%) and 1,773 above the upper band boundary (34.31%).](docs/figures/visual_v15_roof_carpet.svg)

For the same six devices, the [manual ranges for C19](docs/fleet/band-offsets.json) put its
upper boundary at 3.1545 ms. The topping contains 1,332 of 5,138
replies (25.92%) at both display settings. The [original observations](examples/array_controller_confirmation_times_us.json.gz)
give these roof counts.

| Display multiplier | Roof | Replies above the roof | Roof carpet |
|---|---:|---:|---:|
| 3 | 2.631 ms | 1,628 | 31.69% |
| 5 | 4.385 ms | 693 | 13.49% |

At the lower roof, some replies in the body also exceed the roof. At the
higher roof, only part of the topping exceeds it. Two replies exactly at
4.385 ms are excluded from the second carpet.

For the [100 MW PV section](docs/samples/100MW.json), place the outer
boundaries 1,000 ms from each device's median and set the shared roof to
1,000 ms. Device .15 has an empty topping and a visible roof carpet.

| Device | Median (ms) | Upper boundary (ms) | Topping count | Replies above the roof | Roof carpet |
|---|---:|---:|---:|---:|---:|
| .15 | 369.975 | 1,369.975 | 0 | 49 of 494 | 9.92% |
| .32 | 183.514 | 1,183.514 | 1 | 14 of 494 | 2.83% |

In the [signed example](docs/samples/overshoot.json) from §8, all eight
seat pads are empty. All eight objects have minima below the basement
of −0.246 ms, so all eight show basement carpets. For C19, 1,079 of
5,138 samples are strictly below the basement. The 17 samples exactly
at the basement are excluded.

---

## 10. Pooled reference

Both profiles SHALL use the distribution calculated from all samples in the fleet.
The pooled reference shares the objects' measured-value axis. Use the pooled
summary's `lower` and `upper` boundaries to locate its caps (§6). The upper cap shows the
fraction of all samples above the pooled upper boundary. Counting samples above
each object's own upper boundary can give a different fraction. The renderer
SHALL leave the interval between a pooled cap and the plot edge unfilled by that
tail. The border marks the side where pooled samples exceed the clip (§7).
The dashed pooled median spans the plot in both profiles. The pooled
reference keeps its border marks. Section 9 assigns carpets to the
individual object columns.

- **Population by width** SHALL draw a faint distribution centred on the plot.
  Each pooled band's width represents its pooled share, its height the observed range,
  and its colour the interval relative to the pooled median. The reference viewer scales the largest
  pooled share to 92% of the plot width, with a 2-pixel minimum for a nonempty
  pooled band or cap. Compare a pooled cap's width with the pooled body bands.
  Individual objects use their own shared scale within the object columns.
  The reference opacity is 0.08–0.18. This
  layer MAY be drawn above object marks at low opacity and SHALL ignore pointer events.
- **Population by colour** SHALL draw a separate column labelled **Pooled** beside
  the objects. It SHALL use the same band width and percentage-to-colour mapping as
  the objects. A pooled region containing 15% of all fleet samples and an object
  region containing 15% of that object's samples therefore have the same shade.
  Its fill SHALL be confined to its own column.

---

## 11. Sub-minimum placeholder (v1.1, MAY)

For `n < 100`, the package raises `InsufficientDataError` (statistical
§14.9). A renderer MAY reserve the column with a dashed box giving the
sample count or the count and minimum. At the narrowest setting it MAY
use a single line. A placeholder SHALL NOT show a derived distribution.

---

## 12. Interaction

A renderer MAY provide the following interactions.

- **Vertical zoom** uses the wheel and anchors the view at the pointer.
  The scrollbar reflects the visible range and position.
- **Horizontal zoom** uses Shift + wheel or a **pixels per object**
  control. The reported width SHALL match the drawn column width.
- **Auto-fit** adjusts the columns to the available width and allows
  horizontal panning when needed. Resize SHALL repeat the calculation.
- **Filters by pooled band** show or hide entire columns according to where
  each object's median falls in the pooled distribution. The pooled reference
  keeps every sample. Medians outside the six filter intervals stay visible.
- **Cursor tooltip** that names the band under the pointer, its sample count and
  share, and the object's raw `min…max`. Show the signed distance from the median
  in measurement units for explicit offsets, or the score `z = (value − median) / madn`
  for MADN bands. A cap reports the object's corresponding band boundary.
  A carpet reports the applicable roof or basement, the direction of the
  comparison, count, total and percentage. Use the same values for
  keyboard inspection and any exported table of displayed shares.
  **Tooltip decimals** selects automatic formatting or 0 to 6 fixed decimal places
  for measurements. A tie rounds away from zero. This setting applies only to the
  displayed readings. Use the original values for comparisons, counts and drawing.
- **Overlay curves** (median / max / min) drawn through the visible objects, each open-ended
  at both value edges. A median beyond the roof or basement marks its vertex with a dot.
  The max and min curves add no duplicate raw-extreme labels under §9 (§8 point 4).

---

### 12.1 Horizontal measuring line (v1.2.1)

An interactive fleet SHALL provide one horizontal measuring line across the plotting
area and display its numeric value on the shared vertical axis. The
line marks a position without changing the distribution. Its appearance
SHALL distinguish it from the statistical grid.
The user SHALL be able to drag it vertically, adjust it with a keyboard-accessible
control, and show or hide it. The current value and visibility SHALL be preserved
across refresh and view switches, with settings owned separately by each fleet view
and measurement context. Zoom and pan SHALL preserve the numeric value.
If it lies outside the visible range, retain the value and indicate
that it is outside the window. Never move the line to a window edge.
Static report renderings MAY omit this interactive aid.

### 12.2 Profile selection (v1.3)

An interactive fleet SHALL offer **Population by width** and **Population by colour**.
It SHALL save the selection for the fleet view and measurement source and restore it
after a view switch or browser refresh. With no saved choice, it SHALL open in
**Population by width**. Switching profiles SHALL redraw the existing query result
and preserve object order, filters, selections, visible bands and curves, zoom, pan
and the measuring line's value and visibility. Changing object density or zoom SHALL
preserve the selected profile.

### 12.3 Editing band ranges and colours

A renderer MAY offer independent controls for ranges and colours.

- A range edit applies to both profiles. To count samples in the new
  intervals, use the observations for each object and for the pool, or
  load a summary calculated for those intervals. Existing band totals
  alone cannot determine the new counts.
- A colour edit needs only the summary. It applies to **Population by
  width** (§4.1). **Population by colour** continues to map each share
  to a shade (§4.2). Switching back restores the selected band colours.
- An editor SHALL validate the colours and any manual offsets before
  applying a change. An invalid entry leaves the current plot intact.
  Restoring MADN ranges leaves the colours intact. Restoring the
  original colours leaves the ranges intact.

## 13. Axis ticks and label collision (relocated from statistical §10)

- Value-axis ticks SHALL sit on the band boundaries of the **complete fleet sample** (every
  object's samples pooled into one reference distribution) so the numbering matches the
  pooled bands, plus explicit readings at the roof and basement clip.
- When labels overlap, keep both grid lines and omit the lower-priority
  label. Give priority to roof and basement labels, then the pooled
  median and then other band boundaries.
- Use only the dashed pooled median line at the median.
- Numeric labels SHALL use two decimal places for ordinary millisecond
  readings. For nonzero magnitudes below `0.005 ms`, use scientific
  notation. Show exact zero as `0.00`.

---

## 14. Complete visual encoding (relocated from statistical §11, extended)

| Visual property | Statistical meaning |
|---|---|
| x-position | object |
| y-position | measured value, including negative values |
| Body-band height | observed value range within that band |
| Occupied region width | Proportional to the region's share in the width profile. Common horizontal width at the selected zoom in the colour profile. |
| Body-band colour | Interval relative to the median in the width profile. Percentage of the object's samples in the band in the colour profile. |
| Seat pad and topping | Fixed-height caps below and above each body, including the pooled reference. Width or shade shows the share in that tail (§6). |
| Solid line | object median |
| Dashed line | pooled median |
| Pooled reference | Faint background in **Population by width**, labelled adjacent column in **Population by colour** (§10). |
| Red border edge | pooled samples exceed that edge's clip |
| **Maximum above the roof** | The object's maximum exceeds the fleet roof. The label gives the maximum. |
| **Short tick outside the plot** | A sample crosses this limit and neither a carpet nor a numeric extreme is visible in this column. |
| **Roof carpet** | The share of that object’s samples strictly above the fleet roof (§9). |
| **Minimum below the basement** | The object's minimum falls below the fleet basement. The label gives the minimum. |
| **Basement carpet** | The share of that object’s samples strictly below the fleet basement (§9). |
| **Out-of-window median point** | The point marks the median’s true value outside the displayed interval. |
| **Dashed placeholder box with `n`** | **object below the sample minimum (v1.1)** |

---

## 15. Conformance checks

The following checks apply to both profiles.

1. Band height equals the observed range from the contract. Empty bands are gaps.
2. Each region's share uses its object's own `n`. **Population by width** uses a
   shared proportional width scale. **Population by colour** uses equal horizontal
   widths and a shared percentage legend. The pooled reference uses its own `n`.
3. In normal mode, `Σ population + topping + bottoming == n`. In collapsed mode,
   `population` is empty and `n - topping - bottoming` is the number of samples at
   the median. Section 9 still applies when the distribution is collapsed.
   Neither carpet changes the population total.
4. The unzoomed numeric axis equals the v1.2 pooled basement/roof clip at both ends, with
   no value-domain padding. Both sides respond to the same `clipMultiple`, including when
   the pooled minimum is negative.
5. Mark the maximum exactly when `max > roof`. The label gives the maximum.
6. Mark the minimum exactly when `min < basement`. The label gives the minimum.
   Use unrounded extrema and limits for both tests.
7. Every overlay curve uses step-after connections at object positions without invented
   extrema and is open-ended at both value ends. The median marks each out-of-window
   value with a dot. Max and min curves add no duplicate raw-extreme labels.
8. In the width profile, position also indicates signed deviation. In the colour
   profile, counts and percentages are available as text (§4.2).
9. No statistic is recomputed downstream that the payload already carries.
10. A nonzero axis tick or breach value is never printed as `0.00` or `-0.00`.
11. In both profiles, pooled and individual caps have the same fixed height at
    every vertical zoom and clip setting. Only nonempty tails with visible
    boundaries receive caps (§6).
12. The roof carpet represents `count(value > roof) / n`, including when
    `topping == 0`. A sample exactly at the roof is excluded.
13. The basement carpet represents `count(value < basement) / n`, including
    when `bottoming == 0`. A sample exactly at the basement is excluded.
14. Changing display limits leaves all body and tail counts intact.
    Changing band ranges at fixed limits leaves both carpet counts intact.
15. No triangle covers a sample near either display limit. A column
    with a visible extreme label or carpet has no tick at that limit.
16. Curves-only views omit carpets. If a column crosses a limit and its
    label is hidden, the tick lies outside the plotting area. A missing
    share in a glyph view is marked as unavailable (§2.2).

---

## 16. Changes from display version 1.4

[Version 1.4](specification_swi_iceberg_visual_v1.4.md) drew a triangle
or tick at each crossed limit. In version 1.5 numeric extrema and carpets
carry that information. The fallback tick stays outside the data area.
For example, with a 1,000 ms roof, a triangle could cover the single
937.383 ms reply in the upper outer band of controller .2 in the
100 MW example with offsets of 100, 500 and 1,000 ms on either side
of the median.

The statistical model, JSON schemas, band boundaries, tail counts and
carpet counts are unchanged.

## 17. Software compatibility

`swi_iceberg` 1.10.0 and its web viewer implement display version 1.5.
Versions 1.7.0 through 1.9.0 use [version 1.4](specification_swi_iceberg_visual_v1.4.md).
The Python package declares its display version in [render.py](src/swi_iceberg/render.py).
The [user manual](docs/swi_iceberg_User_Manual.md) explains how to supply
observations and read carpet counts.

A reader can use a saved 1.4 summary with a warning about the change
in drawing rules (§2). Preserve the saved display version. An exact
carpet share may require the original observations (§2.2).

---

## 18. License

The text and figures are licensed under [CC BY 4.0](LICENSE-SPEC).
The executable reference code uses [Apache 2.0](LICENSE-CODE). The
[license index](LICENSE) lists which files each license covers.

> swi_iceberg Visual Specification — © 2026 Sven Pauline (copyright owner), associated with
> Sheer Will Industry (SWI). Used under CC BY 4.0.

**End of visual specification v1.5**
