"""A designer's skills, packed into a token budget for a small model.

`pack` keeps, in order, until the budget is used:
1. the task and the grid format;
2. the paragraph before the skill's first section;
3. the first rule of every section, then the second of every section, and so on;
4. the next skill (such as `wright-usonian`), only if the first fitted whole.

Review skills and lines that only point to other files are left out. A token is counted as
four characters.
"""
import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / ".claude/skills"

GRID = """Write the build as a grid file, JSON:
{"name": "...", "size": [W, H, D], "palette": {".": "air", "#": "stone_bricks", ...},
 "layers": [[row, row, ...], ...]}
- layers go bottom up; each layer is D rows from the near edge (where the player stands)
  away; each row is W characters from the player's left to right.
- one character per block, named in the palette with real block ids (and states such as
  oak_stairs[facing=south]); a space leaves the cell as it is; "." clears it to air.
- keep it small: at most 15 wide, 8 high and 15 deep."""


def tokens(text: str) -> int:
    return len(text) // 4


def skills_for(person: str) -> list[Path]:
    """The skill files for a designer, principles first, without the review skill."""
    words = set(re.findall(r"[a-z0-9]+", person.lower()))
    dirs = [d for d in SKILLS.iterdir() if d.is_dir() and d.name.split("-")[0] in words
            and not d.name.endswith("-review") and (d / "SKILL.md").exists()]
    return sorted(dirs, key=lambda d: (not d.name.endswith("-principles"), d.name))


def parse(text: str) -> tuple[str, list[tuple[str, list[str]]]]:
    """(the lead paragraph, [(section heading, [rule, ...]), ...]) from a skill's markdown."""
    text = re.sub(r"^---.*?---\s*", "", text, flags=re.S)
    lead, sections, current = [], [], None
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block or block.startswith("# "):
            continue
        if block.startswith("## "):
            head, _, rest = block.partition("\n")
            current = (head[3:].strip(), [])
            sections.append(current)
            block = rest.strip()
            if not block:
                continue
        if re.search(r"`[\w-]+`|docs/|load ", block) and current is None:
            continue  # "the catalog is in docs/...", "load wright-usonian": pointers, not rules
        items = [" ".join(i.split()) for i in re.split(r"\n- ", "\n" + block) if i.strip()]
        items = [i.lstrip("- ") for i in items]
        (current[1] if current else lead).extend(items)
    return " ".join(lead), sections


def pack(person: str, budget: int) -> tuple[str, dict]:
    """The packed brief and what was kept and dropped."""
    files = skills_for(person)
    if not files:
        raise SystemExit(f"No skills found for {person!r}.")
    out = [f"Design brief: {person}, from the agent's own skills, packed to about {budget} tokens.", GRID]
    used = sum(tokens(p) for p in out)
    kept = total = 0
    for f in files:
        lead, sections = parse((f / "SKILL.md").read_text())
        total += sum(len(rules) for _, rules in sections) + (1 if lead else 0)
        if lead and used + tokens(lead) <= budget:
            out.append(f"{f.name}: {lead}")
            used += tokens(lead)
            kept += 1
        picked: dict[str, list[str]] = {h: [] for h, _ in sections}
        depth = max((len(r) for _, r in sections), default=0)
        full = True
        for i in range(depth):  # the first rule of every section, then the second, ...
            for head, rules in sections:
                if i < len(rules):
                    cost = tokens(rules[i]) + 2 + (0 if picked[head] else tokens(head) + 2)
                    if used + cost > budget:
                        full = False
                        continue
                    picked[head].append(rules[i])
                    used += cost
                    kept += 1
        for head, rules in sections:
            if picked[head]:
                out.append(f"{head}:\n" + "\n".join(f"- {r}" for r in picked[head]))
        if not full:
            break  # the next skill only when this one fitted whole
    text = "\n\n".join(out)
    return text, {"skills": [f.name for f in files], "tokens": tokens(text), "budget": budget,
                  "rules_kept": kept, "rules_total": total}
