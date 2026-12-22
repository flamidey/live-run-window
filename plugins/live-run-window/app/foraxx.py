"""FORAXX palette as ONE Pixel Math step for the DSPX connector (run_process, process "PixelMath").

  python foraxx.py --palette sho --lift 0.30 --gains 0.5 --ha Ha --oiii OIII --sii SII --name Color
prints the settings JSON. Apply it to the Ha image (stretched, starless, registered lines): it makes a new RGB
image and changes nothing else. HOO does not need --sii.

Credits. The palette, its name and its formulas are the work of The Coldest Nights, who asks for credit when they are used:
"PixInsight: Dynamic narrowband combinations with PixelMath" (June 2020)
https://thecoldestnights.com/2020/06/pixinsight-dynamic-narrowband-combinations-with-pixelmath/
  u = O^(1-O), v = (H*O)^(1-H*O);  SHO: R = u*S+(1-u)*H   HOO: R = H   both: G = v*H+(1-v)*O, B = O
The rule of the automatic gains is the one described in the manual of SHORGB-AIP 2.3.1 by Philippe Bernhard (CCD1024),
https://github.com/CCD1024/AIP-Scripts (GPL-3.0). None of that program's code is used here.
  gain = clamp(geometric mean of D / D, 0.20, 2.50), D = P90 - P0.1
Added here: --lift puts each line's median (sky) at that level first; --gains 0..1 is the strength of the
gains (gain^strength); a gain works around the line's sky, so the background keeps its level.
"""
import argparse
import json


def line(v, img, lift):
    """Statements that leave the (lifted) line in v and its sky, P90 and P0.1 in v_s, v_9, v_0."""
    s = ["%s_s=med(%s)" % (v, img), "%s_9=ostat(0.9,%s)" % (v, img), "%s_0=ostat(0.001,%s)" % (v, img), "%s=%s" % (v, img)]
    if lift > 0:
        s.append("{v}_m=(({t})-1)*{v}_s/((2*({t})-1)*{v}_s-({t}))".format(v=v, t=repr(lift)))
        s += ["%s_9=mtf(%s_m,%s_9)" % (v, v, v), "%s_0=mtf(%s_m,%s_0)" % (v, v, v),
              "%s=mtf(%s_m,%s)" % (v, v, v), "%s_s=%r" % (v, lift)]
    return s


def settings(palette="sho", lift=0.0, gains=0.0, ha="Ha", oiii="OIII", sii="SII", name="Color"):
    lines = {"h": ha, "o": oiii}
    if palette == "sho":
        lines["s"] = sii
    pre = []
    for v, img in lines.items():
        pre += line(v, img, lift)
    if gains > 0:
        pre += ["%s_d=max(%s_9-%s_0,0.000001)" % (v, v, v) for v in lines]
        pre.append("a=(%s)^(1/%d)" % ("*".join("%s_d" % v for v in lines), len(lines)))
        for v in lines:
            pre.append("{v}=min(1,max(0,{v}_s+min(2.5,max(0.2,a/{v}_d))^{g!r}*({v}-{v}_s)))".format(v=v, g=gains))
    r = ["u=o^(1-o)", "u*s+(1-u)*h"] if palette == "sho" else ["h"]
    g = ["v=(h*o)^(1-h*o)", "v*h+(1-v)*o"]
    return {"useSingleExpression": False, "expression": ";".join(pre + r), "expression1": ";".join(pre + g),
            "expression2": ";".join(pre + ["o"]), "createNewImage": True, "newImageId": name,
            "newImageColorSpace": "RGB", "newImageSampleFormat": "f32"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--palette", choices=["sho", "hoo"], default="sho")
    p.add_argument("--lift", type=float, default=0.0)
    p.add_argument("--gains", type=float, default=0.0)
    for k, d in (("ha", "Ha"), ("oiii", "OIII"), ("sii", "SII"), ("name", "Color")):
        p.add_argument("--" + k, default=d)
    a = p.parse_args()
    if not (a.lift == 0 or 0.02 <= a.lift <= 0.5) or not 0 <= a.gains <= 1:
        p.error("--lift is 0 or 0.02..0.5, --gains is 0..1")
    print(json.dumps(settings(**vars(a))))
