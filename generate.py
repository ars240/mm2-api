import json
import os
import sys

import scraper

PATH = "data.json"

# start from the last good file, so a page that fails to load never removes its items
old = {"items": []}
if os.path.exists(PATH):
    with open(PATH, encoding="utf-8") as f:
        old = json.load(f)
old_items = old["items"]
for item in old_items:
    if item["category"] in scraper.cached_data:
        scraper.cached_data[item["category"]].append(item)

failed = scraper.update_all_data()
items = scraper.get_all_items()



def key(item):
    return item["category"], item["name"], item["image"].rsplit("/", 1)[-1]


old_values = {key(i): i["value"] for i in old_items}
for item in items:
    before = old_values.get(key(item))
    if before is None:
        print(f"new: {item['name']} = {item['value']}")
    elif before != item["value"]:
        print(f"changed: {item['name']} {before} -> {item['value']}")

updated = scraper.get_updated() or old.get("updated")
with open(PATH, "w", encoding="utf-8") as f:
    json.dump({"updated": updated, "items": items}, f, ensure_ascii=False)

print(f"Site values from {updated}")
print(f"Wrote {len(items)} items, {sum(i.get('worth') is None for i in items)} without a number")
if failed:
    print("Kept old values for: " + ", ".join(failed))
if len(failed) == len(scraper.CATEGORIES):
    sys.exit("Every page failed, the site is down or its layout changed")
