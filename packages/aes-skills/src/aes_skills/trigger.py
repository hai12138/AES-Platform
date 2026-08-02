"""Deterministic trigger matching for skills."""

from __future__ import annotations

import re
from typing import Any

from aes_skills.model.types import SkillSource


class TriggerMatcher:
    """Match a prompt against a skill's trigger policy (no tools called)."""

    def match(
        self,
        skill: SkillSource,
        prompt: str,
        *,
        explicit_invocation: bool = False,
    ) -> dict[str, Any]:
        lowered = prompt.lower()
        policy = skill.trigger_policy or {}
        positive = [str(item).lower() for item in policy.get("positive_intents", [])]
        negative = [str(item).lower() for item in policy.get("negative_intents", [])]
        names = [
            str(item).lower() for item in policy.get("explicit_invocation_names", [])
        ]
        if explicit_invocation:
            matched = any(name in lowered for name in names) or any(
                name in lowered for name in [skill.name.lower(), skill.skill_id.lower()]
            )
            return {
                "triggered": matched,
                "mode": "explicit",
                "confidence": 1.0 if matched else 0.0,
                "reason": "explicit invocation" if matched else "no explicit name",
            }
        if any(item in lowered for item in negative):
            return {
                "triggered": False,
                "mode": "implicit",
                "confidence": 0.0,
                "reason": "negative intent matched",
            }
        positive_hits = [item for item in positive if item in lowered]
        if positive_hits:
            return {
                "triggered": True,
                "mode": "implicit",
                "confidence": min(1.0, 0.5 + 0.1 * len(positive_hits)),
                "reason": f"positive intents: {positive_hits[:3]}",
            }
        return {
            "triggered": False,
            "mode": "implicit",
            "confidence": 0.0,
            "reason": "no positive intent matched",
        }

    def select(
        self,
        skills: list[SkillSource],
        prompt: str,
        *,
        explicit_invocation: bool = False,
    ) -> list[dict[str, Any]]:
        candidates = []
        for skill in skills:
            result = self.match(
                skill, prompt, explicit_invocation=explicit_invocation
            )
            if result["triggered"]:
                candidates.append(
                    {
                        "skill_id": skill.skill_id,
                        "name": skill.name,
                        "confidence": result["confidence"],
                        "reason": result["reason"],
                        "priority": skill.trigger_policy.get("priority", 0),
                    }
                )
        candidates.sort(key=lambda item: (item["priority"], item["confidence"]), reverse=True)
        return candidates
