import ast
import operator
import os
import platform
import shutil
import time
from typing import Any, Dict

from app.db import list_notes, save_note

_ALLOWED_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large")
        return _ALLOWED_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported mathematical expression")


def check_server_status() -> Dict[str, Any]:
    """Tool 1: Inspect live Linux server CPU, memory, disk, and load metrics."""
    disk = shutil.disk_usage("/")
    load_1, load_5, load_15 = (0.0, 0.0, 0.0)
    try:
        load_1, load_5, load_15 = os.getloadavg()
    except OSError:
        pass

    mem_total_mb = None
    mem_avail_mb = None
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            info = {}
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    info[parts[0].strip()] = int(parts[1].strip().split()[0])
            mem_total_mb = round(info.get("MemTotal", 0) / 1024, 1)
            mem_avail_mb = round(info.get("MemAvailable", 0) / 1024, 1)
    except OSError:
        pass

    return {
        "hostname": platform.node(),
        "os": f"{platform.system()} {platform.release()}",
        "architecture": platform.machine(),
        "cpu_count": os.cpu_count(),
        "load_avg": {"1m": round(load_1, 2), "5m": round(load_5, 2), "15m": round(load_15, 2)},
        "memory_mb": {"total": mem_total_mb, "available": mem_avail_mb},
        "disk_gb": {
            "total": round(disk.total / (1024**3), 2),
            "used": round(disk.used / (1024**3), 2),
            "free": round(disk.free / (1024**3), 2),
        },
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def save_note_to_db(content: str) -> Dict[str, Any]:
    """Tool 2: Persist a note in PostgreSQL and return recent saved notes."""
    clean = content.strip() or "Empty note from Agentic AI"
    created = save_note(clean)
    return {
        "saved_note": created,
        "recent_notes": list_notes(limit=5),
    }


def run_math_tool(expression: str) -> Dict[str, Any]:
    """Tool 3: Safely evaluate an arithmetic expression without exec/eval."""
    expr = expression.strip()
    try:
        tree = ast.parse(expr, mode="eval")
        result = _safe_eval(tree.body)
        return {"expression": expr, "result": result, "valid": True}
    except Exception as exc:
        return {"expression": expr, "error": str(exc), "valid": False}
