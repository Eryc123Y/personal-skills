"""Generate or verify numeric report fragments from pinned JSON. Python 3.9+."""
import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def invalid(token):
    raise ValueError(f"invalid JSON number {token}")


def parse(data):
    return json.loads(data, object_pairs_hook=unique, parse_float=Decimal,
                      parse_constant=invalid)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def filename(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_][\w.-]*", name),
            f"expected a single filename, got {name!r}")
    return name


def checked_read(root, name):
    path = root / filename(name)
    require(not path.is_symlink() and path.is_file(), f"missing or linked file {path}")
    return path.read_bytes()


def select(data, path):
    require(isinstance(path, list), "field paths must be arrays")
    for key in path:
        if isinstance(data, list):
            require(type(key) is int and key >= 0, f"invalid index at {path}")
        else:
            require(isinstance(data, dict) and isinstance(key, str), f"bad path {path}")
        data = data[key]
    require(type(data) in (int, Decimal), f"not a number at {path}")
    value = Decimal(data)
    require(value.is_finite(), f"non-finite number at {path}")
    return value


def calculate(raw, field, groups):
    require(set(field) <= {"source", "path", "unit", "group", "minus"}, "unknown field option")
    require(isinstance(field["unit"], str) and field["unit"].strip(), "unit required")
    path = field["path"]
    if "group" not in field:
        require("minus" not in field, "paired differences need a group")
        return select(raw, path), 1
    keys = groups[field["group"]]
    require(isinstance(keys, list) and keys and all(isinstance(k, str) for k in keys)
            and len(set(keys)) == len(keys), "empty, invalid or duplicate sample IDs")
    require(isinstance(raw, dict) and set(keys) == set(raw), "sample IDs differ from plan")
    values = []
    for key in keys:
        x = select(raw[key], path)
        if "minus" in field:
            x -= select(raw[key], field["minus"])
        values.append(x)
    return sum(values, Decimal(0)) / len(values), len(values)


TOKEN = re.compile(r"\{\{([A-Za-z_]\w*)(?::([0-9]{1,2}))?\}\}")


def render(name, template, facts, used):
    require(isinstance(template, str), f"{name}: expected text")
    literal = TOKEN.sub("", template)
    require("{{" not in literal and (name.endswith(".json") or "}}" not in literal),
            f"{name}: malformed token")
    require(not re.search(r"\d", literal), f"{name}: unbound numeric literal in template")
    require(TOKEN.search(template), f"{name}: no numeric fields")

    def replace(match):
        key, places = match.groups()
        used.add(key)
        value = facts[key][0]
        if places is None:
            return format(value, "f")
        rounded = value.quantize(Decimal(1).scaleb(-int(places)), rounding=ROUND_HALF_EVEN)
        return format(abs(rounded) if rounded == 0 else rounded, "f")

    result = TOKEN.sub(replace, template).encode("utf-8")
    if name.endswith(".json"):
        parse(result)
    return result


def build(spec_bytes, raw_dir):
    spec = parse(spec_bytes)
    require(set(spec) == {"sources", "groups", "fields", "outputs"}, "invalid specification keys")
    require(all(isinstance(v, dict) for v in spec.values()), "expected mappings")
    require(spec["outputs"] and spec["fields"], "empty report")
    require(set(spec["sources"]) == {f["source"] for f in spec["fields"].values()},
            "source coverage mismatch")
    require(set(spec["groups"]) == {f["group"] for f in spec["fields"].values() if "group" in f},
            "group coverage mismatch")
    sources = {}
    for name, sha in spec["sources"].items():
        data = checked_read(raw_dir, name)
        require(digest(data) == sha, f"{name}: source SHA-256 changed")
        sources[name] = parse(data)
    outputs, used, facts = {}, set(), {}
    with localcontext() as ctx:
        ctx.prec = 60
        for key, field in spec["fields"].items():
            try:
                facts[key] = calculate(sources[field["source"]], field, spec["groups"])
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise ValueError(f"{key}: {exc}") from exc
        for name, template in spec["outputs"].items():
            require(filename(name).endswith((".md", ".json", ".csv")) and name != "numbers.lock.json",
                    f"invalid output name {name}")
            outputs[name] = render(name, template, facts, used)
    require(set(facts) == used, "unused numeric fields")
    lock = {
        "spec_sha256": digest(spec_bytes),
        "generator_sha256": digest(Path(__file__).read_bytes()),
        "sources": spec["sources"], "groups": spec["groups"],
        "fields": {k: dict(spec["fields"][k], value=str(x), n=n) for k, (x, n) in facts.items()},
        "outputs": {k: digest(v) for k, v in outputs.items()},
    }
    outputs["numbers.lock.json"] = (json.dumps(lock, sort_keys=True, indent=2) + "\n").encode()
    return outputs


def verify(expected, directory):
    require(directory.is_dir() and not directory.is_symlink(), "invalid result directory")
    require({p.name for p in directory.iterdir()} == set(expected), "output inventory mismatch")
    for name, data in expected.items():
        actual = checked_read(directory, name)
        if actual != data:
            pos = next((i for i, (a, b) in enumerate(zip(actual, data)) if a != b),
                       min(len(actual), len(data)))
            line = data[:pos].count(b"\n") + 1
            raise ValueError(f"{name}: content mismatch near line {line}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "check"])
    parser.add_argument("spec", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        files = build(args.spec.read_bytes(), args.raw)
        if args.mode == "build":
            args.out.mkdir(exist_ok=False)
            for name, data in files.items():
                with (args.out / name).open("xb") as stream:
                    stream.write(data)
        verify(files, args.out)
        lock = parse(files["numbers.lock.json"])
        print(f'PASS fields={len(lock["fields"])} outputs={len(files)-1} '
              f'lock_sha256={digest(files["numbers.lock.json"])}')
    except (ValueError, TypeError, KeyError, IndexError, ArithmeticError, OSError) as exc:
        print(f"BLOCK {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
