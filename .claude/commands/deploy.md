---
description: Deploy the local world to Apex MC Hosting (dry run first, then confirm)
---

1. Run `scripts/deploy.sh --dry-run` and summarize what would be uploaded or deleted.
2. Remind the user to stop the Apex server from its panel first.
3. Ask for explicit confirmation. Only after a clear yes, run `scripts/deploy.sh`.
4. Report the result and where the remote backup was saved.
