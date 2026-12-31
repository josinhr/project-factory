"""The command `factory`."""

import argparse
import json
import signal
import sys
from importlib import metadata
from pathlib import Path

from project_factory.flow import Refused, clean, plans, project, status


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="factory",
        description="Lleva un plan aprobado hasta sus pull requests, con agentes encerrados.",
        epilog="Acaba con 0 si ha hecho lo que se le pide, también si después espera una respuesta tuya: eso lo dice «factory status».",
    )
    version = next((known.version for known in metadata.distributions(name="project-factory")), "sin instalar")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version}", help="di qué versión es")
    orders = parser.add_subparsers(dest="order", required=True, metavar="<orden>")
    orders.add_parser("project", help="prepara el proyecto de esta carpeta y lo comprueba encerrado, sin agente")
    start = orders.add_parser("start", help="empieza un plan aprobado, o sigue por donde iba")
    start.add_argument("change", metavar="<cambio>", help="el nombre de su carpeta en openspec/changes/")
    for name, tells in (("fix", "pide un cambio en la PR abierta"), ("answer", "contesta la pregunta pendiente")):
        orders.add_parser(name, help=tells).add_argument("words", metavar='"<palabras>"')
    orders.add_parser("stop", help="para y lo guarda todo; se sigue con «factory start»")
    orders.add_parser("run", help="una vuelta por los planes abiertos; la lanza el temporizador")
    status = orders.add_parser("status", help="cómo va cada plan, y qué te toca")
    status.add_argument("--json", action="store_true", help="para que lo lea un programa")
    return parser


def _do(asked: argparse.Namespace) -> None:
    match asked.order:
        case "project":
            project.prepare(Path.cwd(), _say)
        case "start":
            plans.start(Path.cwd(), asked.change, _say)
        case "fix":
            plans.fix(Path.cwd(), asked.words, _say)
        case "answer":
            plans.answer(Path.cwd(), asked.words, _say)
        case "stop":
            plans.stop(Path.cwd(), _say)
        case "run":
            plans.run(_say)
        case "status" if asked.json:
            _say(json.dumps(status.data(), ensure_ascii=False, indent=1))
        case "status":
            _say("\n".join(status.every(Path.cwd())))


def _say(text: str) -> None:
    print(clean(text), flush=True)  # an agent, a plan or another program may have written part of it


def main() -> int:
    asked = _parser().parse_args()
    for end in (signal.SIGTERM, signal.SIGHUP):  # `factory stop`, systemd and closing the terminal end it as Ctrl+C does
        signal.signal(end, signal.default_int_handler)
    try:
        _do(asked)
    except Refused as error:
        print(clean(str(error)), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nParado. No se ha perdido nada: mira cómo queda con «factory status»", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
