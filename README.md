# Git Changes Agent

An AI-powered agent that automatically updates README.md documentation based on Git diffs and code changes.

## Overview

This tool analyzes Git diffs from push and pull request events, classifies changes that matter for documentation, and generates precise edits to README.md sections. It's designed to keep documentation in sync with code changes automatically.

### Key Features

- **Smart Change Detection**: Identifies API, CLI, configuration, and dependency changes
- **Targeted Updates**: Only modifies relevant README sections, preserving other content
- **Evidence-Based**: All updates are backed by explicit diff evidence
- **Risk Assessment**: Evaluates change risk and handles high-risk changes appropriately
- **GitHub Integration**: Works seamlessly with GitHub Actions workflows

## Installation

### Prerequisites

- Python 3.11 or higher
- Git repository with README.md
- LLM API access (OpenAI, Anthropic, or local model)

### Setup

1. Clone the repository:
```bash
git clone https://github.com/your-org/git-changes-agent.git
cd git-changes-agent
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your LLM provider settings
```

## Usage

### Local Development

Run the agent locally against specific commits:

```bash
# Collect diff between two commits
python scripts/collect_diff.py --base <base-sha> --head <head-sha> --event push

# Plan README updates
python scripts/plan_readme_update.py --diff artifacts/diff.json --readme README.md

# Apply the planned changes
python scripts/apply_readme_patch.py --plan artifacts/plan.json --readme README.md
```

### GitHub Actions Integration

Add the workflow to your repository:

```yaml
# .github/workflows/readme-bot.yml
name: README Bot
on:
  push:
    branches: ["**"]
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

jobs:
  update-readme:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Update README
        uses: ./
        with:
          llm-api-key: ${{ secrets.LLM_API_KEY }}
```

## API

### Core Components

#### DiffCollector
Collects and parses Git diffs between commits.

```python
from scripts.utils.git_io import DiffCollector

collector = DiffCollector()
diff_data = collector.collect_diff(base_sha="abc123", head_sha="def456")
```

#### ReadmeEditor
Applies targeted edits to README sections.

```python
from scripts.utils.readme_editor import ReadmeEditor

editor = ReadmeEditor("README.md")
editor.update_section("## API", new_content)
```

#### LLMPlanner
Generates documentation update plans using LLM analysis.

```python
from scripts.utils.llm import LLMPlanner

planner = LLMPlanner(provider="openai", model="gpt-4")
plan = planner.create_plan(diff_data, readme_content)
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `LLM_PROVIDER` | LLM provider (openai, anthropic, local) | `openai` |
| `LLM_MODEL` | Model name | `gpt-4-turbo-preview` |
| `LLM_API_KEY` | API key for LLM provider | Required |
| `EVENT_TYPE` | GitHub event type (push, pull_request) | Auto-detected |
| `BASE_SHA` | Base commit SHA | Auto-detected |
| `HEAD_SHA` | Head commit SHA | Auto-detected |

### Supported Change Types

- **API Changes**: New functions, classes, HTTP endpoints
- **CLI Changes**: New commands, flags, options
- **Configuration**: Environment variables, config files
- **Dependencies**: Package additions, updates, removals

## Changelog

### v0.1.0 (2024-10-16)

- Initial release
- Basic diff collection and analysis
- README section targeting
- GitHub Actions integration
- Support for OpenAI and Anthropic LLMs
