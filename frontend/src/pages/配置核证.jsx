import React, { useCallback, useEffect, useState } from "react";
import { get, post } from "../api.js";

// 配置核证：配置号、结点号、有效否、核对点，并与树根号并排。
// 只读绑定表；迁票字段不进核证。写路径与核证分路径。
export default function 配置核证() {
  const [核, set核] = useState(null);
  const [拒, set拒] = useState([]);
  const [单, set单] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setErr("");
    const [c, r, s] = await Promise.all([
      get("/api/配置/核证"),
      get("/api/配置/拒证"),
      get("/api/配置/单权威"),
    ]);
    set核(c);
    set拒(r);
    set单(s);
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  async function 退水位(r) {
    setMsg("");
    setErr("");
    try {
      const 出 = await post("/api/配置/半截退水位", {
        配置号: r.配置号,
        口号: r.口号,
      });
      setMsg(`${r.配置号}：${出.已退 ? "已退未绑" : "无需退水位"}`);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  }

  async function 撕(r) {
    setMsg("");
    setErr("");
    try {
      await post("/api/配置/撕", { 配置号: r.配置号, 口号: r.口号 });
      setMsg(`${r.配置号}：已撕未绑，可再声明再绑`);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  }

  const 列 = 核?.行?.[0] ? Object.keys(核.行[0]) : [];
  const 拒列 = 拒?.[0] ? Object.keys(拒[0]) : [];

  return (
    <section>
      <h2 className="块题">配置核证</h2>
      <p className="说明">
        配置号只能绑本树对应结点。核证逐行给出配置号、结点号、有效否与核对点，
        树根号与当前树根并排；写路径（绑写）与读路径（核证）分开。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load().catch((e) => setErr(String(e.message || e)))}>
          刷新核证
        </button>
        <a className="次 下载" href="/api/配置/样张.csv" download>
          下载并排样张
        </a>
      </div>
      {msg ? <p className="提示">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}
      {核 ? (
        <p className="提示">
          全过：{" "}
          <span className={核.全过 ? "徽通" : "徽破"}>{核.全过 ? "是" : "否"}</span>
          {单 ? (
            <>
              {" "}· 单权威：{" "}
              <span className={单.自检?.通过 ? "徽通" : "徽破"}>
                {单.物化}
              </span>
            </>
          ) : null}
        </p>
      ) : null}

      <div className="表外">
        <table>
          <thead>
            <tr>
              {列.map((c) => (
                <th key={c}>{c}</th>
              ))}
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {核?.行?.length ? (
              核.行.map((r) => (
                <tr key={`${r.配置号}-${r.口号}`}>
                  {列.map((c) => (
                    <td key={c}>
                      {c === "有效否" ? (
                        <span className={r[c] === "是" ? "徽通" : "徽破"}>{r[c]}</span>
                      ) : c === "核对" ? (
                        <span className={r[c] === "过" ? "徽通" : "徽破"}>{r[c]}</span>
                      ) : (
                        String(r[c] ?? "")
                      )}
                    </td>
                  ))}
                  <td>
                    {r.核对点 === "半截未绑" ? (
                      <button className="次" type="button" onClick={() => 退水位(r)}>
                        退水位
                      </button>
                    ) : (
                      <button className="次" type="button" onClick={() => 撕(r)}>
                        撕证
                      </button>
                    )}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={列.length + 1}>暂无绑定</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <h3 className="块题 副">混绑拒证</h3>
      <p className="说明">混绑宣称有效却无拒证即错：每次拒都落证，连点只累计次数。</p>
      <div className="表外">
        <table>
          <thead>
            <tr>
              {拒列.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {拒?.length ? (
              拒.map((r) => (
                <tr key={r.拒证号}>
                  {拒列.map((c) => (
                    <td key={c}>{String(r[c] ?? "")}</td>
                  ))}
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={拒列.length || 1}>暂无拒证</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
