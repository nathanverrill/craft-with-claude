---
description: Deploy the local world to Apex MC Hosting (dry run first, then confirm)
---

Every deploy is a numbered release: the active world goes to Apex as its own folder, is archived locally, and the same number is tagged and released on GitHub.

1. Work out the version from the active world (`python3 -m bridge world`): `world-v<number>` is release `v<number>`. If the active world is not named that way, or the tag `v<number>` already exists (`git tag --list 'v*'`), stop and say so: the user picks the world (`bridge world load`) or the number.
2. Run `app/scripts/deploy.sh --dry-run --as world-v<number>` and summarize what would be uploaded or deleted.
3. Say that the upload goes to a new folder, so the live world keeps running and the Apex server does not need to be stopped. Ask for explicit confirmation. Only after a clear yes, run `app/scripts/deploy.sh --as world-v<number>`.
4. If the upload succeeded, archive the world locally: `python3 -m bridge world save` (it writes `app/backups/world-v<number>.tar.gz` with the build list). Then cut the release. If `git status` shows uncommitted changes, say so first: the tag marks the last commit, not the working tree.
   - `git tag -a v<number> -m "World release v<number>"` and `git push origin v<number>`.
   - `gh release create v<number> --title "v<number>" --notes "<notes>"`. The notes give the world folder name (`world-v<number>`), the date, the Minecraft version, and the builds in the world (`python3 -m bridge list`), each in a line.
   - Never attach world files or backups to the release: the repository is public and they hold player data.
5. Report the result, the release link and where the remote backup was saved (there is none for a folder that did not exist before).
6. Offer to start the next world fresh: `python3 -m bridge world new v<number + 1>`. Do it only on a yes: it restarts the local server. The released world stays in `app/server/` and can be loaded again with `bridge world load v<number>`.
7. Tell the user how to make it live: stop the Apex server, set the World field in the Apex panel to `world-v<number>`, and start it. To roll back, set the field to the previous folder.
8. Tell the user which Xbox account console players add to join production: the `APEX_GAMERTAG` line the script prints. It is a different account from the dev one (`DEV_GAMERTAG`). The deploy uploads only world files, so it never changes which account either server is signed in as.
