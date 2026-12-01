#!/usr/bin/env python3
from stepup.core.api import static
from stepup.data.api import check_inventory

static("data.txt", "inventory.jsonl")
check_inventory("inventory.jsonl")
