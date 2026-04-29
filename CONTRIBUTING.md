# Contributing

Thanks for your interest in contributing to this collection of Claude skills.

## Reporting Issues

If you find a bug or have a suggestion:

1. Check existing issues to see if it's already been raised.
2. Open a new issue describing the problem or suggestion. For bugs, include:
   - The skill affected
   - What you expected to happen
   - What actually happened
   - Steps to reproduce
   - Your environment (OS, Python version, Claude Code version if relevant)

## Submitting Changes

1. Fork the repository.
2. Create a branch for your change (`git checkout -b descriptive-branch-name`).
3. Make your changes. If you're modifying an existing skill, check that skill's `SPEC.md` to understand its design intent.
4. Add or update tests as appropriate. Skills with a `tests/` directory should have all tests passing before a PR is opened.
5. Update documentation:
   - `SKILL.md` if the skill's behavior changes
   - `CONFIGURATION.md` if config options change
   - `CHANGELOG.md` with a brief description of your change under "Unreleased"
6. Commit with a clear message describing the change.
7. Open a pull request against `main`.

## Adding a New Skill

If you'd like to contribute a new skill:

1. Open an issue first to discuss whether it fits the repo's scope.
2. Follow the structure used by existing skills:
   - `SPEC.md` documenting design decisions
   - `SKILL.md` with the instructions Claude reads
   - `README.md` for human users
   - `CONFIGURATION.md` if the skill is configurable
   - `scripts/` for any supporting code, with importable modules
   - `tests/` covering core functionality
   - `examples/` if the skill benefits from sample configurations or inputs

## Style and Conventions

- Python code targets Python 3.11+ and uses `pathlib` for file paths.
- Files are UTF-8, no BOM, with LF line endings.
- Scripts in `scripts/` should be importable as modules, not just runnable as `__main__`.
- Configuration uses TOML.

## Design Philosophy

Skills in this repo aim to be:

- **Configurable.** Opinionated defaults, but every meaningful choice exposed via config.
- **Transferable.** No hardcoded paths or personal preferences in the logic.
- **Tested.** Especially for skills handling user data (bibliographies, documents, etc.).
- **Documented.** Both what they do (README) and why they're designed that way (SPEC).

## License

By contributing, you agree that your contributions will be licensed under the MIT License (see [LICENSE](LICENSE)).
