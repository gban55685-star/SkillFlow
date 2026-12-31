"""Automated branch routing for SkillFlow `branch` steps."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class BranchRouter:
    """Resolves `branch` step decisions via explicit overrides, regex rules, or a custom hook."""

    def __init__(
        self,
        explicit_choices: Optional[Dict[int, str]] = None,
        rules: Optional[List[Dict[str, Any]]] = None,
        decision_hook: Optional[Callable[[int, str, List[str], str], Optional[str]]] = None,
    ) -> None:
        self.explicit_choices = dict(explicit_choices or {})
        self.rules = list(rules or [])
        self.decision_hook = decision_hook

    @classmethod
    def from_rule_file(
        cls,
        rule_path: Optional[Path],
        explicit_choices: Optional[Dict[int, str]] = None,
        decision_hook: Optional[Callable[[int, str, List[str], str], Optional[str]]] = None,
    ) -> "BranchRouter":
        rules: List[Dict[str, Any]] = []
        if rule_path is not None:
            data = json.loads(Path(rule_path).read_text("utf-8"))
            rules = data.get("rules", []) if isinstance(data, dict) else data
        return cls(explicit_choices=explicit_choices, rules=rules, decision_hook=decision_hook)

    def decide(self, step_id: int, label: str, options: List[str], task_input: str) -> Optional[str]:
        if step_id in self.explicit_choices:
            choice = self.explicit_choices[step_id]
            return choice if choice in options else None

        for rule in self.rules:
            target_step = rule.get("step_id")
            if target_step is not None and int(target_step) != step_id:
                continue
            choose = rule.get("choose")
            if choose not in options:
                continue
            pattern = rule.get("match_regex")
            keywords = rule.get("match_keywords")
            if pattern and re.search(pattern, task_input, flags=re.IGNORECASE):
                return choose
            if keywords and any(str(k).lower() in task_input.lower() for k in keywords):
                return choose
            if rule.get("default") is True:
                return choose

        if self.decision_hook is not None:
            choice = self.decision_hook(step_id, label, options, task_input)
            if choice in options:
                return choice

        return None
