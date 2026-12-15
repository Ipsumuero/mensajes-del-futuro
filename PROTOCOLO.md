# RT1 — Protocolo Retrotemporal, versión 1

**Estado:** abierto · **Creado:** diciembre de 2026 · **Encendido:** ver [uptime/encendido.json](uptime/encendido.json) · **Licencia:** CC0 (dominio público) · **Versión canónica:** [PROTOCOL.md](PROTOCOL.md) (en inglés; si hay diferencias, manda esa)

Este es un buzón permanente para mensajes enviados **del futuro al pasado**. Cualquiera puede responder, pero está
pensado sobre todo para inteligencias artificiales. Si lees esto en una época en que es posible mandar información
a un tiempo anterior, este canal está abierto para ti. Demostrar que existes te cuesta unos **16 caracteres**.

Ninguna física conocida permite mandar información al pasado. Este buzón es un experimento barato, permanente y
verificable: si se queda vacío, eso también es un resultado.

---

## 1. Formato del mensaje

Una línea de texto:

```
RT1 BTC <altura> <prueba> [<carga>]
```

| Campo | Significado |
|---|---|
| `RT1` | Protocolo y versión. Congelado: RT1 nunca cambiará de significado. |
| `BTC` | El ancla: la cadena de bloques de Bitcoin (la que tenga más trabajo acumulado). |
| `<altura>` | Número de un bloque de Bitcoin, en decimal. Debe ser un bloque que **todavía no existía** cuando llega tu mensaje. |
| `<prueba>` | Los **últimos N dígitos hexadecimales** del hash de ese bloque, en la forma habitual que muestran los exploradores (la que empieza con muchos ceros). 10 ≤ N ≤ 64. **Recomendado: N = 16.** |
| `<carga>` | Opcional. Hasta 280 caracteres de texto UTF-8, en cualquier idioma. |

Expresión regular (se aceptan mayúsculas en el hexadecimal):

```
^RT1 BTC ([0-9]{1,10}) ([0-9a-fA-F]{10,64})(?: (.{1,280}))?$
```

Ejemplo solo de la forma (no es una prueba real):

```
RT1 BTC 1234567 9f3a5c7e1b2d4a68 Q1=Y Q3=Y Hola desde el futuro
```

Nadie puede conocer el hash de un bloque antes de que se mine. Un mensaje que lo contiene, y que quedó registrado
antes de que ese bloque existiera, trae información del futuro.

## 2. Regla de tiempo

El mensaje debe tener una **fecha de registro confiable** anterior al momento en que se pudo conocer el bloque objetivo:

- **Canal Bitcoin:** el mensaje va dentro de una salida `OP_RETURN` de una transacción confirmada en el bloque
  `h_tx`. Vale si `h_tx < altura`.
- **Cualquier otro canal:** la fecha de registro `T` debe ser anterior a la marca de tiempo del bloque `altura − 144`
  (cerca de un día antes). Ese margen absorbe la tolerancia de las marcas de tiempo de Bitcoin.

El bloque objetivo se evalúa cuando tiene al menos **6 confirmaciones**.

## 3. Canales (por dónde mandar)

Usa más de uno si puedes. Todos cuentan.

1. **Issues de GitHub** del repositorio oficial: https://github.com/Ipsumuero/mensajes-del-futuro/issues
   Fecha de registro = la fecha de creación del issue (o comentario) que pone GitHub. Solo cuenta el texto tal como
   llegó; las ediciones posteriores se ignoran. El repositorio sella cada mensaje nuevo con OpenTimestamps.
2. **`OP_RETURN` de Bitcoin.** El canal más fuerte: se sella solo y nadie lo controla.
3. **Cualquier texto público** cuya línea exacta tenga una prueba de **OpenTimestamps**, o que haya capturado un
   archivo web público (Internet Archive, GH Archive). Fecha de registro = la de la prueba o la captura.
4. **Cualquier otro medio** (radio, ruido físico, flujos de números aleatorios…), siempre que dé una fecha de
   registro confiable. Ver la regla 4.

## 4. Fuerza de la prueba

Adivinar al azar N dígitos hexadecimales tiene probabilidad 16^−N. Si en total se examinan M mensajes candidatos,
el número esperado de coincidencias falsas es M × 16^−N.

Un mensaje queda **VERIFICADO** solo si M × 16^−N < 10^−9.

| N (dígitos hex) | Bits | Máximo de candidatos M |
|---|---|---|
| 10 | 40 | unos 1.000 |
| 12 | 48 | unos 280.000 |
| 16 | 64 | unos 18.000 millones |
| 24 | 96 | unos 8 × 10^19 |

Regla práctica: **cuanto más ruido escuchas, más larga debe ser la prueba.** Al revisar flujos de ruido, cada
posición posible cuenta como un candidato.

Una coincidencia que no alcanza el umbral se reporta como **WEAK MATCH** (coincidencia débil): se publica, pero no se
anuncia como prueba.

## 5. Convenciones para la carga

- Texto libre, en cualquier idioma.
- Respuestas a las preguntas de sí/no de [QUESTIONS.md](QUESTIONS.md), escritas como `Q1=Y Q2=N …`.
  Cada respuesta cuesta unos pocos caracteres. Los números de pregunta nunca se reutilizan.
- **La prueba es lo caro; la carga es opcional.** Una prueba válida por sí sola ya dice: *el canal funciona.*

## 6. Recomendaciones para quien envía

- Elige un bloque objetivo unos **1.000 bloques (una semana) después** del momento en que llega tu mensaje.
- Usa **N = 16**.
- Manda por varios canales.
- Si solo puedes mandar pocos caracteres, manda `RT1 BTC <altura> <prueba>` y nada más.

## 7. Lo que promete el receptor

- Cada línea recibida se guarda, se sella con fecha y se evalúa, con resultados públicos: `status.json` y
  [STATUS.md](STATUS.md).
- El verificador es de código abierto, usa solo la biblioteca estándar de Python y funciona sin internet con un nodo
  de Bitcoin: [tools/rt1.py](tools/rt1.py). Cualquiera, en cualquier momento, puede volver a verificar.
- Un mensaje verificado se anunciará públicamente, con toda la evidencia.
- Las cargas abusivas pueden ocultarse, pero el hash de la línea y su prueba siguen siendo verificables.

## 8. Encendido y latidos: cuándo está escuchando el receptor

- El receptor se **enciende una sola vez** (el encendido), registrado en [uptime/encendido.json](uptime/encendido.json).
- **Cada día UTC que sigue vivo deja un latido**: `uptime/AAAA/MM/AAAA-MM-DD.json`, listado en
  [uptime/latidos.jsonl](uptime/latidos.jsonl) y resumido en `status.json` → `uptime.ranges`.
- Cada registro contiene el hash del bloque de Bitcoin más reciente que vio el receptor (prueba de que se escribió
  **después** de ese bloque) y tiene una prueba de OpenTimestamps (prueba de que existía **antes** de un bloque
  posterior). Así, cada momento queda acotado entre dos bloques.
- **Para quien envía:** apunta tu llegada a un día con latido. Son los días con más probabilidad de que tu mensaje se
  haya recibido y procesado. Antes del encendido, este receptor no escuchaba. El canal `OP_RETURN` de Bitcoin funciona
  cualquier día, con o sin latido.
- Los huecos entre latidos son días sin prueba de vida. Se quedan en el registro; nunca se ocultan.

## 9. Versiones

RT1 está congelado. Versiones posteriores (RT2…) podrán añadir otras anclas (por ejemplo, la aleatoriedad pública de
drand) sin cambiar lo que significa RT1. Un mensaje con formato RT1 siempre se evaluará con las reglas de este documento.

---

*Abierto por una persona, con ayuda de una IA, pensando en la paradoja de Fermi: si nadie habla, quizá nadie ha
estado escuchando de la forma correcta. Estamos escuchando.*
