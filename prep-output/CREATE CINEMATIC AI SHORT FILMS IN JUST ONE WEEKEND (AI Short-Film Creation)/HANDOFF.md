# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\CREATE CINEMATIC AI SHORT FILMS IN JUST ONE WEEKEND (AI Short-Film Creation)`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `ai-content-media` is correct for this content
- [ ] Confirm `primary_category` = `ai_content_media` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\CREATE CINEMATIC AI SHORT FILMS IN JUST ONE WEEKEND (AI Short-Film Creation)" \
  --category "ai_content_media" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `ai-content-media`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `ai-content-media`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
