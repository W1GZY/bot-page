"""Generate the public command reference directly from SeanBot's cog decorators."""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CommandDoc:
    name: str
    description: str
    badge: str
    kind: str
    source: str


CATEGORIES = OrderedDict(
    [
        ("general", ("1.0 General & Quick Access", "ph-house-line")),
        ("moderation", ("2.0 Moderation", "ph-shield-checkered")),
        ("security", ("3.0 Security & Logging", "ph-shield-warning")),
        ("workflows", ("4.0 Staff & Member Workflows", "ph-users-three")),
        ("community", ("5.0 Community & Events", "ph-calendar-dots")),
        ("time", ("6.0 Time & Scheduling", "ph-clock")),
        ("messages", ("7.0 Messages, Embeds & Reactions", "ph-chat-circle-text")),
        ("server", ("8.0 Voice, Counters & Server Tools", "ph-sliders-horizontal")),
        ("federation", ("9.0 Federation & Cross-Server Tools", "ph-globe-hemisphere-west")),
        ("wizard101", ("10.0 Wizard101 Toolkit", "ph-magic-wand")),
        ("fun", ("11.0 Fun", "ph-confetti")),
        ("advanced", ("12.0 Advanced Administration", "ph-wrench")),
        ("context", ("13.0 Right-Click Apps", "ph-cursor-click")),
    ]
)


PATH_CATEGORY_RULES = [
    ("federation", "federation"),
    ("thread_watcher", "federation"),
    ("federated_teamups", "federation"),
    ("antiraid", "security"),
    ("honeypot", "security"),
    ("logging_voice_analytics", "server"),
    ("logging", "security"),
    ("moderation", "moderation"),
    ("warn_cog", "moderation"),
    ("seanbot_staff_tools", "workflows"),
    ("publicreport", "workflows"),
    ("report_cog", "workflows"),
    ("ticket", "workflows"),
    ("loa", "workflows"),
    ("calendar", "community"),
    ("raid", "community"),
    ("teamup", "community"),
    ("poll", "community"),
    ("activity_tracker", "community"),
    ("returning_role", "community"),
    ("booster_role", "community"),
    ("birthdays_cog", "community"),
    ("introductions_cog", "community"),
    ("kudos_cog", "community"),
    ("selfroles_cog", "community"),
    ("timeping", "time"),
    ("timezone", "time"),
    ("time_converter", "time"),
    ("event_countdown", "time"),
    ("embed", "messages"),
    ("emoji", "messages"),
    ("reaction", "messages"),
    ("sticky", "messages"),
    ("reply_cog", "messages"),
    ("auto_pin", "messages"),
    ("starboard", "messages"),
    ("temp_channels", "server"),
    ("stats_cog", "server"),
    ("logging_voice_analytics", "server"),
    ("last_message", "server"),
    ("serverstats", "server"),
    ("damage", "wizard101"),
    ("deck", "wizard101"),
    ("beastmoon", "wizard101"),
    ("pet_tome", "wizard101"),
    ("spells", "wizard101"),
    ("items_cog", "wizard101"),
    ("level_scaler", "wizard101"),
    ("recap_tracker", "wizard101"),
    ("statcaps", "wizard101"),
    ("strategy", "wizard101"),
    ("tapestry", "wizard101"),
    ("value_reagent", "wizard101"),
    ("wizard_check", "wizard101"),
    ("wizardinfocog", "wizard101"),
    ("fact_cat", "fun"),
    ("slap", "fun"),
    ("roshambo", "fun"),
    ("discord_quote", "fun"),
    ("command_harvester", "advanced"),
    ("memory_guard", "advanced"),
    ("seanbot_admin", "advanced"),
]


PERMISSION_LABELS = OrderedDict(
    [
        ("administrator", "Administrator"),
        ("manage_guild", "Manage Server"),
        ("manage_roles", "Manage Roles"),
        ("manage_channels", "Manage Channels"),
        ("manage_messages", "Manage Messages"),
        ("manage_webhooks", "Manage Webhooks"),
        ("ban_members", "Ban Members"),
        ("kick_members", "Kick Members"),
        ("moderate_members", "Moderate Members"),
        ("manage_nicknames", "Manage Nicknames"),
        ("manage_expressions", "Manage Expressions"),
        ("manage_emojis_and_stickers", "Manage Expressions"),
    ]
)


PREFIX_PERMISSION_OVERRIDES = OrderedDict(
    [
        ("/emoji suggestion_queue", "Reviewer"),
        ("/emoji suggestion_setup", "Manage Server"),
        ("/timeping admin", "Administrator"),
        ("/timeping defaults", "Manage Server"),
        ("/timeping templates", "Manage Server"),
        ("/timeping auto", "Manage Channels"),
        ("/loa setup", "Administrator"),
        ("/loa config", "Administrator"),
        ("/loa list", "LOA Reviewer"),
        ("/appeals close", "Appeal Reviewer"),
        ("/appeals list", "Appeal Reviewer"),
        ("/appeals view", "Appeal Reviewer"),
        ("/appeals setup", "Manage Server"),
        ("/appeals disable", "Manage Server"),
        ("/appeals notify_", "Manage Server"),
        ("/suggestion close", "Suggestion Reviewer"),
        ("/suggestion list", "Suggestion Reviewer"),
        ("/suggestion setup", "Manage Server"),
        ("/ticket claim", "Ticket Staff"),
        ("/ticket unclaim", "Ticket Staff"),
        ("/ticket add", "Ticket Staff"),
        ("/ticket remove", "Ticket Staff"),
        ("/ticket priority", "Ticket Staff"),
        ("/ticket panel", "Ticket Administrator"),
        ("/ticket setup_channel", "Ticket Administrator"),
        ("/ticket staffsay", "Ticket Staff"),
        ("/publicreport", "Manage Server"),
        ("/antiraid", "Administrator"),
        # The owner gate is an ordinary ``is_owner`` call inside the command body,
        # because presence is one state for the whole bot: there is no decorator
        # for the scanner to read.
        ("/community custombot presence", "Bot Owner"),
        ("/thread admin", "Network Administrator"),
        ("/thread mod", "Network Moderator"),
        ("/relay", "Network Manager"),
    ]
)


def call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{call_name(node.value)}.{node.attr}".strip(".")
    return ""


def keyword_constant(call: ast.Call, key: str, default=None):
    for keyword in call.keywords:
        if keyword.arg == key and isinstance(keyword.value, ast.Constant):
            return keyword.value.value
    return default


def group_parent(call: ast.Call) -> str | None:
    """The variable a nested group is attached to, if it declares one."""
    for keyword in call.keywords:
        if keyword.arg == "parent" and isinstance(keyword.value, ast.Name):
            return keyword.value.id
    return None


def group_call_data(call: ast.Call) -> tuple[str, str | None] | None:
    """A group built as a constructor: `commands.HybridGroup(usage, name=...)`."""
    if call_name(call.func).rsplit(".", 1)[-1] not in {"Group", "HybridGroup"}:
        return None
    name = keyword_constant(call, "name")
    return (str(name), group_parent(call)) if name else None


def decorator_group_data(node: ast.AST) -> tuple[str, str | None] | None:
    """A group declared with a decorator, and the group it hangs off.

    There are two ways a group declares nesting. `@commands.hybrid_group(name="config",
    parent=event_group)` names the parent explicitly, while `@giveaway.group(name="config")`
    nests through the attribute chain: the object being decorated *is* the parent. Reading
    only the keyword form published nested commands as if they sat at the top level
    (`/config event` instead of `/event config event`).
    """
    for decorator in getattr(node, "decorator_list", []):
        if not isinstance(decorator, ast.Call):
            continue
        dotted = call_name(decorator.func)
        if dotted.rsplit(".", 1)[-1] not in {"group", "hybrid_group"}:
            continue
        fallback = getattr(node, "name", "")
        own = str(keyword_constant(decorator, "name", fallback))
        parent = group_parent(decorator)
        if parent is None and "." in dotted:
            base = dotted.rsplit(".", 1)[0]
            if base not in {"commands", "app_commands", "discord"}:
                parent = base
        return (own, parent)
    return None


def resolve_group(name: str, groups: dict[str, tuple[str, str | None]], seen=None) -> str:
    seen = set(seen or ())
    if name in seen or name not in groups:
        return ""
    seen.add(name)
    own, parent = groups[name]
    parent_name = resolve_group(parent, groups, seen) if parent else ""
    return f"{parent_name} {own}".strip()


def _group_decorator(node: ast.AST) -> ast.Call | None:
    """The first decorator on this function that declares a command group."""
    for decorator in getattr(node, "decorator_list", []):
        if not isinstance(decorator, ast.Call):
            continue
        if call_name(decorator.func).rsplit(".", 1)[-1] in {"group", "hybrid_group"}:
            return decorator
    return None


def group_name_node(node: ast.AST) -> ast.AST | None:
    """The *unbound* ``name=`` expression of a group decorator.

    Deliberately separate from :func:`decorator_group_data`: a factory writes
    ``name=group_name``, and only the call site knows what that argument is.
    """
    decorator = _group_decorator(node)
    if decorator is None:
        return None
    return keyword_node(decorator, "name")


def keyword_node(call: ast.Call, key: str) -> ast.AST | None:
    for keyword in call.keywords:
        if keyword.arg == key:
            return keyword.value
    return None


def bind_value(value: ast.AST | None, bindings: dict[str, str], default=None):
    """Resolve a keyword value, substituting a factory argument when one is bound."""
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    if isinstance(value, ast.Name) and value.id in bindings:
        return bindings[value.id]
    return default


def cog_factory_data(
    node: ast.AST,
) -> tuple[tuple[ast.ClassDef, ...], tuple[str, ...], tuple[str, ...]] | None:
    """A function that builds Cog classes whose group name comes from an argument.

    ``make_stats_cog(group_name="emojis")`` registers ``/emojis top15``, but the
    class is built *inside* the factory, so at that point the group name is a
    variable. Nothing in the factory alone can name those commands; the call site
    does, which is why the parameters are reported back to be bound per call.

    Returns the cog classes, the parameters that *name* something (a call must
    supply these as literals or the commands cannot be named at all), and the
    parameters that only supply prose (used when a call passes one, ignored
    otherwise: a factory may compute a description rather than take one).
    """
    args = getattr(node, "args", None)
    if args is None:
        return None
    params = {a.arg for a in args.posonlyargs} | {a.arg for a in args.args}
    params |= {a.arg for a in args.kwonlyargs}
    if not params:
        return None

    classes: list[ast.ClassDef] = []
    driven: set[str] = set()
    prose: set[str] = set()
    for child in ast.walk(node):
        if not isinstance(child, ast.ClassDef):
            continue
        if not any(call_name(base).rsplit(".", 1)[-1] in {"Cog", "GroupCog"} for base in child.bases):
            continue
        class_params: set[str] = set()
        for item in child.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if _group_decorator(item) is None:
                continue
            name_node = group_name_node(item)
            if isinstance(name_node, ast.Name) and name_node.id in params:
                class_params.add(name_node.id)
        if class_params:
            classes.append(child)
            driven |= class_params
            for item in ast.walk(child):
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in item.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    value = keyword_node(decorator, "description")
                    if isinstance(value, ast.Name) and value.id in params:
                        prose.add(value.id)

    if not classes:
        return None
    return (tuple(classes), tuple(sorted(driven)), tuple(sorted(prose)))


def inner_group_names(class_node: ast.ClassDef, bindings: dict[str, str]) -> dict[str, tuple[str, str | None]]:
    """Groups declared inside a factory class, with the arguments bound.

    ``@commands.hybrid_group(name=group_name)`` on ``stats_group``, called with
    ``group_name="emojis"``, is the ``/emojis`` group.
    """
    found: dict[str, tuple[str, str | None]] = {}
    for item in class_node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decorator = _group_decorator(item)
        if decorator is None:
            continue
        own = str(bind_value(group_name_node(item), bindings, item.name))
        parent = group_parent(decorator)
        if parent is None:
            dotted = call_name(decorator.func)
            if "." in dotted:
                base = dotted.rsplit(".", 1)[0]
                if base not in {"commands", "app_commands", "discord"}:
                    parent = base
        if parent in bindings:
            parent = bindings[parent]
        found[item.name] = (own, parent)
    return found


def emit_commands(
    parent: ast.AST,
    *,
    path: Path,
    class_prefix: str,
    all_groups: dict[str, tuple[str, str | None]],
    by_category: dict[str, list[CommandDoc]],
    seen: set[str],
    bindings: dict[str, str] | None = None,
    prefix_only_groups: set[str] | None = None,
) -> None:
    """Collect the commands declared directly in a module or class body."""
    bindings = bindings or {}
    prefix_only_groups = prefix_only_groups or set()
    body = parent.body if isinstance(parent, (ast.Module, ast.ClassDef)) else []
    for node in body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            decorator_name = call_name(decorator.func)
            leaf = decorator_name.rsplit(".", 1)[-1]
            if leaf in {"group", "hybrid_group"}:
                continue
            if leaf not in {"command", "hybrid_command", "context_menu"}:
                continue

            command_name = str(bind_value(keyword_node(decorator, "name"), bindings, node.name))
            base = decorator_name.rsplit(".", 1)[0] if "." in decorator_name else ""
            # This file is a mirror of the slash command tree, so a command that
            # only exists as text must not be published: the site would advertise
            # a slash command Discord never registered, and clicking it would do
            # nothing. Three ways in - an explicit opt-out, a plain
            # ``commands.command`` / ``bot.command``, and a prefix-only group.
            if with_app_command_disabled(decorator):
                continue
            if leaf == "command" and base in PREFIX_ONLY_BASES:
                continue
            if base in prefix_only_groups:
                continue
            prefix = ""
            if base in all_groups:
                prefix = resolve_group(base, all_groups)
            elif base in {"app_commands", "commands", ""}:
                prefix = class_prefix
            full_name = (
                f"Right-click: {command_name}"
                if leaf == "context_menu"
                else "/" + " ".join(part for part in (prefix, command_name) if part).strip()
            )
            if full_name in seen:
                break
            seen.add(full_name)

            badge = decorator_permission(node.decorator_list)
            for command_prefix, override in PREFIX_PERMISSION_OVERRIDES.items():
                if full_name.startswith(command_prefix):
                    badge = override
                    break
            category = category_for(path)
            if leaf == "context_menu":
                category = "context"
            by_category[category].append(
                CommandDoc(
                    name=full_name,
                    description=clean_description(node, decorator, bindings),
                    badge=badge,
                    kind="public" if badge == "Everyone" else "perm",
                    source=str(path).replace("\\", "/"),
                )
            )
            break


def decorator_permission(decorators: list[ast.expr]) -> str:
    discovered: set[str] = set()
    owner_only = False
    for decorator in decorators:
        call = decorator if isinstance(decorator, ast.Call) else None
        name = call_name(call.func if call else decorator)
        if name.endswith("is_owner"):
            owner_only = True
        if not call or not any(
            name.endswith(suffix)
            for suffix in ("has_permissions", "default_permissions", "has_guild_permissions")
        ):
            continue
        for keyword in call.keywords:
            if isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                discovered.add(str(keyword.arg))
    if owner_only:
        return "Bot Owner"
    for permission, label in PERMISSION_LABELS.items():
        if permission in discovered:
            return label
    return "Everyone"


# Namespaces whose plain ``command`` decorator is text-only. ``app_commands``
# is deliberately absent: that one *is* the slash tree, and so is
# ``hybrid_command``, whose namespace looks identical from here.
PREFIX_ONLY_BASES = {"commands", "bot"}


def with_app_command_disabled(decorator: ast.Call) -> bool:
    """True when a decorator opts a command out of the slash tree on purpose."""
    for keyword in decorator.keywords:
        if keyword.arg == "with_app_command" and isinstance(keyword.value, ast.Constant):
            return keyword.value.value is False
    return False


def community_root_name(tree: ast.Module) -> str | None:
    """The shared root this module's groups are grafted under, if any.

    A group declared in a class body cannot name another group as its parent
    (the cog loader would move it back to the top level), so the community
    features hand their group to ``community_group.attach`` from ``cog_load``
    instead. The tree cannot be walked without knowing that, so this reads the
    import: a module that imports ``attach`` from the community module hangs its
    groups under ``/community``, and the reference prints it that way.
    """
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if not str(node.module or "").endswith("cogs.community.community_group"):
            continue
        if any(alias.name == "attach" for alias in node.names):
            return COMMUNITY_ROOT_NAME
    return None


def attached_group_names(tree: ast.Module) -> set[str]:
    """Class-body groups this module hands to ``attach(self, "name")``."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or call_name(node.func) != "attach":
            continue
        for argument in node.args[1:2]:
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                names.add(argument.value)
    return names


def prefix_only_group_names(tree: ast.Module) -> set[str]:
    """Group names that exist only in the prefix tree.

    ``commands.group`` and ``commands.Group`` build a text-only group, so a
    command hanging off one is not a slash command either. The bot's hybrid
    groups are a different animal and stay out of this set.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and call_name(decorator.func) == "commands.group":
                    names.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Call):
            if call_name(node.value.func) != "commands.Group":
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names.update(target.id for target in targets if isinstance(target, ast.Name))
    return names


#: The one root the community features share, so their groups nest under it.
COMMUNITY_ROOT_NAME = "community"


# Descriptions are published both in Discord and on the public site, so
# typographic punctuation is normalised away here rather than relying on every
# cog staying plain: an em dash in a decorator ends up in commands-data.js.
CURLY_QUOTES = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'}


def normalise_punctuation(text: str) -> str:
    text = re.sub(r"\s*\u2014\s*", ", ", text)
    text = re.sub(r"\s*\u2013\s*", "-", text)
    text = text.replace("\u2026", "...")
    for curly, plain in CURLY_QUOTES.items():
        text = text.replace(curly, plain)
    return text


def clean_description(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    decorator: ast.Call,
    bindings: dict[str, str] | None = None,
) -> str:
    description = bind_value(keyword_node(decorator, "description"), bindings or {})
    if not description:
        description = ast.get_docstring(node, clean=True) or ""
    description = re.sub(r"^(User|Staff|Admin(?:istrative)?|Utility) Command:\s*", "", str(description), flags=re.I)
    description = normalise_punctuation(description)
    description = " ".join(description.split())
    if not description:
        description = f"Use the {node.name.replace('_', ' ')} command."
    return description[:260]


def category_for(path: Path) -> str:
    lowered = str(path).replace("\\", "/").lower()
    for needle, category in PATH_CATEGORY_RULES:
        if needle in lowered:
            return category
    return "general"


def class_group_prefix(node: ast.ClassDef) -> str:
    if any(call_name(base).endswith("commands.GroupCog") for base in node.bases):
        for keyword in node.keywords:
            if keyword.arg in {"group_name", "name"} and isinstance(keyword.value, ast.Constant):
                return str(keyword.value.value)
    if not any(call_name(base).endswith("app_commands.Group") for base in node.bases):
        return ""
    for item in node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) or item.name != "__init__":
            continue
        for child in ast.walk(item):
            if not isinstance(child, ast.Call):
                continue
            name = keyword_constant(child, "name")
            if name and (call_name(child.func).endswith("__init__") or call_name(child.func).endswith("super")):
                return str(name)
    return ""


def collect_commands(cogs_dir: Path) -> dict[str, list[CommandDoc]]:
    parsed: list[tuple[Path, ast.Module]] = []
    shared_groups: dict[str, tuple[str, str | None]] = {}
    shared_function_groups: dict[str, tuple[str, str | None]] = {}
    shared_factories: dict[str, tuple[tuple[ast.ClassDef, ...], tuple[str, ...], tuple[str, ...]]] = {}
    factory_classes: set[int] = set()
    for path in sorted(cogs_dir.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        parsed.append((path, tree))
        for child in ast.walk(tree):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                group_data = decorator_group_data(child)
                if group_data:
                    shared_function_groups.setdefault(child.name, group_data)
                factory_data = cog_factory_data(child)
                if factory_data:
                    shared_factories.setdefault(child.name, factory_data)
                    factory_classes.update(id(node) for node in factory_data[0])
                continue
            if not isinstance(child, (ast.Assign, ast.AnnAssign)):
                continue
            value = child.value
            if not isinstance(value, ast.Call):
                continue
            group_data = group_call_data(value)
            if not group_data:
                continue
            targets = child.targets if isinstance(child, ast.Assign) else [child.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    shared_groups.setdefault(target.id, group_data)

    by_category: dict[str, list[CommandDoc]] = {key: [] for key in CATEGORIES}
    seen: set[str] = set()
    for path, tree in parsed:
        groups = dict(shared_groups)
        for child in ast.walk(tree):
            if not isinstance(child, (ast.Assign, ast.AnnAssign)) or not isinstance(child.value, ast.Call):
                continue
            group_data = group_call_data(child.value)
            if not group_data:
                continue
            targets = child.targets if isinstance(child, ast.Assign) else [child.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    groups[target.id] = group_data
        root_name = community_root_name(tree)
        if root_name:
            # The grafted groups and the root itself are not nested in the
            # source, so add both here rather than losing the prefix.
            groups.setdefault(root_name, (root_name, None))
            for attached in attached_group_names(tree):
                own, parent = groups.get(attached, (attached, None))
                if parent is None:
                    groups[attached] = (own, root_name)
        function_groups = dict(shared_function_groups)
        class_prefixes: dict[str, str] = {}
        prefix_only_groups = prefix_only_group_names(tree)

        for child in ast.walk(tree):
            if isinstance(child, ast.ClassDef):
                prefix = class_group_prefix(child)
                if prefix:
                    class_prefixes[child.name] = prefix
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            group_data = decorator_group_data(child)
            if group_data:
                function_groups[child.name] = group_data

        # Groups defined either way share names, so resolve against both at once.
        all_groups = {**function_groups, **groups}

        for parent in ast.walk(tree):
            if not isinstance(parent, (ast.Module, ast.ClassDef)):
                continue
            if isinstance(parent, ast.ClassDef) and id(parent) in factory_classes:
                # Built inside a factory; emitted below, once per call site, where
                # the group name is finally a literal.
                continue
            emit_commands(
                parent,
                path=path,
                class_prefix=class_prefixes.get(parent.name, "") if isinstance(parent, ast.ClassDef) else "",
                all_groups=all_groups,
                by_category=by_category,
                seen=seen,
                prefix_only_groups=prefix_only_groups,
            )

        for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
            factory_data = shared_factories.get(call_name(call.func))
            if not factory_data:
                continue
            class_nodes, required, prose = factory_data
            literal = {
                keyword.arg: keyword.value.value
                for keyword in call.keywords
                if isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str)
            }
            if any(name not in literal for name in required):
                # Without a literal name argument the real group name is not
                # knowable here; skip rather than publish a guess.
                continue
            bindings = {name: literal[name] for name in (*required, *prose) if name in literal}
            for class_node in class_nodes:
                emit_commands(
                    class_node,
                    path=path,
                    class_prefix=class_group_prefix(class_node),
                    # The bound factory groups must win: the global registry also holds a
                    # placeholder entry for the same function, under its own name.
                    all_groups={**all_groups, **inner_group_names(class_node, bindings)},
                    by_category=by_category,
                    seen=seen,
                    prefix_only_groups=prefix_only_groups,
                    bindings=bindings,
                )

        # ContextMenu constructors do not use decorators, so collect their display names separately.
        for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
            if not call_name(call.func).endswith("ContextMenu"):
                continue
            menu_name = keyword_constant(call, "name")
            if not menu_name:
                continue
            full_name = f"Right-click: {menu_name}"
            if full_name in seen:
                continue
            seen.add(full_name)
            by_category["context"].append(
                CommandDoc(
                    name=full_name,
                    description="Open this app from Discord's Apps menu after right-clicking the relevant message or member.",
                    badge="Everyone",
                    kind="public",
                    source=str(path).replace("\\", "/"),
                )
            )

    for commands in by_category.values():
        commands.sort(key=lambda item: item.name.casefold())
    return by_category


def render_javascript(by_category: dict[str, list[CommandDoc]]) -> str:
    sections = []
    for index, (category, (title, icon)) in enumerate(CATEGORIES.items(), start=1):
        commands = by_category.get(category, [])
        if not commands:
            continue
        payload = {
            "id": category,
            "title": title,
            "icon": icon,
            "tocLabel": title,
            "commands": [
                {
                    "name": command.name,
                    "desc": command.description,
                    "badge": command.badge,
                    "type": command.kind,
                }
                for command in commands
            ],
        }
        sections.append(json.dumps(payload, ensure_ascii=False, indent=4))
    return (
        "// Generated by scripts/generate_command_reference.py from alert/cogs.\n"
        "// Edit command decorators or the generator mappings, then regenerate this file.\n"
        f"const commandsDatabase = [{','.join(sections)}];\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cogs", type=Path, default=Path(__file__).resolve().parents[2] / "alert" / "cogs")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "commands-data.js")
    args = parser.parse_args()
    by_category = collect_commands(args.cogs.resolve())
    output = render_javascript(by_category)
    args.output.write_text(output, encoding="utf-8", newline="\n")
    total = sum(len(items) for items in by_category.values())
    print(f"Wrote {total} command and app entries to {args.output}")


if __name__ == "__main__":
    main()
