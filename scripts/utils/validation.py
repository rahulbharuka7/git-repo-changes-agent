"""Validation utilities for ensuring safe and correct operations."""

import re
from typing import List, Set

from .models import DocUpdatePlan, DiffData, ValidationResult


class PlanValidator:
    """Validates documentation update plans for safety and correctness."""
    
    def __init__(self) -> None:
        """Initialize validator."""
        pass
    
    def validate_plan(
        self, 
        plan: DocUpdatePlan, 
        diff_data: DiffData,
        readme_content: str
    ) -> ValidationResult:
        """Validate a complete documentation update plan."""
        
        errors = []
        warnings = []
        
        # Validate plan structure
        structure_result = self._validate_plan_structure(plan)
        errors.extend(structure_result.errors)
        warnings.extend(structure_result.warnings)
        
        # Validate evidence mapping
        evidence_result = self._validate_evidence_mapping(plan, diff_data)
        errors.extend(evidence_result.errors)
        warnings.extend(evidence_result.warnings)
        
        # Validate README sections
        sections_result = self._validate_readme_sections(plan, readme_content)
        errors.extend(sections_result.errors)
        warnings.extend(sections_result.warnings)
        
        # Validate content quality
        content_result = self._validate_content_quality(plan)
        errors.extend(content_result.errors)
        warnings.extend(content_result.warnings)
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _validate_plan_structure(self, plan: DocUpdatePlan) -> ValidationResult:
        """Validate the basic structure of the plan."""
        
        errors = []
        warnings = []
        
        # Check risk level
        if plan.risk_level not in ["low", "medium", "high"]:
            errors.append(f"Invalid risk level: {plan.risk_level}")
        
        # Check plan items
        if not plan.doc_update_plan:
            warnings.append("Plan contains no update items")
        
        for i, item in enumerate(plan.doc_update_plan):
            # Check section anchor
            if not item.section_anchor.strip():
                errors.append(f"Item {i}: Empty section anchor")
            elif not item.section_anchor.startswith('#'):
                warnings.append(f"Item {i}: Section anchor should start with #")
            
            # Check rationale
            if not item.rationale.strip():
                errors.append(f"Item {i}: Empty rationale")
            elif len(item.rationale) < 10:
                warnings.append(f"Item {i}: Rationale is very short")
            
            # Check change type
            if item.change_type not in ["modify", "add", "remove"]:
                errors.append(f"Item {i}: Invalid change type: {item.change_type}")
            
            # Check replacement text
            if item.change_type != "remove" and not item.replacement_text.strip():
                errors.append(f"Item {i}: Empty replacement text for {item.change_type} operation")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _validate_evidence_mapping(
        self, 
        plan: DocUpdatePlan, 
        diff_data: DiffData
    ) -> ValidationResult:
        """Validate that evidence correctly maps to diff data."""
        
        errors = []
        warnings = []
        
        # Get all file paths from diff
        diff_files = {f.path for f in diff_data.files}
        
        for i, item in enumerate(plan.doc_update_plan):
            # Check evidence files exist
            if not item.evidence.files:
                errors.append(f"Item {i}: No evidence files provided")
                continue
            
            missing_files = []
            for file_path in item.evidence.files:
                if file_path not in diff_files:
                    missing_files.append(file_path)
            
            if missing_files:
                errors.append(f"Item {i}: Evidence files not in diff: {missing_files}")
            
            # Check line ranges format
            if not item.evidence.lines:
                warnings.append(f"Item {i}: No line ranges provided in evidence")
            else:
                for line_range in item.evidence.lines:
                    if not re.match(r'^[+-]\d+(-\d+)?$', line_range):
                        warnings.append(f"Item {i}: Invalid line range format: {line_range}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _validate_readme_sections(
        self, 
        plan: DocUpdatePlan, 
        readme_content: str
    ) -> ValidationResult:
        """Validate README section operations."""
        
        errors = []
        warnings = []
        
        # Extract existing sections
        existing_sections = self._extract_sections(readme_content)
        
        for i, item in enumerate(plan.doc_update_plan):
            section_name = item.section_anchor.strip().lower()
            
            # Check for section existence vs. operation type
            section_exists = any(
                section.lower() == section_name 
                for section in existing_sections
            )
            
            if item.change_type in ["modify", "remove"] and not section_exists:
                errors.append(f"Item {i}: Cannot {item.change_type} non-existent section: {item.section_anchor}")
            
            if item.change_type == "add" and section_exists:
                warnings.append(f"Item {i}: Section already exists, will modify instead: {item.section_anchor}")
        
        # Check for duplicate section targets
        section_targets = [item.section_anchor.lower() for item in plan.doc_update_plan]
        duplicates = [s for s in section_targets if section_targets.count(s) > 1]
        if duplicates:
            errors.append(f"Duplicate section targets: {set(duplicates)}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _validate_content_quality(self, plan: DocUpdatePlan) -> ValidationResult:
        """Validate the quality of replacement content."""
        
        errors = []
        warnings = []
        
        for i, item in enumerate(plan.doc_update_plan):
            if item.change_type == "remove":
                continue
            
            content = item.replacement_text.strip()
            
            # Check content length
            if len(content) < 20:
                warnings.append(f"Item {i}: Replacement text is very short")
            elif len(content) > 2000:
                warnings.append(f"Item {i}: Replacement text is very long")
            
            # Check for markdown formatting
            if not re.search(r'[#*`\[\]()]', content):
                warnings.append(f"Item {i}: Content lacks markdown formatting")
            
            # Check for code examples in API sections
            if "api" in item.section_anchor.lower():
                if not re.search(r'```|`[^`]+`', content):
                    warnings.append(f"Item {i}: API section lacks code examples")
            
            # Check for placeholder text
            placeholders = ["TODO", "FIXME", "...", "placeholder", "example"]
            if any(placeholder.lower() in content.lower() for placeholder in placeholders):
                warnings.append(f"Item {i}: Content contains placeholder text")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def _extract_sections(self, readme_content: str) -> List[str]:
        """Extract section headers from README content."""
        
        sections = []
        for line in readme_content.split('\n'):
            if line.strip().startswith('##'):
                sections.append(line.strip())
        
        return sections
    
    def validate_diff_safety(self, diff_data: DiffData) -> ValidationResult:
        """Validate that diff operations are safe to process."""
        
        errors = []
        warnings = []
        
        # Check for suspicious file changes
        sensitive_files = {
            ".github/workflows", "Dockerfile", "docker-compose.yml",
            ".env", "secrets.yml", "config/production"
        }
        
        for file_change in diff_data.files:
            if any(sensitive in file_change.path for sensitive in sensitive_files):
                warnings.append(f"Sensitive file changed: {file_change.path}")
        
        # Check for large diffs
        total_changes = sum(len(f.hunks) for f in diff_data.files)
        if total_changes > 50:
            warnings.append(f"Large diff detected: {total_changes} hunks")
        
        # Check for binary files
        binary_extensions = {".jpg", ".png", ".gif", ".pdf", ".zip", ".tar.gz"}
        for file_change in diff_data.files:
            if any(file_change.path.endswith(ext) for ext in binary_extensions):
                warnings.append(f"Binary file changed: {file_change.path}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    def assess_change_risk(
        self, 
        diff_data: DiffData, 
        plan: DocUpdatePlan
    ) -> str:
        """Assess the overall risk level of changes."""
        
        risk_factors = []
        
        # Check PR labels for risk indicators
        if diff_data.pr and diff_data.pr.labels:
            high_risk_labels = {"breaking-change", "major", "security"}
            if any(label in high_risk_labels for label in diff_data.pr.labels):
                risk_factors.append("high_risk_label")
        
        # Check commit messages for risk indicators
        risk_keywords = {"breaking", "remove", "delete", "deprecate", "major"}
        for msg in diff_data.commit_messages:
            if any(keyword in msg.lower() for keyword in risk_keywords):
                risk_factors.append("risk_keyword_in_commit")
                break
        
        # Check number of files changed
        if len(diff_data.files) > 20:
            risk_factors.append("many_files_changed")
        
        # Check plan complexity
        if len(plan.doc_update_plan) > 5:
            risk_factors.append("complex_plan")
        
        # Determine risk level
        if len(risk_factors) >= 3 or "high_risk_label" in risk_factors:
            return "high"
        elif len(risk_factors) >= 2:
            return "medium"
        else:
            return "low"
