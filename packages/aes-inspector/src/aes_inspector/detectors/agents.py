"""Agent capability detectors: providers, frameworks, tools, RAG, memory."""

from __future__ import annotations

from aes_inspector.detectors.base import Detector, safe_search
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry


class LlmProviderDetector(Detector):
    detector_id = "llm-provider"
    capability = "model-provider"

    PROVIDER_SIGNALS = {
        "openai": ("provider:openai", ["openai", "chat.completions", "OpenAI("]),
        "anthropic": ("provider:anthropic", ["anthropic", "claude", "Anthropic("]),
        "ollama": ("provider:ollama", ["ollama", "Ollama"]),
        "azure-openai": ("provider:azure-openai", ["azure_openai", "azure-openai"]),
        "google": ("provider:google", ["google.generativeai", "gemini"]),
    }

    def detect(self, files, content) -> list[Detection]:
        detections: list[Detection] = []
        for key, (capability, signals) in self.PROVIDER_SIGNALS.items():
            hits: list[str] = []
            locations: list[dict] = []
            for rel, text in sorted(content.items()):
                lowered = text.lower()
                matched = [signal for signal in signals if signal.lower() in lowered]
                if matched:
                    hits.append(rel)
                    locations.extend(self._find_lines(text, matched[0], limit=2))
            if hits:
                detections.append(
                    self._detection(
                        capability,
                        DetectionStatus.DETECTED,
                        min(1.0, 0.6 + 0.1 * len(hits)),
                        f"provider signals in {len(hits)} files",
                        files=hits[:8],
                        locations=locations[:6],
                    )
                )
        return detections or [
            self._detection(
                "model-provider",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no model provider signals",
            )
        ]


class AgentFrameworkDetector(Detector):
    detector_id = "agent-framework"
    capability = "agent-framework"

    def detect(self, files, content) -> list[Detection]:
        signals = {
            "langgraph": ("framework:langgraph", ["langgraph", "StateGraph", "create_agent"]),
            "autogen": ("framework:autogen", ["autogen", "AssistantAgent", "UserProxyAgent"]),
            "crewai": ("framework:crewai", ["crewai", "Crew(", "Agent("]),
            "llamaindex": ("framework:llamaindex", ["llama_index", "LlamaIndex", "VectorStoreIndex"]),
            "langchain-agent": ("framework:langchain-agent", ["initialize_agent", "AgentExecutor", "create_tool_calling_agent"]),
            "openai-assistants": ("framework:openai-assistants", ["assistant", "threads.create", "run.create"]),
            "anthropic-agent": ("framework:anthropic-agent", ["anthropic_agent", "AgentConfig"]),
        }
        detections: list[Detection] = []
        for key, (capability, terms) in signals.items():
            hits = [rel for rel, text in content.items() if any(t in text for t in terms)]
            if hits:
                detections.append(
                    self._detection(
                        capability,
                        DetectionStatus.DETECTED,
                        min(1.0, 0.55 + 0.1 * len(hits)),
                        f"agent framework signals in {len(hits)} files",
                        files=hits[:8],
                    )
                )
        return detections or [
            self._detection(
                "agent-framework",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no agent framework signals",
            )
        ]


class PromptDetector(Detector):
    detector_id = "prompt"
    capability = "prompt"

    SIGNALS = [
        ("system_prompt", ["system_prompt", "system prompt", "system_prompt_template"]),
        ("prompt_template", ["prompt_template", "PromptTemplate", "format_prompt"]),
        ("prompt_file", ["prompts/", ".prompt", "prompt.txt"]),
        ("message_list", ["messages = [", "chat messages", "ChatMessage"]),
    ]

    def detect(self, files, content) -> list[Detection]:
        hits: dict[str, list[str]] = {}
        for name, terms in self.SIGNALS:
            hits[name] = [
                rel for rel, text in content.items() if any(t.lower() in text.lower() for t in terms)
            ]
        found = {name: rels for name, rels in hits.items() if rels}
        if found:
            return [
                self._detection(
                    f"prompt:{name}",
                    DetectionStatus.DETECTED,
                    0.8,
                    f"{len(rels)} files with {name}",
                    files=rels[:6],
                )
                for name, rels in found.items()
            ]
        return [
            self._detection(
                "prompt",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no prompt artifacts",
            )
        ]


class ToolDetector(Detector):
    detector_id = "tool"
    capability = "tool"

    SIGNALS = [
        ("tool_definition", ["def tool", "register_tool", "@tool", r"tools\s*=\s*\[", "function call"]),
        ("tool_calling", [r"tool_calls", r"call_tool", r"tool_call", r"function_call"]),
        ("http_client", [r"httpx\.", r"requests\.", r"aiohttp", r"urllib\.request", r"fetch\("]),
        ("write_operation", [r"os\.remove", r"shutil\.rmtree", r"open\([^)]*['\"]w['\"]", r"subprocess\.run", r"file\.write"]),
    ]

    def detect(self, files, content) -> list[Detection]:
        detections: list[Detection] = []
        for name, terms in self.SIGNALS:
            hits: list[str] = []
            for rel, text in content.items():
                if any(safe_search(term, text) for term in terms):
                    hits.append(rel)
            if hits:
                detections.append(
                    self._detection(
                        f"tool:{name}",
                        DetectionStatus.DETECTED,
                        min(1.0, 0.55 + 0.1 * len(hits)),
                        f"{len(hits)} files with {name}",
                        files=hits[:8],
                    )
                )
        return detections or [
            self._detection(
                "tool",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no tool signals",
            )
        ]


class McpDetector(Detector):
    detector_id = "mcp"
    capability = "mcp"

    def detect(self, files, content) -> list[Detection]:
        server_hits = [
            rel
            for rel, text in content.items()
            if "mcp.server" in text or "FastMCP(" in text or "McpServer" in text
        ]
        client_hits = [
            rel
            for rel, text in content.items()
            if "mcp.client" in text or "McpClient" in text or "ClientSession" in text
        ]
        config_hits = [
            entry.rel_path
            for entry in files
            if "mcp" in entry.rel_path.lower() and entry.rel_path.endswith((".json", ".yaml", ".yml", ".toml"))
        ]
        detections = []
        if server_hits:
            detections.append(
                self._detection(
                    "mcp:server",
                    DetectionStatus.DETECTED,
                    0.9,
                    f"MCP server signals in {len(server_hits)} files",
                    files=server_hits[:8],
                )
            )
        if client_hits:
            detections.append(
                self._detection(
                    "mcp:client",
                    DetectionStatus.DETECTED,
                    0.9,
                    f"MCP client signals in {len(client_hits)} files",
                    files=client_hits[:8],
                )
            )
        if config_hits:
            detections.append(
                self._detection(
                    "mcp:config",
                    DetectionStatus.DETECTED,
                    0.85,
                    f"MCP config files: {len(config_hits)}",
                    files=config_hits[:8],
                )
            )
        return detections or [
            self._detection(
                "mcp",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no mcp signals",
            )
        ]


class RagDetector(Detector):
    detector_id = "rag"
    capability = "rag"

    def detect(self, files, content) -> list[Detection]:
        vector_signals = ["vectorstore", "vector_store", "embedding", "similarity_search", "retriever", "faiss", "chroma", "qdrant", "weaviate", "pinecone"]
        retrieval_signals = ["retrieve", "retriever", "search(query", "top_k", "top-k"]
        source_signals = ["source", "citation", "metadata", "reference"]
        vector_files = [
            rel for rel, text in content.items()
            if any(s in text.lower() for s in vector_signals)
        ]
        retrieval_files = [
            rel for rel, text in content.items()
            if any(s in text.lower() for s in retrieval_signals)
        ]
        source_files = [
            rel for rel, text in content.items()
            if any(s in text.lower() for s in source_signals)
        ]
        if vector_files and retrieval_files:
            return [
                self._detection(
                    "rag:pipeline",
                    DetectionStatus.DETECTED,
                    0.85,
                    f"vector store ({len(vector_files)}) + retrieval ({len(retrieval_files)}) evidence",
                    files=list(dict.fromkeys(vector_files + retrieval_files))[:10],
                    reason="combination of embedding/vector-store and retrieval signals",
                )
            ]
        if vector_files or retrieval_files:
            return [
                self._detection(
                    "rag:pipeline",
                    DetectionStatus.PARTIALLY_DETECTED,
                    0.45,
                    "partial rag evidence (single signal group)",
                    files=(vector_files + retrieval_files)[:8],
                    reason="single signal group present; needs confirmation",
                )
            ]
        if source_files:
            return [
                self._detection(
                    "rag:source-metadata",
                    DetectionStatus.PARTIALLY_DETECTED,
                    0.3,
                    "source metadata signals present without retrieval",
                    files=source_files[:6],
                )
            ]
        return [
            self._detection(
                "rag",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no rag signals",
            )
        ]


class MemoryDetector(Detector):
    detector_id = "memory"
    capability = "memory"

    def detect(self, files, content) -> list[Detection]:
        hits = [
            rel
            for rel, text in content.items()
            if any(
                signal in text.lower()
                for signal in ["memory", "conversation_history", "store_memory", "memory_saver", "Checkpointer"]
            )
        ]
        if hits:
            return [
                self._detection(
                    "memory:component",
                    DetectionStatus.DETECTED,
                    0.7,
                    f"memory signals in {len(hits)} files",
                    files=hits[:8],
                )
            ]
        return [
            self._detection(
                "memory",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no memory signals",
            )
        ]


class AgentTopologyDetector(Detector):
    detector_id = "agent-topology"
    capability = "agent-topology"

    def detect(self, files, content) -> list[Detection]:
        agent_defs = [
            rel
            for rel, text in content.items()
            if any(
                signal in text
                for signal in [
                    "class Agent", "def create_agent", "Agent(", "create_agent",
                    "agent =", "agents = [", "AgentConfig",
                ]
            )
        ]
        multi_signals = [
            rel
            for rel, text in content.items()
            if any(
                signal in text.lower()
                for signal in ["multi-agent", "team", "subagent", "handoff", "supervisor", "swarm"]
            )
        ]
        if agent_defs and multi_signals:
            return [
                self._detection(
                    "topology:multi-agent",
                    DetectionStatus.DETECTED,
                    0.75,
                    f"multiple agent definitions ({len(agent_defs)}) + orchestration signals ({len(multi_signals)})",
                    files=list(dict.fromkeys(agent_defs + multi_signals))[:10],
                    reason="orchestration/team signals present alongside multiple agent definitions",
                )
            ]
        if agent_defs:
            return [
                self._detection(
                    "topology:single-agent",
                    DetectionStatus.DETECTED,
                    0.6,
                    f"{len(agent_defs)} agent definition files without orchestration",
                    files=agent_defs[:8],
                    reason="multiple agent classes do not imply multi-agent topology",
                )
            ]
        return [
            self._detection(
                "agent-topology",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no agent definitions",
            )
        ]
