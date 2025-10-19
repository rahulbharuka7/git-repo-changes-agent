"""Tests for validation functionality."""

import json
from pathlib import Path

import pytest

from scripts.utils.models import DiffData, DocUpdateItem, DocUpdatePlan, Evidence
from scripts.utils.validation import PlanValidator


class TestPlanValidator:
    """Test cases for PlanValidator."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = PlanValidator()
        
        # Load sample diff data
        fixtures_dir = Path(__file__).parent / "fixtures"
        with open(fixtures_dir / "sample_diff.json") as f:
            diff_dict = json.load(f)
        self.diff_data = DiffData(**diff_dict)
        
        # Load sample README
        self.readme_content = (fixtures_dir / "sample_readme.md").read_text()
        
        # Create a valid plan for testing
        self.valid_plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                DocUpdateItem(
                    section_anchor="## API",
                    rationale="Add new endpoint documentation for /v1/items",
                    evidence=Evidence(
                        files=["src/routes.py"],
                        lines=["+45-52"]
                    ),
                    change_type="modify",
                    replacement_text="### GET /v1/items\n\nReturns a list of items."
                )
            ]
        )
    
    def test_validate_valid_plan(self):
        """Test validation of a valid plan."""
        result = self.validator.validate_plan(
            self.valid_plan, 
            self.diff_data, 
            self.readme_content
        )
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_validate_plan_structure_invalid_risk(self):
        """Test validation with invalid risk level."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.risk_level = "invalid"  # type: ignore
        
        result = self.validator._validate_plan_structure(invalid_plan)
        
        assert not result.is_valid
        assert any("Invalid risk level" in error for error in result.errors)
    
    def test_validate_plan_structure_empty_anchor(self):
        """Test validation with empty section anchor."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].section_anchor = ""
        
        result = self.validator._validate_plan_structure(invalid_plan)
        
        assert not result.is_valid
        assert any("Empty section anchor" in error for error in result.errors)
    
    def test_validate_plan_structure_short_rationale(self):
        """Test validation with short rationale."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].rationale = "Short"
        
        result = self.validator._validate_plan_structure(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Rationale is very short" in warning for warning in result.warnings)
    
    def test_validate_plan_structure_invalid_change_type(self):
        """Test validation with invalid change type."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].change_type = "invalid"  # type: ignore
        
        result = self.validator._validate_plan_structure(invalid_plan)
        
        assert not result.is_valid
        assert any("Invalid change type" in error for error in result.errors)
    
    def test_validate_plan_structure_empty_replacement_text(self):
        """Test validation with empty replacement text for modify operation."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = ""
        
        result = self.validator._validate_plan_structure(invalid_plan)
        
        assert not result.is_valid
        assert any("Empty replacement text" in error for error in result.errors)
    
    def test_validate_evidence_mapping_valid(self):
        """Test validation of valid evidence mapping."""
        result = self.validator._validate_evidence_mapping(
            self.valid_plan, 
            self.diff_data
        )
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_validate_evidence_mapping_missing_files(self):
        """Test validation with evidence files not in diff."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].evidence.files = ["nonexistent.py"]
        
        result = self.validator._validate_evidence_mapping(
            invalid_plan, 
            self.diff_data
        )
        
        assert not result.is_valid
        assert any("Evidence files not in diff" in error for error in result.errors)
    
    def test_validate_evidence_mapping_no_files(self):
        """Test validation with no evidence files."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].evidence.files = []
        
        result = self.validator._validate_evidence_mapping(
            invalid_plan, 
            self.diff_data
        )
        
        assert not result.is_valid
        assert any("No evidence files provided" in error for error in result.errors)
    
    def test_validate_evidence_mapping_invalid_line_format(self):
        """Test validation with invalid line range format."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].evidence.lines = ["invalid-format"]
        
        result = self.validator._validate_evidence_mapping(
            invalid_plan, 
            self.diff_data
        )
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Invalid line range format" in warning for warning in result.warnings)
    
    def test_validate_readme_sections_modify_existing(self):
        """Test validation of modifying existing section."""
        result = self.validator._validate_readme_sections(
            self.valid_plan, 
            self.readme_content
        )
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_validate_readme_sections_modify_nonexistent(self):
        """Test validation of modifying non-existent section."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].section_anchor = "## NonExistent"
        
        result = self.validator._validate_readme_sections(
            invalid_plan, 
            self.readme_content
        )
        
        assert not result.is_valid
        assert any("Cannot modify non-existent section" in error for error in result.errors)
    
    def test_validate_readme_sections_add_existing(self):
        """Test validation of adding existing section."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].change_type = "add"
        
        result = self.validator._validate_readme_sections(
            invalid_plan, 
            self.readme_content
        )
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Section already exists" in warning for warning in result.warnings)
    
    def test_validate_readme_sections_duplicate_targets(self):
        """Test validation with duplicate section targets."""
        duplicate_plan = DocUpdatePlan(
            risk_level="low",
            doc_update_plan=[
                self.valid_plan.doc_update_plan[0],
                self.valid_plan.doc_update_plan[0].model_copy(deep=True)
            ]
        )
        
        result = self.validator._validate_readme_sections(
            duplicate_plan, 
            self.readme_content
        )
        
        assert not result.is_valid
        assert any("Duplicate section targets" in error for error in result.errors)
    
    def test_validate_content_quality_short_content(self):
        """Test validation of short replacement content."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = "Short"
        
        result = self.validator._validate_content_quality(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Replacement text is very short" in warning for warning in result.warnings)
    
    def test_validate_content_quality_long_content(self):
        """Test validation of very long replacement content."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = "x" * 3000
        
        result = self.validator._validate_content_quality(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Replacement text is very long" in warning for warning in result.warnings)
    
    def test_validate_content_quality_no_markdown(self):
        """Test validation of content without markdown formatting."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = "Plain text without any markdown formatting at all"
        
        result = self.validator._validate_content_quality(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Content lacks markdown formatting" in warning for warning in result.warnings)
    
    def test_validate_content_quality_api_without_code(self):
        """Test validation of API section without code examples."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = "API documentation without code examples"
        
        result = self.validator._validate_content_quality(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("API section lacks code examples" in warning for warning in result.warnings)
    
    def test_validate_content_quality_placeholder_text(self):
        """Test validation of content with placeholder text."""
        invalid_plan = self.valid_plan.model_copy(deep=True)
        invalid_plan.doc_update_plan[0].replacement_text = "TODO: Add proper documentation here"
        
        result = self.validator._validate_content_quality(invalid_plan)
        
        # Should be valid but with warning
        assert result.is_valid
        assert any("Content contains placeholder text" in warning for warning in result.warnings)
    
    def test_validate_diff_safety_sensitive_files(self):
        """Test validation of diff safety with sensitive files."""
        # Create diff with sensitive file changes
        sensitive_diff = self.diff_data.model_copy(deep=True)
        sensitive_diff.files.append({
            "path": ".github/workflows/deploy.yml",
            "status": "M",
            "language": "yaml",
            "hunks": []
        })
        
        diff_data = DiffData(**sensitive_diff.model_dump())
        result = self.validator.validate_diff_safety(diff_data)
        
        # Should be valid but with warnings
        assert result.is_valid
        assert any("Sensitive file changed" in warning for warning in result.warnings)
    
    def test_validate_diff_safety_large_diff(self):
        """Test validation of large diffs."""
        # Create diff with many hunks
        large_diff = self.diff_data.model_copy(deep=True)
        for i in range(60):  # More than 50 hunks
            large_diff.files[0].hunks.append(large_diff.files[0].hunks[0])
        
        result = self.validator.validate_diff_safety(large_diff)
        
        # Should be valid but with warnings
        assert result.is_valid
        assert any("Large diff detected" in warning for warning in result.warnings)
    
    def test_validate_diff_safety_binary_files(self):
        """Test validation with binary file changes."""
        binary_diff = self.diff_data.model_copy(deep=True)
        binary_diff.files.append({
            "path": "assets/image.png",
            "status": "A",
            "language": None,
            "hunks": []
        })
        
        diff_data = DiffData(**binary_diff.model_dump())
        result = self.validator.validate_diff_safety(diff_data)
        
        # Should be valid but with warnings
        assert result.is_valid
        assert any("Binary file changed" in warning for warning in result.warnings)
    
    def test_assess_change_risk_high_breaking_label(self):
        """Test risk assessment with breaking change label."""
        high_risk_diff = self.diff_data.model_copy(deep=True)
        if high_risk_diff.pr:
            high_risk_diff.pr.labels = ["breaking-change"]
        
        risk = self.validator.assess_change_risk(high_risk_diff, self.valid_plan)
        assert risk == "high"
    
    def test_assess_change_risk_high_breaking_commit(self):
        """Test risk assessment with breaking commit message."""
        high_risk_diff = self.diff_data.model_copy(deep=True)
        high_risk_diff.commit_messages = ["BREAKING: remove old API"]
        
        risk = self.validator.assess_change_risk(high_risk_diff, self.valid_plan)
        assert risk == "high"
    
    def test_assess_change_risk_medium_many_files(self):
        """Test risk assessment with many changed files."""
        medium_risk_diff = self.diff_data.model_copy(deep=True)
        # Add many files
        for i in range(25):  # More than 20 files
            medium_risk_diff.files.append({
                "path": f"src/file_{i}.py",
                "status": "M",
                "language": "python",
                "hunks": []
            })
        
        risk = self.validator.assess_change_risk(medium_risk_diff, self.valid_plan)
        assert risk == "medium"
    
    def test_assess_change_risk_medium_complex_plan(self):
        """Test risk assessment with complex plan."""
        complex_plan = self.valid_plan.model_copy(deep=True)
        # Add many update items
        for i in range(6):  # More than 5 items
            complex_plan.doc_update_plan.append(
                self.valid_plan.doc_update_plan[0].model_copy(deep=True)
            )
        
        risk = self.validator.assess_change_risk(self.diff_data, complex_plan)
        assert risk == "medium"
    
    def test_assess_change_risk_low(self):
        """Test risk assessment for low-risk changes."""
        risk = self.validator.assess_change_risk(self.diff_data, self.valid_plan)
        assert risk == "low"
