# Handoff to promote-folders-to-kb

Prep package: `C:\transcript-pool-kb\prep-output\Insider.Group - Get $30k-$150k per m Pay Per Lead Clients Easily Even As A Beginner_transcript_done`

## Operator review checklist

- [ ] Open `MANIFEST.md` and confirm file counts match expectations
- [ ] Check OVERSIZED count — non-zero means some files won't ship
- [ ] Confirm handle target `lead-gen-agency` is correct for this content
- [ ] Confirm `primary_category` = `lead_gen_agency` is correct

## Run

When ready:

```bash
bash ~/.claude/skills/promote-folders-to-kb/scripts/batch-promote.sh \
  --folder-path "C:\transcript-pool-kb\data\Insider.Group - Get $30k-$150k per m Pay Per Lead Clients Easily Even As A Beginner_transcript_done" \
  --category "lead_gen_agency" \
  --max-concurrent 1 \
  --skip-register
```

This will:
1. Run dry-run to show the publish plan
2. Pause for operator confirmation
3. POST each READY file to handle `lead-gen-agency`
4. Wait for INDEXED
5. Run reconciliation (drift = 0 = clean)

## Expected outcome

- ~0 documents → handle `lead-gen-agency`
- ~0 total chunks indexed (READY files only)
- Reconcile drift = 0
