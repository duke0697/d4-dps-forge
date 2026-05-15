"""d2core 参考数据懒加载器。

加载 fixtures/d2data/ 下的 4 个 JSON 文件，提供 code → 标签/属性查询。
"""
import json
import re
from functools import lru_cache
from pathlib import Path


class D2DataCache:
    """单例懒加载 d2core 参考数据。"""
    _instance: "D2DataCache | None" = None

    def __init__(self, data_dir: Path | str = ""):
        if data_dir:
            self.data_dir = Path(data_dir)
        else:
            self.data_dir = Path(__file__).resolve().parent.parent / "fixtures" / "d2data"
        self._affixes: dict[str, dict] | None = None
        self._aspects: dict[str, dict] | None = None
        self._uniques: dict[str, dict] | None = None
        self._skilltrees: dict[str, dict] = {}

    @classmethod
    def default(cls) -> "D2DataCache":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @property
    def affixes(self) -> dict[str, dict]:
        if self._affixes is None:
            self._affixes = self._load_keyed("affix_zhCN.json")
        return self._affixes

    @property
    def aspects(self) -> dict[str, dict]:
        if self._aspects is None:
            self._aspects = self._load_keyed("aspect_zhCN.json")
        return self._aspects

    @property
    def uniques(self) -> dict[str, dict]:
        if self._uniques is None:
            self._uniques = self._load_keyed("uniqueItem_zhCN.json")
        return self._uniques

    def skilltree(self, class_name: str) -> dict:
        """加载职业技能树。class_name 如 'necromancer'。"""
        cn = class_name.lower()
        if cn not in self._skilltrees:
            fname = f"skilltree_{cn}_zhCN.json"
            path = self.data_dir / fname
            if not path.exists():
                return {}
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            skills_list = raw.get("skills", [])
            self._skilltrees[cn] = {
                "by_id": {s["id"]: s for s in skills_list},
                "by_key": {s.get("key", ""): s for s in skills_list},
            }
        return self._skilltrees[cn]

    def _load_keyed(self, fname: str) -> dict[str, dict]:
        path = self.data_dir / fname
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return {item["key"]: item for item in data if "key" in item}
        return data

    def lookup_affix_label(self, mod_name: str) -> str:
        """查询词缀中文标签。无匹配返回空字符串。"""
        info = self.affixes.get(mod_name)
        if not info:
            return ""
        prefix = info.get("prefix", "")
        suffix = info.get("suffix", "")
        if prefix and suffix:
            return f"{prefix}{suffix}"
        return prefix or suffix or ""

    def lookup_aspect(self, aspect_key: str) -> dict | None:
        """查询传奇威能。"""
        return self.aspects.get(aspect_key)

    def lookup_unique(self, unique_key: str) -> dict | None:
        """查询暗金物品。清理 _x2 等后缀。"""
        clean = re.sub(r"_x\d+$", "", unique_key)
        return self.uniques.get(clean) or self.uniques.get(unique_key)

    def lookup_skill_by_id(self, skill_id: int, class_name: str = "necromancer") -> dict | None:
        st = self.skilltree(class_name)
        return st.get("by_id", {}).get(skill_id)

    def lookup_skill_by_key(self, skill_key: str, class_name: str = "necromancer") -> dict | None:
        st = self.skilltree(class_name)
        return st.get("by_key", {}).get(skill_key)

    def parse_aspect_value(self, affixes_desc: str) -> float | None:
        """从威能描述提取 [X - Y]%[x] 中的最大值 Y。"""
        m = re.findall(r'\[(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\]%\[x\]', affixes_desc)
        if m:
            return max(float(pair[1]) for pair in m) / 100.0
        m2 = re.findall(r'\{c_random\}\[(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\]', affixes_desc)
        if m2:
            return max(float(pair[1]) for pair in m2) / 100.0
        return None


# 模块级快捷函数
_cache = D2DataCache.default()


def lookup_affix(key: str) -> str:
    return _cache.lookup_affix_label(key)


def lookup_aspect(key: str) -> dict | None:
    return _cache.lookup_aspect(key)


def lookup_unique(key: str) -> dict | None:
    return _cache.lookup_unique(key)
