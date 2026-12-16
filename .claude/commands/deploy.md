---
description: Release the local world for Apex MC Hosting (a numbered world release, confirmed first, uploaded by hand)
---

Every deploy is a numbered world release made with `bridge release` (docs/reference.md, World releases): the first of a line is the whole world, later ones only the files changed since. The person uploads it through the Apex panel: uploads to the current Apex server over FTPS arrive cut short, so `app/scripts/deploy.sh` (an FTPS mirror) is not used there, and a truncated region file would damage the world.

1. Work out the release line and version: `ls app/releases/` shows the earlier ones (e.g. `f1-v1.json`); the next update is the next minor number (`f1 v1.1`). A new world or line starts at `v1`. If unsure, ask which line it belongs to.
2. Say what the release will hold, then ask for explicit confirmation before publishing: it uploads to GitHub.
3. On a clear yes: `python3 -m bridge release <line> <version> --publish`. It takes a backup (saving paused), zips the world (or only what changed), records the file list in `app/releases/`, and publishes a GitHub Release on the private repo `nathanverrill/craft-with-claude-worlds`, in parts under 2 GB. Never attach world files or backups to a release of the public repo: they belong only on the private one, and releases never include player data.
4. Report the zip's size and checksum (printed) and the release, and offer to commit the new `app/releases/<line>-<version>.json`.
5. Tell the user how to load it: download the parts and join them (`cat <zip>.part* > <zip>`), stop the Apex server, upload the zip in the panel's file manager and unzip it in the server folder, delete the files its RELEASE text lists under "delete", and start the server. For a v1, set the World field in the Apex panel to the world's folder name first. To roll back an update, unzip the previous release's files over it.
6. Offer to start the next world fresh only for a new line: `python3 -m bridge world new v<number + 1>`. Do it only on a yes: it restarts the local server.
7. Remind them of the server settings the world relies on: `enable-command-block=true` (the F1 kit counter), and the Bedrock plugins (Geyser, Floodgate, the Xbox extension) on the same Minecraft version.
8. Tell the user which Xbox account console players add to join production: `APEX_GAMERTAG` (the production one, `craftwithclaude` unless changed). It is a different account from the dev one (`DEV_GAMERTAG`). A release holds only world files, so it never changes which account either server is signed in as.
