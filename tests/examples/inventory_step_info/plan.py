#!/usr/bin/env python3
from stepup.core.api import call, static
from stepup.data.api import make_inventory

static("work/generate.py")
call("./generate.py", "plan", planning=True, workdir="work/", out="../gen-info.json")
make_inventory(
    "inventory.jsonl",
    paths_info_inp="gen-info.json",
    paths_info_out="gen-info.json",
    exclude="**/*.py",
)
