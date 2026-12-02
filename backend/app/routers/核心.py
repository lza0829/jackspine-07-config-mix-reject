from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.db import 连接, 预置目录
from app.modules import 插脊枚举, 配置混绑拒

api = APIRouter()


class 插入(BaseModel):
    口号: str
    厂商: str = "Acme"
    产品: str = "外设"
    类码: str = "00"
    配置: str = "cfg0"
    幂等键: str = ""


class 钉入(BaseModel):
    结点号: str
    接口序: int = 0
    幂等键: str = ""


class 口号入(BaseModel):
    口号: str = "口甲"


class 声明入(BaseModel):
    配置号: str
    结点号: str


class 绑入(BaseModel):
    配置号: str
    结点号: str


class 撕入(BaseModel):
    配置号: str
    口号: str


class 退水位入(BaseModel):
    配置号: str
    口号: str


def _rows(sql: str, args=()):
    c = 连接()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


@api.get("/api/健康")
def 健康():
    return {"ok": True, "名": "插脊"}


@api.get("/api/总览")
def 总览():
    c = 连接()
    try:
        return 插脊枚举.总览(c)
    finally:
        c.close()


@api.post("/api/演示清台")
def 演示清台():
    c = 连接()
    try:
        return 插脊枚举.演示清台(c)
    finally:
        c.close()


@api.post("/api/演示插棒")
def 演示插棒(body: 口号入 = 口号入()):
    c = 连接()
    try:
        return 插脊枚举.演示插棒(c, body.口号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/宿主口")
def 宿主口():
    return _rows("SELECT * FROM 宿主口册 ORDER BY 口号")


@api.get("/api/插拔流水")
def 插拔流水():
    return _rows("SELECT * FROM 插拔流水 ORDER BY 记时 DESC, 流水号 DESC")


@api.get("/api/枚举树")
def 枚举树():
    return _rows("SELECT * FROM 枚举树 ORDER BY 口号, 层深, 结点号")


@api.get("/api/描述符本")
def 描述符本():
    return _rows("SELECT * FROM 描述符本 ORDER BY 结点号")


@api.get("/api/接口占位")
def 接口占位():
    return _rows("SELECT * FROM 接口占位 ORDER BY 钉时 DESC")


@api.get("/api/热拔账")
def 热拔账():
    return _rows("SELECT * FROM 热拔账 ORDER BY 记时 DESC")


@api.get("/api/空桩")
def 空桩():
    return _rows("SELECT * FROM 空桩 ORDER BY 名")


@api.post("/api/插")
def 插(body: 插入):
    c = 连接()
    try:
        return 插脊枚举.插(
            c,
            body.口号,
            厂商=body.厂商,
            产品=body.产品,
            类码=body.类码,
            配置=body.配置,
            幂等键=body.幂等键,
        )
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/钉占位")
def 钉占位(body: 钉入):
    c = 连接()
    try:
        return 插脊枚举.钉占位(c, body.结点号, body.接口序, body.幂等键)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/释占位/{占位号}")
def 释占位(占位号: str):
    c = 连接()
    try:
        return 插脊枚举.释占位(c, 占位号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/拔")
def 拔(body: 口号入):
    c = 连接()
    try:
        return 插脊枚举.拔(c, body.口号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/枚口核")
def 枚口核(口号: str | None = None):
    c = 连接()
    try:
        return 插脊枚举.枚口核(c, 口号)
    finally:
        c.close()


# —— 配置混绑拒：绑写与核证分路径 —————————————————————————


@api.post("/api/配置/声明")
def 配置声明(body: 声明入):
    c = 连接()
    try:
        return 配置混绑拒.声明配置(c, body.配置号, body.结点号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/配置/绑写")
def 配置绑写(body: 绑入):
    """写路径：绑/拒/半截退水位，返回 discriminated 结果。"""
    c = 连接()
    try:
        return 配置混绑拒.绑串写入(c, body.配置号, body.结点号)
    finally:
        c.close()


@api.get("/api/配置/核证")
def 配置核证(口号: str | None = None):
    """读路径：配置号、结点号、有效否、核对点，与树根号并排。"""
    c = 连接()
    try:
        return 配置混绑拒.核证(c, 口号)
    finally:
        c.close()


@api.get("/api/配置/绑定")
def 配置绑定表(口号: str | None = None):
    c = 连接()
    try:
        if 口号:
            rows = c.execute(
                "SELECT * FROM 配置绑定 WHERE 口号=? ORDER BY 配置号", (口号,)
            ).fetchall()
        else:
            rows = c.execute("SELECT * FROM 配置绑定 ORDER BY 配置号").fetchall()
        return [dict(r) for r in rows]
    finally:
        c.close()


@api.get("/api/配置/拒证")
def 配置拒证(配置号: str | None = None):
    c = 连接()
    try:
        return 配置混绑拒.拒证账(c, 配置号)
    finally:
        c.close()


@api.get("/api/配置/单权威")
def 配置单权威():
    c = 连接()
    try:
        return 配置混绑拒.打出单权威声明(c)
    finally:
        c.close()


@api.post("/api/配置/半截退水位")
def 配置半截退水位(body: 退水位入):
    c = 连接()
    try:
        return 配置混绑拒.半截退水位(c, body.配置号, body.口号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/配置/撕")
def 配置撕(body: 撕入):
    """撕证后再绑：撕掉本口绑定与声明，绝不把迁票字段写进配置核证。"""
    c = 连接()
    try:
        return 配置混绑拒.撕证(c, body.配置号, body.口号)
    finally:
        c.close()


@api.post("/api/配置/演示故事")
def 配置演示故事():
    """现场：本树绑绿 → 混绑红 → 半截混绑拉起 → 撕证后再绑。"""
    c = 连接()
    try:
        return 配置混绑拒.演示故事(c, 预置目录)
    finally:
        c.close()


@api.get("/api/配置/样张.csv")
def 配置样张():
    """并排样张可下载：配置号、结点号、树根号、有效否、核对点。"""
    c = 连接()
    try:
        return PlainTextResponse(
            配置混绑拒.样张csv(c),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=config-binding.csv"},
        )
    finally:
        c.close()

