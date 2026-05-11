# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Second Brain 2.0 - A system that structures what AI knows about your work — Build your AI infrastructure`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `ai-automation` is correct for this content
- [ ] Confirm `primary_category` = `ai_automation` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Second Brain 2.0 - A system that structures what AI knows about your work — Build your AI infrastructure" \
  --category "ai_automation" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `ai-automation`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `ai-automation`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
