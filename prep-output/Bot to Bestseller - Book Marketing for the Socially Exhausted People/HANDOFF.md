# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Bot to Bestseller - Book Marketing for the Socially Exhausted People`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `business-ideas-research` is correct for this content
- [ ] Confirm `primary_category` = `business_ideas_research` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Bot to Bestseller - Book Marketing for the Socially Exhausted People" \
  --category "business_ideas_research" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `business-ideas-research`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~14 documents → handle `business-ideas-research`
- ~173 total chunks indexed (READY files only)
- Reconcile drift = 0
