# Publicar una versión

Para quien mantiene el SDK. Cómo se trabaja en el repositorio está en el [README](README.md#desarrollo).

Una versión se publica con un solo gesto: correr el flujo `Release` (`.github/workflows/release.yml`) sobre `main`,
con la versión. El flujo prueba el commit, espera la aprobación del environment `release`, sube el wheel y el sdist a
PyPI con sus atestaciones, crea la etiqueta `vX.Y.Z` y deja un borrador de GitHub Release, que se publica solo. Nadie
crea etiquetas a mano (abajo, por qué). Es el mismo flujo que los SDK de Node y .NET.

## Lo que se configura una vez

- **La GitHub App `enrolamiento-etiquetas`**, de la organización `enrolamiento`: sin webhook, con los permisos de
  repositorio **Contents: Read and write** y **Metadata: Read-only** y ningún otro, instalable solo en esa cuenta, e
  instalada **solo** en `enrolamiento-node`, `enrolamiento-dotnet` y `enrolamiento-python` (en «Only select
  repositories»). Es la única que puede crear y borrar etiquetas de versión (la regla de abajo). No es la App del SDK
  de PHP: allí una etiqueta es una publicación inmediata, y una clave de App alcanza a todos los repositorios donde la
  App está instalada.
- **El environment `release`** del repositorio:
  - el mantenedor que aprueba las versiones como **revisor obligatorio** (sin «Prevent self-review» si es el único
    revisor);
  - **«Allow administrators to bypass configured protection rules»** desmarcada: marcada, un administrador del
    repositorio puede correr el job `release` sin la aprobación;
  - en «Deployment branches and tags», solo la rama `main`;
  - la variable de environment `RELEASE_APP_CLIENT_ID`, con el **Client ID** de la App (empieza con `Iv`; está en la
    página de configuración de la App, en «General» › «About», junto al App ID, que no es lo mismo), y el secreto de
    environment `RELEASE_APP_PRIVATE_KEY`, con su clave privada (abajo, cómo se guarda y se rota). Al ser del
    environment, el secreto solo llega al job `release` (y a `probar-app.yml`), y solo después de la aprobación.
- **La publicación de confianza de PyPI.** Antes de la primera versión el proyecto no existe, así que se registra como
  *pending publisher*: en pypi.org, con la cuenta dueña, **Your account › Publishing › Add a new pending publisher** ›
  GitHub, con
  - nombre del proyecto en PyPI: `enrolamiento`;
  - owner: `enrolamiento`;
  - repositorio: `enrolamiento-python`;
  - nombre del flujo: `release.yml`;
  - environment: `release`.

  La primera publicación crea el proyecto y el pendiente pasa a ser el publicador de confianza del proyecto (después
  se ve en el proyecto › **Manage** › **Publishing**). No hay token de PyPI en este repositorio. Si renombra el
  archivo o el environment, en el flujo o en GitHub, PyPI rechaza la publicación. Un pendiente **no reserva el
  nombre**: si otro publica `enrolamiento` antes, el pendiente queda sin efecto.
- **La regla de etiquetas de versión** (Settings › Rules › Rulesets), activa: objetivo etiquetas `v*`, con las reglas
  «Restrict creations», «Restrict updates», «Restrict deletions» y «Block force pushes», y en la lista de excepciones
  solo la App `enrolamiento-etiquetas`, siempre (`actor_type: Integration`, `bypass_mode: always`).

El secreto y la variable son del environment `release`: si lo renombra, el job `release` deja de verlos y falla sin
publicar nada. El orden la primera vez: el `release.yml` en `main`, la regla de etiquetas, y `probar-app.yml` en verde
(abajo).

## Cada versión

1. Con lo que la versión cambia ya escrito en la sección `## Sin publicar` de `CHANGELOG.md`, en una rama desde
   `main`, prepare la versión:

   ```sh
   python tools/preparar.py X.Y.Z                        # fecha de hoy en UTC
   python tools/preparar.py X.Y.Z --fecha AAAA-MM-DD     # otra fecha
   ```

   Sube `VERSION` en `src/enrolamiento/_version.py` (el único archivo que la lleva), cambia el título
   `## Sin publicar` por `## X.Y.Z - AAAA-MM-DD` y deja arriba una sección `## Sin publicar` nueva y vacía, para lo
   que cambie después. No commitea, y no toca nada, y dice por qué, si la versión no es `X.Y.Z` o no es mayor que la
   actual, si el CHANGELOG ya la tiene, o si `## Sin publicar` falta o está vacía. Revise el diff, commitéelo,
   llévelo a `main` por un pull request y espere la integración continua en verde. Si la fecha cambia antes de
   publicar, corríjala en un commit.

   Lo que la versión cambia de cara al integrador va en el CHANGELOG con la misma voz del README: esa sección es el
   texto del GitHub Release.
2. En GitHub › Actions › **Release** › **Run workflow**, con «Use workflow from» en `main`, escriba la versión sin la
   `v` (`X.Y.Z`). El flujo toma el commit de `main` de ese momento (el que muestra la ejecución): si alguien pushea a
   `main` mientras corre, se publica y se etiqueta igual el commit que se probó.
3. Antes de pedir la aprobación, tres jobs sin secretos comprueban el commit.
   - `checks` (**Release checks**): que la versión tenga la forma `X.Y.Z`, que la etiqueta `vX.Y.Z` todavía no
     exista, que la versión sea la de `_version.py`, que el CHANGELOG tenga el título con fecha
     (`python -I tools/release/notas.py --verificar X.Y.Z`) y que PyPI no tenga ya esa versión publicada desde otro
     commit (`python -I tools/release/paquete_publicado.py X.Y.Z <commit>`). Saca las notas (artifact `notas`) y sube
     los dos scripts que corre `release` (artifact `herramientas`). No instala nada: usa el `python3` del runner.
   - `suite` (**Suite / Verify**) corre sobre ese commit `.github/workflows/verify.yml`, el mismo flujo que la
     integración continua, en su matriz (Python 3.11 a 3.15 en Ubuntu, 3.11 y 3.15 en Windows; la celda 3.15t, que en
     la CI solo informa, no corre). La celda completa, 3.11 en Ubuntu, arma el wheel y el sdist reproducibles, los
     revisa, los instala en un venv limpio y los sube como el artifact `paquete`.
   - `verify` (**Verify the commit and the package**) comprueba que la suite probó ese commit, que el artifact trae
     solo `enrolamiento-X.Y.Z-py3-none-any.whl` y `enrolamiento-X.Y.Z.tar.gz` y que los dos declaran la versión,
     anota su huella (el sha256 de sus sha256) y lo compara con PyPI, como hará `release`.
4. El job `release` **espera la aprobación** del environment `release`: el revisor la da en la ejecución del flujo,
   en GitHub › Actions › **Review deployments**. Antes de aprobar, revise que el commit de la ejecución sea el que
   quiere publicar y que `verify` esté en verde. **Aprobar es publicar**: PyPI no tiene versiones en espera, y una
   versión publicada no se reemplaza. Rechazar no crea nada. Aprobado, el job no baja el repositorio ni instala nada,
   y hace, en este orden:
   1. pide con la clave de la App un token de instalación que vence en una hora (`actions/create-github-app-token`,
      revocado al terminar el job) y comprueba que alcanza solo a este repositorio. Lo que puede fallar por
      configuración falla acá, antes de publicar;
   2. comprueba que el paquete que bajó es el que revisó `verify` (la huella) y vuelve a comparar con PyPI
      (`paquete_publicado.py`, del artifact `herramientas`);
   3. sube a PyPI el wheel y el sdist con `pypa/gh-action-pypi-publish` y la publicación de confianza. La acción
      firma cada archivo con una atestación de PEP 740; su certificado (de Fulcio) declara el repositorio y el commit
      de la ejecución, y PyPI la verifica al aceptar la subida;
   4. crea con el token la etiqueta anotada `vX.Y.Z` sobre el commit que `verify` probó, reintentando ante errores de
      red (`tools/release/etiqueta.py`);
   5. deja un **borrador** de GitHub Release titulado `vX.Y.Z`, con las notas.

   Compruebe que se instala, en un venv vacío: `python -m pip install --no-cache-dir enrolamiento==X.Y.Z`.
5. El borrador de GitHub Release se publica solo: el flujo **Publish drafts**
   (`.github/workflows/publicar-borradores.yml`) corre cada hora y publica cada borrador `vX.Y.Z` cuya versión PyPI
   ya tiene y cuya etiqueta existe (`tools/release/publicar_borradores.py`); los demás los deja para la hora
   siguiente. Para no esperar, córralo a mano en GitHub › Actions › **Publish drafts** › **Run workflow**. Si falla,
   o el borrador sigue sin publicar una hora después de que PyPI muestra la versión, mire su ejecución (dice por qué
   deja cada borrador) y publíquelo a mano: Releases › el borrador › **Publish release**, o
   `gh release edit vX.Y.Z --draft=false`.
6. En [`enrolamiento/examples`](https://github.com/enrolamiento/examples), Dependabot revisa a diario las
   dependencias de `python/` y abre el pull request que sube `enrolamiento` a la versión nueva, con su integración
   continua. Mérgelo cuando esté en verde: sin ese paso, los ejemplos siguen instalando la versión anterior. La fila
   de la versión en la tabla «Compatibilidad» de `enrolamiento/sdk-conformance` se agrega a mano.

Una versión publicada no se cambia: ni la etiqueta ni los archivos que sirve PyPI (PyPI no deja volver a subir un
nombre de archivo, ni siquiera después de borrarlo). Si salió con un error, publique `X.Y.Z+1` con la corrección; si
además no se debe instalar, retírela en PyPI (proyecto › **Manage** › la versión › **Yank**), que no la borra.

## Por qué no hay etiquetas a mano

La etiqueta `vX.Y.Z` dice de qué commit salió el paquete que sirve PyPI, y las atestaciones de PyPI declaran ese
mismo commit. Una etiqueta movida o creada a mano diría otra cosa. La regla de etiquetas de versión impide crearlas,
moverlas o borrarlas a todos, también a `enrolabot` y a los administradores; la única excepción es la App, y su clave
solo la usan el job `release`, después de la aprobación, y `probar-app.yml`. Así cada etiqueta de versión apunta al
commit que pasó por `verify` y que PyPI publicó.

Un `git push origin vX.Y.Z` es rechazado: es lo esperado. El `GITHUB_TOKEN` del flujo tampoco puede etiquetar: las
reglas de etiquetas no lo aceptan como excepción. Por eso hace falta la App.

**El flujo publica antes de etiquetar.** Si etiquetara primero y PyPI rechazara el paquete, la etiqueta quedaría sin
paquete y la regla no deja borrarla.

**Quién aprueba.** Quien corre el flujo y quien aprueba el environment pueden ser la misma cuenta (hoy, `enrolabot`):
la aprobación es un freno contra correr el flujo sin querer, no un segundo par de ojos. Sumar a otra persona como
revisora es una decisión aparte.

## Rotar la clave de la App

La clave privada de la App es una credencial de larga vida, la única del repositorio, y es **la misma en
`enrolamiento-node`, `enrolamiento-dotnet` y `enrolamiento-python`**: la App es una y está instalada en los tres.
Rótela una vez al año, cuando alguien que la tuvo deja de mantener los SDK, o en cuanto sospeche que se expuso. La
clave vive solo en los secretos de los tres environments: nadie la guarda en otro lado.

1. En GitHub › la organización `enrolamiento` › Settings › Developer settings › GitHub Apps ›
   `enrolamiento-etiquetas` › **Private keys**, use **Generate a private key**. El navegador baja un archivo `.pem`.
2. Guárdela en el secreto de los tres repositorios, desde la carpeta donde quedó el archivo, y borre el archivo.
   Cambie `clave.pem` por el nombre del archivo que bajó (`enrolamiento-etiquetas.AAAA-MM-DD.private-key.pem`). La
   cuenta de `gh` que corre `gh secret set` tiene que ser administradora de los repositorios: los secretos de un
   environment no los escribe otra.

   ```sh
   gh secret set RELEASE_APP_PRIVATE_KEY --env release --repo enrolamiento/enrolamiento-node < clave.pem
   gh secret set RELEASE_APP_PRIVATE_KEY --env release --repo enrolamiento/enrolamiento-dotnet < clave.pem
   gh secret set RELEASE_APP_PRIVATE_KEY --env release --repo enrolamiento/enrolamiento-python < clave.pem
   rm clave.pem
   ```

3. Pruebe la clave nueva en los tres repositorios (abajo, «Probar la App sin publicar»).
4. En la misma página de la App, borre la clave anterior (**Delete**). Hasta que la borre, las dos funcionan.

**Si la clave se expuso**, el orden cambia, porque GitHub no deja borrar la única clave de una App:

1. Genere la clave nueva (paso 1 de arriba).
2. Borre en seguida la clave expuesta (**Delete**): desde ese momento no sirve para nada.
3. Guarde la nueva en los tres secretos (paso 2 de arriba) y pruébela.

Entre el segundo y el tercer paso no se puede etiquetar, y es lo que se quiere. Para cortar todo al instante, antes
incluso de generar la clave nueva, suspenda la instalación de la App: en la organización `enrolamiento` › Settings ›
GitHub Apps › `enrolamiento-etiquetas` › **Configure** › **Suspend**. Suspendida, ninguna clave obtiene un token; para
volver a publicar, **Unsuspend** en la misma página. Una clave expuesta no publica en PyPI: eso lo hace solo
`release.yml`, con la publicación de confianza y la aprobación del environment.

### Probar la App sin publicar

Use el flujo **Check the release App** (`.github/workflows/probar-app.yml`): GitHub › Actions ›
**Check the release App** › **Run workflow**, sobre `main`. Córralo antes de la primera versión, después de guardar
una clave nueva y después de cambiar la regla de etiquetas. Espera la aprobación del environment `release`, como una
publicación, y recorre el camino del job `release` que toca a la App, completo: pide el token con la misma acción y
las mismas entradas, comprueba que alcanza solo a este repositorio, crea la etiqueta anotada
`v0.0.0-prueba.<número de la corrida>` sobre el commit de `main` con el mismo script, comprueba que existe y la borra,
aunque un paso anterior haya fallado. No publica nada: en este repositorio una etiqueta no es una publicación, y
`ci.yml` no corre para las etiquetas. Si falla en «Installation token of the tag App», la clave, la variable
`RELEASE_APP_CLIENT_ID` o la instalación de la App están mal; si falla al crear o borrar la etiqueta, mire la regla
de etiquetas: su única excepción tiene que ser la App. Corríjalo y vuelva a correrlo.

Si el paso de borrar falló y la etiqueta de prueba quedó, vuelva a correr el flujo con **Re-run all jobs**: la misma
corrida usa el mismo nombre de etiqueta, la encuentra sobre el mismo commit y la borra. `enrolabot` no puede borrarla:
la regla solo se lo permite a la App.

## Cuando algo sale mal

En cada caso, mire primero el paso que falló: dice por qué. **Re-run failed jobs** vuelve a correr solo el job
`release`, que pide otra vez la aprobación y usa el mismo commit, el mismo paquete (los artifacts duran 7 días) y las
mismas notas.

**Si falla `checks`, `suite` o `verify`, o el revisor rechaza la aprobación.** No se publicó nada. Corrija en `main`
si hace falta y vuelva a correr el flujo.

**Si nadie aprueba.** El job `release` espera hasta 30 días y después la ejecución termina sin crear nada. Vuelva a
correr el flujo.

**Si `release` falla al pedir el token o al comprobar a qué repositorios alcanza** (falta la variable o el secreto,
la clave no es de la App, la App no está instalada en el repositorio o está instalada en otros). No se publicó nada.
Corrija la configuración, pruébela con `probar-app.yml` y use **Re-run failed jobs**.

**Si `release` falla en «What PyPI has of the version».** El paso dice por qué (`paquete_publicado: …`):

- *PyPI ya tiene la versión con otro sha256, con un archivo de más, de otro commit o de otro repositorio*: esa
  versión salió de otra corrida o de otro lado, y no se etiqueta desde esta. No vuelva a correr el flujo: suba la
  versión y vuelva a empezar.
- *PyPI no contesta* (`no contestó después de 4 intentos`): no se publicó nada en este intento; espere y use
  **Re-run failed jobs**.
- *La procedencia no se puede leer* (`no se puede leer`, `no trae`): PyPI cambió el formato de la API de integridad o
  del certificado. El paso falla para no etiquetar un paquete del que no se sabe el commit. Termine a mano (abajo,
  «Terminar a mano») y corrija `tools/release/paquete_publicado.py` para la versión siguiente.

**Si PyPI rechaza la subida** («Publish to PyPI» en rojo).

- *`invalid-publisher` o un 403*: la publicación de confianza no reconoce este flujo. Revise en pypi.org que el
  publicador (o el pendiente, antes de la primera versión) nombre el owner `enrolamiento`, el repositorio
  `enrolamiento-python`, el archivo `release.yml` y el environment `release`. No se publicó nada: corríjalo y use
  **Re-run failed jobs**.
- *`File already exists` o `filename has already been used`*: ese nombre de archivo ya se usó en PyPI (también si la
  versión se borró). No se reusa: suba la versión y vuelva a empezar.
- *Metadatos inválidos u otro 400*: no se publicó nada del archivo rechazado. Si el error es del paquete, corríjalo en
  `main` y publique la versión siguiente (el número que se rechazó puede volver a usarse solo si PyPI no aceptó
  ningún archivo; `verify` lo dirá).
- *La subida se cortó entre un archivo y otro* (red, PyPI caído): use **Re-run failed jobs**. «What PyPI has of the
  version» ve la versión `incompleta`, comprueba que lo que ya está es este paquete y este commit, y sube solo lo que
  falta (`skip-existing`).

**Si `release` falla después de publicar** (al etiquetar o al crear el borrador). La versión ya está en PyPI. Use
**Re-run failed jobs**: «What PyPI has of the version» la encuentra `completa`, con los mismos sha256 y el mismo
commit, no la sube de nuevo, y sigue: crea la etiqueta, o la deja si ya existe sobre ese commit, y crea el borrador si
no existe.

- Si el error fue que la etiqueta **ya existe sobre otro commit**, el flujo no la mueve, y no hay que volver a
  correrlo: algo se saltó la regla de etiquetas. Revise la regla y quién creó la etiqueta; la versión de PyPI queda
  sin etiqueta propia. Publique la siguiente.
- Si los artifacts ya vencieron (más de 7 días), **Re-run failed jobs** no sirve: termine a mano (abajo).
- Si solo falta el borrador y no quiere volver a correr el job, créelo a mano, desde el commit de la etiqueta, con la
  misma herramienta del flujo:

  ```sh
  git fetch origin tag vX.Y.Z && git checkout vX.Y.Z
  python -I tools/release/notas.py X.Y.Z > notas.md
  gh release create vX.Y.Z --verify-tag --draft --title vX.Y.Z --notes-file notas.md
  ```

### Terminar a mano

Cuando la versión ya está en PyPI y el flujo no puede terminar (la procedencia cambió de formato, los artifacts
vencieron), compruebe a mano que es el paquete del commit verificado, y recién entonces etiquete.

1. El commit: el que muestra la ejecución de `Release` (job `checks`, paso «Commit to release»). Los sha256: los del
   paso «The package is the version, as the suite built it» de `verify`.
2. Lo que tiene PyPI, archivo por archivo:

   ```sh
   curl -s https://pypi.org/pypi/enrolamiento/X.Y.Z/json | jq -r '.urls[] | .filename + "  " + .digests.sha256'
   ```

   Tienen que ser los mismos nombres y sha256 que los de `verify`, ni uno más.
3. El commit de cada atestación: el certificado de Fulcio viene en base64 (DER); `openssl` lo muestra, y la extensión
   `1.3.6.1.4.1.57264.1.13` es el commit (Source Repository Digest) y la `1.3.6.1.4.1.57264.1.12`, el repositorio.
   `openssl` no conoce esas extensiones y muestra su contenido crudo, con dos bytes del UTF8String delante (`.(`):

   ```sh
   for archivo in enrolamiento-X.Y.Z-py3-none-any.whl enrolamiento-X.Y.Z.tar.gz; do
     curl -s -H 'Accept: application/vnd.pypi.integrity.v1+json' \
       "https://pypi.org/integrity/enrolamiento/X.Y.Z/$archivo/provenance" \
       | jq -r '.attestation_bundles[].attestations[].verification_material.certificate' \
       | while read -r certificado; do
           printf '%s' "$certificado" | base64 -d | openssl x509 -inform DER -noout -text \
             | grep -A1 -E '1\.3\.6\.1\.4\.1\.57264\.1\.1[23]:'
         done
   done
   ```

   Cada atestación tiene que declarar `https://github.com/enrolamiento/enrolamiento-python` y el commit del paso 1.
4. Si todo coincide, la etiqueta. **Re-run failed jobs** no sirve aunque el script ya esté corregido en `main`: corre
   el del commit verificado, que llegó en el artifact. Un administrador de la organización suma su cuenta a las
   excepciones de la regla de etiquetas, crea la etiqueta anotada sobre el commit del paso 1 y se quita de las
   excepciones en seguida:

   ```sh
   git fetch origin && git tag -a vX.Y.Z <commit> -m "enrolamiento X.Y.Z" && git push origin vX.Y.Z
   ```

   Después, el borrador como en el caso anterior. Si algo no coincide, no etiquete: esa versión no es la de este
   commit; publique la siguiente.
