import React, { useCallback, useEffect, useState } from "react";
import { get, post } from "../api.js";

// 并排口径：每行以结点为骨，左侧是枚举树（含树根号），右侧是配置核证。
// 配置列只取核证表，绝不读描述符本的配置摘要；树根号左右必须一致。
function 并排(树, 核) {
  const 按结点 = new Map((核?.行 || []).map((r) => [r.结点号, r]));
  return (树 || []).map((n) => ({
    口号: n.口号,
    结点号: n.结点号,
    名: n.名,
    层深: n.层深,
    树根号: 按结点.get(n.结点号)?.树根号 || "",
    当前树根: 按结点.get(n.结点号)?.当前树根 || "",
    配置号: 按结点.get(n.结点号)?.配置号 || "",
    有效否: 按结点.get(n.结点号)?.有效否 || "未绑",
    核对点: 按结点.get(n.结点号)?.核对点 || "未绑",
  }));
}

export default function 枚举树() {
  const [树, set树] = useState([]);
  const [核, set核] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setErr("");
    const [t, c] = await Promise.all([get("/api/枚举树"), get("/api/配置/核证")]);
    set树(t);
    set核(c);
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 行 = 并排(树, 核);

  async function 绑写(n) {
    setErr("");
    setMsg("");
    try {
      const 出 = await post("/api/配置/绑写", {
        配置号: n.配置号 || `cfg-${n.结点号}`,
        结点号: n.结点号,
      });
      setMsg(
        `${出.配置号} → ${n.结点号}：${出.核对点}（有效否 ${出.有效否 ? "是" : "否"}）`
      );
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  }

  return (
    <section>
      <h2 className="块题">枚举树 · 配置并排</h2>
      <p className="说明">
        左为枚举树结点与树根号，右为配置核证（配置号 ↔ 结点号 ↔ 有效否 ↔
        核对点）。配置列只读绑定表；描述符本的配置摘要不参与核证。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load().catch((e) => setErr(String(e.message || e)))}>
          刷新
        </button>
        <a className="次 下载" href="/api/配置/样张.csv" download>
          下载并排样张
        </a>
      </div>
      {msg ? <p className="提示">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}
      {核 ? (
        <p className="提示">
          核证全过：{" "}
          <span className={核.全过 ? "徽通" : "徽破"}>{核.全过 ? "是" : "否"}</span>
        </p>
      ) : null}
      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>口号</th>
              <th>结点号</th>
              <th>名</th>
              <th>层深</th>
              <th>树根号</th>
              <th>当前树根</th>
              <th>配置号</th>
              <th>有效否</th>
              <th>核对点</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {行.length === 0 ? (
              <tr>
                <td colSpan={10}>暂无结点</td>
              </tr>
            ) : (
              行.map((n) => (
                <tr key={n.结点号}>
                  <td>{n.口号}</td>
                  <td>{n.结点号}</td>
                  <td>{n.名}</td>
                  <td>{n.层深}</td>
                  <td>{n.树根号 || "—"}</td>
                  <td>{n.当前树根 || "—"}</td>
                  <td>{n.配置号 || "—"}</td>
                  <td>
                    <span className={n.有效否 === "是" ? "徽通" : "徽破"}>
                      {n.有效否}
                    </span>
                  </td>
                  <td>{n.核对点}</td>
                  <td>
                    <button className="次" type="button" onClick={() => 绑写(n)}>
                      绑到本结点
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
