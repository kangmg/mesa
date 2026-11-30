# Project

Use the repository's computational catalysis tools and choose their order for
the task. UMA/MLIP is the execution backend. Historical VASP evidence can be
read where supported by individual tools. Keep credentials in
`DEPENDENCY/.env`.

Use `initialize-mesa` for environment checks, dependency setup, and skill
registration. Take calculation settings and execution constraints from the
user's task and tool inputs.

Save research artifacts in English under `project/<project_name>/` unless the
user specifies a different destination. User-facing discussion may use the
user's language.

Read the narrowest applicable `SKILL.md`. Resolve earlier tool names through
`SKILL/aliases.json`. Use `skill-creator` to edit skills. If no skill applies,
say "No matching skill found; proceeding without a skill."
