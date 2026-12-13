# swi_iceberg

## A Robust Six-Band MADN Visualization for the Iceberg Fleet

**Design specification — version 1.1 (statistical model)**

**Introduced by:** Sven Pauline
**Year:** 2026
**Copyright:** © 2026 Sven Pauline. Associated with Sheer Will Industry (SWI).
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
**Status:** Canonical **statistical** specification (language-agnostic, publishable)
**Companion documents:**
- [specification_swi_iceberg_visual.md](specification_swi_iceberg_visual.md) — the **display model**
  (geometry, colour, clipping, roof marking, background, interaction). Version 1.1 moved every
  rendering-normative section out of this document and into that one.
- *swi_iceberg User Manual* (`docs/swi_iceberg_User_Manual.md`) — software package usage
**Document split:** this specification defines the **statistical model** — the numbers and the
invariants that must hold. The visual specification defines how those numbers are **drawn**. The
`to_json` payload is the handoff contract between them. The handoff schema and the display
model are versioned independently (`spec_version` and `display_version` in the payload; see
visual spec §2), so a rendering-rule change never forces a schema or statistical bump.
**DOI:** _reserved — the v1.1 version DOI is minted at the next Zenodo deposit (v1.0: 10.5281/zenodo.22736442)_

---

## 0. Naming, provenance, and canonical citation

### 0.1 Name

The individual mark — one object's distribution — is called **a swi_iceberg**,
pronounced **"sweet iceberg."** A chart that lines up many swi_icebergs on one
shared value axis is called **the iceberg fleet**; it is the iceberg fleet that
makes comparison across objects readable.

The `swi` prefix associates the swi_iceberg with **Sheer Will Industry (SWI)**; the
**iceberg** metaphor names its core idea — a compact visible hull whose submerged
tail mass is still accounted for rather than allowed to dominate the view. The
underlying statistic is **MADN** (defined in §3). Authorship is carried in the
citation line (§0.3), not in the name.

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

Each category is rendered as a vertically stacked **six-band swi_iceberg** centered on
its median and scaled by the **Median Absolute Deviation Normalized** (MADN).
Each band records the fraction of that category's samples falling within it and
the observed value range those samples occupy. Both display profiles use that
range for the band's height. **Population by width** (default) draws wider bands
for larger fractions. **Population by colour** uses equal horizontal widths and
draws darker bands for larger fractions.

The six body bands cover the interval from \(-3\) to \(+3\) MADN about the median.
Observations beyond that robust envelope do not stretch the swi_iceberg toward the raw
minimum or maximum; their population is instead carried by two additional tail
regions — the **seat pad** (below \(-3\); the field is `bottoming`) and **topping**
(above \(+3\)). Both profiles draw the tail caps at a fixed symbolic height and
encode their shares using the same population scale as the body bands.

The same statistics are calculated for all samples pooled across the fleet. The
width profile shows them in a faint background and the colour profile in a labelled
column beside the objects.

---

## 2. Motivation and problem space

The original use case was comparing the response times of real-time controllers
for gigawatt-scale hybrid renewable power plants. A plant controller coordinates
hundreds of power converters, typically rated at about 3 MW each. Controller
tests simulate the devices on a real-time system. At operating plants, engineers
read command and acknowledgement timestamps from packet captures. In either
setting, one response time is the elapsed time from a command to its matching
acknowledgement. Hundreds or thousands of pairs per device provide the samples
for comparing devices across the fleet.

In controller selection, the engineering goal is to find the lowest-cost
implementation that meets the plant's timing requirements. A project deadline
and a device's upper band boundary answer different questions. For a deadline,
compare each paired response time with the specified limit to report the
percentage of paired commands acknowledged in time and the largest observed overrun. The device's
upper-tail count measures how many responses exceed its own median plus three
MADN at the default settings.

In plant diagnostics, comparing device medians with the pooled median identifies
devices whose typical response is slow relative to the fleet. Comparing tail
shares shows how often responses are unusually long for each device. Engineers
can then inspect individual measurements, for example to investigate a device
that repeatedly takes about ten times its own median to acknowledge a command.
The same comparisons apply to other measured quantities on a shared axis.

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
\hat{\sigma}_i = \operatorname{MADN}_i = 1.4826 \cdot \operatorname{MAD}_i.
\]

The factor \(1.4826\) makes MADN a consistent estimator of the standard deviation
for normally distributed data, so band boundaries read like familiar "one sigma /
three sigma" lines, while MADN itself remains a robust scale statistic with a 50%
breakdown point and does not assume normality. Each observation receives a robust
score

\[
z = \frac{x - m_i}{\hat{\sigma}_i} \qquad (\hat{\sigma}_i > 0).
\]

> Where this quantity carries a local name — for example the historical **"SWI
> sigma"** — that name denotes MADN as defined here. For a general specification,
> **MADN** is the preferred term.

### 3.4 Robust display envelope (the "waterline")

The central body is bounded by the \(\pm 3\) MADN interval

\[
L_i \equiv m_i - 3\hat{\sigma}_i, \qquad U_i \equiv m_i + 3\hat{\sigma}_i.
\]

These limits are the iceberg's waterline: observations inside are placed by their
actual value; observations outside are accounted for by the tail regions but do
not dictate the swi_iceberg's vertical extent (§7).

---

## 4. Six-band partition

The body partitions the envelope \([L_i, U_i]\) into **six mutually exclusive,
equal-width bands of one MADN each**, numbered bottom-to-top like floors of a
building. Two additional tail regions collect the population outside the envelope.

| Region | Robust z-range | Name |
|---|---|---|
| \(Z_{i,0}\) | \(x < L_i\) (z < −3) | Bottoming (basement) |
| \(Z_{i,1}\) | \([-3, -2)\) | Lower outer |
| \(Z_{i,2}\) | \([-2, -1)\) | Lower mid |
| \(Z_{i,3}\) | \([-1, 0)\) | Lower inner |
| \(Z_{i,4}\) | \([0, +1)\) | Upper inner |
| \(Z_{i,5}\) | \([+1, +2)\) | Upper mid |
| \(Z_{i,6}\) | \([+2, +3]\) | Upper outer |
| \(Z_{i,7}\) | \(x > U_i\) (z > +3) | Topping (roof) |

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

---

## 5. Normalized population

The **normalized population proportion** of region \(k\) is

\[
p_{i,k} = \frac{n_{i,k}}{N_i} \in [0,1], \qquad P_{i,k} = 100\,p_{i,k}\,\%,
\]

and the proportions sum to unity, \(\sum_k p_{i,k} = 1\). Both display profiles
use this proportion. A value of 0.15 means 15% of the category's samples,
including all tail samples in the denominator. [Visual specification, §§3–4](specification_swi_iceberg_visual.md)

---

## 6. Observed value range in height (the height source)

For a non-empty body band \(Z_{i,k}\) the glyph retains the **observed value range** of
the samples inside it:

\[
y^{\min}_{i,k} = \min(Z_{i,k}), \qquad y^{\max}_{i,k} = \max(Z_{i,k}),
\]

carried in the handoff payload as `band_lo[k]` / `band_hi[k]` (`null` for an empty band).
Because band membership is constrained by the band's MADN boundaries, these extremes
cannot leave the band. That the drawn **height** equals this occupied range — and that an
empty band therefore reads as a gap — is the display model's rule,
[§3 of the visual specification](specification_swi_iceberg_visual.md).

---

## 7. Display clipping at ±3 MADN (not winsorization)

An individual swi_iceberg does **not** extend its body to the raw sample minimum or
maximum; the body is bounded by \([L_i, U_i]\). This is **display clipping**, not
statistical deletion and not winsorization: the original observations are **not** replaced
by boundary values — they remain in the distribution and are retained as the
**bottoming** (\(z < -3\)) and **topping** (\(z > +3\)) counts, so population stays
conserved (§12).

The upper and lower tail counts use the same denominator as each body band. The
selected profile determines how their shares are drawn. [Visual specification, §6](specification_swi_iceberg_visual.md)

---

## 8. Medians — object and global

The two location statistics are the **object median** \(m_i\) (§3.2) and the **global
(pooled) median** \(M\) (§10). Both are centers, not bands, and carry no population width.
Their rendering — solid for the object, dashed spanning the plot for the global — is in the
display model, [§5 of the visual specification](specification_swi_iceberg_visual.md).

---

## 9. Color semantics

In **Population by width**, band colour identifies the signed MADN interval.
In **Population by colour**, shade indicates the percentage of the object's samples
in the region. [Visual specification, §4](specification_swi_iceberg_visual.md)

---

## 10. Global (pooled) reference statistics

The fleet reference uses all observations from all devices, retaining every
occurrence of a measured value. A device with 2,000 responses contributes twice
as many observations as one with 1,000. Concatenating the samples gives

\[
X_G = X_1 \mathbin{\Vert} X_2 \mathbin{\Vert} \cdots \mathbin{\Vert} X_K,
\qquad N_G = \sum_{i=1}^{K} N_i,
\]
\[
M = \operatorname{median}(X_G), \qquad
\hat{\Sigma} = 1.4826 \cdot \operatorname{median}_{x \in X_G}|x - M|.
\]

The display model uses the pooled median, pooled MADN and pooled raw extremes to
set the shared roof and basement, including when the pooled median is zero or
negative. Each object's raw minimum and maximum determine whether it crosses
those limits. The default clip multiple is 3. Both profiles use the same limits.
The full calculation is in §7 of the visual specification.

The width profile draws the pooled distribution as a faint background. The colour
profile draws it in a separate column whose percentages use \(N_G\) as the denominator.
[Visual specification, §§7 and 10](specification_swi_iceberg_visual.md)

---

## 11. Complete visual encoding

The full visual-encoding table — every channel (position, height, width, colour, medians,
background, and the v1.1 roof/overshoot/placeholder markers) mapped to its statistical
meaning — now lives in the display model,
[§14 of the visual specification](specification_swi_iceberg_visual.md). This document states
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

When MADN is zero, there are no body bands: samples strictly above or below the
median are counted in topping or bottoming, and the remaining samples equal the
median. Their count is `n - topping - bottoming`; it is represented by the median
line rather than a population band.

---

## 13. Interpretation guide

Read across the fleet first. Compare the solid device medians with the dashed
pooled median on the shared value axis. Then compare where each device's samples
concentrate above and below its median. In **Population by width**, wider bands
indicate larger shares. In **Population by colour**, darker bands indicate larger
shares on the common percentage scale. In both profiles the top and bottom of
each occupied body band give the largest and smallest observed values in it.

### 13.1 Six PV array controllers

The [capture](docs/swi_iceberg_User_Manual.md#21-measuring-confirmation-time) contains
371,650 IEC 104 setpoint commands with unambiguous positive activation
confirmations from 72 photovoltaic array controllers. The median confirmation
time was 0.856 ms across the fleet. Clock alignment across capture files is
unverified for some measurements below 1 ms.

The example selects both extremes of the array controller medians, both extremes of
the maxima and the two medians immediately above and below 0.856 ms. The
30,994 confirmation times in this subset have a pooled median of **0.877 ms**. The
default upper display limit is three times that value, **2.631 ms**.

![Six array controllers in identifier order. All maxima exceed the shared display limit. C18 has the longest confirmation time and C19 the highest median.](docs/figures/swi_iceberg_example.svg)

| Array controller | Matched commands | Median (ms) | Maximum (ms) | Median + 3 MADN (ms) | Above own boundary |
|---|---:|---:|---:|---:|---:|
| C10 | 5,165 | 0.863 | 11.817 | 2.798 | 1,446 (28.00%) |
| C18 | 5,147 | 1.078 | 12.262 | 3.511 | 1,137 (22.09%) |
| C19 | 5,138 | 1.1545 | 11.986 | 3.732 | 1,034 (20.12%) |
| C54 | 5,180 | 0.6675 | 10.666 | 2.238 | 1,702 (32.86%) |
| C59 | 5,196 | 0.845 | 11.082 | 2.766 | 1,429 (27.50%) |
| C64 | 5,168 | 0.633 | 11.211 | 2.030 | 1,773 (34.31%) |
| **Pooled** | **30,994** | **0.877** | **12.262** | **3.128** | **7,598 (24.51%)** |

The table rounds the boundaries after counting. For C64, the upper boundary
is 0.633 + 3 × 0.4655364 = 2.0296092 ms. There were 1,773 confirmation times above
this value and 1,455 above the shared display limit. The pooled row uses the
median and MADN of all 30,994 confirmation times together.

A common threshold changes the comparison. At an illustrative **10 ms**,
C19 exceeded the threshold 98 times (1.91%) and C64 did so 64 times (1.24%).
C19 therefore had more confirmation times above 10 ms, even though C64 had the larger
share above its own boundary. The example assumes no project deadline.

[Statistics for six array controllers](docs/fleet/devices.json) · [Histograms](docs/figures/swi_iceberg_vs_distribution.svg) · [All 72 array controllers](docs/fleet/array_controllers.json)

---

## 14. Statistical invariants

These are the invariants of the **statistical model**; the invariants a conforming
*renderer* must satisfy are in the display model, [§15 of the visual specification](specification_swi_iceberg_visual.md).

1. The median is always the center of a swi_iceberg.
2. MADN is \(1.4826 \times \operatorname{median}(|x - \operatorname{median}(x)|)\).
3. The default envelope is \(\pm 3\) MADN; it is configurable.
4. The body is partitioned into equal intervals in MADN units (default six over
   \(\pm3\)). Each band records its count and, when occupied, its observed value range.
5. The body is clipped to the envelope; out-of-envelope observations are retained
   as bottoming/topping, never discarded.
6. Bands are positioned at absolute value \(m_i + z\hat{\sigma}_i\), so swi_icebergs
   float on a shared axis.
7. Each region's normalized population is its count divided by \(N_i\), the total
   sample count for that object.
8. Region populations sum to \(N_i\) (equivalently, proportions sum to 1).
9. The minimum sample size is 100; below that no swi_iceberg is produced and the user is
   prompted.
10. Zero MAD collapses the swi_iceberg to a single line at the median (no artificial
    spread).
11. Signed value domains are supported; the default latency view clamps the visible
    lower bound at zero.
12. The pooled reference applies the same band and tail calculations to the
    complete fleet sample and uses its total count \(N_G\) for each region's share.

---

## 15. Design rationale

- **Median, not mean.** A location estimator resistant to isolated extremes, and it
  naturally divides the construction into lower and upper halves.
- **MADN, not standard deviation.** MADN down-weights the very outliers the design
  is taming, keeping the waterline stable for log-normal or heavy-tailed data. The
  \(\pm1\) and \(\pm3\) lines are MADN-scale boundaries, not automatically
  normal-distribution probability intervals.
- **Population share.** Each region's fraction can be compared across objects with
  different sample counts. Width supports comparison of silhouettes. Colour supports
  comparison when the available width is only a few pixels per object.
- **Range in height.** Central bands show the actual occupied value range, not just
  a fixed theoretical block, preserving spread information a pure count encoding
  would lose.
- **Tail mass without tail-dominated scale.** Drawing raw extremes preserves
  severity but destroys vertical resolution; deleting them preserves scale but hides
  them. The swi_iceberg takes a third path — clip vertical tail magnitude, keep tail
  population in separate regions.
- **Pooled context.** The pooled reference uses the same band construction as the objects.

---

## 16. Edge cases and degenerate handling

| Situation | Behavior |
|---|---|
| \(N_i = 0\) (empty category) | Draw nothing or a placeholder; never divide by zero. |
| \(N_i < 100\) | Below the canonical minimum: no swi_iceberg, prompt the user (MADN is unstable for small \(n\)). |
| \(\hat{\sigma}_i = 0\) | Collapse to a single line at the median; count samples strictly above and below it in topping and bottoming. Do not inject an artificial epsilon. |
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

We propose and name this composite visualization; we do **not** claim that no
visually similar encoding has ever existed. A conservative statement of the
candidate differentiation for the original width profile follows.

> The swi_iceberg combines median/MADN robust bands, observed value range in
> each band's height, normalized per-band population width, a body clipped to
> \(\pm3\) MADN with tail population preserved as bottoming/topping, and a
> self-similar globally-bounded background. To the author's knowledge this exact
> combination lacks an established standard name.

This is not a patentability opinion or an exhaustive prior-art determination. A
formal literature and patent search should accompany any strong novelty claim.

---

## 19. Recommended figure legend

**Population by width (default)**

> **Figure X.** swi_iceberg comparison of latency distributions across \(K\)
> categories. Each vertical stack is a six-band swi_iceberg centered on its category
> median (solid black line). Bands are signed deviations in units of MADN
> (\(\hat\sigma\)): **seat pad** (the low tail, \(<-3\); field `bottoming`), **lower outer /
> mid / inner** (\(-3\) to \(0\)), **upper inner / mid / outer** (\(0\) to \(+3\)), **topping**
> (the high tail, \(>+3\)). A band's **horizontal width** is proportional to the percentage of the
> category's samples in it (shared scale \(W_{\max}\)); its **vertical height** is
> the observed value range those samples occupy. The body is clipped to \(\pm3\)
> MADN so outliers cannot distort the silhouette; the seat pad and topping carry the
> clipped tail population as fixed-height, width-encoded caps on the same shared
> width scale as the body bands. The faint
> background is the iceberg fleet-wide distribution built from the same rules (dashed line
> = global median), with its outer regions bounded by the global sky/ground
> envelope (red border edge where pooled samples exceed it).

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
- **Body** — the six central bands from \(-3\) to \(+3\) MADN.
- **Bottoming / Topping** — the optional tail regions below \(-3\) / above \(+3\)
  object MADN.
- **MAD** — median absolute deviation. **MADN** — normalized MAD, \(1.4826\cdot\text{MAD}\).
- **SWI sigma** — application-specific alias for MADN when defined identically.
- **Object median / Global median** — per-category \(m_i\) (solid) and pooled \(M\) (dashed).
- **Population width** — a region's horizontal width proportional to its share of samples.
- **Occupied range height** — a body band's vertical extent equal to the observed value range within it.
- **Display clipping** — bounding the body at \(\pm3\) MADN while retaining out-of-envelope observations as bottoming/topping (distinct from winsorization and from deletion).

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
2. Six equal 1-MADN body bands span \(-3\) to \(+3\) MADN.
3. Every region's population share is its count divided by the object's total sample count.
4. Every body band's **height** is the observed value range within it.
5. The body is display-clipped to \(\pm3\) MADN; extremes are retained as
   bottoming and topping counts.
6. A solid line marks the object median; a dashed line marks the global median.
7. A fleet reference applies the same statistics to the pooled sample.
8. Populations are conserved: regions partition the category.
9. Minimum \(N = 100\); zero MAD collapses to a median line.

The result separates **location**, **occupied range**, **population**, **robust
deviation**, and **global context** into distinct but coordinated channels. The channels
themselves — how each is drawn, and the v1.1 roof-breach, overshoot, and placeholder
markers — are specified in the display model,
[specification_swi_iceberg_visual.md](specification_swi_iceberg_visual.md).

**End of statistical specification v1.1**
