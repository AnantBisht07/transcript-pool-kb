# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Ml.School - Learn to Build Machine Learning Systems That Don't Suck 2025 + Backpine - Full-Stack SaaS Development Course on Cloudflare Workers 2025`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `productivity-ops` is correct for this content
- [ ] Confirm `primary_category` = `productivity_ops` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Ml.School - Learn to Build Machine Learning Systems That Don't Suck 2025 + Backpine - Full-Stack SaaS Development Course on Cloudflare Workers 2025" \
  --category "productivity_ops" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `productivity-ops`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `productivity-ops`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
