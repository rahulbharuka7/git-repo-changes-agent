#!/usr/bin/env python3
"""Apply README patches based on update plan."""

import json
import os
import sys
from pathlib import Path

import click

# Add utils to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.git_io import DiffCollector, GitError
from utils.models import DocUpdatePlan
from utils.readme_editor import ReadmeEditor


@click.command()
@click.option(
    "--plan",
    type=click.Path(exists=True),
    help="Update plan JSON file",
    required=True
)
@click.option(
    "--readme",
    type=click.Path(),
    help="README.md file path",
    default="README.md"
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Show what would be changed without applying"
)
@click.option(
    "--commit",
    is_flag=True,
    help="Commit changes after applying"
)
@click.option(
    "--commit-message",
    help="Custom commit message",
    default=""
)
def main(
    plan: str,
    readme: str,
    dry_run: bool,
    commit: bool,
    commit_message: str
) -> None:
    """Apply README patches based on update plan."""
    
    try:
        # Load plan
        click.echo(f"Loading plan from {plan}")
        with open(plan, 'r', encoding='utf-8') as f:
            plan_dict = json.load(f)
        
        update_plan = DocUpdatePlan(**plan_dict)
        
        # Check if there are any updates to apply
        if not update_plan.doc_update_plan:
            click.echo("No updates to apply. Exiting.")
            sys.exit(0)
        
        # Initialize README editor
        readme_path = Path(readme)
        if not readme_path.exists():
            click.echo(f"README file not found: {readme}", err=True)
            sys.exit(1)
        
        click.echo(f"Loading README from {readme}")
        editor = ReadmeEditor(str(readme_path))
        
        # Show current sections
        current_sections = editor.list_sections()
        click.echo(f"Current README sections: {len(current_sections)}")
        for section in current_sections:
            click.echo(f"  - {section}")
        
        # Apply plan
        click.echo(f"\nApplying {len(update_plan.doc_update_plan)} updates...")
        
        for i, item in enumerate(update_plan.doc_update_plan):
            click.echo(f"\n{i+1}. {item.change_type.title()} section: {item.section_anchor}")
            click.echo(f"   Rationale: {item.rationale}")
            click.echo(f"   Evidence: {', '.join(item.evidence.files)} ({', '.join(item.evidence.lines)})")
            
            if dry_run:
                click.echo(f"   Would {item.change_type} with {len(item.replacement_text)} characters")
                if item.replacement_text:
                    preview = item.replacement_text[:100].replace('\n', '\\n')
                    if len(item.replacement_text) > 100:
                        preview += "..."
                    click.echo(f"   Preview: {preview}")
            else:
                # Apply the update
                success = editor._apply_update_item(item)
                if success:
                    click.echo(f"   ✓ Applied successfully")
                else:
                    click.echo(f"   ✗ Failed to apply")
        
        # Show diff preview
        if not dry_run:
            diff_preview = editor.get_diff_preview()
            if diff_preview and diff_preview != "No changes":
                click.echo(f"\nChanges preview:")
                for line in diff_preview.split('\n')[:20]:  # Show first 20 lines
                    click.echo(f"  {line}")
                if len(diff_preview.split('\n')) > 20:
                    click.echo("  ...")
        
        # Validate markdown
        markdown_issues = editor.validate_markdown()
        if markdown_issues:
            click.echo("\nMarkdown validation issues:")
            for issue in markdown_issues:
                click.echo(f"  - {issue}")
        
        if dry_run:
            click.echo("\nDry run complete. No changes applied.")
            sys.exit(0)
        
        # Save changes
        changes_made = editor.save()
        
        if not changes_made:
            click.echo("No changes were made to README.")
            sys.exit(0)
        
        click.echo(f"✓ README updated successfully: {readme}")
        
        # Commit changes if requested
        if commit:
            try:
                collector = DiffCollector()
                
                # Generate commit message
                if not commit_message:
                    update_count = len(update_plan.doc_update_plan)
                    sections = [item.section_anchor.replace('#', '').strip() 
                              for item in update_plan.doc_update_plan]
                    sections_str = ', '.join(sections[:3])
                    if len(sections) > 3:
                        sections_str += f" and {len(sections) - 3} more"
                    
                    commit_message = f"docs(readme): sync with code changes [skip ci]\n\n"
                    commit_message += f"Updated {update_count} section(s): {sections_str}\n"
                    commit_message += f"Risk level: {update_plan.risk_level}"
                
                # Commit the changes
                commit_sha = collector.commit_changes([str(readme_path)], commit_message)
                
                if commit_sha:
                    click.echo(f"✓ Changes committed: {commit_sha[:8]}")
                else:
                    click.echo("No changes to commit")
                
            except GitError as e:
                click.echo(f"Git commit error: {e}", err=True)
                sys.exit(1)
        
        # Show final summary
        click.echo(f"\nSummary:")
        click.echo(f"  - Updates applied: {len(update_plan.doc_update_plan)}")
        click.echo(f"  - Risk level: {update_plan.risk_level}")
        click.echo(f"  - README file: {readme}")
        if commit:
            click.echo(f"  - Committed: Yes")
        
        # Show updated sections
        updated_sections = editor.list_sections()
        if len(updated_sections) != len(current_sections):
            click.echo(f"  - Sections changed: {len(current_sections)} → {len(updated_sections)}")
        
    except FileNotFoundError as e:
        click.echo(f"File not found: {e}", err=True)
        sys.exit(1)
    except json.JSONDecodeError as e:
        click.echo(f"Invalid JSON in plan file: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
