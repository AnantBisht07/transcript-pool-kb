# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Zakaria Airakaz - ECOM Masterclass (Feb.2026 Update)`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `ecommerce-dropshipping` is correct for this content
- [ ] Confirm `primary_category` = `ecommerce_dropshipping` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Zakaria Airakaz - ECOM Masterclass (Feb.2026 Update)" \
  --category "ecommerce_dropshipping" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `ecommerce-dropshipping`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~116 documents → handle `ecommerce-dropshipping`
- ~4,052 total chunks indexed (READY files only)
- Reconcile drift = 0
