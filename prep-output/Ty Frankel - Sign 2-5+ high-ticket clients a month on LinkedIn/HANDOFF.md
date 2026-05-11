# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Ty Frankel - Sign 2-5+ high-ticket clients a month on LinkedIn`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `sales-outreach` is correct for this content
- [ ] Confirm `primary_category` = `sales_outreach` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Ty Frankel - Sign 2-5+ high-ticket clients a month on LinkedIn" \
  --category "sales_outreach" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `sales-outreach`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~37 documents → handle `sales-outreach`
- ~506 total chunks indexed (READY files only)
- Reconcile drift = 0
