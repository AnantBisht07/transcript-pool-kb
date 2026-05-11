# processor=native_text
# source_kind=document

# Your Name's Second Brain

Your AI-powered knowledge management system, configured for your workflow.

## Quick Start

1. Open this repository in [Claude Code](https://claude.ai/code)
2. Type `/start` to begin your first session
3. Follow the guided onboarding

## Your Setup

| Setting | Value |
|---------|-------|
| **Package** | diy_v2 |
| **Workflow** | /my-workflow |
| **Target** | YOUR INFORMATION |
| **First Task** | YOUR INFORMATION |

## Key Commands

| Command | What It Does |
|---------|-------------|
| `/start` | Welcome + first task |
| `/start` | Your main workflow |
| `/recall [topic]` | Search your memories |
| `/learn` | Save patterns from work |
| `/grow` | Check brain health |
| `/kanban` | Visual task board |
| `/overview` | Daily priorities |

## How It Works

Your Second Brain has three layers:

1. **Memory** (`memory/`) — Your business context, style, customers, patterns
2. **Skills** (`.claude/skills/`) — Slash commands tailored to your workflow
3. **Agents** (`.claude/agents/`) — AI specialists for specific tasks

The more you use it, the smarter it gets. Every `/learn` cycle extracts patterns that compound over time.

## Folder Structure

```
memory/
  company/      # Products, positioning, differentiators
  customers/    # ICP, pain points, objections
  personal/     # Your profile and goals
  style-voice/  # Tone, vocabulary, email style
  workflows/    # Primary workflow details
  semantic/     # Patterns learned over time
tasks/          # Task board (JSON files)
plans/          # Execution plans
brain-health/   # Growth tracking
```

## MCP Integrations

- **anysite-mcp**: Web research and monitoring
- **memory-mcp**: Knowledge persistence

Configure MCPs in Claude Code: `claude mcp add [server-name]`

## Support

Email: iwo.szapar@gmail.com

---
*Generated on DATE | Powered by [AI Second Brain](https://iwoszapar.com/second-brain-ai)*
