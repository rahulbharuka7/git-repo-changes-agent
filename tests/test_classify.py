"""Tests for change classification functionality."""

import json
from pathlib import Path

import pytest

from scripts.utils.classify import ChangeClassifier
from scripts.utils.models import DiffData


class TestChangeClassifier:
    """Test cases for ChangeClassifier."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.classifier = ChangeClassifier()
        
        # Load sample diff data
        fixtures_dir = Path(__file__).parent / "fixtures"
        with open(fixtures_dir / "sample_diff.json") as f:
            diff_dict = json.load(f)
        self.diff_data = DiffData(**diff_dict)
    
    def test_classify_changes_api(self):
        """Test classification of API changes."""
        classification = self.classifier.classify_changes(self.diff_data)
        
        # Should detect API function and route additions
        assert len(classification.api_changes) >= 2
        
        # Check for specific changes
        api_changes_text = " ".join(classification.api_changes)
        assert "get_items" in api_changes_text
        assert "/v1/items" in api_changes_text
        assert "src/api.py" in api_changes_text
        assert "src/routes.py" in api_changes_text
    
    def test_classify_changes_cli(self):
        """Test classification of CLI changes."""
        classification = self.classifier.classify_changes(self.diff_data)
        
        # Should detect CLI command additions
        assert len(classification.cli_changes) >= 1
        
        cli_changes_text = " ".join(classification.cli_changes)
        assert "cli/commands.py" in cli_changes_text
    
    def test_classify_changes_dependencies(self):
        """Test classification of dependency changes."""
        classification = self.classifier.classify_changes(self.diff_data)
        
        # Should detect dependency additions
        assert len(classification.deps_changes) >= 2
        
        deps_text = " ".join(classification.deps_changes)
        assert "fastapi" in deps_text
        assert "uvicorn" in deps_text
        assert "requirements.txt" in deps_text
    
    def test_is_documentation_relevant(self):
        """Test documentation relevance detection."""
        classification = self.classifier.classify_changes(self.diff_data)
        
        # Sample diff should be relevant for documentation
        assert self.classifier.is_documentation_relevant(classification)
    
    def test_is_documentation_relevant_false(self):
        """Test documentation relevance detection for irrelevant changes."""
        # Create diff with only test file changes
        empty_diff = DiffData(
            base="abc123",
            head="def456",
            files=[],
            commit_messages=["fix: typo in comment"],
            pr=None
        )
        
        classification = self.classifier.classify_changes(empty_diff)
        assert not self.classifier.is_documentation_relevant(classification)
    
    def test_get_change_summary(self):
        """Test change summary generation."""
        classification = self.classifier.classify_changes(self.diff_data)
        summary = self.classifier.get_change_summary(classification)
        
        # Should contain counts of different change types
        assert "API changes" in summary
        assert "CLI changes" in summary
        assert "dependency changes" in summary
    
    def test_get_change_summary_empty(self):
        """Test change summary for empty classification."""
        empty_diff = DiffData(
            base="abc123",
            head="def456",
            files=[],
            commit_messages=[],
            pr=None
        )
        
        classification = self.classifier.classify_changes(empty_diff)
        summary = self.classifier.get_change_summary(classification)
        
        assert summary == "No significant changes detected"
    
    def test_assess_risk_level_low(self):
        """Test risk assessment for low-risk changes."""
        # Create a simple diff with minor changes
        simple_diff = DiffData(
            base="abc123",
            head="def456",
            files=self.diff_data.files[:1],  # Only one file
            commit_messages=["feat: add new feature"],
            pr=None
        )
        
        classification = self.classifier.classify_changes(simple_diff)
        risk = self.classifier.assess_risk_level(simple_diff, classification)
        
        assert risk == "low"
    
    def test_assess_risk_level_high_breaking_label(self):
        """Test risk assessment for high-risk changes with breaking label."""
        # Modify diff to have breaking change label
        high_risk_diff = DiffData(
            base=self.diff_data.base,
            head=self.diff_data.head,
            files=self.diff_data.files,
            commit_messages=self.diff_data.commit_messages,
            pr=self.diff_data.pr.model_copy(update={"labels": ["breaking-change"]}) if self.diff_data.pr else None
        )
        
        classification = self.classifier.classify_changes(high_risk_diff)
        risk = self.classifier.assess_risk_level(high_risk_diff, classification)
        
        assert risk == "high"
    
    def test_assess_risk_level_high_breaking_commit(self):
        """Test risk assessment for high-risk changes with breaking commit message."""
        high_risk_diff = DiffData(
            base=self.diff_data.base,
            head=self.diff_data.head,
            files=self.diff_data.files,
            commit_messages=["BREAKING: remove old API endpoint"],
            pr=self.diff_data.pr
        )
        
        classification = self.classifier.classify_changes(high_risk_diff)
        risk = self.classifier.assess_risk_level(high_risk_diff, classification)
        
        assert risk == "high"
    
    def test_assess_risk_level_medium(self):
        """Test risk assessment for medium-risk changes."""
        # Create many API changes to trigger medium risk
        many_changes = []
        for i in range(6):  # More than 5 API changes
            many_changes.append(f"Added function func_{i} in src/api.py")
        
        classification = self.classifier.classify_changes(self.diff_data)
        classification.api_changes = many_changes
        
        risk = self.classifier.assess_risk_level(self.diff_data, classification)
        
        assert risk == "medium"
    
    def test_filter_relevant_files(self):
        """Test filtering of relevant files."""
        relevant_files = self.classifier.filter_relevant_files(self.diff_data)
        
        # Should include files with API/CLI/dependency changes
        assert "src/api.py" in relevant_files
        assert "src/routes.py" in relevant_files
        assert "cli/commands.py" in relevant_files
        assert "requirements.txt" in relevant_files
    
    def test_classify_deleted_files(self):
        """Test classification of deleted files."""
        # Create diff with deleted file
        deleted_file_diff = DiffData(
            base="abc123",
            head="def456",
            files=[
                {
                    "path": "src/old_api.py",
                    "status": "D",
                    "language": "python",
                    "hunks": []
                }
            ],
            commit_messages=["remove old API"],
            pr=None
        )
        
        diff_data = DiffData(**deleted_file_diff.model_dump())
        classification = self.classifier.classify_changes(diff_data)
        
        # Should be in other changes
        assert len(classification.other) >= 1
        assert "Deleted file: src/old_api.py" in classification.other
    
    def test_classify_renamed_files(self):
        """Test classification of renamed files."""
        # Create diff with renamed file
        renamed_file_diff = DiffData(
            base="abc123",
            head="def456",
            files=[
                {
                    "path": "src/new_api.py",
                    "status": "R",
                    "language": "python",
                    "hunks": []
                }
            ],
            commit_messages=["rename API file"],
            pr=None
        )
        
        diff_data = DiffData(**renamed_file_diff.model_dump())
        classification = self.classifier.classify_changes(diff_data)
        
        # Should be in other changes
        assert len(classification.other) >= 1
        assert "Renamed file: src/new_api.py" in classification.other
    
    def test_classify_new_files(self):
        """Test classification of new files."""
        # Create diff with new file
        new_file_diff = DiffData(
            base="abc123",
            head="def456",
            files=[
                {
                    "path": "src/new_module.py",
                    "status": "A",
                    "language": "python",
                    "hunks": []
                }
            ],
            commit_messages=["add new module"],
            pr=None
        )
        
        diff_data = DiffData(**new_file_diff.model_dump())
        classification = self.classifier.classify_changes(diff_data)
        
        # Should be in other changes
        assert len(classification.other) >= 1
        assert "Added new file: src/new_module.py" in classification.other
