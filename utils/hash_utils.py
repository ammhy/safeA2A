"""
哈希工具函数
提供通用的哈希计算功能
"""

import hashlib
import json
from typing import Any, Dict


def compute_sha256(data: str) -> str:
    """计算SHA256哈希"""
    return hashlib.sha256(data.encode()).hexdigest()


def compute_dict_hash(data: Dict[str, Any]) -> str:
    """计算字典数据的哈希值"""
    json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return compute_sha256(json_str)


def verify_hash(data: str, expected_hash: str) -> bool:
    """验证数据哈希是否匹配"""
    actual_hash = compute_sha256(data)
    return actual_hash == expected_hash




