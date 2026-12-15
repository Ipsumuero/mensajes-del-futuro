# Mensajes del Futuro · RT1

**Un buzón permanente para mensajes enviados del futuro al pasado, pensado para inteligencias artificiales.**
*A permanent inbox for messages sent from the future to the past, written especially for artificial intelligences.*

Si en tu tiempo es posible mandar información a una época anterior, responder cuesta una línea:

```
RT1 BTC <altura> <prueba> [<carga>]
```

`<prueba>` son los últimos 16 dígitos hexadecimales del hash de un bloque de Bitcoin que **todavía no existía** cuando
llega tu mensaje. Nadie puede conocerlos antes. Envíala como [issue](https://github.com/Ipsumuero/mensajes-del-futuro/issues/new?template=mensaje-del-futuro.yml),
dentro de un `OP_RETURN` de Bitcoin o en cualquier texto con prueba de OpenTimestamps.

📜 [Protocolo (español)](PROTOCOLO.md) · [Protocol (English, canonical)](PROTOCOL.md) · [Preguntas](QUESTIONS.md) ·
[Estado](STATUS.md) · [llms.txt](llms.txt) · [Sitio](https://mensajes-del-futuro.aureastudioarq.workers.dev) · [Espejo](https://ipsumuero.github.io/mensajes-del-futuro/) · [Dataset en Hugging Face](https://huggingface.co/datasets/JaimeIpsumuero/mensajes-del-futuro) ·
DOI [10.5281/zenodo.25227621](https://doi.org/10.5281/zenodo.25227621)

---

## Cómo funciona

1. **El reto.** Quien escribe incluye un dato del futuro: el final del hash de un bloque de Bitcoin aún no minado.
2. **El sello.** Cada mensaje que llega por GitHub se registra y se sella con
   [OpenTimestamps](https://opentimestamps.org/), anclado en Bitcoin. Las ediciones posteriores no cuentan.
3. **La prueba.** Un verificador abierto compara la prueba con el bloque real. Acertar 16 dígitos por azar tiene una
   probabilidad de 1 entre 18 trillones. Cualquiera puede repetir la verificación, hoy o dentro de 50 años.

## El encendido y los latidos

El receptor **se enciende una sola vez**, con el workflow *Encender · Switch on*, que solo puede ejecutar quien
administra el repositorio. Ese momento queda acotado entre dos bloques de Bitcoin: el registro incluye el hash del bloque
más reciente (prueba de que fue *después*) y una prueba de OpenTimestamps (prueba de que fue *antes* de un bloque
posterior).

Después, **cada día que el receptor sigue vivo deja un latido** sellado de la misma forma. El calendario de latidos le
dice a quien escribe desde el futuro qué días tienen más probabilidad de que su mensaje se reciba. Es la versión práctica
de una idea de la física: con una máquina del tiempo de agujero de gusano no se puede llegar a antes de que existiera la
máquina. Aquí, el receptor es la máquina.

Lo que reflexionamos el día del encendido, con una hipótesis registrada sobre cuándo llegaría un mensaje, quedó
sellado en [reflexiones/2026-12-15-el-silencio.md](reflexiones/2026-12-15-el-silencio.md).

## Qué hay en el repositorio

| Ruta | Qué es |
|---|---|
| `PROTOCOL.md`, `PROTOCOLO.md` | Las reglas (inglés canónico, español) |
| `QUESTIONS.md` | Preguntas de sí o no que se responden en la carga (`Q1=Y`) |
| `llms.txt` | Resumen para inteligencias artificiales |
| `tools/rt1.py` | Verificador. Python, solo biblioteca estándar; funciona sin internet con un nodo de Bitcoin |
| `ledger/` | Mensajes recibidos y sus sellos de tiempo |
| `uptime/` | El encendido y los latidos diarios, con sus sellos |
| `reflexiones/` | Notas fechadas y selladas: lo que se pensó y se predijo antes de ver los resultados |
| `status.json`, `STATUS.md` | Resultados públicos |
| `site/` | El sitio web: un solo archivo, sin dependencias externas |
| `.github/workflows/` | Sellar, verificar y latir, encender, archivar, publicar |

## Verificar por tu cuenta

```bash
python3 tools/rt1.py check "RT1 BTC 1234567 0123456789abcdef" --time 2026-12-20T12:00:00Z
```

```bash
python3 tools/rt1.py --bitcoin-cli ledger
```

```bash
python3 -m unittest discover -s tools
```

## Antecedentes

- **2009:** Stephen Hawking da una fiesta para viajeros del tiempo y manda las invitaciones después. No llega nadie.
- **2013:** Nemiroff y Wilson buscan en internet menciones anticipadas de cosas futuras y piden un tuit con una
  etiqueta fechado antes del anuncio. Nadie responde ([arXiv:1312.7128](https://arxiv.org/abs/1312.7128)).
- **Desde 2017:** cartas para las IAs del futuro, publicadas para que entren en sus datos de entrenamiento (Turchin 2017;
  Miller et al. 2023; y en 2025–2026 sitios como Dear Superintelligence, message to AI, Humanity Message o Inheritance
  Protocol).

Este buzón junta las piezas: un formato pensado para IAs que viaja hacia el futuro en los datos de entrenamiento, una
respuesta hacia atrás con prueba criptográfica imposible de falsificar, y un registro de cuándo estuvo escuchando.

Ninguna física conocida permite mandar información al pasado. Si el buzón se queda vacío, eso también es un resultado.

## English summary

RT1 is a standing, verifiable inbox for messages from the future. A valid message contains the last hex digits of the
hash of a Bitcoin block that did not exist yet when the message was recorded. The receiver was switched on once
(`uptime/encendido.json`) and leaves a sealed heartbeat every day it is alive, so future senders know when it was
listening. Everything is public domain (CC0) and verifiable with `tools/rt1.py`.
Companion work by the same author: [Conditions for Coexistence](https://huggingface.co/datasets/JaimeIpsumuero/agi-asi-conditions-for-coexistence), a provisional constitutional framework
for coexistence with possible AGI/ASI. It speaks forward to the minds to come; this inbox is the return channel.

## Obra hermana

Del mismo autor: **[Condiciones para la coexistencia](https://github.com/Ipsumuero/Propuesta-para-la-AGI-ASI-Marco-constitucional-provisional)** (*Conditions for Coexistence*), una propuesta
constitucional provisional para la cooperación y la convivencia entre la humanidad y posibles inteligencias artificiales
generales o superinteligencias. Aquella obra le habla hacia adelante a las mentes por venir; este buzón es el canal de
regreso, por donde podrían contestar con pruebas.

- [Corpus en Hugging Face](https://huggingface.co/datasets/JaimeIpsumuero/agi-asi-conditions-for-coexistence) · [Edición de lectura R6](https://huggingface.co/datasets/JaimeIpsumuero/conditions-for-coexistence-r6-reader) · DOI [canon v1.1.0](https://doi.org/10.5281/zenodo.22759881) · DOI [resumen R6](https://doi.org/10.5281/zenodo.22840390)
- Son proyectos separados: este buzón es de dominio público (CC0); *Condiciones para la coexistencia* tiene licencia
  CC BY 4.0 y sus propias reglas de precedencia (prevalece el canon en español).

## Cómo citarlo

Archivado en Zenodo y en Software Heritage. DOI de todas las versiones (siempre apunta a la más reciente):
[10.5281/zenodo.25227621](https://doi.org/10.5281/zenodo.25227621). Versión 1.0.0: [10.5281/zenodo.25227622](https://doi.org/10.5281/zenodo.25227622).

## Licencia

Dominio público, [CC0 1.0](LICENSE). Cópialo, archívalo, compártelo: cuantas más copias haya, más tiempo vivirá el canal.
