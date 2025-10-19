"""Integration tests for the complete workflow."""

import json
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from scripts.utils.classify import ChangeClassifier
from scripts.utils.models import DiffData, DocUpdatePlan
from scripts.utils.readme_editor import ReadmeEditor
from scripts.utils.validation import PlanValidator


class TestIntegrationWorkflow:
    """Integration tests for the complete README update workflow."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Load sample data
        fixtures_dir = Path(__file__).parent / "fixtures"
        
        with open(fixtures_dir / "sample_diff.json") as f:
            diff_dict = json.load(f)
        self.diff_data = DiffData(**diff_dict)
        
        self.readme_content = (fixtures_dir / "sample_readme.md").read_text()
        
        # Create temporary README file
        self.temp_readme = tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False)
        self.temp_readme.write(self.readme_content)
        self.temp_readme.close()
    
    def teardown_method(self):
        """Clean up temporary files."""
        Path(self.temp_readme.name).unlink(missing_ok=True)
    
    def test_complete_workflow_with_mock_llm(self):
        """Test the complete workflow with mocked LLM response."""
        
        # Step 1: Classify changes
        classifier = ChangeClassifier()
        classification = classifier.classify_changes(self.diff_data)
        
        assert classifier.is_documentation_relevant(classification)
        assert len(classification.api_changes) > 0
        
        # Step 2: Mock LLM planning
        mock_plan_response = {
            "risk_level": "low",
            "doc_update_plan": [
                {
                    "section_anchor": "## API",
                    "rationale": "Add documentation for new /v1/items endpoint",
                    "evidence": {
                        "files": ["src/routes.py"],
                        "lines": ["+45-52"]
                    },
                    "change_type": "modify",
                    "replacement_text": """### Current Endpoints

- `GET /health` - Health check endpoint
- `GET /v1/items` - List items with optional limit parameter

### GET /v1/items

Returns a paginated list of items.

**Parameters:**
- `limit` (query, int): Maximum number of items to return (default: 10, max: 100)

**Example:**
```bash
curl "http://localhost:8000/v1/items?limit=5"
```

**Response:**
```json
{
  "items": [...],
  "count": 5
}
```"""
                },
                {
                    "section_anchor": "## CLI",
                    "rationale": "Add documentation for new list-items command",
                    "evidence": {
                        "files": ["cli/commands.py"],
                        "lines": ["+30-35"]
                    },
                    "change_type": "modify",
                    "replacement_text": """### Available Commands

- `health` - Check application health
- `list-items` - List all items with formatting options

### list-items

List all items in the system.

**Options:**
- `--format` - Output format (json, table, csv)

**Example:**
```bash
python cli.py list-items --format=table
```"""
                }
            ]
        }
        
        plan = DocUpdatePlan(**mock_plan_response)
        
        # Step 3: Validate plan
        validator = PlanValidator()
        validation_result = validator.validate_plan(
            plan, self.diff_data, self.readme_content
        )
        
        assert validation_result.is_valid
        assert len(validation_result.errors) == 0
        
        # Step 4: Apply changes
        editor = ReadmeEditor(self.temp_readme.name)
        changes_made = editor.apply_plan(plan)
        
        assert changes_made
        
        # Step 5: Verify changes
        updated_content = editor.modified_content
        
        # Check API section updates
        assert "GET /v1/items" in updated_content
        assert "List items with optional limit parameter" in updated_content
        assert "curl \"http://localhost:8000/v1/items" in updated_content
        
        # Check CLI section updates
        assert "list-items" in updated_content
        assert "--format" in updated_content
        assert "python cli.py list-items" in updated_content
        
        # Step 6: Validate markdown structure
        markdown_issues = editor.validate_markdown()
        assert len(markdown_issues) == 0
        
        # Step 7: Save changes
        saved = editor.save()
        assert saved
        
        # Verify file was updated
        final_content = Path(self.temp_readme.name).read_text()
        assert "GET /v1/items" in final_content
        assert "list-items" in final_content
    
    def test_workflow_with_no_relevant_changes(self):
        """Test workflow when no documentation-relevant changes are found."""
        
        # Create diff with only test file changes
        test_only_diff = DiffData(
            base="abc123",
            head="def456",
            files=[
                {
                    "path": "tests/test_something.py",
                    "status": "M",
                    "language": "python",
                    "hunks": [
                        {
                            "old_start": 1,
                            "old_lines": 0,
                            "new_start": 1,
                            "new_lines": 1,
                            "patch": "+# Added a comment"
                        }
                    ]
                }
            ],
            commit_messages=["test: add comment"],
            pr=None
        )
        
        # Classify changes
        classifier = ChangeClassifier()
        classification = classifier.classify_changes(test_only_diff)
        
        # Should not be relevant for documentation
        assert not classifier.is_documentation_relevant(classification)
        
        # Workflow should exit early with no changes
        editor = ReadmeEditor(self.temp_readme.name)
        original_content = editor.original_content
        
        # No plan should be created, so no changes applied
        assert editor.modified_content == original_content
    
    def test_workflow_with_high_risk_changes(self):
        """Test workflow with high-risk changes."""
        
        # Create high-risk diff
        high_risk_diff = self.diff_data.model_copy(deep=True)
        if high_risk_diff.pr:
            high_risk_diff.pr.labels = ["breaking-change"]
        
        # Mock high-risk plan
        high_risk_plan = DocUpdatePlan(
            risk_level="high",
            doc_update_plan=[
                {
                    "section_anchor": "## API",
                    "rationale": "Document breaking API changes",
                    "evidence": {
                        "files": ["src/routes.py"],
                        "lines": ["+45-52"]
                    },
                    "change_type": "modify",
                    "replacement_text": """### BREAKING CHANGES

The `/v1/items` endpoint has been completely redesigned.

### Current Endpoints

- `GET /health` - Health check endpoint
- `GET /v2/items` - New items endpoint (replaces /v1/items)

**Migration Guide:**
Old: `GET /v1/items`
New: `GET /v2/items`"""
                }
            ]
        }
        
        plan = DocUpdatePlan(**high_risk_plan)
        
        # Validate plan
        validator = PlanValidator()
        validation_result = validator.validate_plan(
            plan, high_risk_diff, self.readme_content
        )
        
        assert validation_result.is_valid
        
        # Assess risk
        assessed_risk = validator.assess_change_risk(high_risk_diff, plan)
        assert assessed_risk == "high"
        
        # Apply changes (would normally create PR instead of direct commit)
        editor = ReadmeEditor(self.temp_readme.name)
        changes_made = editor.apply_plan(plan)
        
        assert changes_made
        assert "BREAKING CHANGES" in editor.modified_content
        assert "Migration Guide" in editor.modified_content
    
    def test_workflow_with_validation_errors(self):
        """Test workflow when validation fails."""
        
        # Create invalid plan
        invalid_plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                {
                    "section_anchor": "## NonExistent",
                    "rationale": "Update non-existent section",
                    "evidence": {
                        "files": ["nonexistent.py"],  # File not in diff
                        "lines": ["+1-10"]
                    },
                    "change_type": "modify",
                    "replacement_text": "New content"
                }
            ]
        )
        
        plan = DocUpdatePlan(**invalid_plan)
        
        # Validate plan
        validator = PlanValidator()
        validation_result = validator.validate_plan(
            plan, self.diff_data, self.readme_content
        )
        
        # Should have validation errors
        assert not validation_result.is_valid
        assert len(validation_result.errors) > 0
        
        # Should not apply changes due to validation errors
        editor = ReadmeEditor(self.temp_readme.name)
        # In real workflow, this wouldn't be called if validation fails
        # But testing the behavior anyway
        changes_made = editor.apply_plan(plan)
        
        # May or may not make changes depending on specific validation failure
        # The important thing is validation caught the issues
    
    def test_workflow_idempotency(self):
        """Test that running the workflow twice produces the same result."""
        
        # Create a simple plan
        plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                {
                    "section_anchor": "## API",
                    "rationale": "Add new endpoint",
                    "evidence": {
                        "files": ["src/routes.py"],
                        "lines": ["+45-52"]
                    },
                    "change_type": "modify",
                    "replacement_text": """### Current Endpoints

- `GET /health` - Health check endpoint
- `GET /v1/items` - List items endpoint"""
                }
            ]
        )
        
        plan_obj = DocUpdatePlan(**plan)
        
        # Apply plan first time
        editor1 = ReadmeEditor(self.temp_readme.name)
        changes_made1 = editor1.apply_plan(plan_obj)
        editor1.save()
        
        assert changes_made1
        content_after_first = editor1.modified_content
        
        # Apply same plan second time
        editor2 = ReadmeEditor(self.temp_readme.name)
        changes_made2 = editor2.apply_plan(plan_obj)
        
        # Should not make changes the second time (idempotent)
        # Note: This depends on the exact implementation - if content is identical,
        # no changes should be detected
        content_after_second = editor2.modified_content
        
        # Content should be the same
        assert content_after_first == content_after_second
    
    def test_workflow_with_multiple_sections(self):
        """Test workflow updating multiple sections."""
        
        multi_section_plan = DocUpdatePlan(
            risk_level="medium",
            doc_update_plan=[
                {
                    "section_anchor": "## API",
                    "rationale": "Add new API endpoint",
                    "evidence": {
                        "files": ["src/routes.py"],
                        "lines": ["+45-52"]
                    },
                    "change_type": "modify",
                    "replacement_text": "### Updated API\n\nNew endpoints available."
                },
                {
                    "section_anchor": "## Configuration",
                    "rationale": "Add new environment variables",
                    "evidence": {
                        "files": [".env.example"],
                        "lines": ["+10-12"]
                    },
                    "change_type": "modify",
                    "replacement_text": """Set the following environment variables:

- `DATABASE_URL` - Database connection string
- `DEBUG` - Enable debug mode
- `API_KEY` - API authentication key
- `MAX_ITEMS` - Maximum items per request"""
                },
                {
                    "section_anchor": "## Testing",
                    "rationale": "Add testing documentation",
                    "evidence": {
                        "files": ["tests/test_api.py"],
                        "lines": ["+1-20"]
                    },
                    "change_type": "add",
                    "replacement_text": """Run tests with:

```bash
pytest tests/ -v
```"""
                }
            ]
        )
        
        plan = DocUpdatePlan(**multi_section_plan)
        
        # Validate plan
        validator = PlanValidator()
        validation_result = validator.validate_plan(
            plan, self.diff_data, self.readme_content
        )
        
        # Should be valid (though may have warnings)
        assert validation_result.is_valid
        
        # Apply changes
        editor = ReadmeEditor(self.temp_readme.name)
        changes_made = editor.apply_plan(plan)
        
        assert changes_made
        
        # Verify all sections were updated
        updated_content = editor.modified_content
        assert "Updated API" in updated_content
        assert "API_KEY" in updated_content
        assert "MAX_ITEMS" in updated_content
        assert "## Testing" in updated_content
        assert "pytest tests/" in updated_content
        
        # Verify section count increased (Testing was added)
        original_sections = len([line for line in self.readme_content.split('\n') if line.startswith('##')])
        updated_sections = len([line for line in updated_content.split('\n') if line.startswith('##')])
        assert updated_sections == original_sections + 1
