"""Classification utilities for determining change relevance."""

from typing import List

from .diff_parser import DiffParser
from .models import DiffData, RelevanceClassification


class ChangeClassifier:
    """Classifies changes for documentation relevance."""
    
    def __init__(self) -> None:
        """Initialize classifier with diff parser."""
        self.parser = DiffParser()
    
    def classify_changes(self, diff_data: DiffData) -> RelevanceClassification:
        """Classify all changes in the diff data."""
        
        api_changes = []
        cli_changes = []
        config_changes = []
        deps_changes = []
        other = []
        
        for file_change in diff_data.files:
            # Skip deleted files for most classifications
            if file_change.status == "D":
                other.append(f"Deleted file: {file_change.path}")
                continue
            
            # API changes
            functions = self.parser.extract_added_functions(file_change)
            classes = self.parser.extract_added_classes(file_change)
            routes = self.parser.extract_api_routes(file_change)
            
            if functions:
                api_changes.extend([
                    f"Added function {func} in {file_change.path}" 
                    for func in functions
                ])
            
            if classes:
                api_changes.extend([
                    f"Added class {cls} in {file_change.path}" 
                    for cls in classes
                ])
            
            if routes:
                api_changes.extend([
                    f"Added route {route} in {file_change.path}" 
                    for route in routes
                ])
            
            # CLI changes
            commands = self.parser.extract_cli_commands(file_change)
            if commands:
                cli_changes.extend([
                    f"Added CLI command/flag {cmd} in {file_change.path}" 
                    for cmd in commands
                ])
            
            # Config changes
            config_keys = self.parser.extract_config_keys(file_change)
            if config_keys:
                config_changes.extend([
                    f"Added config key {key} in {file_change.path}" 
                    for key in config_keys
                ])
            
            # Dependency changes
            deps = self.parser.extract_dependency_changes(file_change)
            if deps:
                deps_changes.extend([
                    f"Added dependency {dep} in {file_change.path}" 
                    for dep in deps
                ])
            
            # Other significant changes
            if file_change.status == "A":
                other.append(f"Added new file: {file_change.path}")
            elif file_change.status == "R":
                other.append(f"Renamed file: {file_change.path}")
        
        return RelevanceClassification(
            api_changes=api_changes,
            cli_changes=cli_changes,
            config_changes=config_changes,
            deps_changes=deps_changes,
            other=other
        )
    
    def is_documentation_relevant(self, classification: RelevanceClassification) -> bool:
        """Check if changes are relevant for documentation updates."""
        return bool(
            classification.api_changes or 
            classification.cli_changes or 
            classification.config_changes or 
            classification.deps_changes
        )
    
    def get_change_summary(self, classification: RelevanceClassification) -> str:
        """Get a concise summary of changes."""
        summary_parts = []
        
        if classification.api_changes:
            summary_parts.append(f"{len(classification.api_changes)} API changes")
        
        if classification.cli_changes:
            summary_parts.append(f"{len(classification.cli_changes)} CLI changes")
        
        if classification.config_changes:
            summary_parts.append(f"{len(classification.config_changes)} config changes")
        
        if classification.deps_changes:
            summary_parts.append(f"{len(classification.deps_changes)} dependency changes")
        
        if not summary_parts:
            return "No significant changes detected"
        
        return ", ".join(summary_parts)
    
    def assess_risk_level(
        self, 
        diff_data: DiffData, 
        classification: RelevanceClassification
    ) -> str:
        """Assess the risk level of changes."""
        
        # Check for high-risk indicators
        high_risk_indicators = [
            "breaking-change" in (diff_data.pr.labels if diff_data.pr else []),
            any("remove" in change.lower() or "delete" in change.lower() 
                for change in classification.api_changes),
            any("BREAKING" in msg for msg in diff_data.commit_messages),
        ]
        
        if any(high_risk_indicators):
            return "high"
        
        # Check for medium-risk indicators
        medium_risk_indicators = [
            len(classification.api_changes) > 5,
            len(classification.deps_changes) > 3,
            any("major" in msg.lower() for msg in diff_data.commit_messages),
        ]
        
        if any(medium_risk_indicators):
            return "medium"
        
        return "low"
    
    def filter_relevant_files(self, diff_data: DiffData) -> List[str]:
        """Filter files that are relevant for documentation."""
        relevant_files = []
        
        for file_change in diff_data.files:
            # Include files with API/CLI/config changes
            if (self.parser.extract_added_functions(file_change) or
                self.parser.extract_added_classes(file_change) or
                self.parser.extract_api_routes(file_change) or
                self.parser.extract_cli_commands(file_change) or
                self.parser.extract_config_keys(file_change) or
                self.parser.extract_dependency_changes(file_change)):
                relevant_files.append(file_change.path)
        
        return relevant_files
