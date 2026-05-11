# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Patrick Bet-David – Black Friday Digital Course Mega Bundle 2025`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `coaching-consulting` is correct for this content
- [ ] Confirm `primary_category` = `coaching_consulting` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Patrick Bet-David – Black Friday Digital Course Mega Bundle 2025" \
  --category "coaching_consulting" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `coaching-consulting`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `coaching-consulting`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
