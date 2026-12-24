#!/usr/bin/env python3
"""Rebuild index.json, the Graph Dev add-on list that Blender checks for updates.

Run this after publishing a new release on GitHub, then commit and push:
    python3 update_index.py <add-on zip> <add-on zip> ...

Give the install ZIP of every add-on in ADDONS. Each ZIP must be identical to the
one in that add-on's latest GitHub release; Blender downloads it from there.
"""
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote

OWNER = "graph-development"
INDEX_URL = "https://graph-development.github.io/blender-addon-updates/index.json"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
ADDONS = {  # extension id: GitHub repository
    "motion_forge": "Mograph-Gen",
    "cadence": "Modeling-Gen",
    "materials_gen": "Material-Gen",
    "lens_gen": "Camera-Gen",
    "light_gen": "Light-Gen",
    "smart_tabs": "Smart-Tabs",
    "light_data_extractor_blender": "Light-Data-Extractor",
}
HERE = os.path.dirname(os.path.abspath(__file__))


def main(zips):
    with tempfile.TemporaryDirectory() as tmp:
        for path in zips:
            shutil.copy(path, tmp)
        subprocess.run([BLENDER, "--factory-startup", "--command", "extension", "server-generate",
                        "--repo-dir", tmp], check=True, stdout=subprocess.DEVNULL)
        with open(os.path.join(tmp, "index.json"), encoding="utf-8") as f:
            index = json.load(f)

    ids = sorted(item["id"] for item in index["data"])
    if ids != sorted(ADDONS):
        sys.exit(f"Expected one ZIP each for {sorted(ADDONS)}, got {ids}")

    for item in index["data"]:
        repo = ADDONS[item["id"]]
        release = json.loads(subprocess.run(
            ["gh", "api", f"repos/{OWNER}/{repo}/releases/latest"], check=True, capture_output=True).stdout)
        asset = next((a for a in release["assets"] if a["digest"] == item["archive_hash"]), None)
        if not asset:
            sys.exit(f"{item['name']}: this ZIP is not in the latest GitHub release of {repo}")
        item["archive_url"] = asset["browser_download_url"]
        item.setdefault("website", f"https://github.com/{OWNER}/{repo}")

    index["data"].sort(key=lambda item: list(ADDONS).index(item["id"]))
    with open(os.path.join(HERE, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)
        f.write("\n")

    rows = []
    for item in index["data"]:
        e = {k: html.escape(str(item[k])) for k in ("name", "tagline", "version", "website")}
        drag = html.escape(f"{item['archive_url']}?repository={quote(INDEX_URL, safe='')}"
                           f"&blender_version_min={item['blender_version_min']}")
        rows.append(f'<li><h3>{e["name"]} <small>{e["version"]}</small></h3><p>{e["tagline"]}.</p>'
                    f'<p><a class="drag" href="{drag}">Drag into Blender</a> '
                    f'<a href="{e["website"]}">About this add-on</a></p></li>')
    with open(os.path.join(HERE, "page_template.html"), encoding="utf-8") as f:
        page = f.read().replace("{{ADDONS}}", "\n".join(rows)).replace("{{INDEX_URL}}", INDEX_URL)
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print("Updated:", ", ".join(f"{i['name']} {i['version']}" for i in index["data"]))


if __name__ == "__main__":
    main(sys.argv[1:])
