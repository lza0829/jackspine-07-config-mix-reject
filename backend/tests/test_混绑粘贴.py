import json
import os
import tempfile
from pathlib import Path

import pytest

_tmpdir = tempfile.mkdtemp(prefix="jackspine-混绑-")
os.environ["数据目录"] = _tmpdir

from app.db import 连接  # noqa: E402
from app.modules import 插脊枚举  # noqa: E402
from app.modules.配置混绑拒 import (  # noqa: E402
    声明配置,
    半截退水位,
    拒证账,
    核证,
    绑串写入,
)
from app import seed  # noqa: E402

料目录 = Path(__file__).resolve().parents[2] / "fixtures"


def 读料(名: str) -> dict:
    return json.loads((料目录 / 名).read_text(encoding="utf-8"))


def 建树(c, 口号: str, 结点料: list[dict]) -> dict:
    ts = 插脊枚举.现在()
    m = {}
    for 料 in 结点料:
        结点号 = 插脊枚举.新号("结")
        父 = m.get(料.get("父", ""), "") if 料.get("父") else ""
        层深 = 1 if 父 else 0
        c.execute(
            "INSERT INTO 枚举树(结点号,口号,父结点,层深,类码摘要,名,入树时)"
            " VALUES(?,?,?,?,?,?,?)",
            (结点号, 口号, 父, 层深, 料.get("类码", "00"), 料.get("名", "结点"), ts),
        )
        c.execute(
            "INSERT INTO 描述符本(结点号,厂商,产品,配置摘要,世代,写时)"
            " VALUES(?,?,?,?,?,?)",
            (结点号, 料.get("厂商", "Acme"), 料.get("产品", "外设"), "伪配置戳", 1, ts),
        )
        m[料["键"]] = 结点号
    c.execute("UPDATE 宿主口册 SET 态='有树', 更新时=? WHERE 口号=?", (ts, 口号))
    c.commit()
    return m


@pytest.fixture(autouse=True)
def _fresh():
    db = Path(_tmpdir) / "插脊.db"
    if db.exists():
        db.unlink()
    seed.初始化库()
    yield


def _铺(c):
    料 = 读料("混绑粘贴料.json")
    m = 建树(c, 料["口号"], 料["结点"])
    m2 = 建树(c, 料["邻口"]["口号"], 料["邻口"]["结点"])
    for 配 in 料["本树配置"]:
        声明配置(c, 配["配置号"], m[配["声明结点"]])
        绑串写入(c, 配["配置号"], m[配["绑结点"]])
    for 配 in 料["邻口"]["配置"]:
        声明配置(c, 配["配置号"], m2[配["声明结点"]])
        绑串写入(c, 配["配置号"], m2[配["绑结点"]])
    return 料, m, m2


def test_邻口配置号串进本口整拒():
    c = 连接()
    料, m, _ = _铺(c)
    混 = [x for x in 料["混绑"] if x["期望"] == "邻口串入"][0]
    出 = 绑串写入(c, 混["配置号"], m[混["结点"]])
    assert 出["有效否"] is False
    assert 出["核对点"] == "邻口串入"
    # 拒证必须落地且指向邻口串入。
    证 = 拒证账(c, 混["配置号"])
    assert 证 and 证[0]["拒码"] == "邻口串入"
    # 本口不得残留该配置的有效绑定绿。
    本 = c.execute(
        "SELECT * FROM 配置绑定 WHERE 配置号=? AND 口号=?",
        (混["配置号"], 料["口号"]),
    ).fetchall()
    assert all(r["有效否"] == 0 for r in 本)
    c.close()


def test_同树配置粘到第二结点混绑拒():
    c = 连接()
    料, m, _ = _铺(c)
    混 = [x for x in 料["混绑"] if x["期望"] == "他结点已绑"][0]
    出 = 绑串写入(c, 混["配置号"], m[混["结点"]])
    assert 出["有效否"] is False
    assert 出["核对点"] == "他结点已绑"
    证 = 拒证账(c, 混["配置号"])
    assert 证 and 证[0]["拒码"] == "他结点已绑"
    # 原绑定仍在本树原结点，未被混绑覆盖。
    原 = c.execute(
        "SELECT * FROM 配置绑定 WHERE 配置号=? AND 有效否=1", (混["配置号"],)
    ).fetchone()
    assert 原 is not None and 原["结点号"] != m[混["结点"]]
    c.close()


def test_半截混绑退水位():
    c = 连接()
    料, m, _ = _铺(c)
    半 = 料["半截"]
    # 先以本树声明，再把树根号改成空串模拟"配置已写树未对齐"。
    声明配置(c, 半["配置号"], m[半["结点"]])
    c.execute(
        "UPDATE 配置册 SET 树根号=? WHERE 配置号=? AND 口号=?",
        (半["树根号"], 半["配置号"], 料["口号"]),
    )
    c.commit()

    出 = 绑串写入(c, 半["配置号"], m[半["结点"]])
    assert 出["有效否"] is False
    assert 出["核对点"] == "半截未绑"
    assert 出.get("水位号")
    # 半截期间绝不出现有效配置绿。
    行 = [r for r in 核证(c)["行"] if r["配置号"] == 半["配置号"]]
    assert all(r["有效否"] == "否" for r in 行)

    退 = 半截退水位(c, 半["配置号"], 料["口号"])
    assert 退["已退"] is True
    assert 退["退后水位"] == 1
    assert 退["有效否"] is False
    # 拉起后树根补齐：改回已对齐的树根号，再绑才绿。
    真根 = c.execute(
        "SELECT 父结点,结点号 FROM 枚举树 WHERE 结点号=?", (m["根"],)
    ).fetchone()["结点号"]
    c.execute(
        "UPDATE 配置册 SET 树根号=? WHERE 配置号=? AND 口号=?",
        (真根, 半["配置号"], 料["口号"]),
    )
    c.commit()
    再 = 绑串写入(c, 半["配置号"], m[半["结点"]])
    assert 再["有效否"] is True and 再["核对点"] == "本树对齐"
    assert 核证(c)["全过"] is True
    c.close()


def test_连点混绑写不记并发():
    c = 连接()
    料, m, _ = _铺(c)
    混 = [x for x in 料["混绑"] if x["期望"] == "邻口串入"][0]
    首 = 绑串写入(c, 混["配置号"], m[混["结点"]])
    assert 首["次数"] == 1
    for _ in range(4):
        出 = 绑串写入(c, 混["配置号"], m[混["结点"]])
    assert 出["次数"] == 5
    # 同一拒因只一条拒证，绝不新增并发行。
    证 = c.execute(
        "SELECT COUNT(*) FROM 配置拒证 WHERE 配置号=?", (混["配置号"],)
    ).fetchone()[0]
    assert 证 == 1
    # 流水里没有把连点记成并发错。
    并发 = c.execute(
        "SELECT COUNT(*) FROM 配置绑定流水 WHERE 结果 LIKE '%并发%'"
    ).fetchone()[0]
    assert 并发 == 0
    c.close()


def test_错码配置混绑拒():
    c = 连接()
    料, m, _ = _铺(c)
    出 = 绑串写入(c, "cfg-根本不存在", m["子"])
    assert 出["有效否"] is False
    assert 出["核对点"] == "错码配置"
    assert 拒证账(c, "cfg-根本不存在")
    c.close()


def test_混绑拒不留有效绿():
    c = 连接()
    料, m, _ = _铺(c)
    for 混 in 料["混绑"]:
        绑串写入(c, 混["配置号"], m[混["结点"]])
    核 = 核证(c)
    # 好配置仍绿；混绑目标结点上无新增有效绑定。
    有效 = c.execute("SELECT COUNT(*) FROM 配置绑定 WHERE 有效否=1").fetchone()[0]
    assert 有效 == 2
    assert 核["全过"] is True
    c.close()
