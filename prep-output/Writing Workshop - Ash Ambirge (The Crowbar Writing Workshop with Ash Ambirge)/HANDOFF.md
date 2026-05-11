# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Writing Workshop - Ash Ambirge (The Crowbar Writing Workshop with Ash Ambirge)`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `copywriting-offers-funnels` is correct for this content
- [ ] Confirm `primary_category` = `copywriting_offers_funnels` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Writing Workshop - Ash Ambirge (The Crowbar Writing Workshop with Ash Ambirge)" \
  --category "copywriting_offers_funnels" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `copywriting-offers-funnels`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `copywriting-offers-funnels`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
