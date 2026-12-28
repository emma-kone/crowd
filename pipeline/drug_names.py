"""Generic drug names: from "24 HR Metformin hydrochloride 500 MG ... Tablet" to ["metformin"]."""

import re

# Brand names and irregular entries that cannot be read from the text itself.
_NORETHINDRONE = ["norethindrone"]
_LEVONORGESTREL = ["levonorgestrel"]
BRANDS = {
    "camila": _NORETHINDRONE, "errin": _NORETHINDRONE, "jolivette": _NORETHINDRONE,
    "mirena": _LEVONORGESTREL, "kyleena": _LEVONORGESTREL, "liletta": _LEVONORGESTREL,
    "levora": ["ethinyl estradiol", "levonorgestrel"], "seasonique": ["ethinyl estradiol", "levonorgestrel"],
    "trinessa": ["ethinyl estradiol", "norgestimate"], "ortho tri-cyclen": ["ethinyl estradiol", "norgestimate"],
    "yaz": ["drospirenone", "ethinyl estradiol"], "natazia": ["dienogest", "estradiol valerate"],
    "norinyl": ["mestranol", "norethindrone"], "nuvaring": ["ethinyl estradiol", "etonogestrel"],
    "estrostep fe": ["ethinyl estradiol", "ferrous fumarate", "norethindrone"],
    "verzenio": ["abemaciclib"], "pulmozyme": ["dornase alfa"],
    "24hr nicotine transdermal patch": ["nicotine"],
    "acetaminophen/hydrocodone": ["acetaminophen", "hydrocodone"],
}

# Salts and forms do not change the active ingredient.
_SALTS = re.compile(
    r"\b(hydrochloride|hydrocholoride|hydrobromide|bitartrate|succinate|maleate|propionate|acetate|bromide"
    r"|monohydrate|macrocrystals|modified|porcine|potassium|sodium|sulfate)\b"
)
# Here the "salt" is the drug itself.
_KEEP_WHOLE = {"sodium chloride", "ferrous sulfate", "calcium carbonate", "potassium chloride", "magnesium sulfate"}
_PREFIX = re.compile(r"^(nda\d+ |abuse-deterrent |\d+(\.\d+)? (hr|ml|actuat) )+")
_STRENGTH = re.compile(r"\s\d+(\.\d+)?\s*(mg|unt|mcg|ug|g|meq|ml|%)\b.*$")
_INSULIN = re.compile(r"^(regular )?insulin\s+(human|isophane|regular)|^nph insulin")


def ingredients(description: str) -> list[str]:
    """Sorted list of the generic ingredients named in an RxNorm description."""
    text = " ".join(re.sub(r"\[.*?\]", "", description).lower().split())
    for brand, generic in BRANDS.items():
        if text.startswith(brand):
            return generic
    return sorted({_ingredient(part) for part in text.split(" / ")})


def _ingredient(part: str) -> str:
    name = _STRENGTH.sub("", _PREFIX.sub("", part)).strip()
    if _INSULIN.match(name):
        return "insulin human"
    if name in _KEEP_WHOLE:
        return name
    return " ".join(_SALTS.sub("", name).split()) or name
