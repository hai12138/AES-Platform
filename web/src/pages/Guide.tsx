import { Link } from "react-router-dom";

export function Guide() {
  return (
    <article className="doc">
      <h1>快速开始</h1>

      <h2>1. 启动 AES Lab</h2>
      <p>双击桌面或开始菜单中的 <code>AES Lab</code>，等待浏览器自动打开 Web UI。</p>

      <h2>2. 初始化工作区</h2>
      <p>在终端中运行（需要安装目录加入 PATH，或在安装目录内运行）：</p>
      <ol>
        <li>
          <code>aes setup run</code> —— 初始化数据库与内置标准；
        </li>
        <li>
          <code>aes system health</code> —— 确认整体状态为 OK；
        </li>
        <li>
          <code>aes ui status</code> —— 确认本地服务与端口。
        </li>
      </ol>

      <h2 id="import">3. 导入项目</h2>
      <ol>
        <li>
          将示例项目复制到工作区（例如 <code>examples/aes-demo-project</code>）；
        </li>
        <li>
          <code>aes project init &lt;项目路径&gt;</code> —— 生成 <code>.aes/project.yaml</code>；
        </li>
        <li>
          <code>aes project inspect &lt;项目路径&gt;</code> —— 建立项目清单；
        </li>
        <li>
          <code>aes audit &lt;项目路径&gt;</code> —— 运行标准审核并取得审计 ID。
        </li>
      </ol>
      <p>审计状态为 <code>REVIEW_REQUIRED</code> 时，后续审查操作将在此版本的 Web UI 中提供。</p>

      <h2>4. 查看日志与诊断</h2>
      <ul>
        <li>
          启动日志：<code>launcher.log</code> 与 <code>backend.log</code>（数据目录
          <code>data/logs</code>）；
        </li>
        <li>
          诊断：<code>aes system diagnostics</code>；
        </li>
        <li>
          支持包：<code>aes system support-bundle --target &lt;目录&gt;</code>。
        </li>
      </ul>

      <Link className="back-link" to="/">
        ← 返回首页
      </Link>
    </article>
  );
}
