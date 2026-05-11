# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\NHB Guest - Sultanic Recommended - Google Ads Master - Patrick Kenney - Scale Mechanics`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `paid-ads-creative` is correct for this content
- [ ] Confirm `primary_category` = `paid_ads_creative` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\NHB Guest - Sultanic Recommended - Google Ads Master - Patrick Kenney - Scale Mechanics" \
  --category "paid_ads_creative" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `paid-ads-creative`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `paid-ads-creative`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
