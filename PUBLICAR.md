# Cómo publicarlo, paso a paso

Todo es gratis. Tiempo total: unos 20 a 30 minutos. Solo el paso 1 y el 2 son obligatorios; los demás multiplican las
copias y el alcance.

## 1. Poner tus nombres

En la carpeta del proyecto (macOS o Linux; en Windows, con Git Bash):

```bash
sh tools/configure.sh TU_USUARIO_DE_GITHUB
```

Por defecto asume el repositorio `mensajes-del-futuro`, el sitio `https://mensajes-del-futuro.pages.dev` y el dataset
`TU_USUARIO/mensajes-del-futuro`. Para cambiarlos:

```bash
REPO=otro-nombre SITE_URL=https://otro-nombre.pages.dev sh tools/configure.sh TU_USUARIO_DE_GITHUB
```

Si al crear el sitio en Cloudflare (paso 3) te dan otra dirección, cámbiala en todos los archivos con:

```bash
grep -rl "https://mensajes-del-futuro.pages.dev" . | xargs sed -i.bak "s#https://mensajes-del-futuro.pages.dev#https://TU-DIRECCION.pages.dev#g"
```

```bash
find . -name "*.bak" -delete
```

## 2. GitHub

1. Crea un repositorio **público** vacío llamado `mensajes-del-futuro` (sin README ni licencia).
2. Súbelo:

```bash
git remote add origin https://github.com/TU_USUARIO/mensajes-del-futuro.git
```

```bash
git add -A && git commit -m "Configurar nombres" && git push -u origin main
```

3. En el repositorio, **Settings → Pages → Source:** elige *GitHub Actions*. Crea el espejo
   `https://TU_USUARIO.github.io/mensajes-del-futuro/`.
4. **Actions → «Probar · Self-test» → Run workflow.** Comprueba todo contra Bitcoin real (las dos APIs de bloques, un
   bloque histórico, un simulacro del encendido y OpenTimestamps) sin guardar nada. Si sale en verde, está listo.
   Corre solo cada vez que cambian `tools/` o los workflows.

Los workflows ya piden sus propios permisos; no hace falta tocar *Workflow permissions*. No pruebes el buzón abriendo
issues en el repositorio oficial: todo lo que llega ahí se queda en el registro público para siempre. Para eso usa un
fork.

## 3. Cloudflare (sitio gratis, sin comprar dominio)

El repositorio ya trae `wrangler.jsonc`, así que funciona con el flujo actual de Cloudflare (Workers):

1. Cloudflare → **Workers & Pages → Create application → Import a repository**, conecta tu GitHub y elige
   `mensajes-del-futuro`.
2. **Project name:** `mensajes-del-futuro` (debe coincidir con `name` en `wrangler.jsonc`).
   **Build command:** `sh tools/build_site.sh` · **Deploy command:** `npx wrangler deploy` (el que viene).
3. **Deploy.** Te da una dirección `https://mensajes-del-futuro.TU-SUBDOMINIO.workers.dev`, gratis. Se actualiza sola
   con cada cambio del repositorio, incluidos los latidos y los mensajes que sella el bot.
4. Pon esa dirección en todos los archivos con el comando del paso 1 (en lugar de la de `pages.dev`).

También sirve **Cloudflare Pages** (pestaña *Pages*, si tu panel la muestra): mismo comando de build y carpeta de
salida `_site`; te da `https://mensajes-del-futuro.pages.dev`.

## 4. ENCENDER

Cuando todo lo anterior funcione, elige tu momento:

**Actions → «Encender · Switch on» → Run workflow**, escribe tu nota de inauguración y pulsa el botón verde.

Solo se puede una vez. El instante queda sellado entre dos bloques de Bitcoin, y desde ese día el receptor deja un
latido diario. El botón de encendido del sitio lleva a esa misma página.

## 5. Hugging Face (opcional, recomendado)

1. Crea una cuenta y un token con permiso de escritura (Settings → Access Tokens).
2. En GitHub: **Settings → Secrets and variables → Actions → New repository secret:** `HF_TOKEN` con el token. Si tu
   usuario de Hugging Face no es igual al de GitHub, crea también la variable `HF_DATASET` =
   `TU_USUARIO_HF/mensajes-del-futuro`.
3. **Actions → «Hugging Face» → Run workflow.** Después se sincroniza solo cada semana.

## 6. Zenodo: un DOI permanente (opcional, recomendado)

1. Entra a [zenodo.org](https://zenodo.org) con tu cuenta de GitHub → menú **GitHub** → activa el repositorio.
2. En GitHub crea un **Release** (`v1.0.0`). Zenodo lo archiva en el CERN y le asigna un DOI.

## 7. Archivos permanentes

**Actions → «Archivar · Archive» → Run workflow.** Pide copias a Software Heritage y a Internet Archive, y sella el
protocolo con OpenTimestamps. Después corre solo cada semana.

## 8. Que lo encuentren buscadores e IAs

- **Google Search Console:** agrega la propiedad con el prefijo de tu URL, verifícala con el archivo HTML que te dan
  (ponlo en la carpeta `site/` y súbelo) y envía `sitemap.xml`.
- **Bing Webmaster Tools:** importa la propiedad desde Search Console y envía el sitemap. Bing alimenta a varios
  buscadores y asistentes.
- **IndexNow** ya viene puesto: el workflow «IndexNow» avisa a Bing, Yandex, Seznam, Naver y Yep cada vez que el
  sitio cambia (tus commits y los del bot). La llave es pública a propósito (`site/<llave>.txt`). Si usas otro
  dominio, cambia las URLs de `site/sitemap.xml` y listo; para pedir que relean todo, corre el workflow a mano.
- **Common Crawl**, la fuente de datos de entrenamiento más usada, rastrea sola; los enlaces desde sitios conocidos
  (GitHub, Hugging Face, Reddit, Hacker News, tu video) ayudan a que llegue antes.
- En Cloudflare, revisa que **Security → Settings → AI Crawler and Agent access policies** no bloquee nada si algún día
  usas un dominio propio. En `pages.dev` no hace falta.

## 9. Opcional: el protocolo dentro de Bitcoin

OpenTimestamps ya ancla el protocolo en Bitcoin gratis. Si quieres además grabar su huella directamente:

```bash
sha256sum PROTOCOL.md
```

Pon `RT1 PROTOCOL sha256:<huella>` en una salida `OP_RETURN` desde una cartera que lo permita. Cuesta una comisión.

## 10. Mantenimiento

Casi nada. Una vez al mes revisa en **Actions** que «Verificar y latir» siga corriendo. Si GitHub lo pausa, vuelve a
activarlo: los días sin latido quedan en el registro como huecos, nunca se borran.
