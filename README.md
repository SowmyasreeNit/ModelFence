# ModelFence

An offline Python CLI for reviewing shadow AI in development projects. A team approves OpenAI, then a pull request adds another provider and a sample Ollama configuration that listens on every interface. ModelFence flags both changes for review before deployment.

## Try the included scenario

Use Python 3.10+ from the repository root. No packages, model downloads or API keys required. The demo is synthetic. Do not install its dependencies or source its environment file.

    python fence.py demo --policy policy.json
    python -m unittest -v

Expect three files checked and four findings. OpenAI is approved. Anthropic and Ollama need approval. The wildcard bind is high priority and the browser origin wildcard needs review. Change the demo host to 127.0.0.1:11434 and remove the origins override, then rerun to see two remaining reviews.

## Review a project

    python fence.py ../my-project --policy policy.json --json > report.json

Keep the policy in a trusted location outside the project under review. The example approves only openai. Omitting the policy sends every recognized package to review. Use a JSON array containing any of these exact identifiers.

    ["openai", "anthropic", "@anthropic-ai/sdk", "ollama", "google-genai", "@google/genai", "groq", "transformers"]

Approval applies only to dependencies. Server configuration checks always run. For CI, run a trusted copy of the scanner against a separate project checkout and preserve the exit code.

| Exit | Meaning |
| --- | --- |
| 0 | At least one supported file checked, no flags |
| 1 | Review findings |
| 2 | Invalid arguments, incomplete scan or no supported files |

## Coverage and privacy

Reads direct declarations in requirements.txt and package.json (including dev and optional dependencies), plus simple OLLAMA_HOST and OLLAMA_ORIGINS assignments in .env and .env.* files. Last assignment wins within each file. Templates count too. Use relative paths in the report to distinguish examples from deployments.

No network calls or project code execution. Reports contain relative filenames and recognized package names. Treat paths as potentially sensitive. Values from environment files stay out of reports.

Skips symlinks, .git, node_modules, .venv, venv, __pycache__, dist and build. Supported files over 2 MB or unreadable files produce incomplete results. Use a stable local checkout. Dynamic variables, complex dotenv syntax, transitive dependencies, indirect API calls and browser usage are outside scope. A declaration alone cannot establish actual AI use, data transfer or network reachability.
