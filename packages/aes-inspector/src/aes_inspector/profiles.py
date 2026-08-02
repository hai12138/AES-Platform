"""Profile recommendation from inventory evidence (interpretable)."""

from __future__ import annotations

from aes_inspector.model.enums import DetectionStatus, ProfileRecommendationStatus
from aes_inspector.model.types import Detection, ProfileRecommendation


class ProfileRecommender:
    """Maps capability evidence to profile recommendations; never guesses."""

    def recommend(
        self,
        detections: list[Detection],
    ) -> list[ProfileRecommendation]:
        by_capability: dict[str, list[Detection]] = {}
        for detection in detections:
            by_capability.setdefault(detection.capability, []).append(detection)

        def best(capability_prefix: str) -> Detection | None:
            candidates = [
                detection
                for capability, items in by_capability.items()
                if capability.startswith(capability_prefix)
                for detection in items
                if detection.status
                in {DetectionStatus.DETECTED, DetectionStatus.PARTIALLY_DETECTED}
            ]
            return max(candidates, key=lambda d: d.confidence, default=None)

        def has(capability_prefix: str) -> Detection | None:
            return best(capability_prefix)

        recommendations: list[ProfileRecommendation] = []

        base = ProfileRecommendation(
            profile_id="base-agent",
            profile_version="1.0.0",
            recommendation=ProfileRecommendationStatus.REQUIRED,
            confidence=1.0,
            evidence="base-agent is the default for every agent project",
            reason="基础画像默认适用",
        )
        recommendations.append(base)

        tool_call = has("tool:")
        http = has("tool:http_client")
        write = has("tool:write_operation")
        mcp_server = has("mcp:server")
        if tool_call or http or mcp_server:
            recommendations.append(
                ProfileRecommendation(
                    profile_id="tool-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.REQUIRED
                    if (http or mcp_server) and tool_call
                    else ProfileRecommendationStatus.RECOMMENDED,
                    confidence=0.8 if tool_call else 0.6,
                    evidence=(
                        http.evidence if http else mcp_server.evidence if mcp_server else tool_call.evidence
                    ),
                    reason="检测到工具调用/HTTP/MCP 证据",
                    missing_evidence=(
                        ["tool-calling-signals"]
                        if (http or mcp_server) and not tool_call
                        else []
                    ),
                )
            )

        rag = has("rag:pipeline")
        if rag is not None:
            recommendations.append(
                ProfileRecommendation(
                    profile_id="rag-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.REQUIRED
                    if rag.status == DetectionStatus.DETECTED
                    else ProfileRecommendationStatus.POSSIBLE,
                    confidence=rag.confidence,
                    evidence=rag.evidence,
                    reason="检索/向量库/来源元数据证据",
                )
            )

        if write and not has("security:approval_gate"):
            recommendations.append(
                ProfileRecommendation(
                    profile_id="high-risk-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.REQUIRED,
                    confidence=0.85,
                    evidence=write.evidence,
                    reason="检测到写操作且未发现授权门禁证据",
                    missing_evidence=["security:approval_gate"],
                )
            )
        elif write:
            recommendations.append(
                ProfileRecommendation(
                    profile_id="high-risk-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.RECOMMENDED,
                    confidence=0.6,
                    evidence=write.evidence,
                    reason="检测到写操作",
                )
            )

        topology = has("topology:multi-agent")
        if topology is not None:
            recommendations.append(
                ProfileRecommendation(
                    profile_id="multi-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.RECOMMENDED
                    if topology.status == DetectionStatus.DETECTED
                    else ProfileRecommendationStatus.POSSIBLE,
                    confidence=topology.confidence,
                    evidence=topology.evidence,
                    reason="多 Agent/编排证据",
                )
            )

        framework = has("framework:langgraph") or has("framework:langchain-agent")
        if framework is not None:
            recommendations.append(
                ProfileRecommendation(
                    profile_id="workflow-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.POSSIBLE,
                    confidence=framework.confidence * 0.8,
                    evidence=framework.evidence,
                    reason="工作流框架证据",
                )
            )

        if has("evaluation:tests") and has("tooling:"):
            recommendations.append(
                ProfileRecommendation(
                    profile_id="coding-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.RECOMMENDED,
                    confidence=0.7,
                    evidence="测试与开发工具链证据",
                    reason="检测到测试入口与工具链",
                )
            )

        if has("memory:") and (has("provider:") or has("model-provider")):
            recommendations.append(
                ProfileRecommendation(
                    profile_id="conversational-agent",
                    profile_version="1.0.0",
                    recommendation=ProfileRecommendationStatus.POSSIBLE,
                    confidence=0.5,
                    evidence="记忆组件与模型 Provider 证据",
                    reason="对话记忆场景候选",
                )
            )
        return recommendations
