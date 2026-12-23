# swi_iceberg — Visual Specification

## A Normative Rendering and Interaction Contract for the Iceberg Fleet

**Design specification — version 1.3.3 (display model)**

**Introduced by:** Sven Pauline
**Year:** 2026
**Copyright:** © 2026 Sven Pauline. Associated with Sheer Will Industry (SWI).
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
**Status:** Canonical rendering / interaction specification (language-agnostic, publishable)
**Companion document:** [specification_swi_iceberg.md](specification_swi_iceberg.md) — the
**statistical model** (version 1.1). This document is the **display model**; the two
together are the complete swi_iceberg specification.
**Software usage:** [docs/swi_iceberg_User_Manual.md](docs/swi_iceberg_User_Manual.md) — how to
drive the package; not normative for rendering.

---

## 0. Scope, and why this document exists

The swi_iceberg is a **visual** specification: several of its "statistics" exist only
because a picture needs them. A band's *height* is the observed value range
(`band_lo`/`band_hi`) purely so the silhouette can carry occupied range; the
`topping`/`bottoming` counts exist purely so clipped tails can be drawn as caps. In a
mark like this, the statistical model and the rendering cannot be pulled fully apart.

Rather than pretend they separate, version 1.1 splits the specification along the seam
that *does* hold — the **handoff contract** — into three layers:

| Layer | Owns | Document | Mutability at v1.1 |
|---|---|---|---|
| **Statistical core** | median, MADN, band partition, population conservation, the ±3 MADN envelope, tail retention | [specification_swi_iceberg.md](specification_swi_iceberg.md) | **Frozen** — no number changes |
| **Handoff contract** | the `to_json` payload schema (the fields a renderer is allowed to read) | shared; §2 here | **Additive** — gains `min`, `max` |
| **Display model** | geometry, colour, clipping, roof marking, overshoot, background, interaction | **this document** | **New** — relocated + v1.1 additions |

This document **absorbs the visual sections** that lived in the statistical spec at v1.0
(§5 width consequence, §6 height, §7 display clipping, §8 medians, §9 colour, §10
background, §11 encoding table) and **adds the v1.1 display requirements** introduced by
the SCADA fleet view. A conforming renderer implements this document; a conforming
statistician implements the statistical document; the `to_json` payload is the only thing
they share.

### 0.1 Normative language

The words **SHALL**, **SHOULD**, and **MAY** carry their usual meaning. A v1.3.3
renderer SHALL support both display profiles and apply the rules for the selected
profile together with the rules common to both. Section 17 identifies the display
edition implemented by the reference software.

### 0.2 Display profiles

| | Population by width (default) | Population by colour |
|---|---|---|
| How to read an occupied band | A wider band contains a larger share of this object's samples. Colour identifies its signed MADN interval. | All bands have the same horizontal width at a given zoom. A darker shade means a larger share of this object's samples. |
| When to use it | Compare the widths of bands when there is enough space to distinguish them. | Use the heat map to compare shares by shade when several different shares would produce the same minimum band width. |
| Pooled reference | Faint distribution across the plot. | Separate column labelled **Pooled**, using the same percentage legend as the objects. |

Both profiles place each band at its observed values on the fleet's shared axis.
Use **Population by width** when no profile has been selected. The number of
objects and the pixels available per object SHALL NOT override the reader's choice.
Applications define their own acceptance limits for the measured quantity.

![Individual replies taking at least 11.545 ms aligned above the width and colour profiles for 72 PV array controllers. C19 has the highest median and C64 the lowest.](docs/figures/swi_iceberg_display_profiles.png)

The top panel uses a separate time scale. Each dot marks a reply that took
at least **11.545 ms**, ten times C19’s median. The three red dots belong
to C19. The 55 blue dots belong to 26 other controllers. This comparison
uses a common cutoff chosen for the example. Each upper cap below still
counts replies above its own controller’s median plus three MADN.

In the [fleet viewer](https://swi-iceberg.swi-energy.com/fleet/?data=array_controllers.json&ultra=1&slot=8&clip=5),
each dot shares its column’s horizontal centre in both profiles. The
upper chart uses the recorded confirmation time for the dot’s height.
Filtering or collapsing columns keeps the dots aligned. The **Pooled**
column adds no dots because each reply already appears above its controller.

The two fleet panels show the body bands, medians and upper caps of the same 72 PV
array controllers in the same order. The dashed line marks the pooled median of
371,650 recorded confirmation times, **0.856 ms**. The interactive
viewer also marks the maxima. See the [capture notes](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time)
for the selection and the clock alignment warning.

For C64, the band immediately below the median contains 2,576 of 5,168
confirmation times (49.85%). The band immediately above it contains 352 (6.81%).
The first band is wider in the upper panel and darker in the lower panel.
The percentage legend uses square-root spacing. The **Pooled** column uses
all 371,650 measurements as its denominator. [Counts and percentages](docs/figures/swi_iceberg_display_profiles.csv)

---

## 1. Coordinate system and the shared axis

- **x-position** encodes the **object** — one category or entity in the fleet. The mark is
  domain-agnostic: an object may be a device, a cohort, a region, a wealth bracket, a
  service, or anything else that carries a distribution of a measured quantity. Objects are
  laid out left-to-right in a stable, meaningful order whose sort key is chosen by the
  application, not by this specification.
- **y-position** encodes the **absolute measured value** (milliseconds, currency, counts —
  whatever the quantity is) on **one axis shared by the whole fleet**. Every swi_iceberg
  floats at its own `median ± z·MADN` on that common scale (statistical §3.4, §14.6).
- The renderer SHALL NOT give each object its own vertical scale; the comparison the
  fleet exists to enable is destroyed the moment axes differ.

---

## 2. The handoff contract (v1.1)

The package's `to_json(glyph)` is the canonical payload — *"statistics only; no pixels."*
A conforming renderer SHALL read its picture from these fields and SHALL NOT recompute a
statistic that the payload already carries (recomputing invites a second implementation
of the model to drift from the first).

Fields at v1.1:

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
| `topping`, `bottoming` | retained counts beyond the upper / lower envelope; when MADN is zero, counts strictly above / below the median |
| `value` | collapsed-mode single value (equals `median`) |
| **`min`, `max`** | **NEW v1.1** — the object's raw sample extremes, retained so the renderer can detect a shoot-through the pooled summary cannot express (§9) |
| `spec_version` | the **handoff-contract (schema)** edition the payload conforms to (`"1.1"`) — bumps only when a data field changes |
| `display_version` | edition of the drawing rules for the payload (`"1.3.3"` for this edition) |

> **`mode: "normal"` is not the Gaussian normal distribution.** "Normal" here means only
> the general case — a spread with a non-zero MADN — as opposed to `"collapsed"` (zero
> MADN, even when some samples differ from the median). Nothing in the swi_iceberg math assumes any distribution:
> the center is the median and the scale is MADN (the normalized median absolute deviation).
> The `±1`, `±2`, `±3` band edges are **MADN units, not Gaussian standard deviations and not
> probability intervals**. MADN is *compared* to a Gaussian only because a reader already
> knows what "one sigma / three sigma" looks like; the bands stay honest for skewed,
> heavy-tailed, and multi-modal data (statistical §3.3).

**v1.1 change.** `min` and `max` move from a caller-side bolt-on into the payload.
They are trivially `min(values)` / `max(values)`; adding them changes no existing
statistic, but it lets every consumer drop its own recomputation and lets the roof
marker (§9) be defined purely from the contract.

`spec_version` is a **lockstep guard**: a renderer or bridge that pins a version SHALL
refuse to draw a payload whose `spec_version` disagrees, rather than silently rendering a
contract it does not understand.

**Two version axes.** `spec_version` guards the *schema* — whether a renderer can read the
fields at all. `display_version` guards the *drawing rules* — whether the renderer's
geometry, colour, roof marking, curve annotation and overshoot behaviour match the edition
the data was produced for. They move independently: a display-rule change bumps
`display_version` and leaves `spec_version` (and the frozen statistics) untouched. A
conforming renderer pins **both** and refuses — or visibly warns on — a payload whose
`display_version` differs from the edition it implements, so a rendering change can never
be silently drawn by a stale interpretation. Both v1.3.3 profiles read the same schema
1.1 fields. The selected profile is a view setting (§12.2).

---

## 3. Band geometry (relocated from statistical §5–§6)

Each object's envelope is divided into equal intervals in MADN units (default six over ±3).

- **Horizontal width.** Centre each band on its object's x-coordinate. In **Population
  by width**, width SHALL be proportional to `normalized[k]` on one shared width scale,
  subject to the renderer's minimum visible width for an occupied band.
  In **Population by colour**, every occupied band of every object SHALL use the same
  horizontal width at the current horizontal zoom, regardless of sample count.
- **Height** of a band SHALL span the **observed value range** of the samples inside it:
  from `band_lo[k]` to `band_hi[k]`, mapped through the shared y-scale. The band is *not*
  a fixed theoretical block.
- An **empty band** (`population[k] == 0`, `band_lo`/`band_hi` null) SHALL NOT be drawn.
  Two occupied bands can also have space between their observed ranges. A renderer MAY
  draw an explicit gap marker.
- Fallback: if a band is non-empty but its observed range is unavailable, a renderer MAY
  fall back to the theoretical edges `median + edges[k]·madn` … `median + edges[k+1]·madn`.
  Under the reference statistics this never triggers (a non-empty band always has a real
  observed range), so it is a guard, not a behaviour.

**Reading a gap.** Because height is the observed range, the silhouette distinguishes
"clustered data with deserts between clusters" from "continuous spread." A renderer SHALL
NOT invent fill across an empty band to make a column look solid.

---

## 4. Colour (relocated from statistical §9)

### 4.1 Population by width

A diverging green → amber → orange → red ramp keyed to band position, low (fast) to high
(slow). The reference palette, bottom-to-top:

```
#166534  #15803d  #65a30d  #ca8a04  #ea580c  #dc2626
 -3Δ     -2Δ      -1Δ      +1Δ      +2Δ      +3Δ
```

Tail caps use dedicated deep tones: `#14532d` (seat pad), `#7f1d1d` (topping).

**The palette is open.** The hues above are the reference choice; the *profiling* of each
zone — where a colour starts and ends, how many steps there are, and the exact values — is a
branding and accessibility decision, not part of the statistics. Any conforming renderer MAY
retune the ramp and the tail-cap tones to its own palette, provided the bottom-to-top
ordering still reads as low-to-high and the bands remain distinguishable by position.

### 4.2 Population by colour

The renderer SHALL map `100 × normalized[k]` to a sequential light-to-dark
scale. Larger shares SHALL be darker. The legend SHALL identify the denominator
(**Share of each object's samples**) and label percentages on the scale. A linear
or nonlinear scale MAY be used. For example, the figure in §0.2 places 25% halfway
along its ramp using `sqrt(0.25) = 0.5`. Legend positions SHALL match the mapping.

One mapping SHALL cover 0–100% for all objects, tail caps, continuations and the
pooled column. A 15% band SHALL have the same shade after filtering, hiding bands,
panning or zooming. An empty band SHALL be a gap. The lightest occupied shade SHALL
be distinguishable from the plot background.

Readers SHALL be able to obtain each displayed region's count and percentage
without judging its shade. Interactive views SHALL expose both by pointer and
keyboard, identifying the object (or pooled sample) and region. Static figures
SHALL provide equivalent text, for example an accompanying data table.

---

## 5. Medians (relocated from statistical §8)

- **Object median**: a **solid** horizontal rule across the object footprint. Not a band;
  its width encodes no population.
- **Global (pooled) median**: a **dashed** horizontal line spanning the plot, with its
  numeric reading attached to the matching axis tick.

When `mode` is `"collapsed"`, both profiles show the object median as a line.
There are no body bands. The counts above and below the median retain their
meaning under §2.

---

## 6. Display clipping and the tail caps (relocated from statistical §7)

The body is bounded by the ±3 MADN envelope. Observations beyond it do **not** stretch the
body; they are retained as **topping** (above, the high tail) and **seat pad** (below, the
low tail; the handoff field is `bottoming`).

Terminology used throughout these documents and the code comments: **topping** = the high
tail beyond +3 MADN; **seat pad** = the low tail beyond −3 MADN (field `bottoming`);
**roof carpet** = the continuation of a nonempty topping above the roof when the
raw maximum exceeds the roof (§9). The **basement carpet** continues a nonempty
seat pad below the basement when the raw minimum falls below it (§9).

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
`clipMultiple`; a negative sample does not disable either clip:

```
S = |pooled_median|, if pooled_median ≠ 0
    pooled_MADN, if pooled_median = 0 and pooled_MADN > 0
    max(|pooled_min|, |pooled_max|), otherwise
roof     = min( clipMultiple × S, pooled_max )
basement = max(−clipMultiple × S, pooled_min )
```

- **Default and control.** The display-model default is `clipMultiple = 3`; a renderer MAY
  expose a positive multiplier control and MAY choose an explicitly documented application
  default such as SCADA's 2. Raising it moves both clip thresholds away from zero until
  each reaches its own observed extreme. The control SHALL affect both sides together.
- **Signed domains.** Negative measurements are valid. The pooled median may be negative
  or zero, so its absolute magnitude sets the paired thresholds. At exactly zero median,
  the existing pooled MADN supplies the reference; if MADN is also zero, the largest raw
  magnitude is the last nonzero fallback. These are display calculations from existing
  handoff fields, not new statistics. If every pooled value is zero, `roof = basement = 0`:
  show the collapsed zero line in a symmetric non-data viewport, with no breach markers.
  Any other `roof = basement` constant-value case likewise receives a small non-data
  viewport centered on that value; it is not evidence of additional sample range.
- **Independent observed caps.** The formulas are mirrored, but the final bounds need not
  have equal magnitude: one side may reach its pooled extreme first. A renderer SHALL NOT
  substitute the full raw range merely because `pooled_min < 0`.
- The unzoomed numeric axis SHALL run from **basement to roof**, not to padded values or
  the union of object envelopes. Reserve pixel margins *outside* the axis for breach
  markers and labels (§9). Zooming and panning MAY show a narrower value window; their
  full-domain limit is the paired clip. A sample outside either bound gets a breach marker,
  not extra numeric axis space.

---

## 8. Overlay curves and values beyond the visible range (v1.2.2)

The optional median, maximum and minimum curves connect the respective statistics
of the visible objects in display order. Each point belongs to one object; the
space between objects is not a continuous time series and does not contain additional
observations.

1. Each curve SHALL use a **step-after** path. Starting at an object's actual
   value, draw a horizontal segment to the next object's x-position, then a
   vertical segment to that object's actual value. Equal adjacent values therefore
   form a flat segment; a curve changes value only at an object position. No curve
   SHALL add an interpolated peak or dip between objects.
2. Each point SHALL use the **unclamped** value-to-y mapping. A value outside the
   visible window takes the step beyond the roof or basement; the line SHALL NOT
   be pinned to an axis edge. Clip horizontally to the object plotting extent while
   leaving both value ends open.
3. A median outside the visible window SHALL be marked with a dot at its true
   position. A renderer MAY show its numeric value; labels that would overlap
   SHOULD be staggered or deferred to a tooltip.
4. The maximum and minimum curves SHALL NOT add duplicate breach values or dots:
   the object's raw extrema are already marked and labelled under §9.

A run of consecutive median values above the roof stays above the roof between
those objects. When the next object's value is below the roof, the line returns at
that object's position; if the last value is outside the window, the end remains
open. The same rule applies at the basement and to maximum and minimum curves.

In this [example](docs/fleet/overshoot.json), subtract the full fleet median
of 0.856 ms from every confirmation time for C14 through C21. The eight array controllers have
a pooled median offset of 0.082 ms. The default display limits are therefore
−0.246 and +0.246 ms. The median curve steps up to +0.2985 ms at C19 and
returns to −0.066 ms at C20. The red labels show the extremes of the offsets.

![The blue median curve rises above the upper display limit at C19 and steps down at C20.](docs/figures/visual_v11_overshoot.svg)

---

## 9. Roof and basement breach marking (v1.3.3)

When an object's raw maximum exceeds the fleet roof, the renderer SHALL mark the
column with a red triangle at the roof (a 2-pixel tick in a narrow column) and
show the raw maximum above it. Both marks remain when the topping is empty.

The following rules apply in both profiles when the maximum exceeds the roof
and glyphs are visible.

- If `topping > 0`, the renderer SHALL draw a **roof carpet** above the roof
  with the width and colour of the topping. Its share is `topping / n`.
- If `topping == 0`, the renderer SHALL leave the roof carpet blank. It SHALL
  NOT extend a body band above the roof.

The fleet roof and the object's own upper boundary can differ. A maximum above
the roof can still lie within the object's upper boundary. The payload does
not include a count of samples above the fleet roof.

The reference viewer draws each continuation 8 pixels high. A continuation
marks a display limit, while a 4-pixel tail cap marks a distribution's own
boundary (§6). A single object can have both marks.

The roof breach test SHALL be `max > roof + ε`, evaluated against the current
`clipMultiple`-derived roof and answered from the contract's `max` field (§2).

When `min < basement − ε`, the renderer SHALL draw a downward red triangle at
the basement (a 2-pixel tick in a narrow column) and show the raw minimum below
it. Both marks remain when the seat pad is empty.

In both profiles, when the minimum falls below the basement and glyphs are
visible, the seat pad determines whether to draw a **basement carpet**.

- If `bottoming > 0`, the renderer SHALL draw the basement carpet below the
  basement with the width and colour of the seat pad. Its share is `bottoming / n`.
- If `bottoming == 0`, the renderer SHALL leave the basement carpet blank.
  It SHALL NOT extend a body band below the basement.

In the [offset example](docs/figures/visual_v11_overshoot.svg), all eight minima
fall below the fleet basement of −0.246 ms. Each minimum is still within its
controller's own lower boundary. All eight seat pads are empty, so the eight
triangles and minima appear without basement carpets.

Neither carpet adds samples to the population total. In curves-only mode, keep
the triangles (or ticks) and the labels for the maximum and minimum. Omit both
carpets. The overlay curves must not duplicate these labels. Use the extrema
from the payload for both tests.

In the [example with six array controllers](specification_swi_iceberg.md#131-six-pv-array-controllers),
C64 has 1,773 confirmation times above its own upper boundary and 1,455 above the
display limit. Counting the latter requires the original measurements. Both
the cap and the continuation use the share 1,773 / 5,168.

![C64 has a maximum of 11.211 ms. Its cap and the bar above the 2.631 ms display limit both encode 34.31%.](docs/figures/visual_v11_roof_breach.svg)

---

## 10. Pooled reference

Both profiles SHALL use the distribution calculated from all samples in the fleet.
The pooled reference shares the objects' measured-value axis. Use the pooled
median and MADN to locate its caps (§6). For example, the upper cap shows the
fraction of all samples above the pooled upper boundary. Counting samples above
each object's own upper boundary can give a different fraction. The renderer
SHALL leave the interval between a pooled cap and the plot edge unfilled by that
tail. The border marks the side where pooled samples exceed the clip (§7).
The dashed pooled median spans the plot in both profiles.

- **Population by width** SHALL draw a faint distribution centred on the plot.
  Each pooled band's width represents its pooled share, its height the observed range,
  and its colour the signed MADN interval. The reference viewer scales the largest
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

Below the statistical minimum (`n < 100`, statistical §14.9) the package produces **no**
glyph (`InsufficientDataError`). A fleet renderer **MAY** keep such an object visible with a
**placeholder** rather than dropping it: a dashed box carrying the sample count `n` (or
`n / minimum`), degenerating to a plain spine at ultra-compact density. A placeholder with
no number is an empty box and loses the point; the count is the whole message. This
affordance is display-only and SHALL NOT fabricate a distribution the statistics refused to
back.

---

## 12. Interaction

The statistical and geometric contract is language-agnostic; interaction is where a
conforming *fleet* renderer earns its keep. These are **MAY** affordances, all present in
the reference harness:

- **Vertical value zoom** anchored at the cursor (wheel), and a **pan scrollbar** whose
  thumb size and travel *are* the zoom state, so the two cannot drift apart.
- **Horizontal density zoom** (shift + wheel) and a **pixels-per-object** control; the
  reported density SHALL be taken from the same layout function that draws, never echoed
  from the slider.
- **Auto-fit** of the lineup to the container width, with horizontal pan once the fleet
  outgrows it; a resize SHALL re-fit.
- **Per-band show/hide** toggles that hide individual Δ bands inside every mark while the
  pooled reference stays complete.
- **Cursor tooltip** that names the Δ zone under the pointer, that zone's sample count and
  share, the robust score `z = (value − median) / madn`, and the object's raw `min…max`.
- **Overlay curves** (median / max / min) drawn through the visible objects, each open-ended
  at both value edges. A median beyond the roof or basement marks its vertex with a dot;
  the max and min curves add no duplicate raw-extreme labels because the §9 markers provide
  those readings (§8 point 4).

---

### 12.1 Horizontal measuring line (v1.2.1)

An interactive fleet SHALL provide one horizontal measuring line across the plotting
area and display its numeric value on the shared Y axis. The line is a measurement
of position on that axis; it is not a sample, a MADN band edge, a median, or a change
to the distribution. Its appearance SHALL distinguish it from the statistical grid.
The user SHALL be able to drag it vertically, adjust it with a keyboard-accessible
control, and show or hide it. The current value and visibility SHALL be preserved
across refresh and view switches, with settings owned separately by each fleet view
and measurement context. Zoom and pan SHALL preserve the numeric value, not the
screen position. If the value is outside the visible window, do not clamp it to the
window edge: retain the value and show that it is outside the visible window.
Static report renderings MAY omit this interactive aid.

### 12.2 Profile selection (v1.3)

An interactive fleet SHALL offer **Population by width** and **Population by colour**.
It SHALL save the selection for the fleet view and measurement source and restore it
after a view switch or browser refresh. With no saved choice, it SHALL open in
**Population by width**. Switching profiles SHALL redraw the existing query result
and preserve object order, filters, selections, visible bands and curves, zoom, pan
and the measuring line's value and visibility. Changing object density or zoom SHALL
preserve the selected profile.

## 13. Axis ticks and label collision (relocated from statistical §10)

- Value-axis ticks SHALL sit on the Δ band edges of the **complete fleet sample** (every
  object's samples pooled into one reference distribution) so the numbering matches the
  pooled bands, plus explicit readings at the roof and basement clip.
- When two labels would print on top of each other, the **grid line stays and the later
  label is dropped**; priority is roof/basement, then the pooled-median tick (named, e.g.
  "Pooled median 392.4"), then the other Δ edges.
- The median zone edge (z = 0) carries **no solid line** — the dashed global-median line is
  already at that value; a second line there would double up.
- Numeric labels SHALL use two decimal places for ordinary millisecond readings. A nonzero
  magnitude below `0.005 ms` SHALL use a compact scientific label so it is never mistaken
  for zero; exact zero is shown as `0.00`.

---

## 14. Complete visual encoding (relocated from statistical §11, extended)

| Visual property | Statistical meaning |
|---|---|
| x-position | object |
| y-position | measured value, including negative values |
| Body-band height | observed value range within that band |
| Occupied region width | Proportional to the region's share in the width profile. Common horizontal width at the selected zoom in the colour profile. |
| Body-band colour | Signed MADN interval in the width profile. Percentage of the object's samples in the band in the colour profile. |
| Seat pad and topping | Fixed-height caps below and above each body, including the pooled reference. Width or shade shows the share in that tail (§6). |
| Solid line | object median |
| Dashed line | pooled median |
| Pooled reference | Faint background in **Population by width**, labelled adjacent column in **Population by colour** (§10). |
| Red border edge | pooled samples exceed that edge's clip |
| **Roof triangle and maximum** | The object's maximum exceeds the fleet roof. The label gives the maximum. |
| **Roof carpet** | The share of samples in the topping. Empty toppings leave this space blank (§9). |
| **Basement triangle and minimum** | The object's minimum falls below the fleet basement. The label gives the minimum. |
| **Basement carpet** | The share of samples in the seat pad. Empty seat pads leave this space blank (§9). |
| **Out-of-window median point** | **an object’s median exceeds the visible window; its actual value is marked with a point** |
| **Dashed placeholder box with `n`** | **object below the sample minimum (v1.1)** |

---

## 15. Display-layer conformance invariants

A conforming renderer satisfies:

1. Band height equals the observed range from the contract; empty bands are gaps.
2. Each region's share uses its object's own `n`. **Population by width** uses a
   shared proportional width scale. **Population by colour** uses equal horizontal
   widths and a shared percentage legend. The pooled reference uses its own `n`.
3. In normal mode, `Σ population + topping + bottoming == n`. In collapsed mode,
   `population` is empty and `n - topping - bottoming` is the number of samples at
   the median; the reference fleet viewer draws the line without displaying tail counts.
4. The unzoomed numeric axis equals the v1.2 pooled basement/roof clip at both ends, with
   no value-domain padding. Both sides respond to the same `clipMultiple`, including when
   the pooled minimum is negative.
5. A roof breach is flagged iff `max > roof`; its numeric label equals the contract `max`.
6. A basement breach is flagged iff `min < basement`; its numeric label equals the contract
   `min`. Both tests allow a small numeric epsilon and use the contract's raw extrema.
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
12. When the maximum exceeds the roof, the triangle or tick and maximum label
    are independent of the topping. With glyphs visible, a roof carpet appears
    only for a breach with a nonempty topping and represents `topping / n` (§9).
13. When the minimum falls below the basement, the triangle or tick and minimum
    label are independent of the seat pad. With glyphs visible, a basement carpet
    appears only for a breach with a nonempty seat pad and represents `bottoming / n` (§9).

---

## 16. Change log v1.0 → v1.1 (display)

**Relocated here** from the statistical spec (unchanged in substance): band height
(observed range), width consequence, display clipping & tail caps, medians, colour, pooled
background, axis numbering, the complete encoding table.

**New / strengthened at v1.1:**

- Handoff contract gains `min` / `max` (§2).
- Raisable roof clip `clipMultiple` 3→10 and signed-domain axis bounding (§7).
- Roof breach **quantified**: numeric raw-max label + roof carpet continuation (§9).
- **Open-ended median overshoot** drawing rule (§8) — the explicit guidance requested.
- Self-similar background drawn above marks, non-interactive (§10).
- Sub-minimum placeholder (§11).
- Interaction affordances documented as a normative-MAY layer (§12).

**Frozen:** every statistic in the core. No number in `build_iceberg` changes; the
`IcebergGlyph` fields, the six-band partition, MADN, and population conservation are
byte-identical to v1.0.

### 16.1 Patch log v1.1 → v1.1.1 (display only, schema unchanged)

This patch closes a spec ambiguity that produced a real rendering bug (the SCADA
roof-breach label printing the per-iceberg maximum twice) and formalises a **second
version axis** so display-rule edits cannot silently drift from a renderer.

- **Two version axes** (§2): `spec_version` still guards the handoff *schema* and stays
  `"1.1"`; a new `display_version` guards the *drawing rules* and starts at `"1.1.1"`.
  A conforming renderer pins both and refuses or visibly warns on a `display_version`
  mismatch. `src/swi_iceberg/render.py` exports `SPEC_VERSION` and `DISPLAY_VERSION` as
  the source of truth; `to_json` emits `display_version` alongside `spec_version`.
- **§6 terminology sweep**: `topping` = high tail beyond +3 MADN; **seat pad** = low tail
  beyond −3 MADN (the payload field is still `bottoming`); **roof carpet** = the topping's
  continuation drawn above the roof (§9). Field names stay frozen.
- **§6 width rule**: width is the *one* shared population encoding across body bands,
  topping, seat pad, and roof carpet. The only difference between a body band and a tail
  / roof region is **height** — observed value range for the body, fixed symbolic for
  the tails and roof carpet.
- **§8 curve overshoot, corrected**: every overlay curve (median, max, min) is drawn
  open-ended so a value above the window sends its line off the roof. The median and
  min curves annotate an overshoot peak with a dot and number; **the max curve adds
  neither** because the §9 marker already labels that per-iceberg maximum. §9 closes the
  loop with the reciprocal statement ("the numeric label is the single place the
  per-iceberg maximum is printed"). Earlier drafts contradicted each other here.
- **§9 roof marker** wording now uses *roof carpet* and states the shared-width rule.
- **§12 feature list and §14 invariant 6** reframed for the corrected curve rule.

**Not changed:** `spec_version` stays `"1.1"`, the handoff schema is untouched, and the
statistical core (median, MADN, bands, `topping`/`bottoming`, population conservation)
is still byte-identical to v1.0. This is a display-model patch only.

---

### 16.2 Display release v1.2 (schema and statistical core unchanged)

- The roof and basement use one mirrored multiplier and the existing pooled median,
  MADN and raw extrema (§7). A negative pooled minimum no longer disables clipping.
- Both breach edges have a caret, raw-extreme label and population-width carpet (§9).
  The median curve may leave either value edge (§8).
- The unzoomed numeric domain ends at the two clips. Marker space is a pixel margin,
  not extra measured-value range. A zero median uses the §7 fallback.
- `display_version` and renderer pins become `"1.2"`; `spec_version` remains `"1.1"`.
  No `build_iceberg` operation or payload field changes.

---

### 16.3 Display release v1.2.1

The interactive fleet adds the horizontal measuring line described in §12.1.
The display version becomes `1.2.1`; handoff schema `1.1` and all statistics
remain unchanged.

### 16.4 Display release v1.2.2

All three optional curves use step-after connections between object positions (§8).
The previous smooth interpolation could draw values beyond the neighbouring object
statistics, creating a false peak or dip. The curves retain the actual unclamped
median, minimum and maximum values, including departures beyond the visible range.
The display version becomes `1.2.2`; the handoff schema remains `1.1` and the
statistical calculations and payload fields are unchanged.

### 16.5 Display release v1.3

**Population by width** is the default profile. **Population by colour** gives
occupied bands equal horizontal width and maps each region's percentage to shade.
Sections 3–4 define the band geometry and legend, §§6 and 9 apply the profile to
tails and clip continuations, §10 specifies the pooled reference, and §12.2
defines the saved profile selection. Both profiles use JSON schema `1.1`.

### 16.6 Display release v1.3.1

Pooled tails now use the same fixed-height caps as individual tails (§§6 and 10).
This replaces the fill from each pooled boundary to the display limit. The
percentage scales, raw extrema, display limits and JSON schema `1.1` are unchanged.

### 16.7 Display release v1.3.2

An empty topping now leaves the roof carpet blank in both profiles. The triangle
or tick at the roof and the maximum above it remain visible (§9). The basement
rule, statistical calculations and JSON schema `1.1` are unchanged.

### 16.8 Display release v1.3.3

An empty seat pad now leaves the basement carpet blank in both profiles. The
downward triangle or tick at the basement and the minimum below it remain visible
(§9). The roof rule, statistical calculations and JSON schema `1.1` are unchanged.

## 17. Reference-implementation mapping

The web viewer and the Python Matplotlib renderer implement both display profiles.
The Python package also provides text and bitmap representations of one object.

- **Statistics:** `src/swi_iceberg/core.py` → `build_iceberg`, `IcebergGlyph` (frozen).
- **Handoff and the two version axes:** `src/swi_iceberg/render.py` → `to_json` (gains
  `min`, `max` at v1.1; gains `display_version` at v1.1.1), `SPEC_VERSION = "1.1"`,
  `DISPLAY_VERSION = "1.3.3"`. `src/swi_iceberg/__init__.py` re-exports both constants
  and identifies the Python package separately as version 1.4.0.
- **Matplotlib fleet renderer:** [plot.py](src/swi_iceberg/plot.py) draws the
  summaries from [fleet.py](src/swi_iceberg/fleet.py). The optional interaction
  layer supports pointer and keyboard inspection, profile selection and a
  measuring line. The [plant example](examples/plot_fleet.py) exports static
  plots and the tables of shares for both heat maps.
- **Fleet renderer (reference):** `private/verify/src/devices-svg.ts` → `layoutOf`,
  `fullDomain`, `renderDevices`, `RenderOptions` (paired clip, roof and basement carpets,
  numeric raw-extreme labels, open-ended overlay curves with median annotations and
  silent max/min curves). Exports `DISPLAY_VERSION = "1.3.3"`. `main.ts` reads the payload's
  `display_version` and shows an amber banner on mismatch.
- **Separate SCADA implementation.** In `nextjs_ws`, IEC-104 and GOOSE share
  `SCADA/components/swi_view/iceberg-fleet.tsx`. Check `PINNED_SPEC_VERSION` and
  `PINNED_DISPLAY_VERSION` in `SCADA/services/swi_view/analysis_queries.py`
  for the editions used by that application.

---

## 18. License

Specification text and figures: **CC BY 4.0** ([LICENSE-SPEC](LICENSE-SPEC)). Executable reference
code: **Apache-2.0** ([LICENSE-CODE](LICENSE-CODE)). The [LICENSE](LICENSE) file is the index
naming which path falls under which license.

> swi_iceberg Visual Specification — © 2026 Sven Pauline (copyright owner), associated with
> Sheer Will Industry (SWI). Used under CC BY 4.0.

**End of visual specification v1.3.3**
