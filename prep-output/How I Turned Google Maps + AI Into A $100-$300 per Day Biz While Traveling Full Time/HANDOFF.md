# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\How I Turned Google Maps + AI Into A $100-$300 per Day Biz While Traveling Full Time`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `seo-organic-content` is correct for this content
- [ ] Confirm `primary_category` = `seo_organic_content` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\How I Turned Google Maps + AI Into A $100-$300 per Day Biz While Traveling Full Time" \
  --category "seo_organic_content" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `seo-organic-content`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `seo-organic-content`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
