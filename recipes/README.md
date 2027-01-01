# Clonker 20000 Recipes

[Browse Recipes](https://djacobson.github.io/clonker-20000/) opens an independent
static library. The two Config v5 examples cover Roku, Denon and LG together,
and LG webOS over WS and WSS. Both use two rooms and leave the third unconfigured.

In CONFIG, open Browse Recipes, select an example, preview it and download JSON.
Return to the editor and choose **Import JSON...**. Confirming replaces the
whole draft, including unsaved edits. It retains the loaded revision and
neither issues commands nor saves. Save a private backup first.

Replace all documentation addresses (192.0.2.0/24), including Wake-on-LAN
broadcasts, and every synthetic MAC (02:00:00:00:00:00). Set the correct
endpoints before pairing LG devices or replacing PASTE_OR_PAIR_CLIENT_KEY_HERE
privately. Review ports, commands, delays and assignments. Only explicitly
save when ready to activate the configuration with writable storage in CONFIG.

## Maintaining the library

Keep only reviewed public files here. Never copy household exports, device
addresses or credentials into this directory. Prepare complete v5 documents
with only version and rooms, preserving stable IDs. Add relative filenames
and summaries to index.json. Its index_version is independent of Config v5.
The browser embeds all CSS and JavaScript.

From the repository root run `python -m http.server 8000 --bind 127.0.0.1 --directory recipes`
and visit http://127.0.0.1:8000/. Local file URLs can block JSON requests.
With Playwright and Chromium installed run `python -m engineering.probes.browser_recipes`
for offline browser and schema checks.

*Good recipes. Big knobs. More CLONK.*
