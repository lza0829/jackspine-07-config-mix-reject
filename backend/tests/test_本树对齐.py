import json
import os
import tempfile
from pathlib import Path

import pytest

# 测前指定临时库（须在导入 app.db 之前）。
_tmpdir = tempfile.mkdtemp(prefix="jackspine-对齐-")
os.environ["数据目录"] = _tmpdir

from app.db import 连接  # noqa: E402
from app.modules import 插脊枚举  # noqa: E402
from app.modules.配置混绑拒 import (  # noqa: E402
    声明配置,
    单权威自检,
    核证,
    撕证,
    绑串写入,
)
from app import seed  # noqa: E402

料目录 = Path(__file__).resolve().parents[2] / "fixtures"


def 读料(名: str) -> dict:
    return json.loads((料目录 / 名).read_text(encoding="utf-8"))


def 建树(c, 口号: str, 结点料: list[dict]) -> dict:
    """按夹具铺枚举树；返回 键 → 结点号。"""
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
        # 描述符快照故意写伪配置，证明核证绝不读它。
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


def _铺两树(c):
    料 = 读料("本树对齐料.json")
    m = 建树(c, 料["口号"], 料["结点"])
    邻 = 料["邻口"]
    m2 = 建树(c, 邻["口号"], 邻["结点"])
    return 料, m, m2


def test_本树对齐绑绿():
    c = 连接()
    料, m, m2 = _铺两树(c)
    for 配 in 料["配置"]:
        声明配置(c, 配["配置号"], m[配["绑结点"]])
        出 = 绑串写入(c, 配["配置号"], m[配["绑结点"]])
        assert 出["有效否"] is True
        assert 出["核对点"] == "本树对齐"
    for 配 in 料["邻口"]["配置"]:
        声明配置(c, 配["配置号"], m2[配["绑结点"]])
        出 = 绑串写入(c, 配["配置号"], m2[配["绑结点"]])
        assert 出["有效否"] is True

    核 = 核证(c)
    assert 核["全过"] is True
    assert 核["行"] and all(r["核对"] == "过" for r in 核["行"])
    for r in 核["行"]:
        # 配置列与树根号并排且一一对齐。
        assert r["树根号"] == r["当前树根"]
        assert r["有效否"] == "是"

    # 绑定只落在配置绑定表：两棵树各一条。
    n = c.execute("SELECT COUNT(*) FROM 配置绑定 WHERE 有效否=1").fetchone()[0]
    assert n == 2
    c.close()


def test_树结点无配置戳且单权威():
    c = 连接()
    _铺两树(c)
    自检 = 单权威自检(c)
    assert 自检["通过"] is True
    assert 自检["双权威列"] == []
    列 = {r["name"] for r in c.execute("PRAGMA table_info(枚举树)").fetchall()}
    assert not any("配置" in k for k in 列)
    c.close()


def test_撕证后再绑():
    c = 连接()
    料, m, _ = _铺两树(c)
    配 = 料["配置"][0]
    声明配置(c, 配["配置号"], m[配["绑结点"]])
    assert 绑串写入(c, 配["配置号"], m[配["绑结点"]])["有效否"] is True
    assert 核证(c)["全过"] is True

    撕 = 撕证(c, 配["配置号"], 料["口号"])
    assert 撕["核对点"] == "已撕未绑"
    # 切开验：撕后本口该配置无有效绑定。
    行 = [r for r in 核证(c)["行"] if r["配置号"] == 配["配置号"]]
    assert 行 == [] or all(r["有效否"] == "否" for r in 行)

    # 撕证后再绑，单独可点，重新声明 + 绑，仍绿。
    声明配置(c, 配["配置号"], m[配["绑结点"]])
    再 = 绑串写入(c, 配["配置号"], m[配["绑结点"]])
    assert 再["有效否"] is True and 再["核对点"] == "本树对齐"
    assert 核证(c)["全过"] is True
    c.close()
