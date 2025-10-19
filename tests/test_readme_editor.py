"""Tests for README editor functionality."""

import tempfile
from pathlib import Path

import pytest

from scripts.utils.models import DocUpdateItem, DocUpdatePlan, Evidence
from scripts.utils.readme_editor import ReadmeEditor


class TestReadmeEditor:
    """Test cases for ReadmeEditor."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Load sample README content
        fixtures_dir = Path(__file__).parent / "fixtures"
        self.sample_readme = (fixtures_dir / "sample_readme.md").read_text()
        
        # Create temporary README file
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False)
        self.temp_file.write(self.sample_readme)
        self.temp_file.close()
        
        self.editor = ReadmeEditor(self.temp_file.name)
    
    def teardown_method(self):
        """Clean up temporary files."""
        Path(self.temp_file.name).unlink(missing_ok=True)
    
    def test_find_section_bounds_existing(self):
        """Test finding bounds of existing section."""
        start, end = self.editor._find_section_bounds("## API")
        
        assert start != -1
        assert end > start
        
        # Check that we found the right section
        lines = self.editor.modified_content.split('\n')
        assert lines[start].strip() == "## API"
    
    def test_find_section_bounds_nonexistent(self):
        """Test finding bounds of non-existent section."""
        start, end = self.editor._find_section_bounds("## NonExistent")
        
        assert start == -1
        assert end == -1
    
    def test_modify_existing_section(self):
        """Test modifying an existing section."""
        new_content = """### GET /v1/items

Returns a list of items.

**Parameters:**
- `limit` (int): Maximum number of items to return

**Response:**
```json
{
  "items": [...],
  "count": 10
}
```"""
        
        success = self.editor._modify_section(
            *self.editor._find_section_bounds("## API"),
            new_content
        )
        
        assert success
        assert "GET /v1/items" in self.editor.modified_content
        assert "Returns a list of items" in self.editor.modified_content
    
    def test_add_new_section(self):
        """Test adding a new section."""
        new_section = "## Testing"
        new_content = """This section describes how to run tests.

```bash
pytest tests/
```"""
        
        success = self.editor._add_new_section(new_section, new_content)
        
        assert success
        assert "## Testing" in self.editor.modified_content
        assert "pytest tests/" in self.editor.modified_content
    
    def test_remove_section(self):
        """Test removing a section."""
        # Find the CLI section
        start, end = self.editor._find_section_bounds("## CLI")
        assert start != -1
        
        success = self.editor._remove_section(start, end)
        
        assert success
        assert "## CLI" not in self.editor.modified_content
        assert "Available Commands" not in self.editor.modified_content
    
    def test_apply_plan_modify(self):
        """Test applying a plan with modify operation."""
        plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                DocUpdateItem(
                    section_anchor="## API",
                    rationale="Add new endpoint documentation",
                    evidence=Evidence(
                        files=["src/routes.py"],
                        lines=["+45-52"]
                    ),
                    change_type="modify",
                    replacement_text="""### GET /v1/items

List all items with optional filtering.

**Parameters:**
- `limit` (query, int): Maximum items to return (default: 10)

**Example:**
```bash
curl /v1/items?limit=5
```"""
                )
            ]
        )
        
        changes_made = self.editor.apply_plan(plan)
        
        assert changes_made
        assert "GET /v1/items" in self.editor.modified_content
        assert "curl /v1/items" in self.editor.modified_content
    
    def test_apply_plan_add(self):
        """Test applying a plan with add operation."""
        plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                DocUpdateItem(
                    section_anchor="## Testing",
                    rationale="Add testing documentation",
                    evidence=Evidence(
                        files=["tests/test_api.py"],
                        lines=["+1-20"]
                    ),
                    change_type="add",
                    replacement_text="""Run the test suite:

```bash
pytest tests/ -v
```

For coverage reports:

```bash
pytest --cov=src tests/
```"""
                )
            ]
        )
        
        changes_made = self.editor.apply_plan(plan)
        
        assert changes_made
        assert "## Testing" in self.editor.modified_content
        assert "pytest tests/" in self.editor.modified_content
    
    def test_apply_plan_remove(self):
        """Test applying a plan with remove operation."""
        plan = DocUpdatePlan(
            risk_level="medium",
            doc_update_plan=[
                DocUpdateItem(
                    section_anchor="## CLI",
                    rationale="Remove deprecated CLI section",
                    evidence=Evidence(
                        files=["cli/commands.py"],
                        lines=["-30-50"]
                    ),
                    change_type="remove",
                    replacement_text=""
                )
            ]
        )
        
        changes_made = self.editor.apply_plan(plan)
        
        assert changes_made
        assert "## CLI" not in self.editor.modified_content
    
    def test_apply_empty_plan(self):
        """Test applying an empty plan."""
        plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[]
        )
        
        changes_made = self.editor.apply_plan(plan)
        
        assert not changes_made
        assert self.editor.modified_content == self.editor.original_content
    
    def test_get_diff_preview(self):
        """Test getting diff preview."""
        # Make a change
        self.editor._modify_section(
            *self.editor._find_section_bounds("## API"),
            "New API content"
        )
        
        diff = self.editor.get_diff_preview()
        
        assert diff != "No changes"
        assert "+" in diff or "-" in diff
    
    def test_get_diff_preview_no_changes(self):
        """Test diff preview with no changes."""
        diff = self.editor.get_diff_preview()
        assert diff == "No changes"
    
    def test_validate_markdown(self):
        """Test markdown validation."""
        # Create content with validation issues
        bad_content = """# Title

#### Skipped Level

## Empty Section

## Another Section
Content here
"""
        
        self.editor.modified_content = bad_content
        issues = self.editor.validate_markdown()
        
        # Should detect heading level jump and empty section
        assert len(issues) >= 1
        assert any("level jumps" in issue for issue in issues)
    
    def test_get_section_content(self):
        """Test getting content of a specific section."""
        content = self.editor.get_section_content("## API")
        
        assert content is not None
        assert "Current Endpoints" in content
        assert "GET /health" in content
    
    def test_get_section_content_nonexistent(self):
        """Test getting content of non-existent section."""
        content = self.editor.get_section_content("## NonExistent")
        assert content is None
    
    def test_list_sections(self):
        """Test listing all sections."""
        sections = self.editor.list_sections()
        
        expected_sections = [
            "## Overview",
            "## Installation", 
            "## Usage",
            "## API",
            "## CLI",
            "## Configuration",
            "## Changelog"
        ]
        
        for expected in expected_sections:
            assert expected in sections
    
    def test_save_with_changes(self):
        """Test saving when changes were made."""
        # Make a change
        self.editor.modified_content = "# Modified Content"
        
        saved = self.editor.save()
        assert saved
        
        # Verify file was updated
        content = Path(self.temp_file.name).read_text()
        assert content == "# Modified Content"
    
    def test_save_no_changes(self):
        """Test saving when no changes were made."""
        saved = self.editor.save()
        assert not saved
    
    def test_find_insertion_point_known_section(self):
        """Test finding insertion point for known section types."""
        # API section should go after Usage
        insertion_point = self.editor._find_insertion_point("## API")
        
        lines = self.editor.modified_content.split('\n')
        
        # Should be after usage section
        usage_line = next(i for i, line in enumerate(lines) if line.strip() == "## Usage")
        assert insertion_point > usage_line
    
    def test_find_insertion_point_unknown_section(self):
        """Test finding insertion point for unknown section."""
        insertion_point = self.editor._find_insertion_point("## Unknown")
        
        # Should default to end of file
        lines = self.editor.modified_content.split('\n')
        assert insertion_point == len(lines)
    
    def test_modify_section_preserve_formatting(self):
        """Test that section modification preserves markdown formatting."""
        new_content = """### New Endpoint

This is **bold** and *italic* text.

- List item 1
- List item 2

```python
def example():
    return "code"
```"""
        
        self.editor._modify_section(
            *self.editor._find_section_bounds("## API"),
            new_content
        )
        
        # Check that formatting is preserved
        assert "**bold**" in self.editor.modified_content
        assert "*italic*" in self.editor.modified_content
        assert "```python" in self.editor.modified_content
        assert "- List item" in self.editor.modified_content
