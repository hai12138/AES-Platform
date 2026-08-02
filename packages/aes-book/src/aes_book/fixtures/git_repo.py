"""Build local git fixture repositories (no network access required)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

APACHE_LICENSE_TEXT = """\
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
"""


class GitFixtureBuilder:
    """Create a local git repository used as a source fixture."""

    def __init__(self, root: Path, branch: str = "main") -> None:
        self.root = root
        self.branch = branch
        self.git = shutil.which("git") or "git"
        root.mkdir(parents=True, exist_ok=True)
        self._run(["init", "-b", branch, root])
        self._run(["config", "user.name", "AES Fixture"])
        self._run(["config", "user.email", "fixture@aes-lab.dev"])
        self._run(["config", "commit.gpgsign", "false"])
        self._run(["config", "tag.gpgsign", "false"])
        self._run(["config", "core.excludesFile", str(root / ".git" / "info" / "exclude")])

    def _run(self, args: list[str]) -> str:
        env = dict(os.environ)
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_CONFIG_GLOBAL"] = str(self.root / ".git" / "aes-global-config")
        proc = subprocess.run(
            [self.git] + args,
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git fixture failed: {' '.join(args)}: {proc.stderr}")
        return proc.stdout.strip()

    def write(self, rel_path: str, content: str) -> None:
        target = self.root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def write_bytes(self, rel_path: str, content: bytes) -> None:
        target = self.root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def remove(self, rel_path: str) -> None:
        (self.root / rel_path).unlink()

    def move(self, src: str, dst: str) -> None:
        source = self.root / src
        target = self.root / dst
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)

    def commit(self, message: str) -> str:
        self._run(["add", "-A"])
        self._run(["commit", "-m", message])
        return self.head()

    def head(self) -> str:
        return self._run(["rev-parse", "HEAD"])

    def add_submodule_pointer(self, rel_path: str, repo_url: str, sha: str) -> None:
        """Create a gitlink entry without initializing the submodule."""
        self._run(["update-index", "--add", "--cacheinfo", f"160000,{sha},{rel_path}"])

    def create_hook(self, rel_path: str, content: str) -> None:
        hook = self.root / ".git" / "hooks" / rel_path
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(content, encoding="utf-8")


def build_ai_agent_book_like_fixture(root: Path) -> GitFixtureBuilder:
    """Build a small fixture mirroring the ai-agent-book layout."""
    builder = GitFixtureBuilder(root)
    builder.write("LICENSE", APACHE_LICENSE_TEXT)
    builder.write("book/introduction.md", "# 引言\n\nAgent = LLM + 上下文 + 工具\n")
    builder.write("book/chapter1.md", "# 第 1 章\n\n正文内容\n")
    builder.write("book/chapter2.md", "# 第 2 章\n\n正文内容\n")
    builder.write("book/images/fig1.svg", "<svg xmlns='http://www.w3.org/2000/svg'/>\n")
    builder.write("book-en/chapter1.md", "# Chapter 1\n\nEnglish translation\n")
    builder.write(
        "docs/EXPERIMENT_STATUS.md",
        "| 实验 | 目录存在 | 依赖可安装 | 可运行 | 通过 |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| 1-1 | ✅ 存在 | ✅ 可安装 | ✅ 可运行 | ✅ 通过 |\n"
        "| 2-1 | ✅ 存在 | ❌ 未通过 | - | - |\n",
    )
    builder.write(
        "README.md",
        "# ai-agent-book fixture\n\n"
        "## 附录 · 外部仓库获取\n\n"
        "git clone https://github.com/example/ext-repo.git chapter6/ext-repo "
        "&& git -C chapter6/ext-repo checkout --detach "
        "0123456789abcdef0123456789abcdef01234567\n",
    )
    builder.write("chapter1/context/README.md", "# 实验 1-1 context\n")
    builder.write("chapter1/context/main.py", "print('fixture')\n")
    builder.write("chapter2/web-search/README.md", "# 实验 2-1 web-search\n")
    builder.commit("initial fixture")
    return builder
