"""Run python Lightseekers/import_backup.py PATH with a Lightseekers backup.

PATH must contain cards.json (original search response), cards/<first SKU>.jpg,
logo.png, card-back.jpg and rules.pdf. Publish the imported files and cgs.json
together on master so the raw GitHub URLs resolve.
"""

import argparse
import json
from pathlib import Path
import re
import shutil


def import_backup(source, destination):
    config_path = destination / "cgs.json"
    config = json.loads(config_path.read_bytes())
    base = config["autoUpdateUrl"].rsplit("/", 1)[0]
    data = json.loads((source / "cards.json").read_bytes())["hits"]
    cards = data["hits"]
    total = data.get("total", len(cards))
    if isinstance(total, dict):
        total = total["value"]
    if not cards or len(cards) != total:
        raise ValueError(f"Expected a complete catalog, found {len(cards)} of {total}")

    jpg = b"\xff\xd8\xff"
    assets = {"logo.png": b"\x89PNG\r\n\x1a\n", "card-back.jpg": jpg, "rules.pdf": b"%PDF-"}
    for hit in cards:
        card = hit["_source"]
        sku = str(card["skus"][0]["id"])
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", sku) or not card["name"] or card["id"] is None:
            raise ValueError(f"Invalid card record for SKU {sku!r}")
        assets[f"cards/{sku}.jpg"] = jpg

    # Check every referenced file before replacing any existing backup.
    for name, signature in assets.items():
        with (source / name).open("rb") as asset:
            if asset.read(len(signature)) != signature:
                raise ValueError(f"Unexpected file format for {name}")

    (destination / "cards").mkdir(exist_ok=True)
    for name in ["cards.json", *assets]:
        shutil.copyfile(source / name, destination / name)

    config.pop("allCardsUrlPostBodyContent", None)
    config.update(
        allCardsUrl=f"{base}/cards.json",
        bannerImageFileType="png",
        bannerImageUrl=f"{base}/logo.png",
        cardBackImageUrl=f"{base}/card-back.jpg",
        cardImageUrl=base + "/cards/{_source.skus[0].id}.{cardImageFileType}",
        rulesUrl=f"{base}/rules.pdf",
    )
    config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Imported {len(cards)} cards into {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    import_backup(parser.parse_args().backup, Path(__file__).resolve().parent)
