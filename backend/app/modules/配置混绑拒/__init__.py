"""配置混绑拒：配置号只能绑本树对应结点。

物化单权威
----------
配置与结点的绑定只落在 ``配置绑定`` 表（配置号 ↔ 结点号），不向
``枚举树`` 写任何配置戳。``描述符本.配置摘要`` 只是描述符快照，核证
绝不读它；表与戳并行双权威视为错误（见 ``单权威自检``）。

业务口径
--------
* 同树对齐：配置声明所在口号与结点口号一致，且声明树根号 == 结点当前树根。
* 邻口串入：配置号只在别的树里声明过，却拿来绑本口结点，整笔拒。
* 他结点已绑：同一配置号（同一树内）已经绑在别的结点，混绑拒并留拒证。
* 半截未齐：配置写水位已落账，但树根缺失/不符；不写有效绑定，留待
  ``半截退水位`` 拉起退回未绑水位。
* 连点混绑写：同一拒因按指纹合并，只增次数，绝不记成并发错。
"""
from __future__ import annotations

import hashlib
import sqlite3

from app.modules.插脊枚举 import 脊异常, 现在, 新号
from app.窗 import 同窗锁

# 改配置与钉占位共用同一把进程内窗锁；SQLite 侧再用 BEGIN IMMEDIATE 串行。
# 锁定义在 app.窗，便于核心枚举同窗取用。

核点_本树对齐 = "本树对齐"
核点_未绑 = "未绑"
核点_半截 = "半截未绑"
核点_邻口 = "邻口串入"
核点_他结点 = "他结点已绑"
核点_错码 = "错码配置"
核点_已撕 = "已撕未绑"
核点_树根不符 = "树根不符"
核点_结点不在 = "结点不存在"
核点_旧证失效 = "旧证失效待撕"
核点_水位未退 = "水位未退"

建表 = """
CREATE TABLE IF NOT EXISTS 配置册 (
  配置号 TEXT NOT NULL,
  口号 TEXT NOT NULL,
  树根号 TEXT NOT NULL,
  声明结点 TEXT NOT NULL DEFAULT '',
  声明时 TEXT NOT NULL,
  PRIMARY KEY (配置号, 口号)
);
CREATE TABLE IF NOT EXISTS 配置绑定 (
  配置号 TEXT NOT NULL,
  口号 TEXT NOT NULL,
  结点号 TEXT NOT NULL,
  树根号 TEXT NOT NULL,
  有效否 INTEGER NOT NULL DEFAULT 1,
  绑定水位 TEXT NOT NULL DEFAULT '',
  绑时 TEXT NOT NULL,
  核对点 TEXT NOT NULL DEFAULT '本树对齐',
  PRIMARY KEY (配置号, 口号)
);
CREATE TABLE IF NOT EXISTS 配置拒证 (
  拒证号 TEXT PRIMARY KEY,
  指纹 TEXT NOT NULL UNIQUE,
  配置号 TEXT NOT NULL,
  结点号 TEXT NOT NULL,
  口号 TEXT NOT NULL DEFAULT '',
  拒码 TEXT NOT NULL,
  说明 TEXT NOT NULL,
  核对点 TEXT NOT NULL,
  次数 INTEGER NOT NULL DEFAULT 1,
  首次时 TEXT NOT NULL,
  末次时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 配置写水位 (
  水位号 TEXT PRIMARY KEY,
  配置号 TEXT NOT NULL,
  结点号 TEXT NOT NULL,
  口号 TEXT NOT NULL,
  树根号 TEXT NOT NULL DEFAULT '',
  阶段 TEXT NOT NULL DEFAULT '已写待齐',
  退后水位 INTEGER NOT NULL DEFAULT 0,
  记时 TEXT NOT NULL,
  退时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 配置绑定流水 (
  流水号 TEXT PRIMARY KEY,
  配置号 TEXT NOT NULL,
  结点号 TEXT NOT NULL,
  口号 TEXT NOT NULL,
  动作 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  原因 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
"""


def 初始化(c) -> None:
    c.executescript(建表)
    c.commit()


def _表存在(c, 名: str) -> bool:
    return (
        c.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name=?",
            (名,),
        ).fetchone()[0]
        > 0
    )


def _列(c, 表: str) -> set[str]:
    return {r["name"] for r in c.execute(f"PRAGMA table_info({表})").fetchall()}


def _根解析(c, row) -> str:
    """沿父结点上溯到树根；断链时回落到结点自身。"""
    seen = set()
    cur = row
    while cur["父结点"]:
        if cur["结点号"] in seen:
            break
        seen.add(cur["结点号"])
        nxt = c.execute(
            "SELECT * FROM 枚举树 WHERE 结点号=?", (cur["父结点"],)
        ).fetchone()
        if not nxt:
            break
        cur = nxt
    return cur["结点号"]


def _树根号(c, 结点号: str) -> str | None:
    row = c.execute("SELECT * FROM 枚举树 WHERE 结点号=?", (结点号,)).fetchone()
    if not row:
        return None
    return _根解析(c, row)


def _记流水(c, 配置号, 结点号, 口号, 动作, 结果, 原因) -> None:
    c.execute(
        "INSERT INTO 配置绑定流水(流水号,配置号,结点号,口号,动作,结果,原因,记时)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (新号("配流"), 配置号, 结点号, 口号, 动作, 结果, 原因, 现在()),
    )


def _指纹(配置号, 结点号, 拒码) -> str:
    return hashlib.sha256(f"{配置号}|{结点号}|{拒码}".encode("utf-8")).hexdigest()[:32]


def _留拒证(
    c,
    配置号: str,
    结点号: str,
    口号: str,
    拒码: str,
    说明: str,
    核对点: str,
) -> dict:
    """同一拒因按指纹累计次数，绝不因连点新建并发行。"""
    fp = _指纹(配置号, 结点号, 拒码)
    ts = 现在()
    old = c.execute("SELECT * FROM 配置拒证 WHERE 指纹=?", (fp,)).fetchone()
    if old:
        c.execute(
            "UPDATE 配置拒证 SET 次数=次数+1, 末次时=? WHERE 指纹=?",
            (ts, fp),
        )
        次数 = old["次数"] + 1
        证号 = old["拒证号"]
    else:
        证号 = 新号("拒证")
        c.execute(
            "INSERT INTO 配置拒证(拒证号,指纹,配置号,结点号,口号,拒码,说明,核对点,"
            "次数,首次时,末次时) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (证号, fp, 配置号, 结点号, 口号, 拒码, 说明, 核对点, 1, ts, ts),
        )
        次数 = 1
    _记流水(c, 配置号, 结点号, 口号, "拒", 拒码, 说明)
    return {
        "配置号": 配置号,
        "结点号": 结点号,
        "口号": 口号,
        "有效否": False,
        "核对点": 核对点,
        "拒码": 拒码,
        "说明": 说明,
        "拒证号": 证号,
        "次数": 次数,
    }


def 声明配置(c, 配置号: str, 结点号: str) -> dict:
    """把配置号登记为某树的配置；重复声明幂等。"""
    根 = _树根号(c, 结点号)
    if not 根:
        raise 脊异常("结点不存在")
    node = c.execute("SELECT * FROM 枚举树 WHERE 结点号=?", (结点号,)).fetchone()
    口号 = node["口号"]
    with 同窗锁:
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute(
                "INSERT OR IGNORE INTO 配置册(配置号,口号,树根号,声明结点,声明时)"
                " VALUES(?,?,?,?,?)",
                (配置号, 口号, 根, 结点号, 现在()),
            )
            c.commit()
        except Exception:
            c.rollback()
            raise
    return {"配置号": 配置号, "口号": 口号, "树根号": 根}


def _配置行(c, 配置号: str, 口号: str):
    return c.execute(
        "SELECT * FROM 配置册 WHERE 配置号=? AND 口号=?", (配置号, 口号)
    ).fetchone()


def _已绑定(c, 配置号: str, 口号: str):
    return c.execute(
        "SELECT * FROM 配置绑定 WHERE 配置号=? AND 口号=?", (配置号, 口号)
    ).fetchone()


def _绑(c, 配置号, 口号, 结点, 根, 水位) -> None:
    ts = 现在()
    c.execute(
        "INSERT INTO 配置绑定(配置号,口号,结点号,树根号,有效否,绑定水位,绑时,核对点)"
        " VALUES(?,?,?,?,1,?,?,?)"
        " ON CONFLICT(配置号,口号) DO UPDATE SET 结点号=excluded.结点号,"
        "树根号=excluded.树根号,有效否=1,绑定水位=excluded.绑定水位,"
        "绑时=excluded.绑时,核对点=excluded.核对点",
        (配置号, 口号, 结点["结点号"], 根, 水位, ts, 核点_本树对齐),
    )
    _记流水(c, 配置号, 结点["结点号"], 口号, "绑", "成", "")


def _半截水位(c, 配置号, 结点, 口号, 根) -> str:
    水位号 = 新号("水位")
    c.execute(
        "INSERT INTO 配置写水位(水位号,配置号,结点号,口号,树根号,阶段,记时)"
        " VALUES(?,?,?,?,?, '已写待齐', ?)",
        (水位号, 配置号, 结点["结点号"], 口号, 根, 现在()),
    )
    _记流水(c, 配置号, 结点["结点号"], 口号, "写", "半截", 核点_半截)
    return 水位号


def 绑串写入(c, 配置号: str, 结点号: str) -> dict:
    """改配置：把配置号绑到结点上。只落 ``配置绑定`` 表，不写配置戳。"""
    with 同窗锁:
        c.execute("BEGIN IMMEDIATE")
        try:
            node = c.execute("SELECT * FROM 枚举树 WHERE 结点号=?", (结点号,)).fetchone()
            if not node:
                out = _留拒证(c, 配置号, 结点号, "", "结点不存在", "结点不在树中", 核点_结点不在)
                c.commit()
                out["有效否"] = False
                return out
            口号 = node["口号"]
            根 = _根解析(c, node)
            配置 = _配置行(c, 配置号, 口号)
            # 邻口串入：本口没有该配置的声明，但别处声明过同一配置号。
            邻口 = c.execute(
                "SELECT 口号 FROM 配置册 WHERE 配置号=? AND 口号<>?",
                (配置号, 口号),
            ).fetchone()
            if 配置 is None and 邻口:
                out = _留拒证(
                    c, 配置号, 结点号, 口号, "邻口串入",
                    f"配置号仅在 {邻口['口号']} 声明，不得串入本口", 核点_邻口,
                )
                c.commit()
                return out
            if 配置 is None:
                out = _留拒证(
                    c, 配置号, 结点号, 口号, "错码配置",
                    "本口未声明该配置号", 核点_错码,
                )
                c.commit()
                return out
            # 树根不符 = 半截未齐：写水位但不落有效绑定，等拉起。
            if 配置["树根号"] != 根:
                水位 = _半截水位(c, 配置号, node, 口号, 根)
                当前 = _已绑定(c, 配置号, 口号)
                if 当前:
                    c.execute(
                        "UPDATE 配置绑定 SET 有效否=0,核对点=?,绑定水位=? "
                        "WHERE 配置号=? AND 口号=?",
                        (核点_半截, 水位, 配置号, 口号),
                    )
                c.commit()
                return {
                    "配置号": 配置号,
                    "结点号": 结点号,
                    "口号": 口号,
                    "有效否": False,
                    "核对点": 核点_半截,
                    "水位号": 水位,
                    "说明": "配置已写树未对齐，退回未绑水位",
                }
            当前 = _已绑定(c, 配置号, 口号)
            if 当前 and 当前["结点号"] != 结点号 and 当前["有效否"]:
                out = _留拒证(
                    c, 配置号, 结点号, 口号, "他结点已绑",
                    f"配置已绑结点 {当前['结点号']}，不得混绑", 核点_他结点,
                )
                c.commit()
                return out
            _绑(c, 配置号, 口号, node, 根, 新号("水位"))
            c.commit()
        except Exception:
            c.rollback()
            raise
    return {
        "配置号": 配置号,
        "结点号": 结点号,
        "口号": 口号,
        "有效否": True,
        "核对点": 核点_本树对齐,
    }


def 半截退水位(c, 配置号: str, 口号: str) -> dict:
    """拉起半截混绑：撤掉该配置在本口的有效绑定，水位退到未绑。"""
    with 同窗锁:
        c.execute("BEGIN IMMEDIATE")
        try:
            水 = c.execute(
                "SELECT * FROM 配置写水位 WHERE 配置号=? AND 口号=? AND 阶段='已写待齐'"
                " ORDER BY 记时 DESC LIMIT 1",
                (配置号, 口号),
            ).fetchone()
            if not 水:
                cur = _已绑定(c, 配置号, 口号)
                c.rollback()
                if cur and cur["有效否"]:
                    raise 脊异常("无待退水位")
                return {
                    "配置号": 配置号,
                    "口号": 口号,
                    "有效否": False,
                    "核对点": 核点_未绑,
                    "退后水位": 0,
                    "已退": False,
                }
            ts = 现在()
            c.execute(
                "UPDATE 配置绑定 SET 有效否=0,核对点=?,绑定水位='' "
                "WHERE 配置号=? AND 口号=?",
                (核点_未绑, 配置号, 口号),
            )
            c.execute(
                "UPDATE 配置写水位 SET 阶段='已退',退后水位=1,退时=? WHERE 水位号=?",
                (ts, 水["水位号"]),
            )
            _记流水(c, 配置号, 水["结点号"], 口号, "退", "成", 核点_未绑)
            c.commit()
        except Exception:
            c.rollback()
            raise
    return {
        "配置号": 配置号,
        "口号": 口号,
        "有效否": False,
        "核对点": 核点_未绑,
        "退后水位": 1,
        "已退": True,
        "水位号": 水["水位号"],
    }


def 撕证(c, 配置号: str, 口号: str) -> dict:
    """撕掉配置的绑定证据：清本口绑定与声明，配置号可再绑。"""
    with 同窗锁:
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM 配置绑定 WHERE 配置号=? AND 口号=?", (配置号, 口号))
            c.execute("DELETE FROM 配置册 WHERE 配置号=? AND 口号=?", (配置号, 口号))
            _记流水(c, 配置号, "", 口号, "撕", "成", 核点_已撕)
            c.commit()
        except Exception:
            c.rollback()
            raise
    return {"配置号": 配置号, "口号": 口号, "有效否": False, "核对点": 核点_已撕}


def 核证(c, 口号: str | None = None) -> dict:
    """GET 核证：配置号、结点号、有效否、核对点与树根号一一对上。"""
    参数 = ()
    条件 = ""
    if 口号:
        条件 = "WHERE b.口号=?"
        参数 = (口号,)
    行 = []
    全过 = True
    rows = c.execute(
        "SELECT b.配置号,b.口号,b.结点号,b.树根号,b.有效否,b.核对点,"
        "e.口号 AS 结点口号 FROM 配置绑定 b LEFT JOIN 枚举树 e ON e.结点号=b.结点号 "
        + 条件
        + " ORDER BY b.配置号",
        参数,
    ).fetchall()
    for r in rows:
        当前根 = _树根号(c, r["结点号"])
        对齐 = (
            bool(r["有效否"])
            and r["结点口号"] is not None
            and r["结点口号"] == r["口号"]
            and 当前根 == r["树根号"]
            and r["核对点"] == 核点_本树对齐
        )
        if bool(r["有效否"]) and not 对齐:
            全过 = False
        行.append(
            {
                "配置号": r["配置号"],
                "口号": r["口号"],
                "结点号": r["结点号"],
                "树根号": r["树根号"],
                "当前树根": 当前根 or "",
                "有效否": "是" if r["有效否"] else "否",
                "核对点": r["核对点"],
                "核对": "过" if 对齐 or not r["有效否"] else "破",
            }
        )
    return {"全过": 全过, "行": 行}


def 拒证账(c, 配置号: str | None = None) -> list[dict]:
    if 配置号:
        rows = c.execute(
            "SELECT * FROM 配置拒证 WHERE 配置号=? ORDER BY 末次时 DESC", (配置号,)
        ).fetchall()
    else:
        rows = c.execute("SELECT * FROM 配置拒证 ORDER BY 末次时 DESC").fetchall()
    return [dict(r) for r in rows]


def 单权威自检(c) -> dict:
    """树结点上出现配置戳即双权威；绑定只许在 ``配置绑定`` 表。"""
    if not _表存在(c, "枚举树"):
        return {"通过": True, "双权威列": [], "说明": "无枚举树表"}
    列 = _列(c, "枚举树")
    可疑 = sorted(
        k for k in 列 if ("配置" in k or "cfg" in k.lower()) and k not in ("类码摘要",)
    )
    return {
        "通过": not 可疑,
        "双权威列": 可疑,
        "说明": "绑定单物化：配置绑定表" if not 可疑 else "枚举树残留配置戳",
    }


def 打出单权威声明(c) -> dict:
    return {
        "物化": "配置绑定表",
        "字段": ["配置号", "结点号", "树根号", "有效否", "核对点"],
        "禁写": "枚举树.配置戳",
        "自检": 单权威自检(c),
    }


def _建树(c, 口号: str, 结点料: list[dict]) -> dict:
    初始化(c)
    ts = 现在()
    m: dict[str, str] = {}
    for 料 in 结点料:
        结点号 = 新号("结")
        父 = m.get(料["父"], "") if 料.get("父") else ""
        c.execute(
            "INSERT INTO 枚举树(结点号,口号,父结点,层深,类码摘要,名,入树时)"
            " VALUES(?,?,?,?,?,?,?)",
            (结点号, 口号, 父, 1 if 父 else 0, 料.get("类码", "00"), 料.get("名", "结点"), ts),
        )
        m[料["键"]] = 结点号
    c.execute("UPDATE 宿主口册 SET 态='有树', 更新时=? WHERE 口号=?", (ts, 口号))
    c.commit()
    return m


def 演示故事(c, 预置目录) -> dict:
    """现场：本树绑绿 → 混绑红 → 半截混绑拉起 → 撕证后再绑。"""
    import json
    from pathlib import Path

    初始化(c)
    for t in ("配置绑定流水", "配置拒证", "配置写水位", "配置绑定", "配置册"):
        c.execute(f"DELETE FROM {t}")
    for t in ("描述符本", "枚举树"):
        c.execute(f"DELETE FROM {t}")
    ts = 现在()
    for 号 in ("口甲", "口乙"):
        c.execute(
            "UPDATE 宿主口册 SET 态='空', 更新时=? WHERE 口号=?", (ts, 号)
        )
    c.commit()

    对齐 = json.loads(
        (Path(预置目录) / "本树对齐料.json").read_text(encoding="utf-8")
    )
    混 = json.loads(
        (Path(预置目录) / "混绑粘贴料.json").read_text(encoding="utf-8")
    )
    m甲 = _建树(c, 对齐["口号"], 对齐["结点"])
    m乙 = _建树(c, 对齐["邻口"]["口号"], 对齐["邻口"]["结点"])

    账: list[dict] = []

    # 1) 本树绑绿
    配 = 对齐["配置"][0]
    声明配置(c, 配["配置号"], m甲[配["声明结点"]])
    绿 = 绑串写入(c, 配["配置号"], m甲[配["绑结点"]])
    账.append({"步": "本树绑绿", "配置号": 配["配置号"], "核对点": 绿["核对点"], "有效否": 绿["有效否"]})

    # 2) 混绑红：邻口配置号串进本口子结点
    混邻 = 混["混绑"][0]
    # 邻口配置先在邻树声明好，本口并无该配置的声明。
    for 乙配 in 混["邻口"]["配置"]:
        声明配置(c, 乙配["配置号"], m乙[乙配["声明结点"]])
        绑串写入(c, 乙配["配置号"], m乙[乙配["绑结点"]])
    红 = 绑串写入(c, 混邻["配置号"], m甲[混邻["结点"]])
    账.append(
        {
            "步": "混绑红",
            "配置号": 混邻["配置号"],
            "核对点": 红["核对点"],
            "有效否": 红["有效否"],
            "拒证号": 红.get("拒证号"),
        }
    )

    # 3) 半截混绑拉起
    半 = 混["半截"]
    声明配置(c, 半["配置号"], m甲[半["结点"]])
    c.execute(
        "UPDATE 配置册 SET 树根号='' WHERE 配置号=? AND 口号=?",
        (半["配置号"], 对齐["口号"]),
    )
    c.commit()
    截 = 绑串写入(c, 半["配置号"], m甲[半["结点"]])
    退 = 半截退水位(c, 半["配置号"], 对齐["口号"])
    账.append(
        {
            "步": "半截混绑拉起",
            "配置号": 半["配置号"],
            "核对点": 截["核对点"],
            "退后核对点": 退["核对点"],
            "退后水位": 退["退后水位"],
            "有效否": 退["有效否"],
        }
    )

    # 4) 撕证后再绑
    撕 = 撕证(c, 配["配置号"], 对齐["口号"])
    声明配置(c, 配["配置号"], m甲[配["绑结点"]])
    再 = 绑串写入(c, 配["配置号"], m甲[配["绑结点"]])
    账.append(
        {
            "步": "撕证后再绑",
            "配置号": 配["配置号"],
            "撕后核对点": 撕["核对点"],
            "核对点": 再["核对点"],
            "有效否": 再["有效否"],
        }
    )
    c.commit()
    return {"故事": 账, "核证": 核证(c), "单权威": 单权威自检(c)}


def 样张csv(c) -> str:
    """并排样张：配置列 ↔ 树根号，随核证即时生成，可下载。"""
    核 = 核证(c)
    头 = "配置号,口号,结点号,树根号,当前树根,有效否,核对点,核对"
    行 = [
        ",".join(
            [
                r["配置号"],
                r["口号"],
                r["结点号"],
                r["树根号"],
                r["当前树根"],
                r["有效否"],
                r["核对点"],
                r["核对"],
            ]
        )
        for r in 核["行"]
    ]
    return "\n".join([头] + 行) + "\n"
