"""测试底座：先定临时库，再逐测清台，避免用例间串账。"""
import os
import tempfile

# 必须在任何 app 导入之前固定数据目录；各测试文件的 env 赋值随之为 no-op。
os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="jackspine-test-"))

import pytest  # noqa: E402

from app import seed  # noqa: E402
from app.db import 连接  # noqa: E402
from app.modules import 插脊枚举  # noqa: E402


@pytest.fixture(autouse=True)
def _干净库():
    seed.初始化库()
    c = 连接()
    try:
        插脊枚举.演示清台(c)
    finally:
        c.close()
    yield
