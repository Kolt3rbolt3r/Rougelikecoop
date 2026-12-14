# Roguelike V0.034 — Two-player co-op playtest

## Playing

Co-op is a new experimental mode. Solo works from the standalone HTML exactly as before. Internet co-op needs a running relay service; the game does not contain a predeployed public server.

Both players open the same hosted game URL in their browsers. Choose a character on the main menu, choose **Two-player co-op**, then one player chooses **Create private lobby**. Share the six-character code privately with your friend. The other player chooses **Join friend**, enters that code, and joins. The host chooses **Start co-op run** when both are connected. If the game is already hosted by the included server, leave its automatically populated server address unchanged.

The standalone HTML also accepts a public HTTPS server address; both clients must use the same compatible V0.034 relay. No VPN, Tailscale, extension, account inside the game, or client installation is required. On managed school devices, use only with permission and on networks where the service is allowed; this does not override filtering or school policies.

## Hosting: an adult or eligible hosting account holder can deploy once

The separate deployment ZIP has only `index.html`, `server.py`, `requirements.txt`, `render.yaml` and this guide. It is not a pre-hosted game. The Python relay serves the game and the WebSocket connection from the same address. A small public HTTPS service supporting Python and WebSockets is needed. Render is one example; check current account eligibility, terms, free limits and network policy first. Have a parent/guardian or other eligible account holder handle account creation and deployment if needed.

1. Extract the deployment ZIP and put those files at the root of a Git repository owned by the eligible account holder.
2. Use a Python **Web Service** (not a static site) on the hosting service, connected to that repository. On Render the provided `render.yaml` can be used as a Blueprint, or configure the service manually.
3. Build command: `pip install -r requirements.txt`.
4. Start command: `python server.py`.
5. Use the host's assigned HTTPS URL; the server binds to its `PORT` environment variable. A request to `/health` should return `{"ok":true,"version":"0.034"}`. Share the root URL privately with friends.

Docs: https://render.com/docs/web-services and https://render.com/docs/websocket and https://render.com/docs/free. Free services may sleep or restart, interrupting a run. No account or cloud deployment has been performed by ChatGPT. Do not expose a personal computer by opening router ports for this test.

## Local development (optional, not needed on Chromebook)

On a development machine with permission to install Python packages, extract the complete ZIP, install requirements, run `python server.py`, and open http://127.0.0.1:8080/ in a browser. Two browser instances can join locally. This local address only works on that development machine; use hosted HTTPS for remote friends. `python build.py` rebuilds the standalone game after source edits. The game is `game.js` + `coop.js`, `game_shell.html`, and `room_library.json`. The unchanged editor remains V0.018.

## Co-op rules selected for the first playtest

- Exactly two players; host starts only when the guest connects. Both share a dungeon room, map and floor; either player can lead a room transition. Separate character choice, health, passives, trinket, abilities and charges. Loot is free pickup, not reserved for a player; coordinate who gets what.
- Every shared random item reward rolls twice in co-op, selecting distinct names where possible and placing pedestals at separate accessible positions. Includes treasure, boss and challenge item rewards, ordinary room item rewards, event item rewards and chest item jackpots. A chest item jackpot remains item-only (two items instead of one); shops still sell single items and special fixed rewards remain fixed. The existing weighted loot system and team-wide duplicate prevention apply. Trinket rolls remain single. The host's unlock pool determines item eligibility; starter perks on the guest are limited to the Ranger's starting dash for this build.
- Shared gold, keys, potions and Blast Orbs: pickup adds to the same pool, spending removes from that pool once. Personal HP and ability cooldowns are independent. Blast Orbs can damage either player in range; ordinary friendly shots do not harm the partner. Both players receive ability charges from eligible enemy defeats.
- Ordinary authored enemy waves attempt to double enemy count, placing copies in safe free cells. If there is no safe location, a corresponding enemy instead gains double HP. Bosses have twice the solo maximum HP, with normal phase percentages, armor and attack damage. Summoned minion counts and elite probabilities are unchanged. Enemy attacks target nearby players; proximity/area/projectile hazards can affect either.
- Both players must survive: a defeat ends the run for both. No revival, splitting up, host migration, mid-run rejoin, persistent co-op checkpoints, or online achievements in this first playtest. Co-op uses the stock room library, keeps solo save data separate, and uses host unlocks for the loot pool. The host should stay in the foreground; host pause pauses both players. Guest local inventory/menu does not pause the host, but an equipment replacement or event choice requested by the guest pauses the shared simulation until resolved.
- Host browser simulates the game, relay forwards guest inputs and host snapshots. Guest sees authoritative updates about 15 times per second; high latency may be noticeable because there is not yet client prediction. Intended for trusted friends, not competitive multiplayer. If either disconnects, return to the menu and create a new session. Keep codes private.

## Testing / known limitations

`test_coop_relay.py` verifies the real local WebSocket server. `test_coop_sim_browser.py` tests independent browser replicas via a simulated message transport. `test_coop_browser.py` is an additional direct loopback test for a development browser that permits local navigation; the authoring environment blocked that navigation, so this test was not completed. Real cross-network hosting, school Chromebooks, prolonged multiplayer runs, latency, and uncommon item combinations still need testing. Report issues with floor, room, character, and which player was host. Existing JavaScript regression tests, desktop/touch browser controls and boss durability browser tests were also run.
