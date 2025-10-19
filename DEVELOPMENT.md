# Development Guide

This guide covers development setup, testing, and contribution guidelines for the Git Changes Agent.

## Development Setup

### Prerequisites

- Python 3.11 or higher
- Git
- LLM API access (OpenAI, Anthropic, or local model)

### Quick Start

1. **Clone and setup:**
```bash
git clone <repository-url>
cd git-changes-agent
make setup-dev
```

2. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your LLM provider settings
```

3. **Run tests:**
```bash
make test
```

### Environment Configuration

Create a `.env` file with the following variables:

```bash
# LLM Configuration
LLM_PROVIDER=openai  # openai, anthropic, or local
LLM_MODEL=gpt-4-turbo-preview
LLM_API_KEY=your_api_key_here

# Local LLM (if using local provider)
LLM_ENDPOINT=http://localhost:11434/api/generate
```

## Project Structure

```
git-changes-agent/
├── scripts/
│   ├── collect_diff.py          # Git diff collection
│   ├── plan_readme_update.py    # LLM planning
│   ├── apply_readme_patch.py    # README patching
│   └── utils/
│       ├── models.py            # Pydantic data models
│       ├── git_io.py           # Git operations
│       ├── diff_parser.py      # Diff parsing logic
│       ├── classify.py         # Change classification
│       ├── llm.py              # LLM interface
│       ├── readme_editor.py    # README editing
│       └── validation.py       # Validation logic
├── tests/
│   ├── fixtures/               # Test data
│   ├── test_diff_parser.py     # Diff parsing tests
│   ├── test_classify.py        # Classification tests
│   ├── test_readme_editor.py   # Editor tests
│   ├── test_validation.py      # Validation tests
│   └── test_integration.py     # Integration tests
├── .github/workflows/
│   └── readme-bot.yml          # GitHub Actions workflow
└── artifacts/                  # Generated files (gitignored)
```

## Development Workflow

### Local Testing

Test the agent against specific commits:

```bash
# Test with specific SHAs
make run-local BASE_SHA=abc123 HEAD_SHA=def456

# Test with last commit
make test-last-commit

# Apply changes (not dry-run)
make run-local-apply BASE_SHA=abc123 HEAD_SHA=def456
```

### Running Individual Scripts

```bash
# Collect diff data
python scripts/collect_diff.py --base abc123 --head def456 --event push

# Plan updates (requires LLM API key)
python scripts/plan_readme_update.py --diff artifacts/diff.json --readme README.md

# Apply changes
python scripts/apply_readme_patch.py --plan artifacts/plan.json --readme README.md --dry-run
```

### Testing

Run the full test suite:

```bash
# All tests
make test

# With coverage
make test-cov

# Integration tests only
make test-integration

# Specific test file
pytest tests/test_diff_parser.py -v
```

### Code Quality

```bash
# Format code
make format

# Check linting
make lint

# Type checking
mypy scripts/
```

## Architecture

### Core Components

1. **DiffCollector** (`git_io.py`): Collects Git diffs between commits
2. **DiffParser** (`diff_parser.py`): Extracts meaningful changes from diffs
3. **ChangeClassifier** (`classify.py`): Classifies changes for documentation relevance
4. **LLMPlanner** (`llm.py`): Uses LLM to generate documentation update plans
5. **ReadmeEditor** (`readme_editor.py`): Applies targeted edits to README sections
6. **PlanValidator** (`validation.py`): Validates plans for safety and correctness

### Data Flow

```
Git Diff → Classification → LLM Planning → Validation → README Editing
```

1. **Diff Collection**: Extract changes between commits
2. **Classification**: Identify API, CLI, config, and dependency changes
3. **LLM Planning**: Generate structured update plan with evidence
4. **Validation**: Ensure plan is safe and correct
5. **Application**: Apply changes to specific README sections

### LLM Integration

The agent supports multiple LLM providers:

- **OpenAI**: GPT-4 and GPT-3.5 models
- **Anthropic**: Claude models
- **Local**: Any OpenAI-compatible local endpoint

Provider selection is controlled by environment variables:

```python
# Example LLM usage
planner = LLMPlanner(
    provider="openai",  # or "anthropic", "local"
    model="gpt-4-turbo-preview"
)

plan = planner.create_plan(diff_data, readme_content, classification)
```

## Testing Strategy

### Unit Tests

- **test_diff_parser.py**: Tests diff parsing and pattern extraction
- **test_classify.py**: Tests change classification logic
- **test_readme_editor.py**: Tests README section manipulation
- **test_validation.py**: Tests validation rules and safety checks

### Integration Tests

- **test_integration.py**: End-to-end workflow testing with mocked LLM

### Test Fixtures

Located in `tests/fixtures/`:
- `sample_diff.json`: Realistic diff data with API, CLI, and dependency changes
- `sample_readme.md`: Standard README with common sections

### Running Specific Tests

```bash
# Test specific functionality
pytest tests/test_diff_parser.py::TestDiffParser::test_extract_added_functions -v

# Test with specific markers
pytest -m "not integration" tests/

# Test with coverage for specific module
pytest tests/test_readme_editor.py --cov=scripts.utils.readme_editor
```

## Adding New Features

### Adding New Change Types

1. **Update DiffParser** (`diff_parser.py`):
   - Add new pattern recognition methods
   - Update extraction logic

2. **Update ChangeClassifier** (`classify.py`):
   - Add new classification categories
   - Update relevance detection

3. **Update Models** (`models.py`):
   - Add new fields to `RelevanceClassification`
   - Update validation schemas

4. **Add Tests**:
   - Unit tests for new patterns
   - Integration tests for end-to-end flow

### Adding New LLM Providers

1. **Implement Provider** (`llm.py`):
   ```python
   class NewProvider(LLMProvider):
       def generate_plan(self, prompt: str, system_prompt: str, max_tokens: int = 2000) -> str:
           # Implementation here
           pass
   ```

2. **Update LLMPlanner**:
   - Add provider initialization logic
   - Update provider selection

3. **Add Configuration**:
   - Update `.env.example`
   - Document new environment variables

### Adding New README Sections

1. **Update ReadmeEditor** (`readme_editor.py`):
   - Add section order preferences
   - Update insertion logic

2. **Update Validation** (`validation.py`):
   - Add section-specific validation rules
   - Update content quality checks

## Debugging

### Common Issues

1. **LLM API Errors**:
   ```bash
   # Check configuration
   make validate-config
   
   # Test with dry-run
   python scripts/plan_readme_update.py --dry-run
   ```

2. **Git Errors**:
   ```bash
   # Check Git repository state
   git status
   git log --oneline -5
   
   # Test diff collection
   python scripts/collect_diff.py --base HEAD~1 --head HEAD
   ```

3. **Validation Failures**:
   ```bash
   # Run with verbose output
   python scripts/plan_readme_update.py --diff artifacts/diff.json --readme README.md -v
   ```

### Debug Mode

Enable debug logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Artifacts Inspection

Generated files in `artifacts/` directory:
- `diff.json`: Collected diff data
- `plan.json`: Generated update plan
- Debug logs and intermediate results

## Contributing

### Pull Request Process

1. **Fork and Branch**:
   ```bash
   git checkout -b feature/new-feature
   ```

2. **Develop and Test**:
   ```bash
   make test
   make lint
   ```

3. **Update Documentation**:
   - Update README.md if needed
   - Add docstrings to new functions
   - Update this development guide

4. **Submit PR**:
   - Clear description of changes
   - Link to related issues
   - Include test results

### Code Standards

- **Type Hints**: All functions must have type hints
- **Docstrings**: All public functions need docstrings
- **Testing**: New features require tests
- **Formatting**: Use `black` and `isort`
- **Linting**: Pass `mypy` checks

### Commit Messages

Follow conventional commits:
```
feat(parser): add support for GraphQL schema changes
fix(editor): handle empty sections correctly
docs(readme): update installation instructions
test(classify): add tests for dependency detection
```

## Release Process

1. **Update Version**: Update version in `pyproject.toml`
2. **Update Changelog**: Document changes in README.md
3. **Tag Release**: Create Git tag with version
4. **GitHub Release**: Create release with artifacts

## Troubleshooting

### Performance Issues

- **Large Diffs**: The agent limits processing to avoid token overflow
- **Memory Usage**: Large files are truncated during processing
- **API Limits**: Implement rate limiting for LLM calls

### Security Considerations

- **API Keys**: Never commit API keys to repository
- **File Access**: Agent only reads/writes specified files
- **Validation**: All plans are validated before application

### Monitoring

In production, monitor:
- LLM API usage and costs
- Validation failure rates
- README update accuracy
- User feedback on generated documentation
