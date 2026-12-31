"""From a reviewed branch to its pull request, with what is looked at before anything leaves this computer."""

import re
from typing import Any

from project_factory.agents import claude
from project_factory.core.state import AGAIN, ON_TOP, REMOVE, STAY, WITHOUT, YES, State
from project_factory.core.text import names
from project_factory.flow.body import OURS, body
from project_factory.flow.phase import Say, inert
from project_factory.harness import files as harness
from project_factory.repo.git import Repo
from project_factory.repo.github import GitHub
from project_factory.repo.keys import with_keys
from project_factory.store.files import Settings

# What runs by itself, here or on GitHub, or tells an agent what to do, and what is used in place of the code that is read. Also with
# the name of the folder alone: it can be a link
BY_THEMSELVES = re.compile(r"""(?xis) hooks(/(pre|post|commit|prepare|applypatch|update|push|reference)[^/.]*(\.d/.*)?)? | (.*/)?(
    \.(github|gitea|forgejo|circleci|buildkite|woodpecker[^/]*) | \.(travis|gitlab-ci|drone)\.yml | (azure|bitbucket)-pipelines\.yml
    | Jenkinsfile | \.husky | \.?git-?hooks | \.?lefthook[^/]* | \.pre-commit-config\.yaml | \.gitmodules | \.gitattributes
    | \.(vscode|zed|idea|devcontainer[^/]*) | [^/]*\.code-workspace | \.envrc | \.?mise(\.[^/]*)?
    | (AGENTS|CLAUDE|GEMINI)(\.[^/]*)?\.md | \.mcp\.json | \.?opencode(\.[^/]*)?
    | \.(claude|agents|codex|gemini|cursor|windsurf|cline|roo|kiro|junie|continue|aider)[^/]*
    | \.npmrc | \.yarn | \.yarnrc[^/]* | \.pnpmfile\.[^/]* | bunfig\.toml | binding\.gyp
    | \.gitconfig | \.mvn | gradle/wrapper | \.cargo | node_modules | \.?venv | __pycache__ | [^/]*\.pyc )(/.*)?""")


def publish(settings: Settings, state: State, say: Say) -> None:
    """Each step can be repeated: if there was a cut, what is already done is not done again."""
    repo, hub = Repo(settings.path), GitHub(settings.path)
    if why := hub.closed_to_us():
        return state.ask("remote", f"{why}. El trabajo se ve con {state.look()}. ¿Qué hago?", [AGAIN, STAY])
    if state.address and hub.state(state.address) != "OPEN":
        why = "La PR se ha fusionado o cerrado mientras hacía tu cambio"
        return state.ask("late", f"{why}, que se ve con {state.look()}. ¿Qué hago?", [WITHOUT, STAY])
    if not state.address and (already := hub.pull_request(state.branch, state.commit)):
        return state.opened(already)  # there was a cut before its address was saved
    there = hub.head(state.branch)
    if there not in ("", state.commit, state.on if state.address else ""):
        if state.address:
            return state.ask("moved", f"Alguien ha cambiado la PR mientras trabajaba: {state.address}. ¿Qué hago?", [ON_TOP, STAY])
        why = f"En GitHub ya hay una rama {state.branch} que no es de la factoría, y no la toco. Cámbiale el nombre o bórrala"
        return state.ask("remote", f"{why}. ¿Qué hago?", [AGAIN, STAY])
    if alone := by_themselves(repo, state.allowed, state.commit):
        why = f"La fase cambia archivos que se ejecutan solos o que dan órdenes a los agentes: {names(alone)}"
        return state.ask("files", f"{why}. Míralos con {state.look()}. ¿Los subo?", [YES, REMOVE], REMOVE)
    gone, cut = ([file for file in files if harness.TESTS.fullmatch(file)] for files in repo.shorter(state.base, state.commit))
    title = state.result["commit_message"].strip().splitlines()[0]
    rules = [file for file in repo.changed(state.base, state.commit) if harness.RULES.fullmatch(file)]
    text = body(state, claude.called(settings.build.model), gone, cut, rules)
    texts = {
        "el mensaje del commit": repo.git("log", "--max-count=1", "--format=%B", state.commit),
        "el texto de la PR": _raw([state.result, state.findings, state.asked]),
    }
    if state.no_keys != state.commit and (found := with_keys(repo, state.on, state.commit, texts)):
        why = f"Parece que hay una clave en {names(found)}, y no he subido nada"
        return state.ask("keys", f"{why}. ¿Es de mentira y la subo?", [YES, REMOVE], REMOVE)
    say("Subo la rama y dejo la PR")
    if there != state.commit:
        hub.push(state.commit, state.branch)
    if address := state.address:
        whole, marked = re.subn(f"{OURS}.*?{OURS}", lambda _: text, there := hub.body(address), flags=re.DOTALL)
        hub.edit(address, whole if marked else f"{text}\n\n{there}")
    else:
        address = hub.open(state.branch, settings.main, inert(title)[:200], text)
    state.opened(address)


def _raw(data: Any) -> str:
    """Each text as it was written: in the one of the pull request, the signs that change a key would hide it."""
    if isinstance(data, dict):
        data = list(data.values())
    return "\n".join(map(_raw, data)) if isinstance(data, list) else str(data)


def by_themselves(repo: Repo, before: str, after: str) -> list[str]:
    was, now, hooks, root = repo.tree(before), repo.tree(after), repo.hooks(), repo.path.resolve()

    def orders(commit: str, tree: dict[str, str], path: str) -> str:
        return harness.orders(repo.read(commit, path)) if path in tree else harness.orders("{}")

    return [
        path for path in repo.changed(before, after)
        if BY_THEMSELVES.fullmatch(path) or now.get(path, "").startswith(harness.LINK)
        or any(p.is_relative_to(h) for h in hooks for p in (root / path, (repo.path / path).resolve()))
        or (path.split("/")[-1] == harness.PACKAGE and orders(before, was, path) != orders(after, now, path))
    ]  # fmt: skip
