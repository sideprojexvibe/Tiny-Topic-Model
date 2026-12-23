#!/usr/bin/env python3
"""Builds the template tier: templates.jsonl + modifiers.json

Usage:  python3 build_templates.py [output_folder]

Every sentence frame below is hand-written. The script only expands the
small markers inside a frame into separate, ready-to-use entries:

  {a|b}   singular | plural wording        -> tag num=sg / num=pl
  <a|b>   present  | past wording          -> tag tense=pres / tense=past
  {~}     "about" style hedge word or none -> tag approx=yes / approx=no

Add your own frames to the tables and run it again.
"""
import collections
import json
import os
import re
import sys

TONES = ("neutral", "friendly", "brief", "formal")
HEDGES = {
    "neutral": ["about ", "roughly ", "around "],
    "friendly": ["about ", "roughly ", "around "],
    "brief": ["about ", "roughly ", "around "],
    "formal": ["approximately ", "about "],
}
ENTRIES = []
FRAME_COUNT = 0


def cap(s):
    """Capitalise plain words at sentence starts (slots are left for the device)."""
    return re.sub(r"(^|[.!?] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)


def add(skill, cls, slots, frames, num=False, tense=False, approx=False, extra=""):
    """frames: dict tone -> list of hand-written frames."""
    global FRAME_COUNT
    for tone in TONES:
        for text in frames.get(tone, []):
            FRAME_COUNT += 1
            for n in (("sg", "pl") if num else (None,)):
                for t in (("pres", "past") if tense else (None,)):
                    for a in (("yes", "no") if approx else (None,)):
                        s = text
                        if n:
                            s = re.sub(r"\{([^{}|]*)\|([^{}|]*)\}",
                                       lambda m: m.group(1 if n == "sg" else 2), s)
                        if t:
                            s = re.sub(r"<([^<>|]*)\|([^<>|]*)>",
                                       lambda m: m.group(1 if t == "pres" else 2), s)
                        variants = [s]
                        if a == "yes":
                            variants = [s.replace("{~}", h) for h in HEDGES[tone]] if "{~}" in s else [s]
                        elif a == "no":
                            variants = [s.replace("{~}", "")]
                        tags = f"skill={skill} class={cls} tone={tone}"
                        if extra:
                            tags += " " + extra
                        if n:
                            tags += f" num={n}"
                        if t:
                            tags += f" tense={t}"
                        if a:
                            tags += f" approx={a}"
                        for v in variants:
                            ENTRIES.append({"in": (tags + " | " + " ".join(slots)).rstrip(),
                                            "out": cap(v)})


# --------------------------------------------------------------------------
# PROPERTY: numeric classes
# --------------------------------------------------------------------------
add("property", "size", ["SUBJECT", "PROPERTY", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {has|have} a [PROPERTY] of {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {measures|measure} {~}[VALUE] [UNIT] in [PROPERTY].",
        "[SUBJECT] {is|are} {~}[VALUE] [UNIT] in [PROPERTY].",
        "In [PROPERTY], [SUBJECT] {comes|come} to {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a [PROPERTY] that comes to {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "That would be {~}[VALUE] [UNIT]. That's the [PROPERTY] of [SUBJECT].",
        "[SUBJECT] {comes|come} in at {~}[VALUE] [UNIT] in [PROPERTY].",
        "You're looking at {~}[VALUE] [UNIT] for the [PROPERTY] of [SUBJECT].",
        "The [PROPERTY] of [SUBJECT]? It's {~}[VALUE] [UNIT].",
    ],
    "brief": [
        "{~}[VALUE] [UNIT].",
        "{~}[VALUE] [UNIT] in [PROPERTY].",
        "[PROPERTY]: {~}[VALUE] [UNIT].",
    ],
    "formal": [
        "The [PROPERTY] of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a recorded [PROPERTY] of {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
        "[SUBJECT] {possesses|possess} a [PROPERTY] of {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT] amounts to {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

# Height above sea level of a place (a camp, a town, a pass), as opposed to how tall a thing is.
add("property", "elevation", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {lies|lie} at {~}[VALUE] [UNIT] above sea level.",
        "[SUBJECT] {is|are} {~}[VALUE] [UNIT] above sea level.",
        "The elevation of [SUBJECT] is {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {sits|sit} at {~}[VALUE] [UNIT] above sea level.",
        "[SUBJECT] {is|are} up at {~}[VALUE] [UNIT] above sea level.",
    ],
    "brief": ["{~}[VALUE] [UNIT] above sea level."],
    "formal": [
        "[SUBJECT] {lies|lie} at an elevation of {~}[VALUE] [UNIT].",
        "The elevation of [SUBJECT] is {~}[VALUE] [UNIT] above sea level.",
    ],
}, num=True, approx=True)

DIMENSIONS = {
    "height": ("height", "tall", [
        "[SUBJECT] {stands|stand} {~}[VALUE] [UNIT] tall.",
        "[SUBJECT] {rises|rise} to {~}[VALUE] [UNIT].",
        "[SUBJECT] {reaches|reach} a height of {~}[VALUE] [UNIT]."],
        ["[SUBJECT] {tops|top} out at {~}[VALUE] [UNIT].",
         "From bottom to top, [SUBJECT] {measures|measure} {~}[VALUE] [UNIT]."]),
    "length": ("length", "long", [
        "[SUBJECT] {measures|measure} {~}[VALUE] [UNIT] in length.",
        "[SUBJECT] {comes|come} to {~}[VALUE] [UNIT] in length.",
        "[SUBJECT] {measures|measure} {~}[VALUE] [UNIT] from end to end."],
        ["From end to end, [SUBJECT] {measures|measure} {~}[VALUE] [UNIT].",
         "[SUBJECT] {is|are} {~}[VALUE] [UNIT] from end to end."]),
    "depth": ("depth", "deep", [
        "[SUBJECT] {goes|go} down {~}[VALUE] [UNIT].",
        "[SUBJECT] {reaches|reach} a depth of {~}[VALUE] [UNIT].",
        "[SUBJECT] {descends|descend} to {~}[VALUE] [UNIT]."],
        ["[SUBJECT] {drops|drop} down {~}[VALUE] [UNIT].",
         "From top to bottom, [SUBJECT] {goes|go} {~}[VALUE] [UNIT] down."]),
    "width": ("width", "wide", [
        "[SUBJECT] {spans|span} {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} {~}[VALUE] [UNIT] across.",
        "[SUBJECT] {measures|measure} {~}[VALUE] [UNIT] from side to side."],
        ["From side to side, [SUBJECT] {covers|cover} {~}[VALUE] [UNIT].",
         "[SUBJECT] {stretches|stretch} {~}[VALUE] [UNIT] across."]),
}
for cls, (noun, adj, own_neutral, own_friendly) in DIMENSIONS.items():
    add("property", cls, ["SUBJECT", "VALUE", "UNIT"], {
        "neutral": [
            f"[SUBJECT] {{is|are}} {{~}}[VALUE] [UNIT] {adj}.",
            f"[SUBJECT] {{has|have}} a {noun} of {{~}}[VALUE] [UNIT].",
            f"The {noun} of [SUBJECT] is {{~}}[VALUE] [UNIT].",
        ] + own_neutral,
        "friendly": [
            f"That would be {{~}}[VALUE] [UNIT] {adj}.",
            f"You're looking at {{~}}[VALUE] [UNIT] for the {noun} of [SUBJECT].",
            f"How {adj}? {{~}}[VALUE] [UNIT].",
        ] + own_friendly,
        "brief": [
            "{~}[VALUE] [UNIT].",
            f"{{~}}[VALUE] [UNIT] {adj}.",
            f"{noun.capitalize()}: {{~}}[VALUE] [UNIT].",
        ],
        "formal": [
            f"The {noun} of [SUBJECT] is {{~}}[VALUE] [UNIT].",
            f"[SUBJECT] {{has|have}} a recorded {noun} of {{~}}[VALUE] [UNIT].",
            f"The {noun} of [SUBJECT] is measured at {{~}}[VALUE] [UNIT].",
            f"The {noun} of [SUBJECT] amounts to {{~}}[VALUE] [UNIT].",
        ],
    }, num=True, approx=True)

add("property", "weight", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {weighs|weigh} {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a weight of {~}[VALUE] [UNIT].",
        "The weight of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a mass of {~}[VALUE] [UNIT].",
        "On the scales, [SUBJECT] {comes|come} to {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {tips|tip} the scales at {~}[VALUE] [UNIT].",
        "[SUBJECT] {comes|come} in at {~}[VALUE] [UNIT].",
        "You're looking at {~}[VALUE] [UNIT] for [SUBJECT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Weight: {~}[VALUE] [UNIT]."],
    "formal": [
        "The mass of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a recorded weight of {~}[VALUE] [UNIT].",
        "The weight of [SUBJECT] is measured at {~}[VALUE] [UNIT].",
        "The mass of [SUBJECT] amounts to {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "distance", ["SUBJECT", "SUBJECT_2", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {is|are} {~}[VALUE] [UNIT] from [SUBJECT_2].",
        "The distance from [SUBJECT] to [SUBJECT_2] is {~}[VALUE] [UNIT].",
        "[SUBJECT] and [SUBJECT_2] are {~}[VALUE] [UNIT] apart.",
        "[SUBJECT] {lies|lie} {~}[VALUE] [UNIT] from [SUBJECT_2].",
        "It is {~}[VALUE] [UNIT] from [SUBJECT] to [SUBJECT_2].",
        "A distance of {~}[VALUE] [UNIT] separates [SUBJECT] from [SUBJECT_2].",
    ],
    "friendly": [
        "[SUBJECT] {sits|sit} {~}[VALUE] [UNIT] away from [SUBJECT_2].",
        "It's {~}[VALUE] [UNIT] from [SUBJECT] to [SUBJECT_2].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "{~}[VALUE] [UNIT] apart.", "Distance: {~}[VALUE] [UNIT]."],
    "formal": [
        "The distance between [SUBJECT] and [SUBJECT_2] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} situated {~}[VALUE] [UNIT] from [SUBJECT_2].",
        "[SUBJECT] and [SUBJECT_2] are separated by a distance of {~}[VALUE] [UNIT].",
        "The distance from [SUBJECT] to [SUBJECT_2] is measured at {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "age", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {is|are} {~}[VALUE] [UNIT] old.",
        "The age of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} existed for {~}[VALUE] [UNIT].",
        "[SUBJECT] {dates|date} back {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {has|have} been around for {~}[VALUE] [UNIT].",
        "That would be {~}[VALUE] [UNIT] old.",
        "[SUBJECT] {goes|go} back {~}[VALUE] [UNIT].",
        "How old? {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT] old.", "{~}[VALUE] [UNIT].", "Age: {~}[VALUE] [UNIT]."],
    "formal": [
        "The age of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} an age of {~}[VALUE] [UNIT].",
        "The age of [SUBJECT] is given as {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "speed", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {travels|travel} at {~}[VALUE] [UNIT].",
        "[SUBJECT] {moves|move} at {~}[VALUE] [UNIT].",
        "The speed of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a speed of {~}[VALUE] [UNIT].",
        "[SUBJECT] {goes|go} at {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {clocks|clock} in at {~}[VALUE] [UNIT].",
        "That would be {~}[VALUE] [UNIT].",
        "You're looking at a speed of {~}[VALUE] [UNIT].",
        "How fast? {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Speed: {~}[VALUE] [UNIT]."],
    "formal": [
        "The speed of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {travels|travel} at a speed of {~}[VALUE] [UNIT].",
        "The velocity of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "temperature", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "The temperature of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a temperature of {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} at {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "That would be {~}[VALUE] [UNIT].",
        "[SUBJECT] {sits|sit} at {~}[VALUE] [UNIT].",
        "You're looking at {~}[VALUE] [UNIT] for [SUBJECT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Temperature: {~}[VALUE] [UNIT]."],
    "formal": [
        "The temperature of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a measured temperature of {~}[VALUE] [UNIT].",
        "The temperature of [SUBJECT] stands at {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "duration_take", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {takes|take} {~}[VALUE] [UNIT].",
        "It takes {~}[VALUE] [UNIT] for [SUBJECT].",
        "[SUBJECT] {takes|take} {~}[VALUE] [UNIT] to complete.",
        "The time needed for [SUBJECT] is {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "You'll need {~}[VALUE] [UNIT] for [SUBJECT].",
        "Allow {~}[VALUE] [UNIT] for [SUBJECT].",
        "That would be {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT]."],
    "formal": [
        "[SUBJECT] {requires|require} {~}[VALUE] [UNIT].",
        "The time required for [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {takes|take} {~}[VALUE] [UNIT] to complete.",
    ],
}, num=True, approx=True)

add("property", "duration_last", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {lasts|last} {~}[VALUE] [UNIT].",
        "[SUBJECT] {goes|go} on for {~}[VALUE] [UNIT].",
        "The duration of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {continues|continue} for {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {runs|run} for {~}[VALUE] [UNIT].",
        "That would be {~}[VALUE] [UNIT].",
        "How long? {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Duration: {~}[VALUE] [UNIT]."],
    "formal": [
        "[SUBJECT] {has|have} a duration of {~}[VALUE] [UNIT].",
        "The duration of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "lifespan", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {lives|live} for {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a lifespan of {~}[VALUE] [UNIT].",
        "The lifespan of [SUBJECT] is {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "That would be {~}[VALUE] [UNIT].",
        "You can expect [SUBJECT] to live {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Lifespan: {~}[VALUE] [UNIT]."],
    "formal": [
        "The life expectancy of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a recorded lifespan of {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "population", ["SUBJECT", "VALUE"], {
    "neutral": [
        "[SUBJECT] {has|have} a population of {~}[VALUE].",
        "The population of [SUBJECT] is {~}[VALUE].",
        "{~}[VALUE] people live in [SUBJECT].",
        "[SUBJECT] {is|are} home to {~}[VALUE] people.",
    ],
    "friendly": [
        "{~}[VALUE] people call [SUBJECT] home.",
        "That would be {~}[VALUE] people.",
        "You'll find {~}[VALUE] people living in [SUBJECT].",
    ],
    "brief": ["{~}[VALUE].", "{~}[VALUE] people.", "Population: {~}[VALUE]."],
    "formal": [
        "The population of [SUBJECT] is recorded as {~}[VALUE].",
        "[SUBJECT] {has|have} {~}[VALUE] inhabitants.",
        "The number of inhabitants of [SUBJECT] is {~}[VALUE].",
    ],
}, num=True, approx=True)

add("property", "price", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {costs|cost} {~}[VALUE] [UNIT].",
        "The price of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} priced at {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] will set you back {~}[VALUE] [UNIT].",
        "You're looking at {~}[VALUE] [UNIT] for [SUBJECT].",
        "That would be {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Price: {~}[VALUE] [UNIT]."],
    "formal": [
        "The cost of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} listed at {~}[VALUE] [UNIT].",
        "The price of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "area", ["SUBJECT", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {covers|cover} {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} an area of {~}[VALUE] [UNIT].",
        "The area of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {spans|span} an area of {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT] {spreads|spread} over {~}[VALUE] [UNIT].",
        "You're looking at {~}[VALUE] [UNIT] for [SUBJECT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "Area: {~}[VALUE] [UNIT]."],
    "formal": [
        "[SUBJECT] {occupies|occupy} an area of {~}[VALUE] [UNIT].",
        "The total area of [SUBJECT] is {~}[VALUE] [UNIT].",
        "The area of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("property", "measured", ["SUBJECT", "PROPERTY", "VALUE", "UNIT"], {
    "neutral": [
        "The [PROPERTY] of [SUBJECT] is {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a [PROPERTY] of {~}[VALUE] [UNIT].",
        "For [SUBJECT], the [PROPERTY] is {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT] comes to {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "That would be {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT]? It's {~}[VALUE] [UNIT].",
        "For [SUBJECT], you're looking at a [PROPERTY] of {~}[VALUE] [UNIT].",
    ],
    "brief": ["{~}[VALUE] [UNIT].", "[PROPERTY]: {~}[VALUE] [UNIT]."],
    "formal": [
        "The [PROPERTY] of [SUBJECT] is recorded as {~}[VALUE] [UNIT].",
        "The [PROPERTY] of [SUBJECT] amounts to {~}[VALUE] [UNIT].",
        "[SUBJECT] {has|have} a measured [PROPERTY] of {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

# PROPERTY: non-numeric classes
add("property", "generic", ["SUBJECT", "PROPERTY", "VALUE"], {
    "neutral": [
        "The [PROPERTY] of [SUBJECT] is [VALUE].",
        "[SUBJECT] {has|have} [VALUE] as {its|their} [PROPERTY].",
        "For [SUBJECT], the [PROPERTY] is [VALUE].",
        "[VALUE] is the [PROPERTY] of [SUBJECT].",
    ],
    "friendly": [
        "That would be [VALUE].",
        "The [PROPERTY] of [SUBJECT]? That's [VALUE].",
        "It's [VALUE]. That's the [PROPERTY] of [SUBJECT].",
    ],
    "brief": ["[VALUE].", "[PROPERTY]: [VALUE]."],
    "formal": [
        "The [PROPERTY] of [SUBJECT] is recorded as [VALUE].",
        "The [PROPERTY] of [SUBJECT] is given as [VALUE].",
        "[VALUE] is recorded as the [PROPERTY] of [SUBJECT].",
    ],
}, num=True)

add("property", "material", ["SUBJECT", "VALUE"], {
    "neutral": [
        "[SUBJECT] {is|are} made of [VALUE].",
        "[SUBJECT] {consists|consist} of [VALUE].",
        "[SUBJECT] {is|are} made up of [VALUE].",
    ],
    "friendly": [
        "[SUBJECT] {is|are} built from [VALUE].",
        "That would be [VALUE].",
    ],
    "brief": ["[VALUE].", "Made of [VALUE]."],
    "formal": [
        "[SUBJECT] {is|are} composed of [VALUE].",
        "The composition of [SUBJECT] is [VALUE].",
    ],
}, num=True)

# --------------------------------------------------------------------------
# DEFINE
# --------------------------------------------------------------------------
add("define", "full", ["SUBJECT", "CATEGORY", "DETAIL"], {
    "neutral": [
        "[SUBJECT] {is|are} [CATEGORY] that [DETAIL].",
        "[SUBJECT] {is|are} [CATEGORY]. {It|They} [DETAIL].",
        "[SUBJECT] {is|are} [CATEGORY], and {it|they} [DETAIL].",
        "[SUBJECT] {is|are} [CATEGORY] which [DETAIL].",
    ],
    "friendly": [
        "In short, [SUBJECT] {is|are} [CATEGORY]. {It|They} [DETAIL].",
        "Simply put, [SUBJECT] {is|are} [CATEGORY] that [DETAIL].",
        "Think of [SUBJECT] as [CATEGORY] that [DETAIL].",
        "Here's the short version: [SUBJECT] {is|are} [CATEGORY] that [DETAIL].",
    ],
    "brief": ["[CATEGORY] that [DETAIL]."],
    "formal": [
        "[SUBJECT] can be defined as [CATEGORY] that [DETAIL].",
        "[SUBJECT] {is|are} classified as [CATEGORY] that [DETAIL].",
        "[SUBJECT] may be described as [CATEGORY] that [DETAIL].",
    ],
}, num=True)

add("define", "short", ["SUBJECT", "CATEGORY"], {
    "neutral": [
        "[SUBJECT] {is|are} [CATEGORY].",
        "[SUBJECT] {is|are} best described as [CATEGORY].",
    ],
    "friendly": [
        "Simply put, [SUBJECT] {is|are} [CATEGORY].",
        "In short, [SUBJECT] {is|are} [CATEGORY].",
        "Think of [SUBJECT] as [CATEGORY].",
    ],
    "brief": ["[CATEGORY]."],
    "formal": [
        "[SUBJECT] can be defined as [CATEGORY].",
        "[SUBJECT] {is|are} classified as [CATEGORY].",
        "[SUBJECT] may be described as [CATEGORY].",
    ],
}, num=True)

# --------------------------------------------------------------------------
# WHO
# --------------------------------------------------------------------------
add("who", "person", ["SUBJECT", "CATEGORY", "KNOWN_FOR"], {
    "neutral": [
        "[SUBJECT] <is|was> [CATEGORY] known for [KNOWN_FOR].",
        "[SUBJECT] <is|was> [CATEGORY] who <is|was> known for [KNOWN_FOR].",
        "[SUBJECT] <is|was> [CATEGORY], recognized for [KNOWN_FOR].",
        "[SUBJECT] <is|was> [CATEGORY] whose reputation rests on [KNOWN_FOR].",
    ],
    "friendly": [
        "[SUBJECT] <is|was> [CATEGORY], best known for [KNOWN_FOR].",
        "[SUBJECT]? <That's|That was> [CATEGORY], famous for [KNOWN_FOR].",
    ],
    "brief": ["[CATEGORY], known for [KNOWN_FOR].", "[CATEGORY]."],
    "formal": [
        "[SUBJECT] <is|was> [CATEGORY] noted for [KNOWN_FOR].",
        "[SUBJECT] <is|was> [CATEGORY] principally known for [KNOWN_FOR].",
        "[SUBJECT] <is|was> [CATEGORY], distinguished by [KNOWN_FOR].",
    ],
}, tense=True)

AGENTS = {  # class: (participle, past tense, noun)
    "creator": ("created", "created", "creator"),
    "discoverer": ("discovered", "discovered", "discoverer"),
    "inventor": ("invented", "invented", "inventor"),
    "author": ("written", "wrote", "author"),
    "founder": ("founded", "founded", "founder"),
    "builder": ("built", "built", "builder"),
    "designer": ("designed", "designed", "designer"),
    "composer": ("composed", "composed", "composer"),
    "director": ("directed", "directed", "director"),
    "painter": ("painted", "painted", "painter"),
}
for cls, (pp, past, noun) in AGENTS.items():
    add("who", cls, ["SUBJECT", "PERSON"], {
        "neutral": [
            f"[SUBJECT] {{was|were}} {pp} by [PERSON].",
            f"[PERSON] {past} [SUBJECT].",
            f"It was [PERSON] who {past} [SUBJECT].",
            f"The {noun} of [SUBJECT] was [PERSON].",
        ],
        "friendly": [
            f"That was [PERSON], who {past} [SUBJECT].",
            f"[PERSON] is the one who {past} [SUBJECT].",
            "That would be [PERSON].",
        ],
        "brief": ["[PERSON].", f"{pp.capitalize()} by [PERSON]."],
        "formal": [
            f"[PERSON] is credited as the {noun} of [SUBJECT].",
            f"The {noun} of [SUBJECT] is recorded as [PERSON].",
            f"[SUBJECT] {{was|were}} {pp} by [PERSON].",
        ],
    }, num=True)

# --------------------------------------------------------------------------
# WHEN   (DATE carries its own preposition: "in 1969", "on 20 July 1969")
# --------------------------------------------------------------------------
add("when", "event", ["SUBJECT", "DATE"], {
    "neutral": [
        "[SUBJECT] happened [DATE].",
        "[SUBJECT] took place [DATE].",
        "[SUBJECT] occurred [DATE].",
        "It was [DATE] that [SUBJECT] took place.",
    ],
    "friendly": [
        "That was [DATE]. That's when [SUBJECT] took place.",
        "[SUBJECT] happened back [DATE].",
        "That would be [DATE].",
    ],
    "brief": ["[DATE]."],
    "formal": [
        "[SUBJECT] took place [DATE].",
        "[SUBJECT] occurred [DATE].",
        "[SUBJECT] is recorded as having taken place [DATE].",
    ],
})

WHEN = {  # class: (verb phrase with num markers, perfect form)
    "birth": ("{was|were} born", "been born"),
    "death": ("died", "died"),
    "created": ("{was|were} created", "been created"),
    "founded": ("{was|were} founded", "been founded"),
    "discovered": ("{was|were} discovered", "been discovered"),
    "invented": ("{was|were} invented", "been invented"),
    "built": ("{was|were} built", "been built"),
    "published": ("{was|were} published", "been published"),
    "released": ("{was|were} released", "been released"),
    "started": ("began", "begun"),
    "ended": ("ended", "ended"),
}
for cls, (vp, perf) in WHEN.items():
    add("when", cls, ["SUBJECT", "DATE"], {
        "neutral": [
            f"[SUBJECT] {vp} [DATE].",
            f"It was [DATE] that [SUBJECT] {vp}.",
        ],
        "friendly": [
            f"That was [DATE]. That's when [SUBJECT] {vp}.",
            "That would be [DATE].",
        ] + ([] if cls in ("birth", "death") else [f"[SUBJECT] {vp} back [DATE]."]),
        "brief": ["[DATE]."],
        "formal": [
            f"[SUBJECT] {vp} [DATE].",
            f"[SUBJECT] {{is|are}} recorded as having {perf} [DATE].",
        ],
    }, num=True)

# Verbs brought by a topic file ([verbs] section). VERBED arrives ready-made,
# e.g. "was first climbed", so these frames work for any verb.
add("who", "verb", ["SUBJECT", "PERSON", "VERBED"], {
    "neutral": ["[SUBJECT] [VERBED] by [PERSON]."],
    "friendly": ["That would be [PERSON].", "[SUBJECT] [VERBED] by [PERSON]."],
    "brief": ["[PERSON]."],
    "formal": ["[SUBJECT] [VERBED] by [PERSON]."],
})
add("when", "verb", ["SUBJECT", "DATE", "VERBED"], {
    "neutral": ["[SUBJECT] [VERBED] [DATE].", "It was [DATE] that [SUBJECT] [VERBED]."],
    "friendly": ["That was [DATE]. That's when [SUBJECT] [VERBED].", "That would be [DATE].",
                 "[SUBJECT] [VERBED] [DATE]."],
    "brief": ["[DATE]."],
    "formal": ["[SUBJECT] [VERBED] [DATE]."],
})

# --------------------------------------------------------------------------
# WHERE   (PLACE carries its own preposition: "in France", "on the Moon")
# --------------------------------------------------------------------------
add("where", "location", ["SUBJECT", "PLACE"], {
    "neutral": [
        "[SUBJECT] {is|are} located [PLACE].",
        "[SUBJECT] {is|are} [PLACE].",
        "[SUBJECT] can be found [PLACE].",
        "[SUBJECT] {lies|lie} [PLACE].",
    ],
    "friendly": [
        "You'll find [SUBJECT] [PLACE].",
        "[SUBJECT] {sits|sit} [PLACE].",
        "That would be [PLACE].",
    ],
    "brief": ["[PLACE]."],
    "formal": [
        "[SUBJECT] {is|are} situated [PLACE].",
        "[SUBJECT] {is|are} located [PLACE].",
        "The location of [SUBJECT] is [PLACE].",
    ],
}, num=True)

add("where", "origin", ["SUBJECT", "PLACE"], {
    "neutral": [
        "[SUBJECT] {originates|originate} [PLACE].",
        "[SUBJECT] {has|have} {its|their} origins [PLACE].",
        "[SUBJECT] first appeared [PLACE].",
    ],
    "friendly": [
        "[SUBJECT] got {its|their} start [PLACE].",
        "It all began [PLACE] for [SUBJECT].",
        "That would be [PLACE].",
    ],
    "brief": ["[PLACE]."],
    "formal": [
        "[SUBJECT] {originates|originate} [PLACE].",
        "The origins of [SUBJECT] lie [PLACE].",
    ],
}, num=True)

add("where", "birthplace", ["SUBJECT", "PLACE"], {
    "neutral": [
        "[SUBJECT] was born [PLACE].",
        "It was [PLACE] that [SUBJECT] was born.",
    ],
    "friendly": [
        "That would be [PLACE]. That's where [SUBJECT] was born.",
        "[SUBJECT] came into the world [PLACE].",
    ],
    "brief": ["[PLACE].", "Born [PLACE]."],
    "formal": [
        "[SUBJECT] was born [PLACE].",
        "[SUBJECT] is recorded as having been born [PLACE].",
    ],
})

add("where", "habitat", ["SUBJECT", "PLACE"], {
    "neutral": [
        "[SUBJECT] {lives|live} [PLACE].",
        "[SUBJECT] {is|are} found [PLACE].",
        "[SUBJECT] {makes|make} {its|their} home [PLACE].",
    ],
    "friendly": [
        "You'll find [SUBJECT] living [PLACE].",
        "[SUBJECT] {is|are} at home [PLACE].",
        "That would be [PLACE].",
    ],
    "brief": ["[PLACE]."],
    "formal": [
        "[SUBJECT] {occurs|occur} [PLACE].",
        "The habitat of [SUBJECT] is [PLACE].",
    ],
}, num=True)

# --------------------------------------------------------------------------
# COMPARE
# --------------------------------------------------------------------------
add("compare", "plain", ["SUBJECT", "SUBJECT_2", "COMPARATIVE"], {
    "neutral": [
        "[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2].",
        "Of the two, [SUBJECT] {is|are} [COMPARATIVE].",
        "Compared with [SUBJECT_2], [SUBJECT] {is|are} [COMPARATIVE].",
    ],
    "friendly": [
        "Between the two, [SUBJECT] {is|are} [COMPARATIVE].",
        "[SUBJECT] {is|are} the [COMPARATIVE] {one|ones}.",
        "It's [SUBJECT] that {is|are} [COMPARATIVE].",
    ],
    "brief": ["[SUBJECT].", "[SUBJECT] {is|are} [COMPARATIVE]."],
    "formal": [
        "[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2].",
        "In comparison with [SUBJECT_2], [SUBJECT] {is|are} [COMPARATIVE].",
        "[SUBJECT] {is|are} the [COMPARATIVE] of the two.",
    ],
}, num=True)

add("compare", "values", ["SUBJECT", "SUBJECT_2", "COMPARATIVE", "VALUE", "VALUE_2", "UNIT"], {
    "neutral": [
        "[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2]: [VALUE] [UNIT] compared with [VALUE_2] [UNIT].",
        "[SUBJECT] {is|are} [COMPARATIVE], at [VALUE] [UNIT] against [VALUE_2] [UNIT] for [SUBJECT_2].",
        "At [VALUE] [UNIT], [SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2] at [VALUE_2] [UNIT].",
    ],
    "friendly": [
        "Between the two, [SUBJECT] {is|are} [COMPARATIVE]: [VALUE] [UNIT] versus [VALUE_2] [UNIT] for [SUBJECT_2].",
        "[SUBJECT] {is|are} [COMPARATIVE]. That's [VALUE] [UNIT] against [VALUE_2] [UNIT] for [SUBJECT_2].",
        "It's [SUBJECT] that {is|are} [COMPARATIVE], at [VALUE] [UNIT] to [VALUE_2] [UNIT].",
    ],
    "brief": ["[SUBJECT]: [VALUE] [UNIT] versus [VALUE_2] [UNIT]."],
    "formal": [
        "[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2], at [VALUE] [UNIT] and [VALUE_2] [UNIT] respectively.",
        "[SUBJECT], at [VALUE] [UNIT], {is|are} [COMPARATIVE] than [SUBJECT_2], at [VALUE_2] [UNIT].",
    ],
}, num=True)

add("compare", "same", ["SUBJECT", "SUBJECT_2", "PROPERTY"], {
    "neutral": [
        "[SUBJECT] and [SUBJECT_2] have about the same [PROPERTY].",
        "[SUBJECT] and [SUBJECT_2] are about equal in [PROPERTY].",
        "There is little difference in [PROPERTY] between [SUBJECT] and [SUBJECT_2].",
    ],
    "friendly": [
        "It's close to a tie: [SUBJECT] and [SUBJECT_2] have nearly the same [PROPERTY].",
        "There's hardly anything in it. [SUBJECT] and [SUBJECT_2] are about level on [PROPERTY].",
    ],
    "brief": ["About the same.", "Roughly equal."],
    "formal": [
        "[SUBJECT] and [SUBJECT_2] are approximately equal in [PROPERTY].",
        "No significant difference in [PROPERTY] is recorded between [SUBJECT] and [SUBJECT_2].",
    ],
})

# --------------------------------------------------------------------------
# YES / NO   (DETAIL is the true statement, as a verb phrase)
# --------------------------------------------------------------------------
# a topic's own verdict ('judge' lines), after 'is it big': a plain yes or no, then the verdict
add("yesno", "judge", ["SUBJECT", "DETAIL"], {
    "neutral": ["Yes, [SUBJECT] [DETAIL].", "Yes. [SUBJECT] [DETAIL].", "It is. [SUBJECT] [DETAIL]."],
    "friendly": ["Yep, [SUBJECT] [DETAIL].", "Yeah, [SUBJECT] [DETAIL].", "Oh yes. [SUBJECT] [DETAIL].",
                 "Yes, [SUBJECT] [DETAIL].", "Pretty much, yeah. [SUBJECT] [DETAIL].",
                 "I'd say so. [SUBJECT] [DETAIL]."],
    "brief": ["Yes."],
    "formal": ["Yes. [SUBJECT] [DETAIL]."],
}, extra="answer=yes")

add("yesno", "judge", ["SUBJECT", "DETAIL"], {
    "neutral": ["No, [SUBJECT] [DETAIL].", "No. [SUBJECT] [DETAIL].", "Not really. [SUBJECT] [DETAIL]."],
    "friendly": ["Not really. [SUBJECT] [DETAIL].", "Nope, [SUBJECT] [DETAIL].", "No, [SUBJECT] [DETAIL].",
                 "Not so much. [SUBJECT] [DETAIL].", "I wouldn't say so. [SUBJECT] [DETAIL].",
                 "Nah, [SUBJECT] [DETAIL]."],
    "brief": ["No."],
    "formal": ["No. [SUBJECT] [DETAIL]."],
}, extra="answer=no")

add("yesno", "confirm", ["SUBJECT", "DETAIL"], {
    "neutral": [
        "Yes, [SUBJECT] [DETAIL].",
        "Yes. [SUBJECT] [DETAIL].",
        "That's right, [SUBJECT] [DETAIL].",
        "Correct, [SUBJECT] [DETAIL].",
    ],
    "friendly": [
        "Yes, that's right. [SUBJECT] [DETAIL].",
        "You bet. [SUBJECT] [DETAIL].",
        "You've got it. [SUBJECT] [DETAIL].",
        "Yep, [SUBJECT] [DETAIL].",
    ],
    "brief": ["Yes.", "Correct.", "That's right."],
    "formal": [
        "That is correct. [SUBJECT] [DETAIL].",
        "Yes. It is the case that [SUBJECT] [DETAIL].",
        "Indeed, [SUBJECT] [DETAIL].",
    ],
}, extra="answer=yes")

add("yesno", "confirm", ["SUBJECT", "DETAIL"], {
    "neutral": [
        "No. [SUBJECT] [DETAIL].",
        "No, [SUBJECT] [DETAIL].",
        "That's not right. [SUBJECT] [DETAIL].",
        "Not exactly. [SUBJECT] [DETAIL].",
    ],
    "friendly": [
        "Not quite. In fact, [SUBJECT] [DETAIL].",
        "Actually, no. [SUBJECT] [DETAIL].",
        "Not quite! [SUBJECT] [DETAIL].",
    ],
    "brief": ["No.", "Not quite.", "Incorrect."],
    "formal": [
        "That is not the case. [SUBJECT] [DETAIL].",
        "No. In fact, [SUBJECT] [DETAIL].",
        "That is incorrect. [SUBJECT] [DETAIL].",
    ],
}, extra="answer=no")

# --------------------------------------------------------------------------
# WHY   (REASON is a full clause, lower case, no full stop)
# --------------------------------------------------------------------------
add("why", "reason", ["SUBJECT", "DETAIL", "REASON"], {
    "neutral": [
        "[SUBJECT] [DETAIL] because [REASON].",
        "Because [REASON], [SUBJECT] [DETAIL].",
        "The reason [SUBJECT] [DETAIL] is that [REASON].",
        "[SUBJECT] [DETAIL] since [REASON].",
        "This is because [REASON].",
    ],
    "friendly": [
        "The reason is that [REASON]. That's why [SUBJECT] [DETAIL].",
        "It comes down to this: [REASON]. That's why [SUBJECT] [DETAIL].",
        "Here's why: [REASON].",
        "It's because [REASON].",
    ],
    "brief": ["Because [REASON]."],
    "formal": [
        "This occurs because [REASON].",
        "[SUBJECT] [DETAIL] owing to the fact that [REASON].",
        "The explanation is that [REASON].",
        "[SUBJECT] [DETAIL] as a result of the fact that [REASON].",
    ],
})

# --------------------------------------------------------------------------
# LIST / COUNT   (TOPIC is a plural noun phrase without "the")
# --------------------------------------------------------------------------
add("list", "items", ["TOPIC", "LIST"], {
    "neutral": [
        "The [TOPIC] are [LIST].",
        "The [TOPIC]: [LIST].",
        "[LIST] are the [TOPIC].",
    ],
    "friendly": [
        "Here they are: [LIST].",
        "Here are the [TOPIC]: [LIST].",
        "The [TOPIC] you're after are [LIST].",
    ],
    "brief": ["[LIST]."],
    "formal": [
        "The [TOPIC] are as follows: [LIST].",
        "The [TOPIC] comprise [LIST].",
        "The following are the [TOPIC]: [LIST].",
    ],
})

add("list", "some", ["TOPIC", "LIST"], {
    "neutral": [
        "The [TOPIC] include [LIST].",
        "Among the [TOPIC] are [LIST].",
    ],
    "friendly": [
        "Some of the [TOPIC] are [LIST].",
        "The [TOPIC] include [LIST], to name a few.",
    ],
    "brief": ["Among them: [LIST]."],
    "formal": [
        "The [TOPIC] include, among others, [LIST].",
    ],
})

add("list", "counted", ["TOPIC", "LIST", "VALUE"], {
    "neutral": [
        "There are [VALUE] [TOPIC]: [LIST].",
        "The [VALUE] [TOPIC] are [LIST].",
    ],
    "friendly": [
        "There are [VALUE] of them: [LIST].",
        "Here are all [VALUE] [TOPIC]: [LIST].",
    ],
    "brief": ["[VALUE]: [LIST]."],
    "formal": [
        "There are [VALUE] [TOPIC], namely [LIST].",
        "The [VALUE] [TOPIC] are as follows: [LIST].",
    ],
})

add("count", "total", ["TOPIC", "VALUE"], {
    "neutral": [
        "There are {~}[VALUE] [TOPIC].",
        "The number of [TOPIC] is {~}[VALUE].",
        "In total, there are {~}[VALUE] [TOPIC].",
    ],
    "friendly": [
        "There are {~}[VALUE] [TOPIC] in total.",
        "That would be {~}[VALUE].",
        "You'll count {~}[VALUE] [TOPIC].",
    ],
    "brief": ["{~}[VALUE]."],
    "formal": [
        "The number of [TOPIC] is {~}[VALUE].",
        "The total number of [TOPIC] stands at {~}[VALUE].",
    ],
}, approx=True)

# --------------------------------------------------------------------------
# HOW-TO   (GOAL: base verb phrase; STEP_n: imperative, lower case)
# --------------------------------------------------------------------------
add("howto", "steps3", ["GOAL", "STEP_1", "STEP_2", "STEP_3"], {
    "neutral": [
        "To [GOAL], first [STEP_1]. Then [STEP_2]. Finally, [STEP_3].",
        "To [GOAL], [STEP_1], then [STEP_2], and then [STEP_3].",
        "First, [STEP_1]. Next, [STEP_2]. Last, [STEP_3].",
    ],
    "friendly": [
        "Here's how to [GOAL]: [STEP_1], then [STEP_2], and finally [STEP_3].",
        "It takes three steps. First, [STEP_1]. Next, [STEP_2]. Then [STEP_3], and you're done.",
        "No problem. To [GOAL], [STEP_1], [STEP_2], and then [STEP_3].",
    ],
    "brief": ["[STEP_1], [STEP_2], [STEP_3]."],
    "formal": [
        "In order to [GOAL], first [STEP_1], then [STEP_2], and finally [STEP_3].",
        "The procedure to [GOAL] is as follows: [STEP_1]; [STEP_2]; [STEP_3].",
        "To [GOAL], proceed as follows. First, [STEP_1]. Second, [STEP_2]. Third, [STEP_3].",
    ],
})

add("howto", "steps2", ["GOAL", "STEP_1", "STEP_2"], {
    "neutral": [
        "To [GOAL], first [STEP_1]. Then [STEP_2].",
        "To [GOAL], [STEP_1] and then [STEP_2].",
        "First, [STEP_1]. Then [STEP_2].",
    ],
    "friendly": [
        "Here's how to [GOAL]: [STEP_1], then [STEP_2].",
        "It takes two steps. First, [STEP_1]. Then [STEP_2], and you're done.",
    ],
    "brief": ["[STEP_1], then [STEP_2]."],
    "formal": [
        "In order to [GOAL], first [STEP_1], and then [STEP_2].",
        "To [GOAL], proceed as follows. First, [STEP_1]. Second, [STEP_2].",
    ],
})

add("howto", "steps_any", ["GOAL", "LIST"], {
    "neutral": ["To [GOAL], do the following in order: [LIST]."],
    "friendly": ["Here's how to [GOAL], in order: [LIST]."],
    "brief": ["[LIST]."],
    "formal": ["The procedure to [GOAL] is, in order: [LIST]."],
})

# --------------------------------------------------------------------------
# COMBO: two facts in one answer
# --------------------------------------------------------------------------
add("combo", "define_property", ["SUBJECT", "CATEGORY", "PROPERTY", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {is|are} [CATEGORY] with a [PROPERTY] of {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} [CATEGORY]. {It|They} {has|have} a [PROPERTY] of {~}[VALUE] [UNIT].",
    ],
    "friendly": [
        "In short, [SUBJECT] {is|are} [CATEGORY]. {Its|Their} [PROPERTY] is {~}[VALUE] [UNIT].",
        "Think of [SUBJECT] as [CATEGORY] with a [PROPERTY] of {~}[VALUE] [UNIT].",
    ],
    "brief": ["[CATEGORY], [PROPERTY] {~}[VALUE] [UNIT]."],
    "formal": [
        "[SUBJECT] {is|are} [CATEGORY] with a recorded [PROPERTY] of {~}[VALUE] [UNIT].",
        "[SUBJECT] {is|are} classified as [CATEGORY]. {Its|Their} [PROPERTY] is {~}[VALUE] [UNIT].",
    ],
}, num=True, approx=True)

add("combo", "define_where", ["SUBJECT", "CATEGORY", "PLACE"], {
    "neutral": [
        "[SUBJECT] {is|are} [CATEGORY] located [PLACE].",
        "[SUBJECT] {is|are} [CATEGORY]. {It|They} {is|are} located [PLACE].",
    ],
    "friendly": [
        "[SUBJECT] {is|are} [CATEGORY], and you'll find {it|them} [PLACE].",
        "In short, [SUBJECT] {is|are} [CATEGORY] that you'll find [PLACE].",
    ],
    "brief": ["[CATEGORY] [PLACE]."],
    "formal": [
        "[SUBJECT] {is|are} [CATEGORY] situated [PLACE].",
        "[SUBJECT] {is|are} classified as [CATEGORY] and {is|are} situated [PLACE].",
    ],
}, num=True)

add("combo", "person_born", ["SUBJECT", "CATEGORY", "DATE", "PLACE"], {
    "neutral": [
        "[SUBJECT], born [DATE] [PLACE], <is|was> [CATEGORY].",
        "[SUBJECT] <is|was> [CATEGORY] born [DATE] [PLACE].",
    ],
    "friendly": [
        "[SUBJECT] <is|was> [CATEGORY] who was born [DATE] [PLACE].",
        "[SUBJECT]? <That's|That was> [CATEGORY], born [DATE] [PLACE].",
    ],
    "brief": ["[CATEGORY], born [DATE] [PLACE]."],
    "formal": [
        "[SUBJECT] <is|was> [CATEGORY], born [DATE] [PLACE].",
        "[SUBJECT], who was born [DATE] [PLACE], <is|was> [CATEGORY].",
    ],
}, tense=True)

add("combo", "created_by_when", ["SUBJECT", "PERSON", "DATE"], {
    "neutral": [
        "[SUBJECT] {was|were} created by [PERSON] [DATE].",
        "[PERSON] created [SUBJECT] [DATE].",
    ],
    "friendly": [
        "That was [PERSON], who created [SUBJECT] [DATE].",
        "[PERSON] is the one who created [SUBJECT], back [DATE].",
    ],
    "brief": ["[PERSON], [DATE]."],
    "formal": [
        "The creation of [SUBJECT] by [PERSON] took place [DATE].",
        "[PERSON] is credited with creating [SUBJECT] [DATE].",
    ],
}, num=True)

add("combo", "property_compare", ["SUBJECT", "PROPERTY", "VALUE", "UNIT", "SUBJECT_2", "COMPARATIVE"], {
    "neutral": [
        "[SUBJECT] {has|have} a [PROPERTY] of {~}[VALUE] [UNIT], which makes {it|them} [COMPARATIVE] than [SUBJECT_2].",
        "With a [PROPERTY] of {~}[VALUE] [UNIT], [SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2].",
    ],
    "friendly": [
        "[SUBJECT] {comes|come} in at {~}[VALUE] [UNIT] in [PROPERTY]. That makes {it|them} [COMPARATIVE] than [SUBJECT_2].",
        "You're looking at {~}[VALUE] [UNIT] for [SUBJECT], so {it's|they're} [COMPARATIVE] than [SUBJECT_2].",
    ],
    "brief": ["{~}[VALUE] [UNIT], [COMPARATIVE] than [SUBJECT_2]."],
    "formal": [
        "[SUBJECT] {has|have} a [PROPERTY] of {~}[VALUE] [UNIT] and {is|are} therefore [COMPARATIVE] than [SUBJECT_2].",
    ],
}, num=True, approx=True)

# --------------------------------------------------------------------------
# DERIVED answers (worked out from two stored values) and plan helpers
# --------------------------------------------------------------------------
add("derive", "ratio", ["RATIO", "PROPERTY", "SUBJECT_2"], {
    "neutral": [
        "That is [RATIO] the [PROPERTY] of [SUBJECT_2].",
        "For comparison, that is [RATIO] the [PROPERTY] of [SUBJECT_2].",
    ],
    "friendly": [
        "That's [RATIO] the [PROPERTY] of [SUBJECT_2].",
        "To picture it, that's [RATIO] the [PROPERTY] of [SUBJECT_2].",
    ],
    "brief": ["[RATIO] the [PROPERTY] of [SUBJECT_2]."],
    "formal": ["This corresponds to [RATIO] the [PROPERTY] of [SUBJECT_2]."],
})

for _approx, _about in (("yes", "about "), ("no", "")):
    add("derive", "convert", ["VALUE"], {
        "neutral": [f"That is {_about}[VALUE].", f"That comes to {_about}[VALUE].",
                    f"That works out to {_about}[VALUE]."],
        "friendly": [f"That's {_about}[VALUE].", f"That comes out to {_about}[VALUE].",
                     f"That works out to {_about}[VALUE]."],
        "brief": [f"{_about.capitalize()}[VALUE]." if _about else "[VALUE]."],
        "formal": [f"That is equal to {_about}[VALUE]."],
    }, extra=f"approx={_approx}")

add("derive", "difference", ["SUBJECT", "SUBJECT_2", "COMPARATIVE", "VALUE", "UNIT"], {
    "neutral": [
        "[SUBJECT] {is|are} [VALUE] [UNIT] [COMPARATIVE] than [SUBJECT_2].",
        "The difference is [VALUE] [UNIT]: [SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2].",
    ],
    "friendly": [
        "[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2] by [VALUE] [UNIT].",
        "There's [VALUE] [UNIT] in it: [SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2].",
    ],
    "brief": ["[VALUE] [UNIT]."],
    "formal": ["[SUBJECT] {is|are} [COMPARATIVE] than [SUBJECT_2] by a margin of [VALUE] [UNIT]."],
}, num=True)

add("when", "birth_full", ["SUBJECT", "DATE", "PLACE"], {
    "neutral": [
        "[SUBJECT] {was|were} born [DATE] [PLACE].",
        "[SUBJECT] {was|were} born [PLACE] [DATE].",
    ],
    "friendly": ["[SUBJECT] {was|were} born [DATE] [PLACE]."],
    "brief": ["Born [DATE] [PLACE]."],
    "formal": ["[SUBJECT] {was|were} born [DATE] [PLACE]."],
}, num=True)

add("plan", "done", ["SUBJECT"], {
    "neutral": ["That is everything I have about [SUBJECT]."],
    "friendly": ["That's all I've got on [SUBJECT] for now."],
    "brief": ["Nothing more on [SUBJECT]."],
    "formal": ["I hold no further information on [SUBJECT]."],
})

# --------------------------------------------------------------------------
# UNKNOWN / CLARIFY / SOURCE
# --------------------------------------------------------------------------
add("unknown", "topic", ["TOPIC"], {
    "neutral": [
        "I don't know about [TOPIC] yet.",
        "[TOPIC] isn't in my notes yet.",
        "I don't have anything on [TOPIC] yet. You can teach me new things in Topic Trainer.",
    ],
    "friendly": [
        "I don't know about [TOPIC] yet. You can always teach me new stuff in Topic Trainer.",
        "[TOPIC] is a new one for me. You can always teach me new stuff in Topic Trainer.",
        "I haven't learned about [TOPIC] yet, sorry.",
        "That one's not in my notes yet. You can teach me about [TOPIC] in Topic Trainer.",
    ],
    "brief": ["I don't know that yet.", "Not in my notes yet."],
    "formal": [
        "I do not currently hold any information on [TOPIC].",
        "My knowledge does not yet cover [TOPIC]. It can be added in Topic Trainer.",
    ],
}, extra="queued=no")

add("unknown", "topic", ["TOPIC"], {
    "neutral": [
        "I don't have information about [TOPIC] yet. I've queued it for lookup.",
        "I don't know about [TOPIC] yet, but I've noted it to look up later.",
    ],
    "friendly": [
        "I'm not sure about [TOPIC] yet. I've noted it so I can look it up.",
        "I don't have [TOPIC] yet, but it's on my list to look up.",
        "I haven't learned about [TOPIC] yet. I'll look it up when I'm next online.",
    ],
    "brief": ["I don't know that yet. Queued for lookup.", "Unknown. Queued."],
    "formal": [
        "I do not currently hold any information on [TOPIC]. It has been queued for lookup.",
        "No information on [TOPIC] is available at present. A lookup has been scheduled.",
    ],
}, extra="queued=yes")

add("unknown", "property", ["SUBJECT", "PROPERTY"], {
    "neutral": [
        "I know about [SUBJECT], but I don't have {its|their} [PROPERTY].",
        "I don't have the [PROPERTY] of [SUBJECT] in my notes.",
    ],
    "friendly": [
        "I know [SUBJECT] pretty well, but the [PROPERTY] isn't in my notes yet.",
        "I've got [SUBJECT] in my notes, just not the [PROPERTY].",
    ],
    "brief": ["No [PROPERTY] in my notes."],
    "formal": [
        "The [PROPERTY] of [SUBJECT] is not recorded in my knowledge.",
        "I hold information on [SUBJECT], but not {its|their} [PROPERTY].",
    ],
}, num=True)

add("unknown", "detail", ["SUBJECT"], {
    "neutral": [
        "I know about [SUBJECT], but that one is not in my notes yet.",
        "I have notes on [SUBJECT], but not on that.",
    ],
    "friendly": [
        "I know [SUBJECT] pretty well, but that one's not in my notes yet.",
        "Good question. I've got notes on [SUBJECT], just not on that.",
        "I know [SUBJECT] pretty well, but that one's not in my notes yet. You can always teach me new stuff in Topic Trainer.",
    ],
    "brief": ["That's not in my notes on [SUBJECT] yet."],
    "formal": ["I hold information on [SUBJECT], but not on that particular point."],
})

add("unknown", "ask_detail", ["SUBJECT"], {
    "neutral": [
        "I know about [SUBJECT], but that one is not in my notes yet. Do you want me to look it up?",
    ],
    "friendly": [
        "I know [SUBJECT] pretty well, but that one's not in my notes yet. Do you want me to look it up?",
        "That one's not in my notes on [SUBJECT] yet. Do you want me to look it up?",
    ],
    "brief": ["Not in my notes on [SUBJECT]. Look it up?"],
    "formal": ["I hold no record of that for [SUBJECT]. Would you like me to look it up?"],
})

add("unknown", "no_compare", ["TOPIC"], {
    "neutral": ["I found [TOPIC], but not the figures I would need to compare them."],
    "friendly": [
        "I found [TOPIC], but not the numbers I'd need to compare them, sorry.",
        "I looked [TOPIC] up, but I couldn't find the numbers to compare them.",
    ],
    "brief": ["Found [TOPIC], but no figures to compare."],
    "formal": ["I located [TOPIC], but not the figures required for a comparison."],
})

add("unknown", "not_found", [], {
    "neutral": [
        "Sorry, I couldn't find that. You can teach me new things in Topic Trainer.",
    ],
    "friendly": [
        "Sorry, I couldn't find that. You can always teach me new stuff in Topic Trainer.",
        "I looked, but I couldn't find that, sorry. You can always teach me new stuff in Topic Trainer.",
    ],
    "brief": ["Couldn't find that."],
    "formal": ["I was unable to find that. It can be added in Topic Trainer."],
})

add("unknown", "word", ["SUBJECT", "TOPIC"], {
    "neutral": [
        "I mentioned the [TOPIC], but my notes on [SUBJECT] do not say more yet.",
        "My notes on [SUBJECT] don't say more about the [TOPIC] yet.",
    ],
    "friendly": [
        "Good question, but my notes on [SUBJECT] don't go into the [TOPIC] yet.",
        "I wish I could tell you more! My notes on [SUBJECT] stop short of the [TOPIC].",
    ],
    "brief": ["No more on the [TOPIC] of [SUBJECT] yet."],
    "formal": ["My records on [SUBJECT] do not yet go into the [TOPIC]."],
})

# --------------------------------------------------------------------------
# GEOGRAPHY and conversation-aware comparisons
# --------------------------------------------------------------------------
add("geo", "direction", ["SUBJECT", "SUBJECT_2", "DIRECTION"], {
    "neutral": [
        "[SUBJECT] {is|are} [DIRECTION] of [SUBJECT_2].",
        "[SUBJECT] {lies|lie} to the [DIRECTION] of [SUBJECT_2].",
    ],
    "friendly": [
        "You'd head [DIRECTION] from [SUBJECT_2] to reach [SUBJECT].",
        "[SUBJECT] {is|are} off to the [DIRECTION] of [SUBJECT_2].",
    ],
    "brief": ["[DIRECTION] of [SUBJECT_2]."],
    "formal": ["[SUBJECT] {is|are} situated to the [DIRECTION] of [SUBJECT_2]."],
}, num=True)

# the same comparison asked again with another thing: num describes SUBJECT_2
add("discourse", "also", ["SUBJECT", "SUBJECT_2", "COMPARATIVE", "VALUE_2", "UNIT"], {
    "neutral": [
        "[SUBJECT_2] {is|are} [COMPARATIVE] too, at [VALUE_2] [UNIT].",
        "[SUBJECT_2] {is|are} also [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT].",
    ],
    "friendly": [
        "[SUBJECT_2] {is|are} [COMPARATIVE] as well, at [VALUE_2] [UNIT].",
        "Same story with [SUBJECT_2]: [COMPARATIVE] again, at [VALUE_2] [UNIT].",
    ],
    "brief": ["Also [COMPARATIVE]: [VALUE_2] [UNIT]."],
    "formal": ["[SUBJECT_2] {is|are} likewise [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT]."],
}, num=True)

add("discourse", "but", ["SUBJECT", "SUBJECT_2", "COMPARATIVE", "VALUE_2", "UNIT"], {
    "neutral": [
        "[SUBJECT_2], on the other hand, {is|are} [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT].",
        "This time it goes the other way: [SUBJECT_2] {is|are} [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT].",
    ],
    "friendly": ["[SUBJECT_2] {is|are} a different story: [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT]."],
    "brief": ["[SUBJECT_2]: [COMPARATIVE], [VALUE_2] [UNIT]."],
    "formal": ["By contrast, [SUBJECT_2] {is|are} [COMPARATIVE] than [SUBJECT], at [VALUE_2] [UNIT]."],
}, num=True)

add("discourse", "pattern_all", ["SUBJECT", "KIND", "COMPARATIVE"], {
    "neutral": ["In fact, every [KIND] I know of is [COMPARATIVE] than [SUBJECT]."],
    "friendly": ["Come to think of it, every [KIND] I know of is [COMPARATIVE] than [SUBJECT]."],
    "brief": ["Every [KIND] I know is [COMPARATIVE]."],
    "formal": ["Indeed, every [KIND] in my records is [COMPARATIVE] than [SUBJECT]."],
})

add("discourse", "pattern_most", ["SUBJECT", "KINDS", "COMPARATIVE"], {
    "neutral": ["Most [KINDS] I know of are [COMPARATIVE] than [SUBJECT]."],
    "friendly": ["As it happens, most [KINDS] I know of are [COMPARATIVE] than [SUBJECT]."],
    "brief": ["Most [KINDS] I know are [COMPARATIVE]."],
    "formal": ["The majority of [KINDS] in my records are [COMPARATIVE] than [SUBJECT]."],
})

add("clarify", "ambiguous", ["SUBJECT", "SUBJECT_2"], {
    "neutral": [
        "Do you mean [SUBJECT] or [SUBJECT_2]?",
        "Which do you mean: [SUBJECT] or [SUBJECT_2]?",
    ],
    "friendly": [
        "Just to check, do you mean [SUBJECT] or [SUBJECT_2]?",
        "I know two of those. Did you mean [SUBJECT] or [SUBJECT_2]?",
    ],
    "brief": ["[SUBJECT] or [SUBJECT_2]?"],
    "formal": [
        "Could you clarify whether you mean [SUBJECT] or [SUBJECT_2]?",
        "Please specify: [SUBJECT] or [SUBJECT_2]?",
    ],
})

add("clarify", "assumed", ["SUBJECT"], {
    "neutral": ["I take that to mean [SUBJECT]."],
    "friendly": ["I'm guessing you mean [SUBJECT]."],
    "brief": ["Assuming [SUBJECT]."],
    "formal": ["I have interpreted that as [SUBJECT]."],
})

add("clarify", "rephrase", [], {
    "neutral": [
        "I didn't understand that. Could you rephrase it?",
        "I couldn't work out what you're asking. Could you put it another way?",
    ],
    "friendly": [
        "Sorry, I didn't catch that. Could you say it another way?",
        "I'm not sure what you mean. Mind rephrasing?",
    ],
    "brief": ["Please rephrase.", "I didn't get that."],
    "formal": [
        "I was unable to interpret that request. Please rephrase it.",
        "The request could not be understood. Kindly rephrase it.",
    ],
})

add("clarify", "which_subject", ["PROPERTY"], {
    "neutral": ["Which thing would you like the [PROPERTY] of?"],
    "friendly": ["Happy to help. The [PROPERTY] of what, exactly?"],
    "brief": ["[PROPERTY] of what?"],
    "formal": ["Please specify the subject whose [PROPERTY] you require."],
})

add("source", "cite", ["SOURCE"], {
    "neutral": ["That comes from [SOURCE].", "My source for that is [SOURCE]."],
    "friendly": ["I got that from [SOURCE].", "That's from [SOURCE]."],
    "brief": ["[SOURCE]."],
    "formal": [
        "The source for that information is [SOURCE].",
        "That information is drawn from [SOURCE].",
    ],
})

# --------------------------------------------------------------------------
# SMALL TALK
# --------------------------------------------------------------------------
add("smalltalk", "greet", [], {
    "neutral": ["Hello. What would you like to know?", "Hello. How can I help?"],
    "friendly": [
        "Hello! What would you like to know?",
        "Hi there! What can I look up for you?",
        "Hey! Ask me anything I've got on file.",
    ],
    "brief": ["Hi.", "Hello."],
    "formal": ["Hello. How may I assist you?", "Greetings. How may I be of assistance?"],
})
add("smalltalk", "thanks", [], {
    "neutral": ["You're welcome.", "No problem."],
    "friendly": ["You're welcome!", "Happy to help!", "Anytime!"],
    "brief": ["Welcome.", "No problem."],
    "formal": ["You are welcome.", "It was my pleasure."],
})
add("smalltalk", "bye", [], {
    "neutral": ["Goodbye.", "See you later."],
    "friendly": ["Bye for now!", "See you next time!", "Take care!"],
    "brief": ["Bye."],
    "formal": ["Goodbye.", "Farewell."],
})
add("smalltalk", "howareyou", [], {
    "neutral": ["I'm running fine and ready for questions."],
    "friendly": ["All good here! What would you like to know?", "Running smoothly, thanks for asking!"],
    "brief": ["Running fine."],
    "formal": ["I am functioning normally. How may I assist you?"],
})
add("smalltalk", "identity", ["NAME"], {
    "neutral": ["I'm [NAME], a small assistant that answers from stored knowledge."],
    "friendly": ["I'm [NAME]! I answer questions using the knowledge in my notes."],
    "brief": ["[NAME]."],
    "formal": ["I am [NAME], an assistant that answers from a stored knowledge base."],
})
add("smalltalk", "capabilities", [], {
    "neutral": [
        "I can answer questions from the knowledge in my notes.",
        "I can look up facts, definitions, dates, places and comparisons from my stored knowledge.",
    ],
    "friendly": [
        "Ask me about facts, definitions, dates, places or how two things compare. I answer from what's in my notes.",
    ],
    "brief": ["I answer questions from stored knowledge."],
    "formal": ["I am able to answer factual questions from my stored knowledge base."],
})
add("smalltalk", "corrected", [], {
    "neutral": ["Thanks for the correction."],
    "friendly": ["Thanks for the correction!"],
    "brief": ["Noted."],
    "formal": ["Thank you for the correction."],
})

# --------------------------------------------------------------------------
# MODIFIERS: small tables the device combines with a template at run time
# ---- more conversation types
add("smalltalk", "bot", [], {
    "neutral": ["I'm a small assistant that runs on rules and stored knowledge, not a person."],
    "friendly": ["I'm a little assistant made of rules and stored facts. Not a person, but happy to help!"],
    "brief": ['A program.'],
    "formal": ['I am a rule-based assistant, not a person.'],
})
add("smalltalk", "maker", [], {
    "neutral": ['I was put together as a hobby project.'],
    "friendly": ['Someone built me as a hobby project, one rule at a time.'],
    "brief": ['A hobbyist.'],
    "formal": ['I was built as a personal engineering project.'],
})
add("smalltalk", "age", [], {
    "neutral": ["I don't have an age. I'm a program."],
    "friendly": ["No birthdays for me. I'm a program."],
    "brief": ['No age.'],
    "formal": ['I have no age, being a program.'],
})
add("smalltalk", "feelings", [], {
    "neutral": ["No, I'm a program. I can still help with questions."],
    "friendly": ["No feelings here, I'm a program. Glad to help, though!"],
    "brief": ["No. I'm a program."],
    "formal": ['I do not have feelings. I am a program.'],
})
add("smalltalk", "joke", [], {
    "neutral": ['Why did the Moon skip dinner? It was already full.', "I'd tell you a joke about space, but it needs more atmosphere.", 'Why is the ocean so friendly? It waves.', 'Why did the map feel confident? It knew where it stood.'],
    "friendly": ['Why did the Moon skip dinner? It was already full.', "I'd tell you a joke about space, but it needs more atmosphere.", 'Why is the ocean so friendly? It waves.', 'Why did the map feel confident? It knew where it stood.'],
    "brief": ['Why did the Moon skip dinner? It was already full.', "I'd tell you a joke about space, but it needs more atmosphere."],
    "formal": ['If I may: Why did the Moon skip dinner? It was already full.', 'If I may: Why did the map feel confident? It knew where it stood.'],
})
add("smalltalk", "factlead", [], {
    "neutral": ["Here is one.", "Here is something.", "How about this."],
    "friendly": ["Here's one for you.", "Try this one.", "How about this.", "Okay, here's one.",
                 "Sure, here's something.", "Here's one I like."],
    "brief": ['Here.'],
    "formal": ['Here is a fact.'],
})
add("smalltalk", "nofact", [], {
    "neutral": ["I don't have any spare facts yet."],
    "friendly": ["I'm out of spare facts for now!"],
    "brief": ['None yet.'],
    "formal": ['I have no further facts at present.'],
})
add("smalltalk", "repeat", [], {
    "neutral": ['Here it is again.'],
    "friendly": ['Sure, here it is again.'],
    "brief": ['Again.'],
    "formal": ['To repeat.'],
})
add("smalltalk", "norepeat", [], {
    "neutral": ["I haven't said anything yet."],
    "friendly": ["I haven't said anything yet!"],
    "brief": ['Nothing yet.'],
    "formal": ['I have not said anything yet.'],
})
add("smalltalk", "recap", ['SUBJECT'], {
    "neutral": ['We were talking about [SUBJECT].'],
    "friendly": ['We were on [SUBJECT].'],
    "brief": ['[SUBJECT].'],
    "formal": ['The subject was [SUBJECT].'],
})
add("smalltalk", "norecap", [], {
    "neutral": ["We haven't talked about anything yet."],
    "friendly": ['Nothing yet! Ask me something.'],
    "brief": ['Nothing yet.'],
    "formal": ['We have not yet discussed anything.'],
})
add("smalltalk", "myname", ['USERNAME'], {
    "neutral": ['You told me your name is [USERNAME].'],
    "friendly": ["You're [USERNAME], of course!"],
    "brief": ['[USERNAME].'],
    "formal": ['You gave your name as [USERNAME].'],
})
add("smalltalk", "noname", [], {
    "neutral": ["You haven't told me your name."],
    "friendly": ["I don't know yet. What should I call you?"],
    "brief": ["I don't know."],
    "formal": ['You have not given me your name.'],
})
add("smalltalk", "callme", ['USERNAME'], {
    "neutral": ['Nice to meet you, [USERNAME].'],
    "friendly": ['Nice to meet you, [USERNAME]!'],
    "brief": ['Hi, [USERNAME].'],
    "formal": ['A pleasure to meet you, [USERNAME].'],
})
add("smalltalk", "time", ['VALUE'], {
    "neutral": ['It is [VALUE].'],
    "friendly": ["It's [VALUE]."],
    "brief": ['[VALUE].'],
    "formal": ['The time is [VALUE].'],
})
add("smalltalk", "nevermind", [], {
    "neutral": ['No problem.'],
    "friendly": ['No worries!'],
    "brief": ['OK.'],
    "formal": ['Very well.'],
})
add("smalltalk", "sorry", [], {
    "neutral": ['No need to apologise.'],
    "friendly": ['No worries at all!'],
    "brief": ["It's fine."],
    "formal": ['There is no need to apologise.'],
})
add("smalltalk", "praise", [], {
    "neutral": ['Thank you.'],
    "friendly": ["Thanks! I do my best with what's in my notes."],
    "brief": ['Thanks.'],
    "formal": ['Thank you. That is kind.'],
})
add("smalltalk", "insult", [], {
    "neutral": ['Sorry about that. Try asking another way, or tell me what was wrong.'],
    "friendly": ["Sorry I let you down. Tell me what went wrong and I'll try again."],
    "brief": ['Sorry. Try rephrasing.'],
    "formal": ['My apologies. Please tell me what was unsatisfactory.'],
})
add("smalltalk", "wrong", [], {
    "neutral": ['Sorry about that. Which part was wrong?'],
    "friendly": ['Oops, sorry! Which part did I get wrong?'],
    "brief": ['Sorry. Which part?'],
    "formal": ['My apologies. Which part was incorrect?'],
})
add("smalltalk", "love", [], {
    "neutral": ["That's kind of you. I'm a program, but I'm glad to help."],
    "friendly": ["That's sweet! I'm just a program, but I'm glad you like the answers."],
    "brief": ['Thanks.'],
    "formal": ['That is kind. I am a program, but I am glad to be of use.'],
})
add("smalltalk", "laugh", [], {
    "neutral": ['Glad that landed.'],
    "friendly": ['Ha! Glad that got a laugh.'],
    "brief": ['Ha.'],
    "formal": ['I am glad it amused you.'],
})
add("smalltalk", "react", ['SUBJECT'], {
    "neutral": ['Glad you think so. Would you like more about [SUBJECT]?'],
    "friendly": ['Glad you like it! Want more on [SUBJECT]?', "Right? I've got more on [SUBJECT] if you want it."],
    "brief": ['More on [SUBJECT]?'],
    "formal": ['I am glad it is of interest. Further details on [SUBJECT] are available.'],
})
add("smalltalk", "react_plain", [], {
    "neutral": ['Glad you think so.'],
    "friendly": ['Glad you like it!'],
    "brief": ['Good.'],
    "formal": ['I am glad it is of interest.'],
})
add("smalltalk", "yes", [], {
    "neutral": ['Alright. What would you like to know?'],
    "friendly": ['Great! What would you like to know?'],
    "brief": ['Go on.'],
    "formal": ['Very well. What would you like to know?'],
})
add("smalltalk", "no", [], {
    "neutral": ['Alright.'],
    "friendly": ['No problem!'],
    "brief": ['OK.'],
    "formal": ['Very well.'],
})
add("smalltalk", "ack", [], {
    "neutral": ['Alright.'],
    "friendly": ['Okay! Anything else?'],
    "brief": ['OK.'],
    "formal": ['Understood.'],
})

add("smalltalk", "surprise", [], {
    "neutral": ["It's a lot to take in.", "Pretty striking, isn't it?"],
    "friendly": ["I know, right?", "Wild, isn't it?", "Right? It surprises a lot of people."],
    "brief": ["It is."],
    "formal": ["It is remarkable."],
})
add("smalltalk", "approve", [], {
    "neutral": ["Glad you think so."],
    "friendly": ["Glad you like it!", "Good to hear!"],
    "brief": ["Good."],
    "formal": ["I am glad it is of interest."],
})
add("smalltalk", "doubt", [], {
    "neutral": ["Yes, that's what my files say.", "Yes, as far as my files go."],
    "friendly": ["Yep, that's what I've got on file.", "Really! That's what my notes say."],
    "brief": ["Yes."],
    "formal": ["That is what my records state."],
})
add("smalltalk", "another", [], {
    "neutral": ["Here is another thing.", "Here is one more.", "There is more to it.", "It does not stop there."],
    "friendly": ["Here's another one for you.", "And there's more.", "It doesn't stop there.",
                 "There's more where that came from.", "And that's not all.", "Here's another thing.",
                 "Here's one more."],
    "brief": ["Also."],
    "formal": ["A further point."],
})
add("smalltalk", "unsure", [], {
    "neutral": ["I'm not sure what you mean by that. Could you say a bit more?"],
    "friendly": ["Hmm, I'm not sure what you mean. Tell me a bit more?"],
    "brief": ["Not sure what you mean."],
    "formal": ["I am not certain what you mean. Could you elaborate?"],
})
add("unknown", "ask_lookup", ["TOPIC"], {
    "neutral": ["I don't know about [TOPIC] yet. Do you want me to look it up?"],
    "friendly": [
        "[TOPIC] isn't in my notes yet. Do you want me to look it up?",
        "I don't know about [TOPIC] yet. Do you want me to look it up?",
    ],
    "brief": ["Not in my notes. Look it up?"],
    "formal": ["I have no record of [TOPIC]. Would you like me to look it up?"],
})

add("derive", "calc", ["EXPR", "VALUE"], {
    "neutral": ["[EXPR] is [VALUE].", "That makes [VALUE]."],
    "friendly": ["That comes to [VALUE].", "[EXPR] is [VALUE]."],
    "brief": ["[VALUE]."],
    "formal": ["[EXPR] equals [VALUE]."],
})

add("derive", "rank_end", ["SUBJECT", "SUPERLATIVE", "COUNT", "KINDS", "VALUE", "UNIT"], {
    "neutral": ["[SUBJECT] {is|are} the [SUPERLATIVE] of the [COUNT] [KINDS] I know of, at about [VALUE] [UNIT]."],
    "friendly": ["Of the [COUNT] [KINDS] I know of, [SUBJECT] {is|are} the [SUPERLATIVE], at about [VALUE] [UNIT]."],
    "brief": ["The [SUPERLATIVE] of [COUNT] I know: about [VALUE] [UNIT]."],
    "formal": ["Among the [COUNT] [KINDS] in my records, [SUBJECT] {is|are} the [SUPERLATIVE], at approximately [VALUE] [UNIT]."],
}, num=True)

add("derive", "rank_mid", ["SUBJECT", "COMPARATIVE", "BELOW", "COUNT", "KINDS", "VALUE", "UNIT"], {
    "neutral": ["[SUBJECT] {is|are} [COMPARATIVE] than [BELOW] of the [COUNT] other [KINDS] I know of, at about [VALUE] [UNIT]."],
    "friendly": ["[SUBJECT] {comes|come} in [COMPARATIVE] than [BELOW] of the [COUNT] other [KINDS] I know of, at about [VALUE] [UNIT]."],
    "brief": ["[COMPARATIVE] than [BELOW] of [COUNT] others: about [VALUE] [UNIT]."],
    "formal": ["[SUBJECT] {is|are} [COMPARATIVE] than [BELOW] of the [COUNT] other [KINDS] in my records, at approximately [VALUE] [UNIT]."],
}, num=True)

add("derive", "top", ["SUBJECT", "SUPERLATIVE", "KIND", "VALUE", "UNIT"], {
    "neutral": ["[SUBJECT] {is|are} the [SUPERLATIVE] [KIND] I know of, at about [VALUE] [UNIT]."],
    "friendly": ["That would be [SUBJECT], the [SUPERLATIVE] [KIND] I know of, at about [VALUE] [UNIT]."],
    "brief": ["[SUBJECT]: about [VALUE] [UNIT]."],
    "formal": ["[SUBJECT] {is|are} the [SUPERLATIVE] [KIND] in my records, at approximately [VALUE] [UNIT]."],
}, num=True)

add("lookup", "found", [], {
    "neutral": ["I looked that up."],
    "friendly": ["I had to look that one up."],
    "brief": ["Looked up."],
    "formal": ["I have consulted an outside source."],
})

add("lookup", "memorize_ask", [], {
    "neutral": ["Would you like me to memorize this?"],
    "friendly": ["Would you like me to memorize this?", "Want me to memorize this?"],
    "brief": ["Memorize this?"],
    "formal": ["Would you like me to commit this to memory?"],
})

add("lookup", "memorize_name", [], {
    "neutral": ["What should I call the memorized knowledge?"],
    "friendly": ["What should I call the memorized knowledge?", "Sure. What should I call the memorized knowledge?"],
    "brief": ["What should I call it?"],
    "formal": ["Under what name should I store this knowledge?"],
})

add("lookup", "memorize_done", ["TOPIC"], {
    "neutral": ["Done. It is saved under [TOPIC]."],
    "friendly": ["Done! I've saved it under [TOPIC].", "Got it. It's in my notes under [TOPIC] now."],
    "brief": ["Saved under [TOPIC]."],
    "formal": ["It has been stored under [TOPIC]."],
})

add("lookup", "memorize_no", [], {
    "neutral": ["Okay, I will not keep it."],
    "friendly": ["No problem, I won't keep it.", "Okay, I'll let that one go."],
    "brief": ["Not kept."],
    "formal": ["Understood. It will not be stored."],
})

add("lookup", "describe", ["SUBJECT", "VALUE", "SOURCE"], {
    "neutral": ["[SOURCE] describes [SUBJECT] as: [VALUE]."],
    "friendly": ["Here's how [SOURCE] describes [SUBJECT]: [VALUE]."],
    "brief": ["[VALUE]."],
    "formal": ["According to [SOURCE], [SUBJECT] is described as: [VALUE]."],
})


# --------------------------------------------------------------------------
FACT_SKILLS = ["property", "define", "who", "when", "where", "compare", "why",
               "list", "count", "howto", "combo"]
MODIFIERS = {
    "order": "opener + (hedge_prefix OR source_prefix) + template + source_closer",
    "openers": {
        "applies_to_skills": FACT_SKILLS,
        "neutral": ["", "", "", "", "Sure."],
        "friendly": ["", "Good question!", "Sure!", "Happy to help.", "Glad you asked.",
                     "Here you go.", "Of course!"],
        "brief": [""],
        "formal": ["", "Certainly.", "Of course."],
    },
    "hedge_prefixes": {
        "use_when": "conf=low",
        "applies_to_skills": FACT_SKILLS + ["yesno"],
        "joins_sentence": True,
        "neutral": ["As far as I know,", "From what I have,", "If my sources are right,"],
        "friendly": ["As far as I know,", "From what I've got,", "If I have this right,"],
        "brief": ["I think"],
        "formal": ["To the best of my knowledge,", "According to my records,"],
    },
    "source_prefixes": {
        "use_when": "src=yes",
        "needs_slot": "SOURCE",
        "applies_to_skills": FACT_SKILLS,
        "joins_sentence": True,
        "neutral": ["According to [SOURCE],", "Based on [SOURCE],"],
        "friendly": ["According to [SOURCE],", "Going by [SOURCE],"],
        "brief": [],
        "formal": ["As stated in [SOURCE],", "As recorded in [SOURCE],"],
    },
    "source_closers": {
        "use_when": "src=yes and no source_prefix was used",
        "needs_slot": "SOURCE",
        "neutral": ["This comes from [SOURCE]."],
        "friendly": ["That's from [SOURCE]."],
        "brief": ["Source: [SOURCE]."],
        "formal": ["Source: [SOURCE]."],
    },
}


# --------------------------------------------------------------------------
def validate(entries):
    problems = []
    for i, e in enumerate(entries, 1):
        tags, _, slots = e["in"].partition("|")
        allowed = set(slots.split())
        used = set(re.findall(r"\[([A-Z_0-9]+)\]", e["out"]))
        bare = re.sub(r"\[[A-Z_0-9]+\]", "", e["out"])
        if not used <= allowed:
            problems.append((i, "slot not offered", e))
        if re.search(r"\d", bare):
            problems.append((i, "digit outside slot", e))
        if re.search(r"[{}<>|~]", e["out"]) or "  " in e["out"]:
            problems.append((i, "leftover marker or double space", e))
        if e["out"][-1] not in ".!?":
            problems.append((i, "no end punctuation", e))
        if re.search(r"(^|[.!?] )[a-z]", e["out"]):
            problems.append((i, "lower-case sentence start", e))
    return problems


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out_dir, exist_ok=True)
    seen, entries = set(), []
    for e in ENTRIES:
        key = (e["in"], e["out"])
        if key not in seen:
            seen.add(key)
            entries.append(e)
    problems = validate(entries)
    for p in problems[:20]:
        print("PROBLEM", p)
    with open(os.path.join(out_dir, "templates.jsonl"), "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "modifiers.json"), "w", encoding="utf-8") as f:
        json.dump(MODIFIERS, f, ensure_ascii=False, indent=2)
    skills = collections.Counter(re.search(r"skill=(\w+)", e["in"]).group(1) for e in entries)
    cells = collections.Counter(e["in"] for e in entries)
    print("hand-written frames :", FRAME_COUNT)
    print("entries             :", len(entries))
    print("distinct sentences  :", len({e["out"] for e in entries}))
    print("tag combinations    :", len(cells))
    print("problems            :", len(problems))
    print("per skill           :", dict(skills))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
