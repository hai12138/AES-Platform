import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type ConfigCatalog, type ConfigItem } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import {
  Badge,
  Card,
  ErrorBanner,
  InfoBanner,
  Loading,
  ModuleGuide,
  ToastStack,
} from "../components/ui";

function ItemValue({ item }: { item: ConfigItem }) {
  const value = item.value;
  if (item.type === "boolean") {
    return value ? "开启" : "关闭";
  }
  if (item.type === "object" && value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return "未配置";
    return (
      <span className="mono">
        {entries.map(([key, val]) => `${key}: ${String(val)}`).join(" · ")}
      </span>
    );
  }
  const text = value === undefined || value === null ? "" : String(value);
  return <span className="mono">{text || "—"}</span>;
}

function ConfigItemRow({ item }: { item: ConfigItem }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="config-item">
      <div className="config-item-head">
        <h4>{item.zh_name}</h4>
        <div className="config-item-tags">
          {item.required && <Badge label="必填" tone="warn" />}
          {item.configured === true && <Badge label="已配置" tone="ok" />}
          {item.configured === false && <Badge label="未配置" tone="dim" />}
        </div>
      </div>
      <p className="muted config-desc">{item.description}</p>
      <div className="config-item-line">
        <span className="config-value">
          <ItemValue item={item} />
        </span>
        <button className="btn btn-sm btn-ghost" onClick={() => setOpen(!open)}>
          {open ? "收起详情" : "查看说明"}
        </button>
        <Link className="btn btn-sm btn-secondary" to={item.page_href}>
          去管理
        </Link>
      </div>
      {open && (
        <dl className="kv config-meta">
          <dt>英文字段</dt>
          <dd className="mono">{item.english_field}</dd>
          <dt>用途</dt>
          <dd>{item.purpose}</dd>
          <dt>默认值</dt>
          <dd className="mono">{item.default}</dd>
          <dt>示例</dt>
          <dd className="mono">{item.example}</dd>
          <dt>风险或费用提示</dt>
          <dd>{item.risk}</dd>
          <dt>修改后何时生效</dt>
          <dd>{item.applies_when}</dd>
        </dl>
      )}
    </div>
  );
}

export function Settings() {
  const { data, loading, error, reload } = useApi<ConfigCatalog>(() => api.settingsCatalog(), []);
  const settings = useApi<{ settings: Array<{ key: string; value: string }> }>(() => api.settings(), []);
  const { items, push, remove } = useToast();
  const debugTerminal = settings.data?.settings?.find((s) => s.key === "debug.show_terminal")?.value === "1";

  async function toggleDebugTerminal(checked: boolean) {
    try {
      await api.saveSetting("debug.show_terminal", checked ? "1" : "0");
      push("ok", checked ? "已开启「显示调试终端」（开发者模式，重启后保留）" : "已关闭调试终端");
      settings.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "保存失败");
    }
  }
  const [busy, setBusy] = useState("");
  const [testResult, setTestResult] = useState("");

  async function testProvider() {
    setBusy("test-provider");
    setTestResult("");
    try {
      const result = await api.e3ProviderTest();
      setTestResult(
        result.success
          ? `连接成功 · 模型 ${result.reported_model || result.requested_model} · ${result.latency_ms}ms`
          : `连接失败 · ${result.error}（${result.error_category}）`,
      );
      push(result.success ? "ok" : "err", result.success ? "Provider 连接正常" : "Provider 连接失败");
    } catch (err) {
      push("err", err instanceof Error ? err.message : "测试失败");
    } finally {
      setBusy("");
    }
  }

  async function copyDiagnostics() {
    if (!data) return;
    const lines = [
      "AES Lab 配置中心摘要",
      `产品版本：${data.product_version}`,
      data.groups
        .flatMap((g) =>
          g.items.map((item) => `${g.zh_name} / ${item.zh_name}：${String(item.value ?? "—")}`),
        )
        .join("\n"),
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      push("ok", "配置摘要已复制到剪贴板");
    } catch {
      push("err", "无法复制，请手动选择文本");
    }
  }

  async function openLogs() {
    try {
      await api.openLogs();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法打开日志目录");
    }
  }

  async function openWorkspace() {
    try {
      await api.openWorkspace();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法打开工作区目录");
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="无法读取配置中心" />;

  return (
    <div>
      <h1 className="page-title">配置中心</h1>
      <p className="page-subtitle">
        所有用户可见配置都有中文说明。完整 Secret 永不显示明文。
      </p>

      <ModuleGuide
        title="配置中心"
        when="理解或调整执行器、模型服务、执行方案、安全与预算配置时"
        affects="执行方案、任务启动与模型调用"
        beginner="从「模型服务」创建连接并测试，再到「执行方案」组合使用；这里集中查看全部配置与生效时机。"
      >
        <p>
          每个配置项都有中文说明、用途、是否必填、默认值、风险提示与生效时机；
          Secret 只以引用形式保存，界面始终不显示明文。
        </p>
      </ModuleGuide>

      <Card title="推荐预设">
        <div className="preset-grid">
          {data.presets.map((preset) => (
            <div key={preset.preset_id} className="preset-card">
              <h4>{preset.zh_name}</h4>
              <p className="muted">{preset.description}</p>
              <p className="hint">适用于：{preset.applies_to.join("、")}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card title="开发者选项" className="mt-4">
        <label className="field" style={{ display: "block" }}>
          <input
            type="checkbox"
            checked={debugTerminal}
            onChange={(e) => void toggleDebugTerminal(e.target.checked)}
            style={{ marginRight: "0.4rem" }}
          />
          显示调试终端（默认关闭；开启后测试执行器使用可见控制台，便于排查）
        </label>
        <p className="hint">
          默认所有后台 Host / 测试 / 工具子进程以隐藏窗口启动（Windows），stdout/stderr 仍由 AES 捕获，不闪烁终端。
        </p>
      </Card>

      <InfoBanner className="mt-4">{data.secret_policy}</InfoBanner>

      {data.groups.map((group) => (
        <Card key={group.key} title={group.zh_name} className="mt-4">
          <p className="muted">{group.description}</p>
          {group.key === "model_provider" && (
            <div className="actions" style={{ margin: "0.5rem 0" }}>
              <button
                className="btn btn-sm btn-secondary"
                onClick={() => void testProvider()}
                disabled={busy === "test-provider"}
              >
                {busy === "test-provider" ? "测试中…" : "测试已配置的 Provider 连接"}
              </button>
              {testResult && <span className="hint" style={{ marginLeft: "0.5rem" }}>{testResult}</span>}
            </div>
          )}
          {group.items.length === 0 ? (
            <p className="muted">暂无已配置项。点击“去管理”进入对应页面完成配置。</p>
          ) : (
            group.items.map((item) => <ConfigItemRow key={item.key} item={item} />)
          )}
        </Card>
      ))}

      <div className="actions mt-4">
        <button className="btn btn-secondary" onClick={() => void copyDiagnostics()}>
          复制配置摘要
        </button>
        <button className="btn btn-secondary" onClick={() => void openLogs()}>
          打开日志目录
        </button>
        <button className="btn btn-secondary" onClick={() => void openWorkspace()}>
          打开工作区目录
        </button>
        <button className="btn btn-ghost" onClick={reload}>
          刷新配置
        </button>
      </div>

      <InfoBanner className="mt-4">
        受控代码任务执行通过通用 Agent Host / Model Provider / Execution Profile
        适配器实现。本页不会自动修改任何配置或源码；所有变更都通过各管理页面完成。
      </InfoBanner>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
