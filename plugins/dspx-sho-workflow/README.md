# SHO workflow by Fabrice

An optional companion to the *Live run window for DSPX*: one astrophotographer's recipe for turning mono Ha, SII and OIII masters of an emission nebula into a finished image in [DSPX](https://www.deepskycolors.com/apps/dspx/), with Claude doing the steps.

**It is one person's approach, not a universal rule.** It was tuned on a single target, the Bubble Nebula, with a mono camera and 3 nm filters under a Bortle 9 sky. On your data, keep the order and the checks and expect to change the numbers. The matters of taste (palette, faint gas, strength of the blue, core brightness, stars) are listed at the top of [the recipe](skills/sho-workflow/SKILL.md): tell Claude what you prefer, or edit the table.

## What you need

- DSPX connected to Claude Code. The live run window is recommended but not required: without it, Claude asks its questions in the chat.
- Three masters, registered, cropped to the same size, linear. Ha and OIII alone work as HOO, which is untested.
- The recipe uses these extra programs. If one is missing, Claude uses a DSPX process instead, and those replacements **have not been tested** with this recipe.

| Program | Price | Used for |
|---|---|---|
| BlurXTerminator, StarXTerminator, NoiseXTerminator (RC Astro) | paid | sharpening, star removal, noise |
| GraXpert | free | gradients |

## What has been tested

The colour part is new in 1.3.0. Version 1.2.0 passed every check, but its colours were too orange and the blue was lost, so it was replaced. The new steps and numbers are those of one finished image of the author's Bubble Nebula, made in DSPX Beta 59 on Windows from linear images without stars that were already cleaned and sharpened. The final check had no failure and no warning; the brightest gas is a little flat, the price of strong faint gas.

**Not tested:** the written recipe 1.3.0 in one run from the masters to the end, any other target or camera, macOS and Linux, HOO, and the replacements for the programs above. The structure step needs Beta 58 or later; Claude skips it in an older DSPX. DSPX asks for one click to approve the colour formula (Pixel Math).

## Install

Same as the live run window: move the folder `dspx-sho-workflow` into `.claude/skills` in your home folder, then start a new Claude Code session. From GitHub: `/plugin install dspx-sho-workflow --marketplace flamidey/live-run-window`.

Then say: *"Process my Ha, SII and OIII masters with Fabrice's SHO workflow."* To remove it, delete the folder.

## Credits

The FORAXX palette is the work of [The Coldest Nights](https://thecoldestnights.com/2020/06/pixinsight-dynamic-narrowband-combinations-with-pixelmath/). Licence: MIT, see [LICENSE](LICENSE).
