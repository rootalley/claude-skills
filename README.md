# Claude Skills

A collection of [Claude](https://claude.ai) skills for use with Claude Code, Claude Desktop, and the Claude API.

Skills are markdown-based instruction sets (with optional supporting scripts) that Claude loads on demand to handle specific tasks. This repo contains skills I've built for my own workflows, shared in case they're useful to others.

## Skills

| Skill | Description |
|-------|-------------|
| _Coming soon_ | _Skills will be listed here as they're added._ |

<!--
Format for entries:
| [skill-name](skills/skill-name/) | One-sentence description of what it does. |
-->

## Installation

Skills can be installed at the user level (available in all your Claude sessions) or project level (scoped to a single workspace).

**User-level install:**

```bash
git clone https://github.com/YOUR-USERNAME/claude-skills.git
cp -r claude-skills/skills/SKILL-NAME ~/.claude/skills/
```

**Project-level install:**

```bash
cd /path/to/your/project
git clone https://github.com/YOUR-USERNAME/claude-skills.git /tmp/claude-skills
mkdir -p .claude/skills
cp -r /tmp/claude-skills/skills/SKILL-NAME .claude/skills/
```

Each skill has its own `README.md` with skill-specific install notes, configuration, and usage instructions.

## Requirements

Most skills in this repo target:

- Python 3.11 or later
- Claude Code, Claude Desktop, or API access

Per-skill dependencies are listed in each skill's `requirements.txt`.

## Repository Layout

```
claude-skills/
├── skills/
│   └── <skill-name>/
│       ├── SPEC.md              # Design specification
│       ├── SKILL.md             # Instructions Claude reads
│       ├── README.md            # User-facing documentation
│       ├── CONFIGURATION.md     # Configuration reference
│       ├── scripts/             # Supporting Python modules
│       ├── tests/               # Test suite
│       └── examples/            # Example configurations
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## Contributing

Contributions, issues, and suggestions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT — see [LICENSE](LICENSE).
