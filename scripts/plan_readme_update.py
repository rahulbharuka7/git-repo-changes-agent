#!/usr/bin/env python3
"""Plan README updates using LLM analysis."""

import json
import os
import sys
from pathlib import Path
from typing import Dict, Optional

import click

# Add utils to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.classify import ChangeClassifier
from utils.llm import LLMPlanner, LLMError
from utils.models import DiffData
from utils.validation import PlanValidator


@click.command()
@click.option(
    "--diff",
    type=click.Path(exists=True),
    help="Diff data JSON file",
    required=True
)
@click.option(
    "--readme",
    type=click.Path(exists=True),
    help="README.md file path",
    default="README.md"
)
@click.option(
    "--output",
    type=click.Path(),
    help="Output plan JSON file",
    default="artifacts/plan.json"
)
@click.option(
    "--llm-provider",
    type=click.Choice(["openai", "anthropic", "local"]),
    help="LLM provider",
    default=lambda: os.getenv("LLM_PROVIDER", "openai")
)
@click.option(
    "--llm-model",
    help="LLM model name",
    default=lambda: os.getenv("LLM_MODEL", "")
)
@click.option(
    "--context-dir",
    type=click.Path(exists=True),
    help="Directory with additional context files",
    default="docs"
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Show what would be done without calling LLM"
)
def main(
    diff: str,
    readme: str,
    output: str,
    llm_provider: str,
    llm_model: str,
    context_dir: str,
    dry_run: bool
) -> None:
    """Plan README updates using LLM analysis."""
    
    try:
        # Load diff data
        click.echo(f"Loading diff data from {diff}")
        with open(diff, 'r', encoding='utf-8') as f:
            diff_dict = json.load(f)
        
        diff_data = DiffData(**diff_dict)
        
        # Load README content
        click.echo(f"Loading README from {readme}")
        readme_path = Path(readme)
        if not readme_path.exists():
            click.echo(f"README file not found: {readme}", err=True)
            sys.exit(1)
        
        readme_content = readme_path.read_text(encoding='utf-8')
        
        # Classify changes
        click.echo("Classifying changes...")
        classifier = ChangeClassifier()
        classification = classifier.classify_changes(diff_data)
        
        # Check if changes are relevant
        if not classifier.is_documentation_relevant(classification):
            click.echo("No documentation-relevant changes found. Exiting.")
            
            # Create empty plan
            empty_plan = {
                "risk_level": "low",
                "doc_update_plan": []
            }
            
            # Save empty plan
            output_path = Path(output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(empty_plan, f, indent=2)
            
            print(json.dumps(empty_plan, indent=2))
            sys.exit(0)
        
        # Show classification summary
        summary = classifier.get_change_summary(classification)
        click.echo(f"Change summary: {summary}")
        
        if dry_run:
            click.echo("\nDry run - would analyze these changes:")
            if classification.api_changes:
                click.echo("API Changes:")
                for change in classification.api_changes:
                    click.echo(f"  - {change}")
            
            if classification.cli_changes:
                click.echo("CLI Changes:")
                for change in classification.cli_changes:
                    click.echo(f"  - {change}")
            
            if classification.config_changes:
                click.echo("Config Changes:")
                for change in classification.config_changes:
                    click.echo(f"  - {change}")
            
            if classification.deps_changes:
                click.echo("Dependency Changes:")
                for change in classification.deps_changes:
                    click.echo(f"  - {change}")
            
            sys.exit(0)
        
        # Load context files
        context_files = {}
        context_path = Path(context_dir)
        if context_path.exists() and context_path.is_dir():
            click.echo(f"Loading context files from {context_dir}")
            for file_path in context_path.glob("*.md"):
                if file_path.stat().st_size < 10000:  # Limit file size
                    context_files[str(file_path)] = file_path.read_text(encoding='utf-8')
        
        # Initialize LLM planner
        click.echo(f"Initializing LLM planner ({llm_provider})")
        try:
            planner = LLMPlanner(
                provider=llm_provider,
                model=llm_model if llm_model else None
            )
        except LLMError as e:
            click.echo(f"LLM initialization error: {e}", err=True)
            sys.exit(1)
        
        # Create plan
        click.echo("Generating documentation update plan...")
        try:
            plan = planner.create_plan(
                diff_data=diff_data,
                readme_content=readme_content,
                classification=classification,
                context_files=context_files if context_files else None
            )
        except LLMError as e:
            click.echo(f"LLM planning error: {e}", err=True)
            sys.exit(1)
        
        # Validate plan
        click.echo("Validating plan...")
        validator = PlanValidator()
        validation_result = validator.validate_plan(plan, diff_data, readme_content)
        
        if validation_result.errors:
            click.echo("Plan validation errors:", err=True)
            for error in validation_result.errors:
                click.echo(f"  - {error}", err=True)
            sys.exit(1)
        
        if validation_result.warnings:
            click.echo("Plan validation warnings:")
            for warning in validation_result.warnings:
                click.echo(f"  - {warning}")
        
        # Assess risk
        assessed_risk = validator.assess_change_risk(diff_data, plan)
        if assessed_risk != plan.risk_level:
            click.echo(f"Risk level adjusted from {plan.risk_level} to {assessed_risk}")
            plan.risk_level = assessed_risk  # type: ignore
        
        # Save plan
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        plan_dict = plan.model_dump()
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(plan_dict, f, indent=2)
        
        # Output to stdout for pipeline use
        print(json.dumps(plan_dict, indent=2))
        
        click.echo(f"Plan saved to {output_path}")
        click.echo(f"Risk level: {plan.risk_level}")
        click.echo(f"Update items: {len(plan.doc_update_plan)}")
        
        # Show plan summary
        if plan.doc_update_plan:
            click.echo("\nPlanned updates:")
            for i, item in enumerate(plan.doc_update_plan):
                click.echo(f"  {i+1}. {item.change_type.title()} {item.section_anchor}")
                click.echo(f"     Rationale: {item.rationale}")
                click.echo(f"     Evidence: {', '.join(item.evidence.files)}")
        else:
            click.echo("No updates planned.")
        
    except FileNotFoundError as e:
        click.echo(f"File not found: {e}", err=True)
        sys.exit(1)
    except json.JSONDecodeError as e:
        click.echo(f"Invalid JSON in diff file: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
