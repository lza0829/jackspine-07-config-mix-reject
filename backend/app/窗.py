"""进程内同窗锁：改配置与钉占位共用一个并发窗。"""
from __future__ import annotations

import threading

同窗锁 = threading.RLock()
