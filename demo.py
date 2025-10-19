#!/usr/bin/env python3
"""Demo script showing Git Changes Agent functionality."""

import json
import tempfile
from pathlib import Path

from scripts.utils.classify import ChangeClassifier
from scripts.utils.models import DiffData, DocUpdateItem, DocUpdatePlan, Evidence
from scripts.utils.readme_editor import ReadmeEditor
from scripts.utils.validation import PlanValidator


def create_demo_diff() -> DiffData:
    """Create a realistic demo diff for demonstration."""
    
    demo_diff = {
        "base": "abc123def456",
        "head": "def456ghi789", 
        "files": [
            {
                "path": "src/api.py",
                "status": "M",
                "language": "python",
                "hunks": [
                    {
                        "old_start": 50,
                        "old_lines": 0,
                        "new_start": 50,
                        "new_lines": 8,
                        "patch": "@@ -50,0 +50,8 @@\n+def create_user(user_data: dict) -> User:\n+    \"\"\"Create a new user.\n+    \n+    Args:\n+        user_data: User information dictionary\n+    \n+    Returns:\n+        Created User object\n+    \"\"\"\n+    return User.create(**user_data)"
                    }
                ]
            },
            {
                "path": "src/routes.py", 
                "status": "M",
                "language": "python",
                "hunks": [
                    {
                        "old_start": 25,
                        "old_lines": 0,
                        "new_start": 25,
                        "new_lines": 6,
                        "patch": "@@ -25,0 +25,6 @@\n+@app.post(\"/api/v1/users\")\n+async def create_user_endpoint(user: UserCreate):\n+    \"\"\"Create user endpoint.\"\"\"\n+    result = create_user(user.dict())\n+    return {\"user\": result, \"status\": \"created\"}"
                    }
                ]
            },
            {
                "path": "cli/user_commands.py",
                "status": "A",
                "language": "python", 
                "hunks": [
                    {
                        "old_start": 0,
                        "old_lines": 0,
                        "new_start": 1,
                        "new_lines": 10,
                        "patch": "@@ -0,0 +1,10 @@\n+import click\n+\n+@click.command()\n+@click.option(\"--name\", required=True, help=\"User name\")\n+@click.option(\"--email\", required=True, help=\"User email\")\n+def create_user(name, email):\n+    \"\"\"Create a new user via CLI.\"\"\"\n+    user_data = {\"name\": name, \"email\": email}\n+    # Implementation here\n+    click.echo(f\"Created user: {name}\")"
                    }
                ]
            },
            {
                "path": "requirements.txt",
                "status": "M",
                "language": None,
                "hunks": [
                    {
                        "old_start": 15,
                        "old_lines": 0,
                        "new_start": 15,
                        "new_lines": 2,
                        "patch": "@@ -15,0 +15,2 @@\n+sqlalchemy>=2.0.0\n+alembic>=1.12.0"
                    }
                ]
            }
        ],
        "commit_messages": [
            "feat(api): add user creation endpoint",
            "feat(cli): add create-user command",
            "deps: add database dependencies"
        ],
        "pr": {
            "title": "Add user management functionality",
            "body": "This PR adds the ability to create users via both API and CLI interfaces.",
            "labels": ["feature", "api", "cli"],
            "number": 42
        }
    }
    
    return DiffData(**demo_diff)


def create_demo_readme() -> str:
    """Create a demo README for testing."""
    
    return """# Demo Project

A demonstration project for the Git Changes Agent.

## Overview

This project showcases automatic README updates based on code changes.

## Installation

Install the project:

```bash
pip install -r requirements.txt
```

## Usage

Basic usage:

```bash
python main.py
```

## API

### Current Endpoints

- `GET /health` - Health check endpoint

## CLI

### Available Commands

- `health` - Check application health

## Configuration

Configure the application with environment variables:

- `DATABASE_URL` - Database connection string
- `DEBUG` - Enable debug mode

## Changelog

### v1.0.0

- Initial release
"""


def create_demo_plan() -> DocUpdatePlan:
    """Create a demo update plan."""
    
    return DocUpdatePlan(
        risk_level="low",
        doc_update_plan=[
            DocUpdateItem(
                section_anchor="## API",
                rationale="Add documentation for new user creation endpoint",
                evidence=Evidence(
                    files=["src/routes.py", "src/api.py"],
                    lines=["+25-30", "+50-57"]
                ),
                change_type="modify",
                replacement_text="""### Current Endpoints

- `GET /health` - Health check endpoint
- `POST /api/v1/users` - Create a new user

### POST /api/v1/users

Create a new user in the system.

**Request Body:**
```json
{
  "name": "John Doe",
  "email": "john@example.com"
}
```

**Response:**
```json
{
  "user": {
    "id": 123,
    "name": "John Doe", 
    "email": "john@example.com"
  },
  "status": "created"
}
```

**Example:**
```bash
curl -X POST http://localhost:8000/api/v1/users \\
  -H "Content-Type: application/json" \\
  -d '{"name": "John Doe", "email": "john@example.com"}'
```"""
            ),
            DocUpdateItem(
                section_anchor="## CLI",
                rationale="Add documentation for new create-user command",
                evidence=Evidence(
                    files=["cli/user_commands.py"],
                    lines=["+1-10"]
                ),
                change_type="modify",
                replacement_text="""### Available Commands

- `health` - Check application health
- `create-user` - Create a new user

### create-user

Create a new user via command line interface.

**Options:**
- `--name` (required) - User's full name
- `--email` (required) - User's email address

**Example:**
```bash
python cli.py create-user --name "John Doe" --email "john@example.com"
```"""
            ),
            DocUpdateItem(
                section_anchor="## Configuration",
                rationale="Update configuration with new database requirements",
                evidence=Evidence(
                    files=["requirements.txt"],
                    lines=["+15-16"]
                ),
                change_type="modify",
                replacement_text="""Configure the application with environment variables:

- `DATABASE_URL` - Database connection string (required for user management)
- `DEBUG` - Enable debug mode
- `DB_POOL_SIZE` - Database connection pool size (default: 5)

**Database Setup:**

The application now requires a database for user management. Set up your database:

```bash
# PostgreSQL example
export DATABASE_URL="postgresql://user:password@localhost/dbname"

# SQLite example  
export DATABASE_URL="sqlite:///./app.db"
```

Run migrations:
```bash
alembic upgrade head
```"""
            )
        ]
    )


def run_demo() -> None:
    """Run the complete demo workflow."""
    
    print("🤖 Git Changes Agent Demo")
    print("=" * 50)
    
    # Step 1: Create demo data
    print("\n1. Creating demo diff data...")
    diff_data = create_demo_diff()
    print(f"   ✓ Created diff with {len(diff_data.files)} changed files")
    print(f"   ✓ Commit messages: {len(diff_data.commit_messages)}")
    print(f"   ✓ PR: #{diff_data.pr.number if diff_data.pr else 'N/A'}")
    
    # Step 2: Classify changes
    print("\n2. Classifying changes...")
    classifier = ChangeClassifier()
    classification = classifier.classify_changes(diff_data)
    
    print(f"   ✓ API changes: {len(classification.api_changes)}")
    print(f"   ✓ CLI changes: {len(classification.cli_changes)}")
    print(f"   ✓ Dependency changes: {len(classification.deps_changes)}")
    print(f"   ✓ Documentation relevant: {classifier.is_documentation_relevant(classification)}")
    
    # Show classification details
    if classification.api_changes:
        print("     API changes:")
        for change in classification.api_changes[:3]:
            print(f"       - {change}")
    
    if classification.cli_changes:
        print("     CLI changes:")
        for change in classification.cli_changes[:3]:
            print(f"       - {change}")
    
    # Step 3: Create demo plan (simulating LLM output)
    print("\n3. Creating update plan (simulated LLM output)...")
    plan = create_demo_plan()
    print(f"   ✓ Risk level: {plan.risk_level}")
    print(f"   ✓ Update items: {len(plan.doc_update_plan)}")
    
    for i, item in enumerate(plan.doc_update_plan):
        print(f"     {i+1}. {item.change_type.title()} {item.section_anchor}")
        print(f"        Evidence: {', '.join(item.evidence.files)}")
    
    # Step 4: Validate plan
    print("\n4. Validating plan...")
    readme_content = create_demo_readme()
    validator = PlanValidator()
    validation_result = validator.validate_plan(plan, diff_data, readme_content)
    
    print(f"   ✓ Valid: {validation_result.is_valid}")
    print(f"   ✓ Errors: {len(validation_result.errors)}")
    print(f"   ✓ Warnings: {len(validation_result.warnings)}")
    
    if validation_result.warnings:
        print("     Warnings:")
        for warning in validation_result.warnings[:3]:
            print(f"       - {warning}")
    
    # Step 5: Apply changes
    print("\n5. Applying changes to README...")
    
    # Create temporary README file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(readme_content)
        temp_readme_path = f.name
    
    try:
        editor = ReadmeEditor(temp_readme_path)
        changes_made = editor.apply_plan(plan)
        
        print(f"   ✓ Changes applied: {changes_made}")
        
        if changes_made:
            # Show diff preview
            diff_preview = editor.get_diff_preview()
            print("\n   📝 Changes preview (first 10 lines):")
            for line in diff_preview.split('\n')[:10]:
                print(f"     {line}")
            if len(diff_preview.split('\n')) > 10:
                print("     ...")
            
            # Validate markdown
            markdown_issues = editor.validate_markdown()
            print(f"   ✓ Markdown validation issues: {len(markdown_issues)}")
            
            # Show final sections
            final_sections = editor.list_sections()
            print(f"   ✓ Final README sections: {len(final_sections)}")
            
            # Save changes
            saved = editor.save()
            print(f"   ✓ Changes saved: {saved}")
            
            # Show updated content sample
            print("\n   📄 Updated README sample:")
            updated_content = Path(temp_readme_path).read_text()
            api_section_start = updated_content.find("## API")
            if api_section_start != -1:
                api_section = updated_content[api_section_start:api_section_start+500]
                print("     " + api_section.replace('\n', '\n     ')[:400] + "...")
    
    finally:
        # Clean up
        Path(temp_readme_path).unlink(missing_ok=True)
    
    # Step 6: Summary
    print("\n6. Demo Summary")
    print("   ✓ Diff collection and parsing")
    print("   ✓ Change classification")
    print("   ✓ Update plan generation (simulated)")
    print("   ✓ Plan validation")
    print("   ✓ README section updates")
    print("   ✓ Markdown validation")
    
    print(f"\n🎉 Demo completed successfully!")
    print("\nTo run the agent on real commits:")
    print("   make run-local BASE_SHA=<base> HEAD_SHA=<head>")
    print("\nTo test with your last commit:")
    print("   make test-last-commit")


if __name__ == "__main__":
    run_demo()
