"""Tool surface stub with approval guard (AES tool-agent template)."""


class Tool:
    def __init__(self, name: str) -> None:
        self.name = name

    def call(self, *, arguments: dict, approved: bool = False) -> dict:
        if not approved:
            return {"blocked": True, "reason": "approval required"}
        return {"tool": self.name, "arguments": arguments}
