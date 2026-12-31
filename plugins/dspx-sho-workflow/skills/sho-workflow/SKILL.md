---
name: sho-workflow
description: "SHO workflow by Fabrice: one astrophotographer's recipe for mono narrowband masters (Ha, SII, OIII) of emission nebulae in DSPX, from linear masters to a finished image with Gaia star colours. Use it when the user asks for 'the SHO workflow', 'Fabrice's workflow', or wants mono Ha/SII/OIII masters processed in DSPX and agrees to use it. Not for RGB, LRGB, one-shot-colour, galaxies or clusters."
---

# SHO workflow by Fabrice (mono Ha / SII / OIII masters)

One person's approach and taste, not a universal rule. It was tuned on **one target**, the Bubble Nebula (NGC 7635), with a mono
camera, 3 nm filters, 0.84 arcsec per pixel, under a **Bortle 9** sky, about 8 to 10 hours per line in 60 s frames. On other data
keep the order and the checks, and expect to change the numbers. Tell the user this once, at the start.

Everything goes through the DSPX connector (`mcp__dspx__*` or `mcp__dspx-beta__*`). Read `get_guide` first; where it and this
recipe differ on safety or on what a tool can do, DSPX's guide wins. Check unfamiliar settings with `describe_process`.

## Taste dials (ask, or change freely)
These are preferences. Offer them as choices, with the author's value as one option, and do what the user likes.

| Dial | Author's choice | Other values tried |
|---|---|---|
| Palette | Line Colorizer, Ha hue 55 (golden) | Ha hue 45 more orange, 32 salmon; FORAXX SHO, see "FORAXX variant" |
| Gas | gold in the bright gas, red in the faint gas, no brown | leave the hues as the palette gives them |
| Blue core | deep blue rather than aqua | skip the aqua-to-blue pass |
| Dust lanes (`DarkStructures` strength/contrast) | 1.7 / 1.2 | 1.1 / 0.75, or 0.6 / 0.4 |
| Structure in the luminance | `StructureEqualizer`, without the two wide `Clarity` passes | `Clarity` only: softer dust lanes, brighter core; both: strongest, more black spots |
| Sky level | 0.115 | 0.09 darker |
| Sharpening (`sn` on Ha) | 0.8, soft | lower if stars or edges show rings |
| Filament contrast (`Clarity` amount, late) | 0.9 | 0 to 0.5 |
| Stars put back (`StarRecombination` amount) | 0.85 | 0.6 smaller presence, 1 full |

## Extra tools, and what to use without them
Look at `list_processes` and try the tool once; if it answers that its program is missing, use the replacement and say so. The
replacements are DSPX's own processes. **They have not been tested with this recipe**: start from their defaults and judge by the checks.

| Used here | What it is | Without it |
|---|---|---|
| `BlurXTerminator` | RC Astro, paid | `AISharpen` (Correct only for the first pass, then moderate amounts) |
| `StarXTerminator` | RC Astro, paid | `DeepStarRemoval` with its Linear option, stars image asked for |
| `NoiseXTerminator` | RC Astro, paid | `NoiseReduction`, gentle |
| `GraXpertBackgroundExtraction` | GraXpert, free, separate program | `BackgroundExtraction` `{"modelType":"Polynomial","polyDegree":2,"samplesPerRow":10}` |

No DSPX script is needed. The FORAXX variant needs the live run window for DSPX (its `foraxx.py`); without it, use Line Colorizer.

## Inputs (ask only for what is missing)
The three masters, registered to one another, cropped to the same size, linear and plate solved (solve them with `AstroResolver` if
not); an output folder; a short target name. Stack them as usual: removing the gradient on each sub before stacking, instead of once on
the stack, gave the author no gain on three data sets. Only Ha and OIII: use HOO, skip every SII step.

## Hard rules
1. The masters are read only. Every save is a new name in the output folder. A save can rename the image to the file's name:
   rename it back, because later steps use the names.
2. Deconvolution (`BlurXTerminator`, `AISharpen`) only on linear data.
3. Read the `report` of every `run_process`. A failed check means undo and redo gentler, or skip, **except these, which are
   normal here** (seen on the author's own data, with a final image that passes every check):
   - `hue_drift` failed on `BackgroundNeutralization` (3.3): the palette gives the sky a cast, and this step removes it.
   - `channel_clip` failed on a mask: a mask is mostly black. Pass `measure` false for mask steps.
   - `star_dark_rings` failed on the stars image: it is judged as a full image unless `star_layer` is true. Pass it.
   - `residual_structure` failed on `StructureEqualizer`, `LRGBCombination` and `DarkStructures`: these steps are meant to change the structure.
   - `star_count` and `star_contrast` warnings on starless images; `core_burnt_32` warnings between 4a and 4d.
4. The stars stay out until the end: work on the starless image, put the stars back last.
5. Work on one image and undo what fails; no needless copies, since the connector cannot close windows. Rename new images at once.

**Masked step** ("apply P through mask M"): make M, rename it, `set_mask` on the target, run P, `clear_mask`.
**Exact copy**: `StarRecombination` `starlessImage` = the image, `starsImage` = `Stars`, `amount` 0, `target` "NewImage"; rename it.

With the live run window, the stages are its compartments: 1a = shapes, 1b = gradient, 1c and 1d = linear, 2 = stretch, 3 and 4a-4d = colour,
5 = stars, 4e-4f and the final check = finish. Without it, ask the same questions in the chat.

## 1. Linear, each line
Open, rename to `Ha`, `SII`, `OIII`.
- **a. Star shapes**: `BlurXTerminator` `{"correct_only":true}`.
- **b. Gradient**: SII and OIII `GraXpertBackgroundExtraction` `{"correction":"Subtraction","smoothing":0.5}`; Ha `BackgroundExtraction`
  `{"modelType":"Polynomial","polyDegree":2,"samplesPerRow":10}`, because GraXpert's AI took most of the faint Ha haze with the gradient in the author's test. Check four corner boxes (300 x 250 px)
  against a dark sky box: excess = (corner median - sky median) / (3.5 x noise). Above 5%, try another model
  and keep the flatter result. (Measured here: on SII the polynomial of degree 2 left 14%, GraXpert 4%.) GraXpert's `Sample-free` correction is not a safe
  default: on the author's Ha it left one corner 82% too bright, against 12% for the polynomial. `residual_structure` a little over its limit is normal when nebula fills the frame.
- **c. Sharpen**: `BlurXTerminator` `{"ss":0.25,"ash":-0.25,"sn":0.8}` on Ha, `sn` 0.5 on SII and OIII. `star_fwhm` on Ha must stay at 2 px or
  more; if not, undo and use `ss` 0.15. Then `StarXTerminator`: Ha `{"stars":true}` (rename the star image `Stars`), SII and OIII `{"stars":false}`.
- **d. Structure**, on the luminance only (`StructureEqualizer`, DSPX Beta 58 or later; look for it in `list_processes`): make an exact copy of the
  linear starless `Ha`, rename it `HaLum`, and run `{"amount":1,"protectSky":true}` on it. Not on the colour lines: it brightens the bright gas and
  would push the palette toward Ha. The median and noise of a dark sky box must not move (here: less than 0.1%); in the core the contrast rose 13%.
  If the core looks harsh at 100%, undo and use `amount` 0.5. Older DSPX: skip this step and use all three `Clarity` passes in 2.5.
- Offer to save the three linear starless images and `Stars`.

## 2. Stretch and noise, each line
No linear fit between the lines (it tripled the noise of SII and OIII here).
1. From each line's median (sky) and noise, with T = 0.04: c0 = max(0, sky - 3.5 x noise); x = (sky - c0) / (1 - c0);
   m = ((T - 1) x) / ((2T - 1) x - T).
2. `Histogram` with `H` = five entries; only the 4th changes: `{"c0":c0,"c1":1,"m":m,"r0":0,"r1":1}`, the others
   `{"c0":0,"c1":1,"m":0.5,"r0":0,"r1":1}`. The median should come out near 0.04. A `channel_clip` warning up to about 0.4% is normal; 1% or more is not.
   `HaLum` gets exactly the same `H` values as `Ha`. (`StructureEqualizer` skipped: copy `HaLum` from the stretched `Ha` now.)
3. Copy `MaskOiii` from OIII (later mask), before the noise reduction. `Ha` itself becomes the colour line.
4. `NoiseXTerminator`: SII and OIII `{"dn":0.9,"it":2}`, `Ha` `{"dn":0.8,"it":2}`, `HaLum` `{"dn":0.6,"it":1}`.
5. Luminance, on `HaLum`, in order:
   - `HyperbolicStretch` `{"stretchChannel":"SC_RGB","stretchFactor":1.5,"symmetryPoint":0.07,"localIntensity":4,"shadowProtection":0.03,"highlightProtection":0.85}`
   - `ColorLight` `{"highlights":-50,"whites":-25}` (`core_burnt_32` at 90% or less)
   - `Clarity` `{"clarityAmount":0.14}`. Only without the structure step, or if the user wants both: before it, `{"clarityAmount":0.3,"clarityRadius":96,"clarityEdgeThreshold":6}`,
     then `{"clarityAmount":0.3,"clarityRadius":24,"clarityEdgeThreshold":5}`
   - `NoiseXTerminator` `{"dn":0.6,"it":1}`

## 3. Palette
1. Ask for the palette (with the live run window: `live palette --lines sho`, or `hoo`).
   Line Colorizer, run on `Ha`: `{"haImage":"Ha","haHue":55,"haBrightness":90,"siiImage":"SII","siiHue":0,"siiBrightness":150,"siiMidtone":0.25,"oiiiImage":"OIII","oiiiHue":200,"oiiiBrightness":170,"oiiiMidtone":0.35,"blend":"Screen","newImage":true}`.
   Rename the result `Color`. For FORAXX, see the variant below.
2. Dark reference: scan boxes of about 700 x 660 px with `get_image_statistics`; take the lowest median with a low MAD, away from the nebula.
3. `BackgroundNeutralization` `{"useROI":true,"roiX0":..,"roiY0":..,"roiX1":..,"roiY1":..,"backgroundHigh":0.4,"mode":"TargetBackground","targetBackground":0.09}`.
4. `LRGBCombination` on `Color`: `{"newImage":false,"channels":[{"enabled":false,"id":"","k":1},{"enabled":false,"id":"","k":1},{"enabled":false,"id":"","k":1},{"enabled":true,"id":"HaLum","k":1}],"noiseReduction":true,"layersRemoved":4,"layersProtected":2,"mc":0.4}`.
5. `NoiseXTerminator` `{"csep":true,"di":0.5,"dc":0.9,"it":1}`.

## 4. Refinement (starless)
Measure the hues before the hue steps: the masks and curves below are placed for the hues this palette gave. Move the points if
yours differ, and skip a step whose problem you do not see. In `Curves` `H`, x and y are hue / 360.
- **a. Saturation by hue**: `Saturation` `HS` `[{"x":0,"y":0.4},{"x":0.1,"y":0.35},{"x":0.2,"y":0.2},{"x":0.35,"y":0.1},{"x":0.5,"y":0.8},{"x":0.58,"y":0.9},{"x":0.7,"y":0.6},{"x":0.85,"y":-0.2},{"x":1,"y":0.4}]`.
- **b. Gold**, masked: `ColorMask` `{"hue":25,"hueWidth":40,"fuzziness":0.6,"satLow":0.12,"lightLow":0.22,"smoothness":5}` (`MaskGold`); `Curves` `H`
  `[{"x":0,"y":0},{"x":0.03,"y":0.02},{"x":0.06,"y":0.035},{"x":0.1,"y":0.07},{"x":0.14,"y":0.115},{"x":0.194,"y":0.194},{"x":1,"y":1}]`, `S` 0.5 to 0.53. This one leans
  to red; for more gold use `H` `[{"x":0,"y":0},{"x":0.015,"y":0.017},{"x":0.042,"y":0.06},{"x":0.069,"y":0.106},{"x":0.125,"y":0.145},{"x":0.194,"y":0.194},{"x":1,"y":1}]`, `S` 0.5 to 0.56.
- **c. OIII**, masked. A hue mask cannot find faint OIII under Ha and SII, so the line image is the mask: `MaskOiii`, `Blur` `{"sigma":4}`, then `Histogram`
  4th entry with `c0` = median + 1.5 x MAD measured **after** the blur, `m` 0.02. `Curves` at 0.5: `R` 0.43, `G` 0.54, `B` 0.63, `S` 0.56.
  - Aqua to deep blue, masked: `ColorMask` `{"hue":185,"hueWidth":60,"fuzziness":0.6,"satLow":0.04,"smoothness":28}` (`MaskBlue`); `Curves` `H`
    `[{"x":0,"y":0},{"x":0.42,"y":0.42},{"x":0.48,"y":0.54},{"x":0.52,"y":0.59},{"x":0.58,"y":0.63},{"x":0.7,"y":0.7},{"x":1,"y":1}]`, `S` 0.5 to 0.55. Keep the mask this
    soft: at 8 the blue had a hard edge.
- **d. More colour and sky**: `Saturation` `HS` `[{"x":0,"y":0.777},{"x":0.0795,"y":0.174},{"x":0.2055,"y":-0.068},{"x":0.6289,"y":0.568},{"x":0.7834,"y":0.15},{"x":0.9341,"y":0.47},{"x":1,"y":1}]` (strong reds: a
  taste choice). Then the sky: `Curves` `K` `[{"x":0,"y":0},{"x":<dark box median>,"y":0.115},{"x":0.4,"y":0.42},{"x":1,"y":1}]`.
- **e. Dust and filaments**: `DarkStructures` `{"strength":1.7,"contrast":1.2,"scaleMin":8,"scaleMax":128,"protectColor":true,"protectStars":false}`. If the dark sky turns
  blotchy, run it through a wide `RangeMask` `{"lowRange":0.12,"highRange":1,"fuzziness":0.1,"smoothness":60,"toLightness":true}`. Then `Clarity`
  `{"clarityAmount":0.9,"clarityRadius":12,"clarityEdgeThreshold":2.5}` through `ColorMask` `{"useHue":false,"lightLow":0.17,"fuzziness":0.6,"smoothness":5}` (`MaskGas`).
- **f. Sky noise**, masked: `RangeMask` `{"lowRange":0.18,"highRange":1,"fuzziness":1,"smoothness":6,"invert":true,"toLightness":true}` (`MaskSky`);
  `NoiseXTerminator` `{"csep":true,"di":0.7,"dc":0.8,"it":1}`. `highlight_texture` must stay at 95% or more.
- Offer to save the starless image.

## FORAXX variant
The palette is by The Coldest Nights (thecoldestnights.com); say so when it is used. Steps b, c and d above were tuned for Line Colorizer and do
not fit it as written. After 3.5, what worked on the same data with "SHO, balanced":
1. `ColorLight` `{"highlights":-40,"whites":-20}`.
2. Gold in the bright gas, through `ColorMask` `{"hue":14,"hueWidth":60,"fuzziness":0.7,"satLow":0.1,"lightLow":0.2,"smoothness":6}`: `Curves` `H`
   `[{"x":0,"y":0.02},{"x":0.034,"y":0.105},{"x":0.07,"y":0.13},{"x":0.12,"y":0.15},{"x":0.18,"y":0.18},{"x":1,"y":1}]`.
3. `Saturation` `HS` `[{"x":0,"y":0.5},{"x":0.1,"y":0.35},{"x":0.2,"y":0.2},{"x":0.35,"y":0.1},{"x":0.5,"y":0.4},{"x":0.62,"y":0.4},{"x":0.75,"y":0},{"x":0.85,"y":-0.2},{"x":1,"y":0.5}]`, then the sky curve of 4d.
4. Brown faint gas to red, through `ColorMask` `{"hue":11,"hueWidth":40,"fuzziness":0.5,"satLow":0.06,"lightHigh":0.36,"smoothness":6}`: `Curves` `H`
   `[{"x":0,"y":0},{"x":0.014,"y":0.004},{"x":0.028,"y":0.009},{"x":0.045,"y":0.02},{"x":0.065,"y":0.05},{"x":0.09,"y":0.088},{"x":0.12,"y":0.12},{"x":0.5,"y":0.5},{"x":1,"y":1}]`.
5. Teal to blue, through `ColorMask` `{"hue":190,"hueWidth":150,"fuzziness":0.3,"satLow":0,"lightLow":0.28,"smoothness":28}`: `Curves` at 0.5: `R` 0.41, `G` 0.44, `B` 0.56;
   at 1: `G` 0.95, `B` 0.98.
6. 4e with the wide mask, then bring a bright core down: `Curves` `K` `[{"x":0,"y":0},{"x":0.3,"y":0.3},{"x":0.55,"y":0.545},{"x":0.8,"y":0.745},{"x":1,"y":0.9}]`, then 4f.

## 5. Stars
1. `Stars`: `ConvertColor` `{"mode":"ToRGB"}`, `ArcsinhStretch` `{"stretch":1000,"protectHighlights":true}`, then `Histogram` 4th entry `m` 0.12 (0.08 if the
   log says every sample was scaled down). Use `star_layer` true on this image from here on.
2. `CatalogStarColor` `{"amount":1,"saturation":2,"unmatchedStars":"FieldAverage","growth":1.2}`. It needs the plate solution and the internet.
3. `StarRecombination` `{"starlessImage":"Color","starsImage":"Stars","mode":"Screen","amount":0.85,"target":"NewImage"}`.

## End
`check_image` on the result with all checks and `object_type` `emission_nebula`. A burnt-core warning centred on a bright star is expected.
Report sky level, noise, star width and warnings in plain words, list the files saved and what is still a matter of taste.
