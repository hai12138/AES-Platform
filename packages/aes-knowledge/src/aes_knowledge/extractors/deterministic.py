"""Deterministic knowledge extractors (13 types).

Signals combine AST node type, heading path, list/table structure, sentence
boundaries and nearby context; regexes are local helpers only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from aes_knowledge.extractors.base import Extractor, block_text, window_text
from aes_knowledge.model import (
    AtomCandidate,
    BlockRef,
    ContextWindow,
    GenerationMethod,
    KnowledgeType,
    SourceRole,
)
from aes_knowledge.version import EXTRACTOR_VERSION

SENTENCE_RE = re.compile(r"[^。！？!?\n]+[。！？!?]?")
DEFINITION_RE = re.compile(r"(是指|指的是|定义为|被定义为|称为|被称作|本质是|即)")
PRINCIPLE_RE = re.compile(r"(原则|原理|应当|应遵循|必须遵循|核心约束|关键约束)")
PATTERN_RE = re.compile(r"(模式|Pattern|How to|how to)")
ANTI_PATTERN_RE = re.compile(r"(反模式|AntiPattern|Anti-Pattern|反例)")
DECISION_RE = re.compile(r"(选择|决策|何时|When to|when to|Decision|decision)")
PROCEDURE_RE = re.compile(r"(步骤|流程|Step|Procedure|procedure)")
CHECKLIST_RE = re.compile(r"(清单|检查项|Checklist|checklist)")
METRIC_RE = re.compile(r"(指标|度量|公式|Metric|metric|评估标准)")
CONSTRAINT_RE = re.compile(r"(必须|不得|禁止|应当|建议|MUST|SHOULD|MAY|should|must|shall)")
FAILURE_RE = re.compile(r"(失败|故障|错误处理|Failure|failure|异常处理)")
EXPERIMENT_RE = re.compile(r"(实验|Experiment|试验)")
EVIDENCE_CLAIM_RE = re.compile(r"(实验表明|数据表明|结果显示|实测|研究表明|测量结果|benchmark)")
OPEN_QUESTION_RE = re.compile(r"(待研究|开放问题|尚不清楚|未解决|Open Question|future work|展望)")
TERM_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
NUMBERED_STEP_RE = re.compile(r"^(\d+[.、)．]\s*)")
CONDITION_RE = re.compile(r"(如果|当.*时|若|如果.*则)")
PAIR_RE = re.compile(r"(失败原因|问题|故障)[^。]*[:：]([^。]*)")
SOLUTION_RE = re.compile(r"(解决|修复|应对|处理|恢复|改进)[^。]*[:：]([^。]*)")
EXPERIMENT_ID_RE = re.compile(r"\b\d+-\d+\b")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_RE.findall(text) if s.strip()]


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _first_sentence(text: str) -> str:
    sentences = _sentences(text)
    return _clean(sentences[0]) if sentences else _clean(text)[:300]


def _candidate(
    context: ContextWindow,
    *,
    atom_type: KnowledgeType,
    title: str,
    statement: str,
    confidence: float,
    description: str = "",
    applies_to: list[str] | None = None,
    preconditions: list[str] | None = None,
    recommended_actions: list[str] | None = None,
    prohibited_actions: list[str] | None = None,
    limitations: list[str] | None = None,
    exceptions: list[str] | None = None,
    meta: dict | None = None,
    extractor_id: str,
) -> AtomCandidate:
    if not statement:
        return None  # type: ignore[return-value]
    primary = context.primary_block
    source_blocks = [
        BlockRef(
            source_block_id=str(primary["id"]),
            source_compile_run=str(primary.get("compile_run_id") or ""),
            source_snapshot=str(primary.get("snapshot_id") or ""),
            source_file=str(primary.get("file_path") or ""),
            role=SourceRole.PRIMARY,
            span={"start_line": primary.get("start_line"), "end_line": primary.get("end_line")},
        )
    ]
    seen_sources = {primary["id"]}
    for supporting in context.window_blocks:
        if supporting["id"] in seen_sources:
            continue
        seen_sources.add(supporting["id"])
        if len(source_blocks) >= 8:
            break
        source_blocks.append(
            BlockRef(
                source_block_id=str(supporting["id"]),
                source_compile_run=str(supporting.get("compile_run_id") or ""),
                source_snapshot=str(supporting.get("snapshot_id") or ""),
                source_file=str(supporting.get("file_path") or ""),
                role=SourceRole.SUPPORTING,
                span={
                    "start_line": supporting.get("start_line"),
                    "end_line": supporting.get("end_line"),
                },
            )
        )
    return AtomCandidate(
        atom_type=atom_type,
        title=_clean(title)[:200],
        statement=_clean(statement),
        description=_clean(description)[:2000],
        applies_to=applies_to or [],
        preconditions=preconditions or [],
        recommended_actions=recommended_actions or [],
        prohibited_actions=prohibited_actions or [],
        limitations=limitations or [],
        exceptions=exceptions or [],
        source_blocks=source_blocks,
        generation_method=GenerationMethod.DETERMINISTIC,
        extractor_id=extractor_id,
        extractor_version=EXTRACTOR_VERSION,
        confidence=confidence,
        meta=meta or {},
    )


def _heading(context: ContextWindow) -> str:
    title_path = context.title_path
    return title_path[-1] if title_path else ""


def _confidence(signals: int, total: int) -> float:
    return round(min(0.95, 0.45 + 0.25 * (signals / max(1, total))), 2)


class _Base(Extractor):
    extractor_version = EXTRACTOR_VERSION

    def extract(self, context: ContextWindow) -> list[AtomCandidate]:
        return [candidate for candidate in self._run(context) if candidate is not None]

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:  # pragma: no cover
        return []


class ConceptExtractor(_Base):
    extractor_id = "concept-definition"
    atom_type = KnowledgeType.CONCEPT

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        bold_terms = TERM_BOLD_RE.findall(text)
        definition = next((s for s in _sentences(text) if DEFINITION_RE.search(s)), "")
        term = bold_terms[0] if bold_terms else (_heading(context) if context.title_path else "")
        if not definition or not term:
            return []
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=term,
                statement=definition,
                description=window_text(context),
                confidence=_confidence(2 if bold_terms else 1, 2),
                extractor_id=self.extractor_id,
                meta={"signals": ["definition-sentence", "term-in-heading-or-bold"]},
            )
        ]


class PrincipleExtractor(_Base):
    extractor_id = "principle-statement"
    atom_type = KnowledgeType.PRINCIPLE

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        matched = [s for s in _sentences(text) if PRINCIPLE_RE.search(s)]
        if not matched and not PRINCIPLE_RE.search(heading):
            return []
        statement = _first_sentence(text) if matched else _clean(heading)
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or statement[:60],
                statement=statement,
                description=window_text(context),
                confidence=_confidence(len(matched), 2),
                extractor_id=self.extractor_id,
                meta={"signals": ["principle-keyword", "heading"]},
            )
        ]


class PatternExtractor(_Base):
    extractor_id = "pattern-heading"
    atom_type = KnowledgeType.PATTERN

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        if not (PATTERN_RE.search(heading) or (PATTERN_RE.search(text) and "优点" in text)):
            return []
        sentences = _sentences(text)
        advantages = [
            s for s in sentences if any(k in s for k in ("优点", "好处", "优势", "benefit"))
        ]
        limitations = [
            s for s in sentences if any(k in s for k in ("限制", "局限", "不适用", "limitation"))
        ]
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or _first_sentence(text)[:60],
                statement=_first_sentence(text),
                description=window_text(context),
                recommended_actions=advantages,
                limitations=limitations,
                confidence=_confidence(2, 3),
                extractor_id=self.extractor_id,
                meta={"signals": ["pattern-heading", "advantages-list"]},
            )
        ]


class AntiPatternExtractor(_Base):
    extractor_id = "antipattern-heading"
    atom_type = KnowledgeType.ANTI_PATTERN

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        if not (ANTI_PATTERN_RE.search(heading) or (ANTI_PATTERN_RE.search(text) and "缺点" in text)):
            return []
        sentences = _sentences(text)
        harms = [s for s in sentences if any(k in s for k in ("缺点", "危害", "风险", "问题", "drawback"))]
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or _first_sentence(text)[:60],
                statement=_first_sentence(text),
                description=window_text(context),
                prohibited_actions=harms,
                confidence=_confidence(2, 3),
                extractor_id=self.extractor_id,
                meta={"signals": ["antipattern-heading", "harm-list"]},
            )
        ]


class DecisionGuideExtractor(_Base):
    extractor_id = "decision-guide"
    atom_type = KnowledgeType.DECISION_GUIDE

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        conditional = CONDITION_RE.search(text)
        if not (DECISION_RE.search(heading) or DECISION_RE.search(text) and conditional):
            return []
        applies_to = [s for s in _sentences(text) if any(k in s for k in ("适用", "场景", "适用场景"))]
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or _first_sentence(text)[:60],
                statement=_first_sentence(text),
                description=window_text(context),
                applies_to=applies_to,
                preconditions=[_clean(conditional.group(0))] if conditional else [],
                confidence=_confidence(2, 3),
                extractor_id=self.extractor_id,
                meta={"signals": ["decision-heading", "condition"]},
            )
        ]


class ProcedureExtractor(_Base):
    extractor_id = "procedure-steps"
    atom_type = KnowledgeType.PROCEDURE

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        heading = _heading(context)
        primary_type = context.primary_block.get("block_type")
        if primary_type not in ("LIST", "LIST_ITEM", "HEADING"):
            return []
        window = context.window_blocks
        if not PROCEDURE_RE.search(heading):
            return []
        steps: list[str] = []
        for block in [context.primary_block, *window]:
            raw = str(block.get("raw_content") or "")
            block_type = block.get("block_type")
            if block_type == "LIST_ITEM":
                cleaned = _clean(re.sub(r"^[-*+]\s*", "", raw))
                if cleaned and cleaned not in steps:
                    steps.append(cleaned)
            elif block_type == "LIST":
                for line in raw.split("\n"):
                    if NUMBERED_STEP_RE.match(line.strip()):
                        cleaned = _clean(NUMBERED_STEP_RE.sub("", line.strip()))
                        if cleaned and cleaned not in steps:
                            steps.append(cleaned)
        if not steps:
            return []
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or "Procedure",
                statement="；".join(steps[:50]),
                description=window_text(context),
                recommended_actions=steps[:50],
                confidence=_confidence(len(steps), 3),
                extractor_id=self.extractor_id,
                meta={"signals": ["procedure-heading", "numbered-steps"], "step_count": len(steps)},
            )
        ]


class ChecklistExtractor(_Base):
    extractor_id = "checklist-items"
    atom_type = KnowledgeType.CHECKLIST

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        heading = _heading(context)
        text = block_text(context)
        primary_type = context.primary_block.get("block_type")
        if primary_type not in ("LIST", "LIST_ITEM", "HEADING"):
            return []
        items: list[str] = []
        for block in [context.primary_block, *context.window_blocks]:
            raw = str(block.get("raw_content") or "")
            for line in raw.split("\n"):
                stripped = line.strip()
                if stripped.startswith(("- [ ]", "- [x]", "- [X]", "* [ ]", "* [x]")):
                    item = _clean(re.sub(r"^[-*]\s*\[[ xX]\]\s*", "", stripped))
                    if item and item not in items:
                        items.append(item)
        if not items:
            return []
        if not (CHECKLIST_RE.search(heading) or CHECKLIST_RE.search(text)):
            return []
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or "Checklist",
                statement="；".join(items[:50]),
                recommended_actions=items[:50],
                confidence=_confidence(len(items), 2),
                extractor_id=self.extractor_id,
                meta={"signals": ["checklist-heading", "task-items"], "item_count": len(items)},
            )
        ]


class MetricExtractor(_Base):
    extractor_id = "metric-declaration"
    atom_type = KnowledgeType.METRIC

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        block_type = context.primary_block.get("block_type")
        if block_type != "METRIC_DECLARATION" and not METRIC_RE.search(text):
            return []
        formula = ""
        match = re.search(r"公式\s*[:：]\s*([^）)\n。；;！!]+)", text)
        if match:
            formula = _clean(match.group(1))
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=_heading(context) or _first_sentence(text)[:60],
                statement=_first_sentence(text),
                description=window_text(context),
                confidence=_confidence(2, 2),
                extractor_id=self.extractor_id,
                meta={"formula": formula, "signals": ["metric-declaration-block", "metric-keyword"]},
            )
        ]


class ConstraintExtractor(_Base):
    extractor_id = "constraint-statement"
    atom_type = KnowledgeType.CONSTRAINT

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        candidates: list[AtomCandidate] = []
        for sentence in _sentences(text):
            if not CONSTRAINT_RE.search(sentence):
                continue
            prohibited = any(k in sentence for k in ("不得", "禁止", "不要", "必须避免", "MUST NOT"))
            recommended = not prohibited
            candidates.append(
                _candidate(
                    context,
                    atom_type=self.atom_type,
                    title=_heading(context) or sentence[:60],
                    statement=_clean(sentence),
                    recommended_actions=[_clean(sentence)] if recommended else [],
                    prohibited_actions=[_clean(sentence)] if prohibited else [],
                    confidence=_confidence(1, 1),
                    extractor_id=self.extractor_id,
                    meta={"signals": ["constraint-keyword"], "polarity": "prohibited" if prohibited else "recommended"},
                )
            )
        return candidates


class FailureModeExtractor(_Base):
    extractor_id = "failure-mode-pair"
    atom_type = KnowledgeType.FAILURE_MODE

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        if not FAILURE_RE.search(heading) and not FAILURE_RE.search(text):
            return []
        failure = ""
        resolution = ""
        for line in text.split("\n"):
            pair = PAIR_RE.search(line)
            if pair and not failure:
                failure = _clean(pair.group(2))
            solution = SOLUTION_RE.search(line)
            if solution and not resolution:
                resolution = _clean(solution.group(2))
        if not failure and not resolution:
            failure = _first_sentence(text)
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or _first_sentence(text)[:60],
                statement=failure or _first_sentence(text),
                recommended_actions=[resolution] if resolution else [],
                confidence=_confidence(2, 3),
                extractor_id=self.extractor_id,
                meta={"resolution": resolution, "signals": ["failure-heading", "pair"]},
            )
        ]


class ExperimentClaimExtractor(_Base):
    extractor_id = "experiment-claim"
    atom_type = KnowledgeType.EXPERIMENT_CLAIM

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        heading = _heading(context)
        block_type = context.primary_block.get("block_type")
        experiment_id = EXPERIMENT_ID_RE.search(text + " " + heading)
        if (
            block_type not in ("EXPERIMENT_DECLARATION", "EXPERIMENT_STEP")
            and not EXPERIMENT_RE.search(heading)
        ):
            return []
        purpose = next((s for s in _sentences(text) if "目的" in s or "假设" in s), "")
        acceptance = next((s for s in _sentences(text) if "验收" in s or "门禁" in s), "")
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=heading or f"实验 {experiment_id.group(0)}" if experiment_id else heading,
                statement=purpose or _first_sentence(text),
                description=window_text(context),
                preconditions=[s for s in _sentences(text) if "环境" in s or "依赖" in s],
                meta={
                    "experiment_id": experiment_id.group(0) if experiment_id else None,
                    "acceptance_gate": acceptance,
                    "signals": ["experiment-declaration", "purpose/acceptance"],
                },
                confidence=_confidence(2, 3),
                extractor_id=self.extractor_id,
            )
        ]


class EvidenceClaimExtractor(_Base):
    extractor_id = "evidence-claim"
    atom_type = KnowledgeType.EVIDENCE_CLAIM

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        matched = [s for s in _sentences(text) if EVIDENCE_CLAIM_RE.search(s)]
        if not matched:
            return []
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=_first_sentence(text)[:80],
                statement=_clean(matched[0]),
                description=window_text(context),
                confidence=_confidence(len(matched), 1),
                extractor_id=self.extractor_id,
                meta={"signals": ["evidence-phrase"], "claim_count": len(matched)},
            )
        ]


class OpenQuestionExtractor(_Base):
    extractor_id = "open-question"
    atom_type = KnowledgeType.OPEN_QUESTION

    def _run(self, context: ContextWindow) -> list[AtomCandidate]:
        text = block_text(context)
        matched = [s for s in _sentences(text) if OPEN_QUESTION_RE.search(s)]
        if not matched:
            return []
        return [
            _candidate(
                context,
                atom_type=self.atom_type,
                title=_first_sentence(text)[:80],
                statement=_clean(matched[0]),
                description=window_text(context),
                confidence=0.6,
                extractor_id=self.extractor_id,
                meta={"signals": ["open-question-phrase"]},
            )
        ]


DETERMINISTIC_EXTRACTORS: tuple[Extractor, ...] = (
    ConceptExtractor(),
    PrincipleExtractor(),
    PatternExtractor(),
    AntiPatternExtractor(),
    DecisionGuideExtractor(),
    ProcedureExtractor(),
    ChecklistExtractor(),
    MetricExtractor(),
    ConstraintExtractor(),
    FailureModeExtractor(),
    ExperimentClaimExtractor(),
    EvidenceClaimExtractor(),
    OpenQuestionExtractor(),
)


def all_deterministic_extractors() -> list[Extractor]:
    return list(DETERMINISTIC_EXTRACTORS)
