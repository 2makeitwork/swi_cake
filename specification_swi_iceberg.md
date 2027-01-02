# swi_iceberg

## A Robust Six-Band MADN Visualization for the Iceberg Fleet

**Design specification — version 1.1 (statistical model)**

**Introduced by:** Sven Pauline
**Year:** 2026
**Copyright:** © 2026 Sven Pauline. Associated with Sheer Will Industry (SWI).
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
**Status:** Canonical **statistical** specification (language-agnostic, publishable)
**Companion documents:**
- [Visual specification](specification_swi_iceberg_visual_v1.5.md) — rules for drawing the glyphs and interacting with the chart.
- [User manual](docs/swi_iceberg_User_Manual.md) — Python examples and viewer controls.

This specification defines the statistics for each group and for all samples
combined. The renderer reads them from the JSON summary produced by `to_json`.
The summary identifies the data format with `spec_version` and the drawing
rules with `display_version`. The two versions can change independently.

The MADN model below remains the default. The optional
[boundaries in measurement units](#41-optional-boundaries-in-measurement-units)
use a separate JSON schema and leave version 1.1 results unchanged.

**DOI:** _reserved — the v1.1 version DOI is minted at the next Zenodo deposit (v1.0: 10.5281/zenodo.22736442)_

---

## 0. Naming, provenance, and canonical citation

### 0.1 Name

One **swi_iceberg**, pronounced **“sweet iceberg,”** is a glyph that shows
one group’s distribution. **Iceberg Fleet** places these glyphs side by
side on a shared value axis.

The `swi` prefix refers to **Sheer Will Industry (SWI)**. The name
*iceberg* refers to the way the chart accounts for samples outside the
visible range. Even when the display cuts off extreme values, the tail
percentages still include those samples.

### 0.2 Provenance

- **Originator / copyright holder:** Sven Pauline.
- **Association / brand:** Sheer Will Industry (SWI).
- **Introduced concept:** the swi_iceberg.
- **Content license:** CC BY 4.0 — anyone may reuse the specification with attribution.
- **Scholarly provenance:** a permanent DOI identifies each published version.

### 0.3 Canonical citation

> Pauline, Sven. (2026). *swi_iceberg: A Robust Six-Band MADN Visualization for
> the Iceberg Fleet* (Version 1.1). Zenodo. DOI reserved for the v1.1 deposit
> (the v1.0 record is https://doi.org/10.5281/zenodo.22736442).

### 0.4 Attribution

Reuse should carry attribution in a manner appropriate to the medium (Creative
Commons recommends the TASL approach: Title, Author, Source, License) and indicate
whether changes were made. Suggested string:

> swi_iceberg — © 2026 Sven Pauline (copyright owner), associated with Sheer Will
> Industry (SWI). Used under CC BY 4.0.

---

## 1. Abstract

The **swi_iceberg** is a categorical distribution mark for comparing groups
of observations (devices, servers, cohorts) whose distributions may differ in
location, spread, skewness, tail weight, and sample size.

Each category occupies one column, called an **iceberg glyph**. By default,
its six bands are centered on its median and scaled by the **normalized median
absolute deviation** (MADN). Section 4.1 also allows distances in the measurement unit.
Each band records the fraction of that category's samples falling within it and
the observed value range those samples occupy. Both display profiles use that
range for the band's height. **Population by width** (default) draws wider bands
for larger fractions. **Population by colour** uses equal horizontal widths and
draws darker bands for larger fractions.

The default bands extend three MADN below and above the median. Two additional
regions count samples outside the outer boundaries. The **seat pad** counts
samples below the lower boundary (`bottoming`), and the **topping** counts
samples above the upper boundary. Both profiles draw the tail caps at a fixed height and
encode their shares using the same population scale as the body bands.

The same statistics are calculated for all samples pooled across the fleet. The
width profile shows them in a faint background and the colour profile in a labelled
column beside the objects.

---

## 2. Motivation and problem space

Iceberg Fleet was developed to compare latency across hundreds of controllers
at large renewable power plants. In the photovoltaic (PV) example in §13.1,
the plant controller sends commands to individual array controllers. Each
**latency sample** is the time from sending a command to receiving the
matching reply. The timestamps come from recorded network traffic.

Two controllers can have similar medians and maxima yet differ in how often
they record high latency. Each band shows the percentage of one controller’s
latency samples that fall in a given interval. Percentages allow comparisons
across controllers with different sample counts.

The choice of boundaries depends on the question. The default upper tail
counts latency samples more than three MADN above each controller's median.
With an upper offset of +2 ms, it counts samples more than 2 ms above each
median, regardless of the spread. To check a common deadline measured from
the start of each command, compare every latency sample directly with that
deadline. This gives the percentage within the deadline and the largest
observed overrun.

---

## 3. Statistical foundation

### 3.1 Notation

For category \(i \in \{1,\dots,K\}\), let

\[
X_i = \{x_{i1}, x_{i2}, \dots, x_{iN_i}\}
\]

be the set of valid numeric observations (invalid and missing entries removed
beforehand), with sample count \(N_i = |X_i|\).

### 3.2 Robust center

\[
m_i = \operatorname{median}(X_i)
\]

The median is the center of the swi_iceberg and is rendered as a **solid horizontal
rule** across the swi_iceberg footprint (§8).

### 3.3 Robust scale (MADN)

Define the median absolute deviation

\[
\operatorname{MAD}_i = \operatorname{median}_{x \in X_i}\bigl(|x - m_i|\bigr),
\]

and normalize it for consistency under a Gaussian reference:

\[
\Delta_i = \operatorname{MADN}_i = 1.4826 \cdot \operatorname{MAD}_i.
\]

The factor \(1.4826\) makes MADN a consistent estimator of the standard deviation
for normally distributed data, so band boundaries read like familiar "one sigma /
three sigma" lines, while MADN itself remains a robust scale statistic with a 50%
breakdown point and does not assume normality. Each observation receives a robust
score

\[
z = \frac{x - m_i}{\Delta_i} \qquad (\Delta_i > 0).
\]

> Where this quantity carries a local name — for example the historical **"SWI
> sigma"** — that name denotes MADN as defined here. For a general specification,
> **MADN** is the preferred term.

### 3.4 Robust display envelope (the "waterline")

The default body boundaries are

\[
L_i \equiv m_i - 3\Delta_i, \qquad U_i \equiv m_i + 3\Delta_i.
\]

These limits determine which samples enter the body. The two tails count
samples outside the limits (§7).

---

## 4. Six-band partition

The default partition divides \([L_i, U_i]\) into **six mutually exclusive
bands of one MADN each**, numbered from the lowest values to the highest.
Two additional tail regions count the samples outside the envelope.

| Region | Robust z-range | Name |
|---|---|---|
| \(Z_{i,0}\) | \(x < L_i\) (z < −3) | Lower tail (seat pad) |
| \(Z_{i,1}\) | \([-3, -2)\) | Lower outer |
| \(Z_{i,2}\) | \([-2, -1)\) | Lower mid |
| \(Z_{i,3}\) | \([-1, 0)\) | Lower inner |
| \(Z_{i,4}\) | \([0, +1)\) | Upper inner |
| \(Z_{i,5}\) | \([+1, +2)\) | Upper mid |
| \(Z_{i,6}\) | \([+2, +3]\) | Upper outer |
| \(Z_{i,7}\) | \(x > U_i\) (z > +3) | Upper tail (topping) |

Equivalently, for the two body-end bands the envelope is closed, and every valid
observation belongs to exactly one region:

\[
X_i = \bigsqcup_{k} Z_{i,k}, \qquad Z_{i,a} \cap Z_{i,b} = \varnothing \;\; (a \ne b).
\]

An implementation may adopt a different but internally consistent convention for
observations that land exactly on a boundary. The default resolution is one MADN
per band; a finer resolution (smaller band width in MADN units) simply increases
the number of body bands and is a configurable parameter, not a change of model.

Let

\[
n_{i,k} = |Z_{i,k}|, \qquad N_i = \sum_{k} n_{i,k}.
\]

### 4.1 Optional boundaries in measurement units

For a tolerance relative to the median, a caller can supply six signed
distances in the same unit as the measurements. In increasing order they
must satisfy `d1 < d2 < d3 < 0 < d4 < d5 < d6`. Insert zero, then add the
seven distances to each object's median. Apply the same calculation to
the median of all pooled samples. For example, if the largest offset is
+2 ms, the upper boundary is 3.1545 ms for a median of 1.1545 ms and
2.633 ms for a median of 0.633 ms. A common deadline requires a separate
comparison of each latency sample with that deadline.

For this option, the supplied boundaries replace the equal MADN intervals
in §§3.4, 4 and 14. MADN remains a measured statistic. A zero MADN leaves
all six intervals in place. Each interior boundary belongs to the higher
band, including the median. Both outer boundaries belong to the body.
Only observations strictly outside those boundaries enter the tails.
Observed ranges, denominators and population conservation are unchanged.
The [visual specification, §2.1](specification_swi_iceberg_visual_v1.5.md#21-optional-boundaries-in-measurement-units)
describes how schema 1.2 records these limits.

---

## 5. Normalized population

The **normalized population proportion** of region \(k\) is

\[
p_{i,k} = \frac{n_{i,k}}{N_i} \in [0,1], \qquad P_{i,k} = 100\,p_{i,k}\,\%,
\]

and the proportions sum to unity, \(\sum_k p_{i,k} = 1\). Both display profiles
use this proportion. A value of 0.15 means 15% of the category's samples,
including all tail samples in the denominator. [Visual specification, §§3–4](specification_swi_iceberg_visual_v1.5.md)

---

## 6. Observed value range in height (the height source)

For a non-empty body band \(Z_{i,k}\) the glyph retains the **observed value range** of
the samples inside it:

\[
y^{\min}_{i,k} = \min(Z_{i,k}), \qquad y^{\max}_{i,k} = \max(Z_{i,k}),
\]

carried in the handoff payload as `band_lo[k]` / `band_hi[k]` (`null` for an empty band).
The observed range lies within the interval. Its endpoints determine the
height of the band. Empty intervals stay blank.

For adjacent non-empty bands `k` and `k+1`, the distance between their
observed ranges is `band_lo[k+1] - band_hi[k]`. No sample lies strictly
between those two values. The counts and shares still describe the
full intervals. The two endpoints alone cannot reveal gaps within a band.

For example, with offsets of 100, 500 and 1,000 ms on either side of the
median, [controller `.16`](docs/swi_iceberg_User_Manual.md#25-reading-a-gap-between-bands)
has `band_hi[4] = 674.432` ms and `band_lo[5] = 729.190` ms. The
54.758 ms gap crosses the shared boundary at 690.078 ms. Both intervals
contain samples. Section 3 of the [visual specification](specification_swi_iceberg_visual_v1.5.md)
describes how to draw these ranges.

---

## 7. Display clipping at ±3 MADN (not winsorization)

The body ends at \([L_i, U_i]\). Samples below \(L_i\) count toward **bottoming**
and samples above \(U_i\) count toward **topping**. With the default boundaries
these conditions are \(z < -3\) and \(z > +3\). With explicit offsets (§4.1),
the smallest and largest offsets set the limits. Display clipping preserves
the original observations and their counts (§12).

The upper and lower tail counts use the same denominator as each body band. The
selected profile determines how their shares are drawn. [Visual specification, §6](specification_swi_iceberg_visual_v1.5.md)

---

## 8. Medians — object and global

The two location statistics are the **object median** \(m_i\) (§3.2) and the **global
(pooled) median** \(M\) (§10). Both are centers, not bands, and carry no population width.
Their rendering — solid for the object, dashed spanning the plot for the global — is in the
display model, [§5 of the visual specification](specification_swi_iceberg_visual_v1.5.md).

---

## 9. Color semantics

In **Population by width**, band colour identifies the interval relative to the median.
In **Population by colour**, shade indicates the percentage of the object's samples
in the region. [Visual specification, §4](specification_swi_iceberg_visual_v1.5.md)

---

## 10. Global (pooled) reference statistics

The fleet reference uses all observations from all devices, retaining every
occurrence of a measured value. A device with 2,000 samples contributes twice
as many observations as one with 1,000. Concatenating the samples gives

\[
X_G = X_1 \mathbin{\Vert} X_2 \mathbin{\Vert} \cdots \mathbin{\Vert} X_K,
\qquad N_G = \sum_{i=1}^{K} N_i,
\]
\[
M = \operatorname{median}(X_G), \qquad
\Delta = 1.4826 \cdot \operatorname{median}_{x \in X_G}|x - M|.
\]

The display model uses the pooled median, pooled MADN and pooled raw extremes to
set the shared roof and basement, including when the pooled median is zero or
negative. Each object's raw minimum and maximum determine whether it crosses
those limits. The default clip multiple is 3. Both profiles use the same limits.
The full calculation is in §7 of the visual specification.

The width profile draws the pooled distribution as a faint background. The colour
profile draws it in a separate column whose percentages use \(N_G\) as the denominator.
[Visual specification, §§7 and 10](specification_swi_iceberg_visual_v1.5.md)

---

## 11. Complete visual encoding

The full visual-encoding table — every channel (position, height, width, colour, medians,
background, and the v1.1 roof/overshoot/placeholder markers) mapped to its statistical
meaning — now lives in the display model,
[§14 of the visual specification](specification_swi_iceberg_visual_v1.5.md). This document states
only the quantities those channels encode.

---

## 12. Conservation of population

Because the regions form a partition of the category population,

\[
\sum_{k} n_{i,k} = N_i \qquad\text{and}\qquad \sum_{k} p_{i,k} = 1.
\]

Every valid sample contributes to exactly one region; clipped observations are not
lost from the population accounting — they move into bottoming or topping. This is
the key property that distinguishes display clipping from data removal, and it is
the primary implementation invariant (§14).

When MADN determines the boundaries and is zero, the body collapses to a
single line. Samples strictly above or below the median count toward the
upper or lower tail. The median line represents the remaining
`n - topping - bottoming` samples. Explicit offsets (§4.1) retain all six
bands even when MADN is zero.

---

## 13. Interpretation guide

Read across the fleet first. Compare the solid device medians with the dashed
pooled median on the shared value axis. Then compare where each device's samples
concentrate above and below its median. In **Population by width**, wider bands
indicate larger shares. In **Population by colour**, darker bands indicate larger
shares on the common percentage scale. In both profiles the top and bottom of
each occupied body band give the largest and smallest observed values in it.

### 13.1 Six PV array controllers

The [recorded data](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time)
contain 371,650 latency samples from 72 array controllers at a 250 MW PV plant.
The anonymous labels C01 through C72 identify the controllers. Each sample
comes from one command and its uniquely matched positive reply. The pooled
median is **0.856 ms**. Clock alignment between recording files remains
unverified for some samples below 1 ms.

Six controllers illustrate three comparisons. C64 and C19 have the lowest
and highest median latency. C54 and C18 have the lowest and highest maximum
latency. The medians for C59 and C10 are the closest below and above the
pooled median. The 30,994 latency samples from these six controllers have
a pooled median of **0.877 ms**. The default upper display limit is three
times that value, **2.631 ms**.

![Latency for six array controllers. All maxima exceed the shared display limit. C18 has the highest maximum and C19 the highest median.](docs/figures/swi_iceberg_example.svg)

| Array controller | Latency samples | Median (ms) | Maximum (ms) | Median + 3 MADN (ms) | Samples above this boundary |
|---|---:|---:|---:|---:|---:|
| C10 | 5,165 | 0.863 | 11.817 | 2.798 | 1,446 (28.00%) |
| C18 | 5,147 | 1.078 | 12.262 | 3.511 | 1,137 (22.09%) |
| C19 | 5,138 | 1.1545 | 11.986 | 3.732 | 1,034 (20.12%) |
| C54 | 5,180 | 0.6675 | 10.666 | 2.238 | 1,702 (32.86%) |
| C59 | 5,196 | 0.845 | 11.082 | 2.766 | 1,429 (27.50%) |
| C64 | 5,168 | 0.633 | 11.211 | 2.030 | 1,773 (34.31%) |
| **Pooled** | **30,994** | **0.877** | **12.262** | **3.128** | **7,598 (24.51%)** |

The table rounds the boundaries after counting. For C64, the upper boundary
is 0.633 + 3 × 0.4655364 = 2.0296092 ms. There were 1,773 latency samples above
this value and 1,455 above the shared display limit. The pooled row uses the
median and MADN of all 30,994 latency samples together.

The [same six controllers with manually assigned bands](docs/fleet/band-offsets.json)
use offsets of −1, −0.5, −0.25, +0.5, +1 and +2 ms from each median.
C19's upper boundary becomes 1.1545 + 2 = **3.1545 ms**. Of its 5,138 latency
samples, 1,332 (25.92%) exceed this boundary. The default upper boundary
gives 1,034 (20.12%). Both percentages use all 5,138 samples.

For a common threshold of **10 ms** measured from each command, C19 has
98 latency samples above the threshold (1.91%) and C64 has 64 (1.24%).
C19 has the larger share above 10 ms, while C64 has the larger share above
its own default boundary. The 10 ms threshold is illustrative.

[Statistics for six array controllers](docs/fleet/devices.json) · [Histograms](docs/figures/swi_iceberg_vs_distribution.svg) · [All 72 array controllers](docs/fleet/array_controllers.json)

---

## 14. Statistical invariants

These are the invariants of the **statistical model**; the invariants a conforming
*renderer* must satisfy are in the display model, [§15 of the visual specification](specification_swi_iceberg_visual_v1.5.md).

1. The median is always the center of a swi_iceberg.
2. MADN is \(1.4826 \times \operatorname{median}(|x - \operatorname{median}(x)|)\).
3. The default envelope is \(\pm 3\) MADN.
4. The default partition uses six equal intervals in MADN units. Explicit
   offsets (§4.1) allow unequal intervals. Each band records its count and,
   when occupied, its observed value range.
5. The body ends at the envelope. The tails count all samples outside it.
6. All objects share the same measurement axis. A boundary lies at
   \(m_i + z\Delta_i\) for a MADN interval or \(m_i + d\) for a supplied offset \(d\).
7. Each region's normalized population is its count divided by \(N_i\), the total
   sample count for that object.
8. Region populations sum to \(N_i\) (equivalently, proportions sum to 1).
9. The minimum sample size is 100; below that no swi_iceberg is produced and the user is
   prompted.
10. Zero MAD collapses MADN bands to a single line at the median. Explicit
    offsets still define six bands.
11. Signed value domains are supported. For the latency samples in §13.1,
    the lower display limit is zero because the minimum observed value is zero.
12. The pooled reference applies the same band and tail calculations to the
    complete fleet sample and uses its total count \(N_G\) for each region's share.

---

## 15. Design rationale

- **Median.** The median separates the upper and lower bands and resists
  isolated extreme values.
- **MADN.** The median absolute deviation limits the influence of isolated
  extremes on the default band boundaries. The share within \(\pm1\) or
  \(\pm3\) MADN depends on the distribution.
- **Distances in measurement units.** When a timing tolerance specifies
  a distance from the median, a fixed offset makes the same distance
  comparable across groups with different spreads.
- **Population share.** Each region's fraction can be compared across objects with
  different sample counts. Width supports comparison of silhouettes. Colour supports
  comparison when the available width is only a few pixels per object.
- **Observed range.** Band height shows how far apart the lowest and highest
  observations in the interval are.
- **Tails.** Separate tail counts show how often measurements cross each
  outer boundary. Labelling extremes beyond the plot limits preserves room
  to compare values near the median.
- **Pooled context.** The pooled reference uses the same band construction as the objects.

---

## 16. Edge cases and degenerate handling

| Situation | Behavior |
|---|---|
| \(N_i = 0\) (empty category) | Draw nothing or a placeholder; never divide by zero. |
| \(N_i < 100\) | Below the canonical minimum: no swi_iceberg, prompt the user (MADN is unstable for small \(n\)). |
| \(\Delta_i = 0\) | MADN bands collapse to the median line. The tails count samples strictly above and below it. Explicit offsets retain the six intervals (§4.1). |
| Empty body band | \(p=0\). Both profiles leave a gap (an explicit gap marker is optional). |
| Occupied tail | The cap at the object's corresponding envelope boundary uses the tail's share of all its samples. |
| Strongly multimodal data | A band stores population and occupied range but not internal gaps; two clusters at opposite ends of a band read the same as continuous fill there. The swi_iceberg is a robust summary, not a full density estimate. |
| Very large \(W_{\max}\) in the width profile | Choose \(W_{\max}\) so the widest expected band fills roughly 70–80% of the inter-column space; opaque mode requires \(W_{\max}\) ≤ column spacing. |

---

## 17. Relation to existing visualization families

The comparisons below describe the original **Population by width** profile.

- **Box plots** partition by quantiles and typically an interquartile range; the
  swi_iceberg partitions by median-centered MADN regions and encodes
  normalized population in width — it is not a conventional box plot.
- **Variable-width box plots** vary the width of a whole box by total count; here
  width varies **independently per band** by that band's population fraction.
- **Violin and density plots** use continuously varying width (a kernel-density
  estimate); this swi_iceberg uses a small number of discrete robust zones and direct
  population fractions.
- **The K-line (candlestick chart)** was Sven Pauline's starting point for the
  design. Each candlestick gives the opening, closing, high and low prices in one
  trading interval. Each horizontal position in the iceberg fleet identifies a
  device, and the mark there summarizes that device's distribution of measurements.
- **Statistical process-control zone charts** share the deviation-region idea but
  draw horizontal reference lines on a run chart; this swi_iceberg uses robust MADN
  scale, per-category population-width bands, observed-range heights, explicit tail
  regions, and a self-similar background bounded by a global sky/ground envelope.

---

## 18. Novelty statement

This specification names the visualization and describes how the original
width profile combines several encodings. Similar designs may exist.

> The swi_iceberg combines median/MADN robust bands, observed value range in
> each band's height, normalized per-band population width, a body clipped to
> \(\pm3\) MADN with tail population preserved as bottoming/topping, and a
> self-similar globally-bounded background. To the author's knowledge this exact
> combination lacks an established standard name.

This is not a patentability opinion or an exhaustive prior-art determination. A
formal literature and patent search should accompany any strong novelty claim.

---

## 19. Recommended figure legend

These legends describe the default MADN boundaries. For manually assigned
bands, give the six signed distances and their unit in the legend.

**Population by width (default)**

> Each column shows one group’s distribution. The solid line marks its median.
> Three intervals on either side of the median each span one normalized median
> absolute deviation (Δ). A band extends from the smallest to the largest
> observed value in its interval. Its width shows the percentage of the group’s
> samples in that interval. The two caps use the same width scale for samples
> more than 3Δ below or above the median. The faint background shows all
> samples combined, and the dashed line marks their median.

**Population by colour**

> Each column shows one object's distribution. The body bands have equal horizontal
> width and span the observed values in each MADN interval. Darker bands contain a
> larger percentage of that object's samples. The caps use the same percentage legend
> for the lower and upper tails. The column labelled **Pooled** shows percentages of
> all fleet samples. Solid lines mark object medians and the dashed line marks the
> pooled median.

---

## 20. Terminology

- **swi_iceberg** — the complete per-category mark (six body bands plus
  bottoming/topping).
- **Body** — the intervals within the outer boundaries, by default six
  bands spanning \(-3\) to \(+3\) MADN.
- **Bottoming / Topping** — counts below the lower boundary and above the
  upper boundary, respectively.
- **MAD** — median absolute deviation. **MADN** — normalized MAD, \(1.4826\cdot\text{MAD}\).
- **SWI sigma** — application-specific alias for MADN when defined identically.
- **Object median / Global median** — per-category \(m_i\) (solid) and pooled \(M\) (dashed).
- **Population width** — a region's horizontal width proportional to its share of samples.
- **Occupied range height** — a body band's vertical extent equal to the observed value range within it.
- **Display clipping** — limiting the body to the selected boundaries and
  retaining counts in both tails.

---

## 21. File metadata for deposit

- **Title:** swi_iceberg: A Robust Six-Band MADN Visualization for the Iceberg Fleet
- **Creators:** Sven Pauline (Sheer Will Industry / SWI)
- **Description:** Statistical specification of the swi_iceberg, covering median/MADN bands, regional population shares, observed value ranges, retained tails and the pooled fleet reference.
- **Keywords:** visualization; distribution comparison; robust statistics; median absolute deviation; MADN; outlier visualization; latency; categorical data; swi_iceberg
- **License:** CC BY 4.0 (text and figures)
- **Related identifiers:** implementation repository — https://github.com/2makeitwork/swi_cake
- **Publisher:** Zenodo
- **Publication date:** _[ISO-8601, set at deposit]_

The operational deposit steps (record creation, upload, and filling the minted DOI
into the three placeholder lines) are maintained locally together with the deposit
metadata, and are intentionally not part of this published document.

---

## 22. References

[1] Tukey, J. W. (1977). *Exploratory Data Analysis.* Addison-Wesley.
[2] Wickham, H., & Stryjewski, L. (2011). *40 Years of Boxplots.*
[3] Borgo, R., et al. (2013). *Glyph-based Visualization: Foundations, Design Guidelines, Techniques and Applications.* Eurographics State of the Art Reports.
[4] Leys, C., et al. (2013). *Do not use the mean when you are expecting a difference: Robustness of the median and MAD.* Journal of Experimental Social Psychology.
[5] Shewhart, W. (1931); Western Electric *Quality Control Handbook* — sigma-zone rules.
[6] Robust-scale convention: for a Gaussian, \(\sigma \approx 1.4826 \cdot \operatorname{MAD}\).

---

## 23. License

**swi_iceberg — design specification.** Copyright © 2026 Sven Pauline. Associated
with Sheer Will Industry (SWI).

This document is licensed under CC BY 4.0: you may share and adapt it for any
purpose, including commercially, with attribution, a link to the license, and an
indication of changes. Full text: https://creativecommons.org/licenses/by/4.0/. CC
BY 4.0 governs the copyright in this text and its figures; it grants no patent
right, and any patent position on the mechanism is separate from this copyright
license. The copyright license does not, by itself, create exclusive rights over
the underlying statistical or visualization method.

The executable reference implementation is offered under the Apache License,
Version 2.0 (see `LICENSE-CODE`).

**Authorship:** Sven Pauline, 2026.

---

## 24. Summary of defining properties

1. The object median is the center; MADN is the robust scale.
2. By default, six equal 1-MADN body bands span \(-3\) to \(+3\) MADN. Section 4.1 allows six signed offsets in measurement units instead.
3. Every region's population share is its count divided by the object's total sample count.
4. Every body band's **height** is the observed value range within it.
5. Samples beyond the outer boundaries count toward bottoming and topping.
6. A solid line marks the object median; a dashed line marks the global median.
7. A fleet reference applies the same statistics to the pooled sample.
8. Populations are conserved: regions partition the category.
9. The minimum sample count is \(N = 100\). Zero MAD collapses MADN bands to a median line.

The result separates **location**, **occupied range**, **population**, **robust
deviation**, and **global context** into distinct but coordinated channels. The channels
themselves — how each is drawn, and the v1.1 roof-breach, overshoot, and placeholder
markers — are specified in the display model,
[specification_swi_iceberg_visual_v1.5.md](specification_swi_iceberg_visual_v1.5.md).

**End of statistical specification v1.1**
