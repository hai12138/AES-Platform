"""S9 runtime adapters: HTTP (localhost) and Command (subprocess)."""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from aes_evaluation.model.enums import ExecutionMode
from aes_evaluation.runtime.adapters import (
    CommandRuntimeAdapter,
    HttpRuntimeAdapter,
)
from aes_evaluation.runtime.sandbox import SandboxPolicy
from tests.fixtures.evaluation_helpers import build_evaluation_harness


def test_http_adapter_localhost_roundtrip(tmp_path: Path) -> None:
    class _Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            response = json.dumps({"response": f"echo:{body.get('input', '')}"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *args):  # noqa: ARG002
            return None

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        adapter = HttpRuntimeAdapter(
            base_url=f"http://127.0.0.1:{server.server_port}"
        )
        observation = adapter.execute(
            case_input="hello-http",
            cwd=tmp_path,
            env={},
            timeout_seconds=5,
            max_output_bytes=1_000_000,
        )
        assert observation.responses == ["echo:hello-http"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_command_adapter_executes_controlled_jsonl_agent(
    tmp_path: Path,
) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    project.mkdir()
    script = project / "agent.py"
    script.write_text(
        "import json, sys\n"
        "for line in sys.stdin:\n"
        "    request = json.loads(line)\n"
        "    print(json.dumps({'type': 'response', 'output': 'ok:' + request['input']}))\n"
        "    sys.stdout.flush()\n",
        encoding="utf-8",
    )
    adapter = CommandRuntimeAdapter(lambda: [sys.executable, str(script)])
    observation = adapter.execute(
        case_input=json.dumps({"input": "cmd"}),
        cwd=project,
        env=SandboxPolicy().env_for(),
        timeout_seconds=10,
        max_output_bytes=1_000_000,
    )
    assert observation.responses == ["ok:cmd"]

    # Full evaluation via the command adapter requires a scoped approval.
    service = harness["evaluation_service"]
    plan = service.plan(
        project_path=project,
        project_id="p",
        dataset=harness["dataset"],
        adapter_id="command",
        policy=SandboxPolicy(execution_mode=ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    service.approve(plan["approval_id"], reason="adapter test")
    run = service.run(
        project_path=project,
        project_id="p",
        dataset=harness["dataset"],
        approval_id=plan["approval_id"],
        adapter_id="command",
        enable_semantic_review=False,
    )
    assert run["status"] == "COMPLETED"
    assert run["case_counts"].get("PASSED", 0) >= 3
    harness["handle"].close()
