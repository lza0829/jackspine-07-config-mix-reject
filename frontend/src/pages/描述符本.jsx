import React, { useCallback, useEffect, useState } from "react";
import { get } from "../api.js";

// 描述符本与枚举树并排：左描述符快照，右枚举树树根号与绑定配置列。
// 描述符本的配置摘要只是快照，不作为核证权威；配置列取自绑定表。
export default function 描述符本() {
  const [描述, set描述] = useState([]);
  const [树, set树] = useState([]);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setErr("");
    const [d, t, c] = await Promise.all([
      get("/api/描述符本"),
      get("/api/枚举树"),
      get("/api/配置/核证"),
    ]);
    set描述(d);
    set树(t);
    set核(c);
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 结点表 = new Map(树.map((n) => [n.结点号, n]));
  const 核表 = new Map((核?.行 || []).map((r) => [r.结点号, r]));
  const 键 = Array.from(
    new Set([...描述.map((d) => d.结点号), ...树.map((n) => n.结点号)])
  );

  return (
    <section>
      <h2 className="块题">描述符本 · 枚举树并排</h2>
      <p className="说明">
        左为描述符快照，右为枚举树与绑定配置列。配置列与树根号同源绑定表；
        描述符本的配置摘要不提升为第二权威。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load().catch((e) => setErr(String(e.message || e)))}>
          刷新
        </button>
        <a className="次 下载" href="/api/配置/样张.csv" download>
          下载并排样张
        </a>
      </div>
      {err ? <p className="提示 错">{err}</p> : null}
      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>结点号</th>
              <th>描述符·厂商</th>
              <th>描述符·产品</th>
              <th>描述符·配置摘要（快照）</th>
              <th>枚举树·口号</th>
              <th>枚举树·名</th>
              <th>枚举树·树根号</th>
              <th>绑定·配置号</th>
              <th>绑定·有效否</th>
              <th>绑定·核对点</th>
            </tr>
          </thead>
          <tbody>
            {键.length === 0 ? (
              <tr>
                <td colSpan={10}>暂无结点</td>
              </tr>
            ) : (
              键.map((k) => {
                const d = 描述.find((x) => x.结点号 === k) || {};
                const n = 结点表.get(k) || {};
                const r = 核表.get(k) || {};
                return (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{d.厂商 || "—"}</td>
                    <td>{d.产品 || "—"}</td>
                    <td>{d.配置摘要 || "—"}</td>
                    <td>{n.口号 || "—"}</td>
                    <td>{n.名 || "—"}</td>
                    <td>{r.树根号 || "—"}</td>
                    <td>{r.配置号 || "—"}</td>
                    <td>
                      <span className={r.有效否 === "是" ? "徽通" : "徽破"}>
                        {r.有效否 || "未绑"}
                      </span>
                    </td>
                    <td>{r.核对点 || "未绑"}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
