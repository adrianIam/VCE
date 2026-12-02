"""Write plain clipboard text from the Pandoc representation of the LaTeX bank."""

import re


ITEM_LABEL = re.compile(r"(?:[A-Da-z]+|\d+)\.")


def plain_text(document, figure_text, source):
    def inline(node):
        kind = node["t"]
        value = node.get("c")
        if kind == "Str":
            return value
        if kind in {"Space", "SoftBreak"}:
            return " "
        if kind == "LineBreak":
            return "\n"
        if kind in {"Emph", "Strong"}:
            return inlines(value)
        if kind == "Code":
            return value[1]
        if kind == "Link":
            return inlines(value[1])
        if kind == "Math":
            mode, equation = value
            if mode["t"] == "DisplayMath":
                return f"\n\\[\n{equation.strip()}\n\\]\n"
            return f"\\({equation}\\)"
        if kind == "Image":
            return figure_text(value[2][0])
        if kind == "RawInline" and value[0] == "latex" and value[1].strip() in {
            r"\hfill", r"\quad", r"\qquad",
        }:
            return " "
        raise ValueError(f"{source}: unsupported clipboard inline {node}")

    def inlines(nodes):
        return "".join(inline(node) for node in nodes)

    def table(value):
        _, caption, columns, head, bodies, foot = value
        lines = [blocks(caption[1])] if caption[1] else []
        row_groups = [head[1]]
        for _, _, intermediate_head, body in bodies:
            row_groups.extend([intermediate_head, body])
        row_groups.append(foot[1])
        for group in row_groups:
            for _, cells in group:
                row = []
                for _, _, rowspan, colspan, contents in cells:
                    if rowspan != 1:
                        raise ValueError(f"{source}: clipboard table contains a row span")
                    row.append(" ".join(blocks(contents).splitlines()))
                    row.extend([""] * (colspan - 1))
                if len(row) != len(columns):
                    raise ValueError(f"{source}: clipboard table row has the wrong number of columns")
                lines.append("\t".join(row))
        return "\n".join(lines)

    def list_item(item, ordered):
        if ordered:
            first = item[0]
            parts = first["c"]
            label = inline(parts[0]) if parts and parts[0]["t"] == "Strong" else ""
            if not ITEM_LABEL.fullmatch(label):
                raise ValueError(f"{source}: clipboard list item is missing its original label")
            rest = parts[1:]
            item = [{**first, "c": rest}, *item[1:]] if inlines(rest).strip() else item[1:]
        else:
            label = "•"
        body = blocks(item)
        if not body:
            return label
        separator = "\n  " if item[0]["t"] in {"Table", "OrderedList", "BulletList"} else " "
        # Indent continued paragraphs and nested subparts without introducing extra table columns.
        lines = body.split("\n")
        continuation = "\n".join(f"  {line}" if line else "" for line in lines[1:])
        return label + separator + lines[0] + ("\n" + continuation if continuation else "")

    def block(node):
        kind = node["t"]
        if kind in {"Para", "Plain"}:
            return inlines(node["c"]).strip()
        if kind in {"OrderedList", "BulletList"}:
            ordered = kind == "OrderedList"
            items = node["c"][1] if ordered else node["c"]
            return "\n".join(list_item(item, ordered) for item in items)
        if kind == "Table":
            return table(node["c"])
        raise ValueError(f"{source}: unsupported clipboard block {kind}")

    def blocks(nodes):
        return "\n\n".join(piece for node in nodes if (piece := block(node)))

    return blocks(document["blocks"])
