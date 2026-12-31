# project-factory

[English](README.md)

**Apruebas un plan una vez. Cada fase te llega como una pull request: un agente la hace encerrado, tu proyecto se comprueba en una copia limpia y otro agente la revisa. Cuando la fusionas, empieza la siguiente.**

<img src="assets/cycle.es.svg" width="720" alt="Apruebas un plan. Por su cuenta, en tu equipo: un agente construye una fase, se comprueba y otro agente la revisa. Después hay una pull request: la pruebas y la fusionas, y empieza la fase siguiente.">

Es para quien ya planifica con un agente y, en casi todas las pull requests, solo tiene que decir «está fusionada, sigue». Este programa lo dice por ti. Nunca fusiona: eso es siempre cosa tuya.

**Estado:** primera versión, para Linux y solo con Claude Code. Tu proyecto necesita [project-harness](https://github.com/josinhr/project-harness) y un remoto privado en GitHub. De momento, la orden y sus pull requests hablan español.

## Qué está probado y qué no

Comprobado por el autor el 31 de diciembre de 2026, en un solo equipo con Arch Linux (x86_64):

- **Probado sin agentes de verdad:** 320 pruebas automáticas, con un agente y un GitHub de mentira, y encierro, Git y búsqueda de claves de verdad. También pasan en Ubuntu, en GitHub Actions.
- **Si esas pruebas notan un fallo:** el 30 de diciembre se metieron 60 fallos a propósito en el código. Las pruebas cazaron 38, y cada uno de los otros 22 tiene su prueba desde entonces.
- **Probado con agentes de verdad, una sola vez:** el 27 y el 28 de diciembre, una versión anterior de este código llevó las dos fases de un plan de ejemplo hasta sus pull requests, con Claude Opus construyendo y revisando.
- **Sin probar con agentes de verdad:** que al fusionar empiece la fase siguiente, que siga después de reiniciar el equipo o cuando vuelve tu cuota, un proyecto con dependencias de npm, y los modelos que vienen puestos (Sonnet construye y Opus revisa).
- **Sin probar de ninguna forma:** el uso diario en otra distribución, `aarch64` y proyectos grandes.

## Verlo funcionar, sin ninguna cuenta

El agente y el GitHub de este ejemplo son de mentira. El encierro, Git, la comprobación y la búsqueda de claves son de verdad. Trabaja en una carpeta temporal, tarda unos diez segundos y no gasta nada. Necesita Python 3.11, Git, `prlimit`, `bubblewrap` 0.11, `socat`, `gitleaks` 8.19, una sesión de systemd ([detalles](#qué-necesitas)) y 5 GB libres en la carpeta temporal. Si la tuya es más pequeña, usa otra: `TMPDIR=/var/tmp python3 examples/demo.py`.

```sh
git clone https://github.com/josinhr/project-factory.git
cd project-factory
python3 examples/demo.py
```

El primer agente escribe `helo` en vez de `hello`, y dice que ha acabado. Esto es parte de lo que sale:

```text
$ factory start greet
Compruebo que el proyecto está bien antes de empezar
Fase 1 de 2: It says hello. El agente está trabajando
El agente ha acabado. Lo compruebo en una copia limpia
No vale: la comprobación no pasa en una copia limpia. Lo intenta otra vez
Fase 1 de 2: It says hello. El agente está trabajando
El agente ha acabado. Lo compruebo en una copia limpia
Otro agente la revisa
Subo la rama y dejo la PR
greet (greeter): fase 1 de 2, PR abierta: https://github.com/example/greeter/pull/1
  Te toca: mírala y, si GitHub no está en rojo, fusiónala, o pide un cambio con «factory fix "…"»
```

Es decir: el agente trabaja, su trabajo no pasa la comprobación en una copia limpia, lo intenta otra vez, ahora pasa, otro agente la revisa y la pull request queda abierta. «Te toca» quiere decir que ahora te toca a ti.

## Qué necesitas

| En tu equipo | |
|---|---|
| Linux con systemd | Con tu sesión abierta: pone los límites de cada agente, y el temporizador |
| Python 3.11 o posterior, y [uv](https://docs.astral.sh/uv/getting-started/installation/) | uv instala la orden |
| Git, `socat` y `prlimit` (`util-linux`) | Con `git config user.name` y `user.email` puestos: los commits llevan ese nombre, sin tu firma GPG o SSH. `socat` tiene que ser el de tu distribución, en `/usr/bin` |
| [`bubblewrap`](https://github.com/containers/bubblewrap) 0.11 o posterior | El encierro. El de Ubuntu 24.04 es más viejo. Se usa el primero que haya en tu `PATH` |
| [`gitleaks`](https://github.com/gitleaks/gitleaks/releases) 8.19 o posterior | Busca claves antes de subir nada. Los de Debian 13, Ubuntu 24.04 y Ubuntu 26.04 son más viejos |
| [`gh`](https://github.com/cli/cli#installation), después de `gh auth login` | Las pull requests. `GH_TOKEN` no basta: el temporizador no lo tiene |
| [Claude Code](https://code.claude.com/docs/en/setup), después de entrar con tu suscripción | Usa esa cuenta. `ANTHROPIC_API_KEY` no les llega a los agentes, y solo con esa clave no empieza |
| `notify-send`, si quieres avisos en el escritorio | En Debian y Ubuntu, el paquete es `libnotify-bin` |

| En tu proyecto | |
|---|---|
| [project-harness](https://github.com/josinhr/project-harness) 4.0 | Trae el formato de los planes, las guías que leen los agentes y, en `AGENTS.md`, la línea que dice con qué orden se comprueba todo |
| Un remoto privado en GitHub, que se llame `origin` | A uno público no se sube nada. Sin uno privado, la primera fase se queda en una rama de tu equipo, sin pull request, y ahí se para |

Si tu comprobación usa OpenSpec, como la de project-harness, también hace falta Node.js 22.20 o posterior.

## Empezar

1. Instálalo:

   ```sh
   uv tool install git+https://github.com/josinhr/project-factory
   ```

   Si uv dice que su carpeta no está en tu `PATH`, pasa `uv tool update-shell`. Más adelante, `uv tool upgrade project-factory` lo actualiza.

2. Pon project-harness en tu proyecto, como dice su README, y súbelo a la rama principal. Tu orden de comprobar se va a pasar en copias limpias, sin `node_modules` ni `.venv`, así que tiene que instalar lo que necesita, como hacen `npm ci && …` y `uv run …`. Pásala una vez en tu terminal: los agentes no tienen internet, y usan lo que uv y npm ya se han bajado. Después:

   ```sh
   factory project    # pasa tu comprobación en el encierro, sin agente
   ```

3. Abre Claude Code en tu proyecto y planifica con `/rpi-plan <lo que quieres>`. Cuando apruebes el plan, pídele que lo guarde con un commit **en la rama principal**, y súbelo. La factoría solo lee el plan ahí, y las ramas `<cambio>-1`, `<cambio>-2`… son suyas: si `<cambio>-1` ya existe, no empieza.

4. Empieza. `<cambio>` es el nombre de su carpeta en `openspec/changes/`:

   ```sh
   factory start <cambio>
   ```

La primera fase se hace en esa terminal y, si la cierras, sigue sola en unos minutos. Mientras haya un plan en marcha, un temporizador tuyo mira cada 3 minutos si has fusionado. Un aviso en el escritorio te dice cuándo te toca.

| Quieres | |
|---|---|
| ver cómo va | `factory status` |
| probar la pull request | en «Más detalle», al final de su texto, están la orden para tenerla en tu carpeta y las de probarla |
| seguir con la fase siguiente | fusiónala en GitHub |
| cambiar algo | `factory fix "el aviso, más corto"` |
| contestar una pregunta | `factory answer 1`, o tus palabras si te dice que valen |
| parar, sin perder nada | `factory stop`, y más tarde `factory start <cambio>` |

## Qué puede hacer un agente y qué no

- **Ve** una copia de tu proyecto con su historia, `/usr`, las cachés de uv y npm, y lo que enseñen sus ajustes.
- **No ve** tus claves, tus otros proyectos ni el resto de tu carpeta personal. Lo que ejecuta no tiene internet.
- **No puede** tocar tu carpeta o tus ramas, subir nada, fusionar, ni cambiar sus límites: una hora, 4 GB de memoria, 4 procesadores, 512 procesos, 400 vueltas y un trabajo que costaría 15 dólares con la API. Con tu suscripción, esos dólares no los paga nadie.
- **Se te pregunta antes** si cambia el plan que aprobaste, o un archivo que se ejecuta solo o da órdenes a los agentes, como un flujo de GitHub, un hook o `AGENTS.md`. También si cambia cómo se comprueba el proyecto: tu orden de comprobar, los archivos que nombra, y los que buscan sus herramientas, como un `Makefile` o los scripts de `package.json`. `factory project` te dice cuáles son.

Tras dos intentos fallidos, se para y te pregunta.

## Lo que no frena, y lo que no hace

- **GitHub Actions se ejecuta antes de que mires.** Al subir la rama, los flujos que tu proyecto ya tenía se ejecutan con el código de la fase, con internet y con sus secretos. Si la fase cambia uno de esos flujos, te pregunta; si cambia un programa que ellos llaman, no.
- **No sube nada a un repositorio público.** De momento, solo a uno privado.
- **No hace capturas.** Los agentes no tienen navegador. Si cambia algo que se ve en una pantalla, al agente se le pide que lo cuente con palabras y que avise de que nadie lo ha mirado: míralo tú.
- **No lee los comentarios de GitHub ni arregla lo que allí falle.** Si una comprobación está en rojo, te avisa y no te dice que fusiones. El arreglo pídelo con `factory fix`.
- **No resuelve conflictos.** Si la pull request choca con la rama principal, resuélvelo tú en ella, o ciérrala y elige «Hacerla otra vez», que repite la fase. `factory fix` no sabe qué ha cambiado en la rama principal.
- **No ve todas las claves.** gitleaks no mira dentro de lo comprimido, como un zip, y se le puede pasar una en una línea de más de 100.000 letras.
- **Un agente puede escribir pruebas que pasan siempre.** Quien revisa lo mira, y también se puede equivocar: échales un ojo. Si borra una prueba o le quita líneas, la pull request lo dice, y no depende de que lo cuente un agente. Las conoce por dónde están (`tests/`, `__tests__/`, `integration-tests/`, `cypress/`, `e2e/` y los pasos de `features/`) o por su nombre (`test_x`, `x_test`, `x.test`, `x.spec`, `x.cy`, `XTest`, `XSpec`, `x.feature`, `conftest.py`). No ve otras, ni una que sigue ahí pero se salta.
- **Los ajustes de una comprobación la pueden apagar.** `pytest.ini`, `conftest.py` o `pyproject.toml` pueden decir qué pruebas no se pasan, y `package-lock.json` o `uv.lock`, qué programa las pasa. Las fases los cambian por buenas razones, así que no se pregunta: la pull request dice cuáles han cambiado. Míralos.
- **Lo que lee un agente llega a Anthropic:** tu proyecto, `/usr` y lo que enseñen los ajustes.
- **La sala donde piensa Claude Code comparte la red de tu equipo, incluido `localhost`.** Allí solo corre Claude Code, sin herramientas propias ni tu proyecto; el código de tu proyecto se ejecuta en otro encierro sin red.

[El resto está aquí](docs/ARCHITECTURE.md#what-the-sandbox-does-not-stop), en inglés.

## Conviene saberlo

- **Trabaja un agente a la vez** en todo el equipo, y cada proyecto tiene un solo plan en marcha. Si ya hay uno trabajando, la orden lo dice y no hace nada.
- **Cuánto gasta:** dos sesiones de Claude Code por fase si todo va bien, y otras dos por cada `factory fix`. Como mucho 12 al día por plan. Si se acaba tu cuota, espera a que vuelva. Si tienes activado el uso extra de pago, se para antes, al 95 % de la cuota.
- **Los ajustes** de cada proyecto están en `~/.config/project-factory/projects/<nombre>.toml`. Lo crea `factory project`, y puedes cambiar:
  - `[build]` y `[review]`: el modelo que construye (Sonnet 5.6) y el que revisa (Opus 5.6).
  - `language`: el idioma en que te escriben los agentes. Viene como `"español"`, y puede ser `"English"`. Los títulos de la pull request siguen en español de momento.
  - `see`: programas de fuera de `/usr`, como `<sitio en tu equipo>:<sitio dentro>`. Un programa: `"~/.local/bin/mi-programa:/opt/mio/bin/mi-programa"`. Una carpeta entera, que tiene sus programas en `bin`: `"~/.rustup/toolchains/<nombre>:/opt/rust"`. Con mise, asdf o Volta, enseña la carpeta de la versión, como `"~/.asdf/installs/nodejs/<versión>:/opt/node"`: sus lanzadores no funcionan dentro.
  - `caches`: carpetas de tu casa con librerías ya bajadas, como `[".cache/uv", ".npm", ".m2/repository", ".cargo/registry"]`. Enseña solo la carpeta de las librerías: la del programa entero puede tener claves.
- **Tu orden de comprobar** tiene 20 minutos, y en el disco tiene que haber 5 GB libres.
- **Lo que escribas en el texto de la pull request** se queda, si va antes de la primera marca `<!-- project-factory … -->` o después de la última.
- **Si reinicias el equipo**, sigue cuando entras en tu sesión.
- **En Ubuntu 24.04**, AppArmor puede no dejar abrir el encierro: entonces `factory project` se para, con lo que ha dicho `bwrap`.
- **Los errores inesperados del temporizador** quedan enteros en `journalctl --user -u project-factory`. Los de una orden que pasas tú salen en tu terminal.
- No copia los submódulos de Git.

## Quitarlo

```sh
factory stop                          # en cada proyecto con un plan en marcha
uv tool uninstall project-factory
rm -r ~/.config/project-factory ~/.local/share/project-factory ~/.local/state/project-factory
```

En cada proyecto quedan las ramas `factory/*` y las referencias `refs/project-factory/*`. El temporizador se quita solo cuando no hay ningún plan en marcha. Si sigue ahí, quítalo a mano:

```sh
systemctl --user disable --now project-factory.timer
rm ~/.config/systemd/user/project-factory.*
```

## Más

Todo esto está en inglés:

- [Cómo funciona por dentro](docs/ARCHITECTURE.md), [por qué es así](docs/ARCHITECTURE.md#discarded) y [qué ha cambiado](docs/CHANGELOG.md).
- [Cómo proponer un cambio](CONTRIBUTING.md) y [cómo avisar de un problema de seguridad](SECURITY.md).

## Créditos

- El arnés de este repositorio, en `.agents/`, es project-harness. Varias de sus skills están adaptadas del [arnés de agentes de Codely](https://github.com/CodelyTV/agent-harness), con licencia MIT: [cuáles son, y su aviso](.agents/templates/THIRD_PARTY_NOTICES.md).
- [bubblewrap](https://github.com/containers/bubblewrap), [gitleaks](https://github.com/gitleaks/gitleaks) y [OpenSpec](https://github.com/Fission-AI/OpenSpec) son programas aparte que este usa.

## Licencia

[MIT](LICENSE)
