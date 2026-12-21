"""Check agentSkill combinations on complete resources without fetching provider URLs."""
import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://openagrinet.github.io/network-specs/"


def main():
    registry = Registry()
    for path in ROOT.glob("schema/*/v0.2/attributes.yaml"):
        registry = registry.with_resource(
            BASE + path.relative_to(ROOT).as_posix(),
            Resource.from_contents(yaml.safe_load(path.read_text()), default_specification=DRAFT202012),
        )

    descriptor = ROOT / "scripts/fixtures/beckn/Descriptor-v2.1.yaml"
    registry = registry.with_resource(
        "https://schema.beckn.io/Descriptor/v2.1/attributes.yaml",
        Resource.from_contents(yaml.safe_load(descriptor.read_text()), default_specification=DRAFT202012),
    )
    aif = ROOT / "api/external/aif"
    catalog = json.loads((aif / "catalog.json").read_text())
    resources = [r["resourceAttributes"] for r in catalog["message"]["catalogs"][0]["resources"]]
    raw = "https://raw.githubusercontent.com/OpenAgriNet/network-specs/main/"
    languages = set("as bn en gu hi kn mai ml mr or pa ta te".split())
    for attrs in resources:
        instructions = attrs["agentSkill"]["instructions"]
        assert set(instructions) == languages
        assert all(entry["text"].strip() for entry in instructions.values())
    mandi = ROOT / "api/external/agmarknet"
    selection_doc = mandi / "market-prices/v0.2/selection.md"
    assert selection_doc.read_text().strip()
    markets = json.loads((mandi / "catalog.json").read_text())["message"]["catalogs"]
    selected = next(r["resourceAttributes"] for c in markets for r in c["resources"]
                    if r["descriptor"]["code"] == "agmarknet-market-prices")
    assert selected["agentSkill"]["url"] == raw + selection_doc.relative_to(ROOT).as_posix()
    english = selected["agentSkill"]["instructions"]["en"]
    assert set(english) == {"text"} and english["text"].strip()
    resources.append(selected)
    for pack, example in (("AgricultureResource", "general-agriculture"),
                          ("AgricultureAdvisory", "applicability-cotton-sowing-window")):
        resources.append(json.loads((ROOT / f"schema/{pack}/v0.2/examples/{example}.json").read_text()))

    for attrs in resources:
        name = attrs["@type"].split(":")[-1]
        ref = f"{BASE}schema/{name}/v0.2/attributes.yaml#/components/schemas/{name}"
        validator = Draft202012Validator({"$ref": ref}, registry=registry, format_checker=FormatChecker())
        validator.validate(attrs)
        validator.validate({k: v for k, v in attrs.items() if k != "agentSkill"})
        inline = {"text": "# Lookup\nAsk for the crop."}
        link = {"url": "https://example.org/skill.md"}
        selection = {"text": "Use for crop lookups."}
        validator.validate({**attrs, "agentSkill": selection})
        validator.validate({**attrs, "agentSkill": {**selection, **link}})
        for entry in (inline, link, {**inline, **link}):
            skill = {**selection, "instructions": {"hi-IN": entry, "en": inline}}
            validator.validate({**attrs, "agentSkill": skill})
        for invalid in (None, "bare string", [], {}, {"text": "  "}, link, {**link, "text": ""},
                        {**selection, "url": "http://example.org"}, {**selection, "url": "relative.md"},
                        {"instructions": {"en": inline}}, {**selection, "extra": True}):
            assert not validator.is_valid({**attrs, "agentSkill": invalid}), (name, invalid)
        for invalid in ({}, [], {"hi_IN": inline}, {"en": {}}, {"en": "bare"},
                        {"en": {"extra": True}}, {"en": {"text": " "}}, {"en": {"url": "http://example.org"}},
                        {"en": {"url": "relative.md"}}, {"en": {**link, "extra": True}}):
            skill = {**selection, "instructions": invalid}
            assert not validator.is_valid({**attrs, "agentSkill": skill}), (name, invalid)
    print(f"Checked inline, hosted, combined, absent and invalid skills on {len(resources)} resources.")


if __name__ == "__main__":
    main()
