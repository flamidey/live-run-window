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
| Palette | deep red gas, yellow-orange ridges, blue oxygen, mixed with Pixel Math from the real line ratios | FORAXX or Line Colorizer, see "Palette variants" |
| Faint background gas (curve in 2.4) | strongly lifted | a gentler curve, given there: more contrast around the bright core |
| Blue (the 0.95 in the blue formula of 3.1) | 0.95, strong | 0.8 softer |
| Structure in the luminance | `StructureEqualizer` at its defaults | `amount` 0.5, or skip it |
| Core brightness (`ColorLight` highlights/whites) | -55 / -40 | -50 / -25 brighter; near white, no colour shows |
| Sharpening (`sn` on Ha) | 0.8, soft | lower if stars or edges show rings |
| Stars put back (`StarRecombination` amount) | 0.75 | 0.6 smaller presence, 1 full |

## Extra tools, and what to use without them
Look at `list_processes` and try the tool once; if it answers that its program is missing, use the replacement and say so. The
replacements are DSPX's own processes. **They have not been tested with this recipe**: start from their defaults and judge by the checks.

| Used here | What it is | Without it |
|---|---|---|
| `BlurXTerminator` | RC Astro, paid | `AISharpen` (Correct only for the first pass, then moderate amounts) |
| `StarXTerminator` | RC Astro, paid | `DeepStarRemoval` with its Linear option, stars image asked for |
| `NoiseXTerminator` | RC Astro, paid | `NoiseReduction`, gentle |
| `GraXpertBackgroundExtraction` | GraXpert, free, separate program | `BackgroundExtraction` `{"modelType":"Polynomial","polyDegree":2,"samplesPerRow":10}` |

No DSPX script is needed. `StretchFusion` and `StructureEqualizer` are DSPX's own. The FORAXX variant needs the live run window for DSPX (its `foraxx.py`); without it, use the recipe's own colour.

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
   - `channel_clip` failed on a mask: a mask is mostly black. Pass `measure` false for mask steps.
   - `star_dark_rings` failed on the stars image: it is judged as a full image unless `star_layer` is true. Pass it.
   - `residual_structure` failed on `StructureEqualizer`, the `Curves` of 2.4 and `LRGBCombination`: these steps are meant to change the structure.
   - `star_count` and `star_contrast` on starless images: pass `starless` true.
   - `highlight_texture` failed when the stars went back: the strong faint-gas curve flattens the brightest gas. The gentler curve of 2.4 reduces it.
4. **Passing the checks does not make a good picture.** Look at the whole field and at a 100% crop before you show a result, and name the
   defects you see: burnt or white core, lost blue, orange or brown gas, a grey veil over the sky, flat bright gas.
5. The stars stay out until the end: work on the starless image, put the stars back last.
6. Work on one image and undo what fails; no needless copies, since the connector cannot close windows. Rename new images at once.

**Masked step** ("apply P through mask M"): make M, rename it, `set_mask` on the target, run P, `clear_mask`.
**Exact copy**: `StarRecombination` `starlessImage` = the image, `starsImage` = `Stars`, `amount` 0, `target` "NewImage"; rename it.

With the live run window, the stages are its compartments: 1a = shapes, 1b = gradient, 1c = linear, 2 = stretch, 3 = colour,
4 = stars, the final check = finish. Without it, ask the same questions in the chat.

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
- Offer to save the three linear starless images and `Stars`.

## 2. Noise, stretch and luminance
1. While still linear: make an exact copy of the starless `Ha` and rename it `HaLum` (brightness and detail). Then `NoiseXTerminator`:
   SII and OIII `{"dn":0.9,"it":2}`, `Ha` `{"dn":0.8,"it":2}`. These three only give colour, so they can be cleaned strongly.
2. **Same curve on the three lines**, so that their real proportions survive and decide the colour. Take a dark sky box (scan boxes of about
   700 x 660 px, lowest median with a low MAD, away from the nebula) and read each line's median there (sky). Choose one range W for Ha:
   about 18 x (median of a 200 px box on the bright gas around the core - Ha sky). Then W(SII) = W / 3.5 and W(OIII) = W / 3.3: the
   weaker lines count more. For each line c0 = sky - 0.005 x W(line), c1 = c0 + W(line).
   `Histogram` with `H` = five entries; only the 4th changes: `{"c0":c0,"c1":c1,"m":0.0872,"r0":0,"r1":1}`, the others `{"c0":0,"c1":1,"m":0.5,"r0":0,"r1":1}`.
   Check: the dark box is near 0.05 on the three lines, the bright gas box near 0.4 on Ha. (Author: W 0.002.) The factors 3.5 and 3.3 belong
   to the author's exposures: if the oxygen or the SII looks too weak or too strong, change its factor, not the formula.
3. `HaLum`, in order: `NoiseXTerminator` `{"dn":0.6,"it":1}`; `StretchFusion` `{"skyTarget":0.1,"globalContrast":0.5,"highlightTarget":0.8,"levels":8}`;
   `NoiseXTerminator` `{"dn":0.7,"it":1}`; `StructureEqualizer` `{"amount":1,"protectSky":true}` (DSPX Beta 58 or later; older: skip it);
   `ColorLight` `{"highlights":-55,"whites":-40}`. The core must stay well below white, or its blue disappears: here `core_burnt_32` fell from 83% to 0.4%.
4. **Faint gas**, on `HaLum`: `Curves` `K`
   `[{"x":0,"y":0},{"x":0.069,"y":0.084},{"x":0.097,"y":0.132},{"x":0.13,"y":0.213},{"x":0.205,"y":0.335},{"x":0.3,"y":0.415},{"x":0.45,"y":0.525},{"x":0.7,"y":0.725},{"x":1,"y":1}]`,
   then `NoiseXTerminator` `{"dn":0.6,"it":1}`. The first two points are the darkest lanes and the empty sky, which rise little; 0.13 to 0.3 is the faint gas. Measure
   yours and move the points in x. Gentler: `[{"x":0,"y":0},{"x":0.069,"y":0.078},{"x":0.097,"y":0.116},{"x":0.13,"y":0.172},{"x":0.205,"y":0.278},{"x":0.3,"y":0.365},{"x":0.45,"y":0.495},{"x":0.7,"y":0.715},{"x":1,"y":1}]`
   with `dn` 0.5. `FaintSignalLift` at 0.8 lifted the empty sky as well and left a grey veil.

## 3. Colour (starless)
This is the recipe's own palette, also in the live run window's modes auto and review. Open its palette question only if the user wants another look: see "Palette variants".
1. One `PixelMath` step on `Ha`, which makes the colour image. DSPX always asks the user to approve it: one click.
   Settings: `useSingleExpression` false, `createNewImage` true, `newImageId` `Color`, `newImageColorSpace` `RGB`, `symbols` `h, s, o, w, g, t`, and
   - `expression` (red): `h=max(0,Ha-0.052); s=max(0,SII-0.052); o=max(0,OIII-0.052); w=o/(o+0.55*h+0.01); g=min(1,max(0,(o-0.05)/0.08)); g=g*g*(3-2*g); t=0.78*g*min(1,max(0,(w-0.36)/0.28)); 0.08+(0.9*h+0.8*s)*(1-t)+t*0.09*(0.35+o)`
   - `expression1` (green): `h=max(0,Ha-0.052); o=max(0,OIII-0.052); w=o/(o+0.55*h+0.01); g=min(1,max(0,(o-0.05)/0.08)); g=g*g*(3-2*g); t=0.78*g*min(1,max(0,(w-0.36)/0.28)); 0.08+h*min(0.04+1.25*h,0.86)*(1-t)+t*0.44*(0.35+o)`
   - `expression2` (blue): `h=max(0,Ha-0.052); o=max(0,OIII-0.052); w=o/(o+0.55*h+0.01); g=min(1,max(0,(o-0.05)/0.08)); g=g*g*(3-2*g); t=0.78*g*min(1,max(0,(w-0.36)/0.28)); 0.08+0.02*h*(1-t)+t*0.95*(0.35+o)`

   How it works: 0.052 is the sky after 2.2 (use your own value if it differs). Green grows with the brightness of Ha, so faint gas is red and bright gas goes to
   yellow. `w` is the share of oxygen and `t` turns the pixel blue where that share is high, even where Ha is bright too. Blue too small: lower 0.36.
   Blue on empty sky: raise the 0.05.
2. `LRGBCombination` on `Color`: `{"newImage":false,"channels":[{"enabled":false,"id":"","k":1},{"enabled":false,"id":"","k":1},{"enabled":false,"id":"","k":1},{"enabled":true,"id":"HaLum","k":1}],"noiseReduction":true,"layersRemoved":4,"layersProtected":2,"mc":0.35}`.
3. A light lift of the reds: `Saturation` `HS` `[{"x":0,"y":0.22},{"x":0.05,"y":0.08},{"x":0.12,"y":0},{"x":0.35,"y":0},{"x":0.5,"y":0},{"x":0.62,"y":0},{"x":0.8,"y":0},{"x":1,"y":0.22}]`. At 0.55 the reds turned neon.
4. Red in the lifted faint gas, so that it is not a pale veil, masked: `RangeMask` `{"lowRange":0.13,"highRange":0.45,"fuzziness":0.3,"smoothness":20,"toLightness":true}` (`MaskGas`); one `Curves` step with
   `S` `[{"x":0,"y":0},{"x":0.25,"y":0.35},{"x":0.5,"y":0.62},{"x":1,"y":1}]` and `H` `[{"x":0,"y":0},{"x":0.03,"y":0.012},{"x":0.06,"y":0.035},{"x":0.09,"y":0.08},{"x":0.14,"y":0.14},{"x":0.95,"y":0.95},{"x":1,"y":1}]` (x and y are hue / 360: orange moves toward red).
5. Blue patches far from the core: look at the stretched `OIII` there first. Structured gas is real oxygen: keep it. Only a smooth glow at a corner or an edge is a
   gradient: go back to 1b for it.
6. Show the whole field and a 100% crop, with the defects named, and ask about the blue and the faint gas before the stars. Offer to save the starless image.

## 4. Stars
1. `Stars`: `ConvertColor` `{"mode":"ToRGB"}`, `ArcsinhStretch` `{"stretch":1000,"protectHighlights":true}`, then `Histogram` 4th entry `m` 0.12 (0.08 if the
   log says every sample was scaled down). Use `star_layer` true on this image from here on.
2. `CatalogStarColor` `{"amount":1,"saturation":2,"unmatchedStars":"FieldAverage","growth":1.2}`. It needs the plate solution and the internet.
3. `StarRecombination` `{"starlessImage":"Color","starsImage":"Stars","mode":"Screen","amount":0.75,"target":"StarlessImage"}`.

## End
`check_image` on the result with all checks and `object_type` `emission_nebula`. A burnt-core warning centred on a bright star is expected.
Report sky level, noise, star width and warnings in plain words, list the files saved and what is still a matter of taste.

## Palette variants
Other looks, tuned with an older luminance and an older stretch, so use them as a set. The author no longer uses them: the Line Colorizer version, although it passed
every check, looked too orange and lost the blue. With the live run window, `live palette --lines sho` (or `hoo`) shows the choice.
1. Stretch each line apart, from its median (sky) and noise, with T = 0.04: c0 = max(0, sky - 3.5 x noise); x = (sky - c0) / (1 - c0); m = ((T - 1) x) / ((2T - 1) x - T);
   `Histogram` 4th entry `{"c0":c0,"c1":1,"m":m,"r0":0,"r1":1}`, `HaLum` with the values of `Ha`. Then the noise reduction of 2.1 (after the stretch here), `HaLum` `{"dn":0.6,"it":1}`.
2. `HaLum`: `HyperbolicStretch` `{"stretchChannel":"SC_RGB","stretchFactor":1.5,"symmetryPoint":0.07,"localIntensity":4,"shadowProtection":0.03,"highlightProtection":0.85}`,
   `ColorLight` `{"highlights":-50,"whites":-25}`, `Clarity` `{"clarityAmount":0.14}`, `NoiseXTerminator` `{"dn":0.6,"it":1}`.
3. The palette, result renamed `Color`: FORAXX with the live run window's `foraxx.py`, or `LineColorizer` on `Ha`:
   `{"haImage":"Ha","haHue":45,"haBrightness":90,"siiImage":"SII","siiHue":0,"siiBrightness":150,"siiMidtone":0.25,"oiiiImage":"OIII","oiiiHue":200,"oiiiBrightness":170,"oiiiMidtone":0.35,"blend":"Screen","newImage":true}`.
4. `BackgroundNeutralization` `{"useROI":true,"roiX0":..,"roiY0":..,"roiX1":..,"roiY1":..,"backgroundHigh":0.4,"mode":"TargetBackground","targetBackground":0.09}` on the dark sky box
   (a `hue_drift` failure is normal here), `LRGBCombination` as in 3.2 with `mc` 0.4, then `NoiseXTerminator` `{"csep":true,"di":0.5,"dc":0.9,"it":1}`.

### After FORAXX
The palette is by The Coldest Nights (thecoldestnights.com); say so when it is used. What worked on the same data with "SHO, balanced":
1. `ColorLight` `{"highlights":-40,"whites":-20}`.
2. Gold in the bright gas, through `ColorMask` `{"hue":14,"hueWidth":60,"fuzziness":0.7,"satLow":0.1,"lightLow":0.2,"smoothness":6}`: `Curves` `H`
   `[{"x":0,"y":0.02},{"x":0.034,"y":0.105},{"x":0.07,"y":0.13},{"x":0.12,"y":0.15},{"x":0.18,"y":0.18},{"x":1,"y":1}]`.
3. `Saturation` `HS` `[{"x":0,"y":0.5},{"x":0.1,"y":0.35},{"x":0.2,"y":0.2},{"x":0.35,"y":0.1},{"x":0.5,"y":0.4},{"x":0.62,"y":0.4},{"x":0.75,"y":0},{"x":0.85,"y":-0.2},{"x":1,"y":0.5}]`, then the sky: `Curves` `K` `[{"x":0,"y":0},{"x":<dark box median>,"y":0.115},{"x":0.4,"y":0.42},{"x":1,"y":1}]`.
4. Brown faint gas to red, through `ColorMask` `{"hue":11,"hueWidth":40,"fuzziness":0.5,"satLow":0.06,"lightHigh":0.36,"smoothness":6}`: `Curves` `H`
   `[{"x":0,"y":0},{"x":0.014,"y":0.004},{"x":0.028,"y":0.009},{"x":0.045,"y":0.02},{"x":0.065,"y":0.05},{"x":0.09,"y":0.088},{"x":0.12,"y":0.12},{"x":0.5,"y":0.5},{"x":1,"y":1}]`.
5. Teal to blue, through `ColorMask` `{"hue":190,"hueWidth":150,"fuzziness":0.3,"satLow":0,"lightLow":0.28,"smoothness":28}`: `Curves` at 0.5: `R` 0.41, `G` 0.44, `B` 0.56;
   at 1: `G` 0.95, `B` 0.98.
6. Dust, through `RangeMask` `{"lowRange":0.12,"highRange":1,"fuzziness":0.1,"smoothness":60,"toLightness":true}`: `DarkStructures` `{"strength":1.7,"contrast":1.2,"scaleMin":8,"scaleMax":128,"protectColor":true,"protectStars":false}`
   (`residual_structure` fails, as intended). Bring a bright core down: `Curves` `K` `[{"x":0,"y":0},{"x":0.3,"y":0.3},{"x":0.55,"y":0.545},{"x":0.8,"y":0.745},{"x":1,"y":0.9}]`.
   Sky noise, through `RangeMask` `{"lowRange":0.18,"highRange":1,"fuzziness":1,"smoothness":6,"invert":true,"toLightness":true}`: `NoiseXTerminator` `{"csep":true,"di":0.7,"dc":0.8,"it":1}`.
