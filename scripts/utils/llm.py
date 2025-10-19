"""LLM interface for generating documentation update plans."""

import json
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import httpx
from pydantic import ValidationError

from .models import DocUpdatePlan, DiffData, RelevanceClassification


class LLMError(Exception):
    """LLM operation error."""
    pass


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    @abstractmethod
    def generate_plan(
        self, 
        prompt: str, 
        system_prompt: str,
        max_tokens: int = 2000
    ) -> str:
        """Generate a response from the LLM."""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""
    
    def __init__(self, api_key: str, model: str = "gpt-4-turbo-preview") -> None:
        """Initialize OpenAI provider."""
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.openai.com/v1"
    
    def generate_plan(
        self, 
        prompt: str, 
        system_prompt: str,
        max_tokens: int = 2000
    ) -> str:
        """Generate a response using OpenAI API."""
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": max_tokens,
            "temperature": 0.1,  # Low temperature for consistent output
        }
        
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=data
                )
                response.raise_for_status()
                
                result = response.json()
                return result["choices"][0]["message"]["content"]
                
        except httpx.HTTPError as e:
            raise LLMError(f"OpenAI API error: {e}") from e
        except KeyError as e:
            raise LLMError(f"Unexpected OpenAI response format: {e}") from e


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider."""
    
    def __init__(self, api_key: str, model: str = "claude-3-sonnet-20240229") -> None:
        """Initialize Anthropic provider."""
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.anthropic.com/v1"
    
    def generate_plan(
        self, 
        prompt: str, 
        system_prompt: str,
        max_tokens: int = 2000
    ) -> str:
        """Generate a response using Anthropic API."""
        
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
        
        data = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system_prompt,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,
        }
        
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{self.base_url}/messages",
                    headers=headers,
                    json=data
                )
                response.raise_for_status()
                
                result = response.json()
                return result["content"][0]["text"]
                
        except httpx.HTTPError as e:
            raise LLMError(f"Anthropic API error: {e}") from e
        except KeyError as e:
            raise LLMError(f"Unexpected Anthropic response format: {e}") from e


class LocalProvider(LLMProvider):
    """Local LLM provider (placeholder for local models)."""
    
    def __init__(self, endpoint: str, model: str = "local-model") -> None:
        """Initialize local provider."""
        self.endpoint = endpoint
        self.model = model
    
    def generate_plan(
        self, 
        prompt: str, 
        system_prompt: str,
        max_tokens: int = 2000
    ) -> str:
        """Generate a response using local LLM endpoint."""
        
        # This is a placeholder implementation
        # In practice, this would connect to a local LLM server
        # like Ollama, LocalAI, or a custom endpoint
        
        data = {
            "model": self.model,
            "prompt": f"{system_prompt}\n\nUser: {prompt}",
            "max_tokens": max_tokens,
            "temperature": 0.1,
        }
        
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(self.endpoint, json=data)
                response.raise_for_status()
                
                result = response.json()
                return result.get("response", result.get("text", ""))
                
        except httpx.HTTPError as e:
            raise LLMError(f"Local LLM error: {e}") from e


class LLMPlanner:
    """Plans documentation updates using LLM analysis."""
    
    SYSTEM_PROMPT = """You are a meticulous documentation maintainer. Your job is to analyze code changes and propose precise README updates.

CRITICAL REQUIREMENTS:
1. Only propose edits backed by explicit diff evidence
2. If uncertain or evidence is insufficient, return an empty plan
3. Focus on user-facing changes: APIs, CLI, configuration, dependencies
4. Keep updates concise and practical
5. Always include specific evidence mapping to files and line ranges

OUTPUT FORMAT:
You must respond with valid JSON matching this exact schema:
{
  "risk_level": "low|medium|high",
  "doc_update_plan": [
    {
      "section_anchor": "## Section Name",
      "rationale": "Brief explanation of why this update is needed",
      "evidence": {
        "files": ["path/to/file.py"],
        "lines": ["+120-150"]
      },
      "change_type": "modify|add|remove",
      "replacement_text": "New markdown content for this section"
    }
  ]
}

RISK ASSESSMENT:
- high: Breaking changes, API removals, major version bumps
- medium: New major features, significant API additions
- low: Minor additions, bug fixes, documentation improvements"""

    def __init__(
        self, 
        provider: str = "openai", 
        model: Optional[str] = None,
        api_key: Optional[str] = None
    ) -> None:
        """Initialize LLM planner."""
        
        # Get configuration from environment if not provided
        api_key = api_key or os.getenv("LLM_API_KEY")
        if not api_key and provider != "local":
            raise LLMError(f"LLM_API_KEY environment variable required for {provider}")
        
        # Set default models
        if not model:
            model_defaults = {
                "openai": "gpt-4-turbo-preview",
                "anthropic": "claude-3-sonnet-20240229",
                "local": "local-model"
            }
            model = model_defaults.get(provider, "gpt-4-turbo-preview")
        
        # Initialize provider
        if provider == "openai":
            self.provider = OpenAIProvider(api_key, model)
        elif provider == "anthropic":
            self.provider = AnthropicProvider(api_key, model)
        elif provider == "local":
            endpoint = os.getenv("LLM_ENDPOINT", "http://localhost:11434/api/generate")
            self.provider = LocalProvider(endpoint, model)
        else:
            raise LLMError(f"Unsupported LLM provider: {provider}")
    
    def create_plan(
        self,
        diff_data: DiffData,
        readme_content: str,
        classification: RelevanceClassification,
        context_files: Optional[Dict[str, str]] = None
    ) -> DocUpdatePlan:
        """Create a documentation update plan."""
        
        # Build the prompt
        prompt = self._build_prompt(
            diff_data, readme_content, classification, context_files
        )
        
        try:
            # Generate response from LLM
            response = self.provider.generate_plan(prompt, self.SYSTEM_PROMPT)
            
            # Parse JSON response
            response_data = json.loads(response.strip())
            
            # Validate and create plan
            plan = DocUpdatePlan(**response_data)
            
            # Validate evidence
            validated_plan = self._validate_evidence(plan, diff_data)
            
            return validated_plan
            
        except json.JSONDecodeError as e:
            raise LLMError(f"Invalid JSON response from LLM: {e}") from e
        except ValidationError as e:
            raise LLMError(f"Invalid plan structure: {e}") from e
        except Exception as e:
            raise LLMError(f"Failed to create plan: {e}") from e
    
    def _build_prompt(
        self,
        diff_data: DiffData,
        readme_content: str,
        classification: RelevanceClassification,
        context_files: Optional[Dict[str, str]] = None
    ) -> str:
        """Build the prompt for the LLM."""
        
        prompt_parts = []
        
        # Add README sections
        prompt_parts.append("=== CURRENT README SECTIONS ===")
        sections = self._extract_readme_sections(readme_content)
        for section, content in sections.items():
            prompt_parts.append(f"\n{section}")
            prompt_parts.append(content[:500] + "..." if len(content) > 500 else content)
        
        # Add change classification
        prompt_parts.append("\n=== CHANGE CLASSIFICATION ===")
        if classification.api_changes:
            prompt_parts.append("API Changes:")
            for change in classification.api_changes[:10]:  # Limit to avoid token overflow
                prompt_parts.append(f"- {change}")
        
        if classification.cli_changes:
            prompt_parts.append("CLI Changes:")
            for change in classification.cli_changes[:10]:
                prompt_parts.append(f"- {change}")
        
        if classification.config_changes:
            prompt_parts.append("Config Changes:")
            for change in classification.config_changes[:10]:
                prompt_parts.append(f"- {change}")
        
        if classification.deps_changes:
            prompt_parts.append("Dependency Changes:")
            for change in classification.deps_changes[:10]:
                prompt_parts.append(f"- {change}")
        
        # Add commit context
        if diff_data.commit_messages:
            prompt_parts.append("\n=== COMMIT MESSAGES ===")
            for msg in diff_data.commit_messages[:5]:
                prompt_parts.append(f"- {msg}")
        
        # Add PR context
        if diff_data.pr:
            prompt_parts.append("\n=== PULL REQUEST INFO ===")
            if diff_data.pr.title:
                prompt_parts.append(f"Title: {diff_data.pr.title}")
            if diff_data.pr.labels:
                prompt_parts.append(f"Labels: {', '.join(diff_data.pr.labels)}")
        
        # Add relevant diff excerpts
        prompt_parts.append("\n=== RELEVANT DIFF EXCERPTS ===")
        for file_change in diff_data.files[:5]:  # Limit files to avoid token overflow
            if file_change.hunks:
                prompt_parts.append(f"\nFile: {file_change.path}")
                for i, hunk in enumerate(file_change.hunks[:3]):  # Limit hunks
                    lines = hunk.patch.split('\n')
                    added_lines = [line for line in lines if line.startswith('+')]
                    if added_lines:
                        prompt_parts.append(f"Lines +{hunk.new_start}-{hunk.new_start + hunk.new_lines}:")
                        prompt_parts.extend(added_lines[:5])  # Limit lines
        
        return "\n".join(prompt_parts)
    
    def _extract_readme_sections(self, readme_content: str) -> Dict[str, str]:
        """Extract sections from README content."""
        sections = {}
        current_section = None
        current_content = []
        
        for line in readme_content.split('\n'):
            if line.startswith('##'):
                # Save previous section
                if current_section:
                    sections[current_section] = '\n'.join(current_content)
                
                # Start new section
                current_section = line.strip()
                current_content = []
            elif current_section:
                current_content.append(line)
        
        # Save last section
        if current_section:
            sections[current_section] = '\n'.join(current_content)
        
        return sections
    
    def _validate_evidence(
        self, 
        plan: DocUpdatePlan, 
        diff_data: DiffData
    ) -> DocUpdatePlan:
        """Validate that evidence in plan matches actual diff data."""
        
        valid_items = []
        file_paths = {f.path for f in diff_data.files}
        
        for item in plan.doc_update_plan:
            # Check if evidence files exist in diff
            if not item.evidence.files:
                continue  # Skip items without evidence
            
            has_valid_evidence = any(
                file_path in file_paths 
                for file_path in item.evidence.files
            )
            
            if has_valid_evidence and item.replacement_text.strip():
                valid_items.append(item)
        
        return DocUpdatePlan(
            risk_level=plan.risk_level,
            doc_update_plan=valid_items
        )
