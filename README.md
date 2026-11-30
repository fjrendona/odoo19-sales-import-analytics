# `sales_import_analytics`: importación y análisis de ventas para Odoo 19

> Desarrollado como solución a la prueba técnica de un proceso de selección para desarrollador Odoo 19.

Módulo para Odoo 19 Community con estas funciones:

1. **Importar** las ventas del mes desde un Excel mediante un asistente.
2. **Validarlas** por completo: si una fila falla no se importa nada y se muestran todos los errores.
3. **Guardarlas** en un modelo propio.
4. **Analizarlas** en un tablero con gráfico y tabla dinámica.
5. **Mostrar en tiempo real** en la lista de ventas los registros nuevos que crean otros usuarios o procesos, sin recargar la página y sin polling.
6. **Versionar lotes:** si el Excel trae la columna opcional *Referencia*, reconoce que un archivo corregido es una nueva versión (o una corrección parcial) de un lote ya importado, lo compara fila por fila y deja decidir antes de guardar. El tablero solo cuenta la versión vigente.

| | |
|---|---|
| Módulo | [`sales_import_analytics/`](sales_import_analytics/) (versión `19.0.1.3.0`) |
| Excel de ejemplo | [`samples/ventas_junio_2026.xlsx`](samples/ventas_junio_2026.xlsx) (válido, 24 ventas) · [`samples/ventas_julio_2026.xlsx`](samples/ventas_julio_2026.xlsx) (válido, 18 ventas) · [`samples/ventas_agosto_2026.xlsx`](samples/ventas_agosto_2026.xlsx) (válido, 16 ventas) · [`samples/ventas_con_errores.xlsx`](samples/ventas_con_errores.xlsx) (10 errores) · [`samples/ventas_septiembre_2026.xlsx`](samples/ventas_septiembre_2026.xlsx) (con *Referencia*, 23 ventas), [`_v2`](samples/ventas_septiembre_2026_v2.xlsx) (nueva versión) y [`_correccion`](samples/ventas_septiembre_2026_correccion.xlsx) (corrección parcial) |
| Tests | 106 tests Python + 13 tests JS (hoot, Chrome headless), todos en verde |

---

## 1. Instalación

### Requisitos

- Docker con Docker Compose v2.
- Un clon de Odoo 19 Community: `git clone -b 19.0 --depth 1 https://github.com/odoo/odoo.git`.

### Puesta en marcha

```bash
cp .env.example .env                 # ajustar ODOO_SRC a la ruta del clon de Odoo 19
mkdir -p logs && chmod 777 logs      # el contenedor escribe logs/odoo.log
docker compose build odoo
docker compose up -d                 # el primer arranque crea la BD odoo19_db con `base`
```

Instalar el módulo:

```bash
docker exec odoo_19 python3 /opt/odoo/odoo-bin -d odoo19_db \
  --db_host=db --db_user=odoo --db_password=odoo \
  --addons-path=/opt/odoo/addons,/mnt/extra-addons \
  -i sales_import_analytics --stop-after-init --http-port=8099
docker restart odoo_19
```

Abrir **http://localhost:8070** con el usuario `admin` y la contraseña `admin`. El administrador ya es *Responsable* del módulo.

> **Si en el mismo navegador usas otro Odoo en `localhost`** (por ejemplo, un Odoo Enterprise en el puerto 8069), las cookies se comparten, porque se asignan por host y no por puerto. Esto tiene dos efectos:
> - Iniciar sesión en uno cierra la sesión del otro (`session_id`).
> - Si el otro tiene el modo oscuro activado, la cookie `color_scheme=dark` hace que el gráfico del tablero pinte ejes y leyenda en blanco sobre el fondo claro de Community.
>
> Para evitarlo, abre este Odoo con otro nombre de host, por ejemplo **http://127.0.0.1:8070**, o borra la cookie `color_scheme` de `localhost`.

| Servicio | Contenedor | Host |
|---|---|---|
| Odoo 19 | `odoo_19` | `localhost:8070` |
| PostgreSQL 16 | `odoo19_db` | `localhost:5433` |

**Cómo está montado el entorno.**

- La imagen `odoo:19.0` solo aporta el *runtime*: Python, wkhtmltopdf y las librerías. El código de Odoo es el del clon local, montado en solo lectura en `/opt/odoo`.
- El `Dockerfile` elimina el Odoo que trae la imagen. Si no, sus addons entrarían en el namespace `odoo.addons` por delante de los del clon.
- El `Dockerfile` también instala Chrome y `websocket-client` para los tests JS.
- `docker-compose.override.yml` activa el modo desarrollo (`--dev=reload,xml`).

### Ejecutar los tests

```bash
docker exec odoo_19 python3 /opt/odoo/odoo-bin -d odoo19_db \
  --db_host=db --db_user=odoo --db_password=odoo \
  --addons-path=/opt/odoo/addons,/mnt/extra-addons \
  -u sales_import_analytics --test-enable --test-tags=/sales_import_analytics \
  --stop-after-init --http-port=8099
```

Resultado esperado en el log: `[HOOT] Test suite succeeded` y `0 failed, 0 error(s)`.

---

## 2. Uso

La aplicación **Análisis de Ventas** tiene estos menús:

| Menú | Qué hace |
|---|---|
| **Tablero** | Gráfico de barras por mes con los estados **apilados** (Confirmada, Borrador, Cancelada), tabla dinámica mes × estado y lista. El segmento *Confirmada* es el total vendido; el filtro **Confirmadas** está a un clic. |
| **Ventas** | Lista en tiempo real, formulario, gráfico y tabla dinámica. Búsqueda y agrupación por vendedor, cliente, producto, estado, mes y lote. |
| **Importar Excel** | Asistente de importación. |
| **Configuración → Lotes de importación** | Cada archivo importado: quién lo importó, cuándo, cuántas ventas y cuántos maestros nuevos creó. Borrar un lote deshace esa importación. Por defecto muestra los lotes **vigentes**; en la pestaña *Versiones* de un lote se ve su historial, qué cambió en cada versión y el botón **Restaurar**. |
| **Configuración → Ajustes** | Umbral de coincidencia para reconocer versiones (80 % por defecto). Solo administradores. |
| **Configuración → Vendedores** | Catálogo de vendedores, con enlace opcional a un usuario de Odoo. |

### Formato del Excel

`Fecha | Cliente | Vendedor | Producto | Cantidad | Valor Unitario | Valor Total | Estado`

Columna opcional: **`Referencia`** (por ejemplo, el número de factura). Si la cabecera existe, cada fila debe traerla y no puede repetirse en el archivo. Es la clave que permite comparar versiones de un lote (§3, *Versionamiento de lotes*). Sin ella, el importador se comporta exactamente como antes.

El importador tolera las variaciones habituales de un archivo hecho a mano:

- **Cabeceras:** en cualquier orden, sin distinguir mayúsculas ni tildes. Las columnas extra se ignoran.
- **Fechas:** celda de fecha, o texto `AAAA-MM-DD` o `DD/MM/AAAA`.
- **Números:** celda numérica, o texto en formato colombiano (`1.234,50`).
- **Estados:** *Borrador*, *Confirmada* o *Cancelada*, y sus variantes (*confirmado*, *Confirmed*, *Anulada*…).
- **Nombres:** "Cliente A", "cliente a " y "CLIENTE A" son el mismo cliente.
- **Filas vacías:** se ignoran.

Límites: 5 MB y 10.000 filas por archivo.

### Prueba rápida con los ejemplos

1. Importa `samples/ventas_con_errores.xlsx`. No se crea ninguna venta y aparecen **10 errores**, cada uno con su fila, columna y motivo:

   ```text
   Fila 3 · Cliente: Campo obligatorio.
   Fila 5 · Valor Total: No coincide con Cantidad × Valor Unitario: se esperaba 9,840,000.00 y se recibió 9,000,000.00.
   Fila 6 · Estado: Estado no reconocido «Pendiente». Valores admitidos: Borrador, Confirmada, Cancelada.
   Fila 7 · Fecha: Fecha no válida «31/02/2026». Use una celda de fecha o el formato AAAA-MM-DD o DD/MM/AAAA.
   …
   ```

2. Importa `samples/ventas_junio_2026.xlsx`. Aparece el aviso *"24 ventas importadas (7 clientes, 6 productos y 4 vendedores nuevos)"* y se abren las ventas del lote.
3. Abre **Tablero**. Junio de 2026 muestra tres segmentos: *Confirmada* **81.128.750** (19 ventas), *Borrador* 36.600.000 y *Cancelada* 6.660.000. Con el filtro *Confirmadas* queda solo el total vendido.
4. Importa `samples/ventas_julio_2026.xlsx`. Reutiliza los clientes, productos y vendedores de junio (aunque estén escritos con otras mayúsculas) y solo crea los nuevos: *"18 ventas importadas (2 clientes, 1 productos y 1 vendedores nuevos)"*. El tablero pasa a mostrar dos meses; julio suma **104.035.000** confirmadas (13 ventas).
5. Vuelve a importar cualquiera de los dos archivos. Se bloquea porque ya se importó, **aunque el archivo se haya vuelto a guardar** (se compara el contenido, no los bytes). Marcando *Importar de todas formas* se importa de nuevo.
6. **Tiempo real:** abre *Ventas* en dos navegadores (o en una ventana privada) e importa `samples/ventas_agosto_2026.xlsx` en uno de ellos. En el otro aparecen las 16 ventas de agosto sin recargar, con una sola recarga de la lista. Para simular un flujo continuo de ventas:

   ```bash
   docker exec -i odoo_19 python3 /opt/odoo/odoo-bin shell -d odoo19_db --db_host=db \
     --db_user=odoo --db_password=odoo --addons-path=/opt/odoo/addons,/mnt/extra-addons \
     --http-port=8098 < scripts/simulate_sales_stream.py
   ```

   Crea una venta cada 300 ms durante 20 s. En la pestaña *Red* de las herramientas de desarrollo se ve una recarga cada 2 s mientras dura el flujo, y ninguna cuando se detiene.

7. **Versiones de un lote** (requiere el perfil *Responsable*):
   1. Importa `samples/ventas_septiembre_2026.xlsx` (23 ventas con referencia).
   2. Importa `samples/ventas_septiembre_2026_v2.xlsx`. En lugar de importarse como lote nuevo, el asistente pasa a **Comparar con el lote existente**: *21 sin cambios, 1 actualizada (FV-0905, cantidad 12 → 14), 1 nueva (FV-0924) y 1 que falta en el archivo (FV-0923)*. La tabla **Impacto en el total vendido** muestra septiembre con una diferencia de **+5.090.000**: FV-0905 pasa de 9.840.000 a 11.480.000 y FV-0924 suma 3.450.000. Si marcas *Eliminar* en FV-0923, la diferencia pasa al instante a **−1.360.000**, porque se restan sus 6.450.000. La columna *Total al reemplazar* da desde el principio **−1.360.000**: *Reemplazar lote* quita FV-0923 con o sin la casilla. Todavía no se ha guardado nada.
   3. **Guardar como nueva versión** crea la v2 con 24 ventas: la que falta se conserva porque no se marcó *Eliminar*. La v1 queda como *Reemplazada* y el tablero de septiembre cuenta solo la v2. Desde el lote, *Restaurar* vuelve a la v1.
   4. Antes, vuelve a dejar vigente la v1: abre el lote v2, pestaña *Versiones*, y pulsa **Restaurar** en la v1. La corrección trae los mismos cambios que la v2, así que contra la v2 el asistente responde que *el archivo no trae cambios respecto al lote vigente*. Con la v1 vigente, importa `samples/ventas_septiembre_2026_correccion.xlsx` (5 ventas, 4 ya importadas). Se reconoce como **corrección parcial** y ofrece **Aplicar solo los cambios al lote existente**: actualiza FV-0905 y agrega FV-0924 en el mismo lote, sin tocar las otras 19 ventas.

Los Excel se regeneran con `python3 scripts/generate_sample_excels.py`.

---

## 3. Diseño

### Flujo de negocio

```mermaid
flowchart TD
    A(["Analista con el Excel<br/>de ventas del mes"]) --> B["Importar Excel<br/>(asistente)"]
    B --> C{"¿Extensión .xlsx<br/>y hasta 5 MB?"}
    C -- No --> X1["Error de archivo"]
    C -- Sí --> E["Leer y validar TODAS las filas<br/>cabeceras · tipos · obligatorios · mayores que 0<br/>total = cantidad × unitario · estado"]
    E --> F["Resolver maestros<br/>clientes · productos · vendedores<br/>(una consulta por modelo)"]
    F --> G{"¿Clientes o productos nuevos<br/>y quien importa es Usuario?"}
    G -- Sí --> H["Error de fila:<br/>solo un Responsable puede crearlos"]
    G -- No --> I{"¿Hay algún error?"}
    H --> I
    I -- Sí --> X3["Todo o nada: no se crea ninguna venta.<br/>Se listan todos los errores con fila y columna"]
    X3 -. "corregir el archivo" .-> B
    I -- No --> D{"¿Mismas ventas que un lote vigente?<br/>(huella SHA-256 del contenido)"}
    D -- "Sí, sin forzar" --> X2["Bloqueado: indica el lote previo"]
    D -- "Sí, forzado" --> J["Crear maestros faltantes<br/>(sudo acotado · solo Responsable)"]
    D -- No --> VV{"¿Trae Referencia y se parece<br/>a un lote vigente? (umbral)"}
    VV -- No --> J
    VV -- "Sí" --> CMP["Comparar fila por fila y esperar la decisión:<br/>nueva versión · reemplazar · aplicar corrección · cancelar"]
    CMP --> J
    J --> K["Crear el lote y las ventas<br/>en un único create()"]
    K --> L["Aviso: N ventas importadas<br/>y maestros nuevos · abre las ventas del lote"]
    K --> M[/"commit → UN aviso de bus<br/>al grupo del módulo"/]
    M --> N["Listas de ventas abiertas<br/>por otros usuarios"]
    N --> O["Throttle de 2 s:<br/>una recarga por ventana"]
    O --> P["La lista nativa muestra las ventas<br/>sin recargar la página"]
    K --> Q["Tablero: gráfico mes × estado<br/>y tabla dinámica"]
    Q --> R(["Análisis por vendedor, cliente,<br/>producto, estado y mes"])
    K -. "deshacer la importación" .-> S["Responsable borra el lote<br/>→ sus ventas se borran en cascada"]

    V["Ventas creadas a mano<br/>o por integraciones (RPC)"] --> M
```

Las ventas creadas a mano o por una integración pasan por las mismas validaciones del modelo y generan el mismo aviso en tiempo real, porque ambas cosas viven en `sales.import.record` y no en el asistente.

### Modelos

| Modelo | Propósito |
|---|---|
| `sales.import.record` | La venta. `Many2one` a `res.partner`, `product.product` y al vendedor; importes `Monetary` en la moneda de la compañía; `state` (`draft` / `confirmed` / `cancelled`). Índices en fecha, cliente, vendedor, producto, estado y lote, que son las dimensiones del tablero. |
| `sales.import.batch` | El lote: archivo, huella SHA-256 del contenido, número de ventas y de maestros creados. Las ventas se borran en cascada con él. Cada versión es un lote completo enlazado con la anterior (`version`, `is_current`, `previous_batch_id`, `origin_batch_id`) y guarda cuántas ventas cambiaron. |
| `sales.import.salesperson` | El vendedor tal como aparece en el Excel, con un `user_id` opcional. |
| `sales.import.wizard` | El asistente (`TransientModel`), en dos pasos: archivo y, si hace falta, comparación con un lote existente. |
| `sales.import.wizard.line` | Detalle de la comparación (`TransientModel`): solo las ventas actualizadas, nuevas o faltantes, con su resumen antes y después. |
| `sales.import.wizard.month` | Impacto de la comparación en el total vendido de cada mes afectado (`TransientModel`): total actual, total con los cambios y diferencia. |
| `res.config.settings` | El umbral de coincidencia, guardado en el parámetro del sistema `sales_import_analytics.version_match_threshold`. |

### Decisiones

| Tema | Decisión | Por qué |
|---|---|---|
| Cliente / Producto | `Many2one` con búsqueda o creación. Productos por referencia interna y luego por nombre. | Con `Char`, "Cliente A" y "cliente a" serían dos clientes en el análisis. |
| Vendedor | Modelo propio, **nunca `res.users`** | Crear usuarios desde un Excel implica accesos y licencias. Además, el vendedor de un archivo externo no tiene por qué ser usuario. |
| Validación | En el **modelo** (`models.Constraint` + `@api.constrains`) y además en el parser | Se cumple por cualquier vía de creación: UI, importación o RPC. El parser, además, reporta los errores por fila. |
| Todo o nada | Se valida todo antes de crear nada | Una importación parcial impide reimportar el archivo corregido sin duplicar. |
| Valor Total | Se guarda el del archivo y se valida contra cantidad × unitario con la tolerancia de redondeo de la moneda | Sin descuentos ni impuestos en el archivo, una diferencia solo puede ser un error de datos. |
| Duplicados | Por archivo, no por fila, con una huella SHA-256 de las **ventas leídas** (nombres normalizados, sin importar el orden) y no de los bytes | Dos filas iguales pueden ser dos ventas reales; el mismo archivo dos veces, no. Excel guarda metadatos como la fecha de guardado, así que un hash de los bytes no detectaría un archivo abierto y vuelto a guardar sin cambios. |
| "Total del mes" | Agrupación por mes de la fecha de venta, con los estados apilados en el gráfico | Un filtro "este mes" dejaría vacío el tablero para datos de junio de 2026. Apilar por estado separa el total vendido (*Confirmada*) sin ocultar borradores ni canceladas; un filtro por defecto las hacía invisibles. |
| Tablero | Vistas nativas graph y pivot | Cubren el enunciado sin reimplementar gráficos. |
| Versiones | Columna *Referencia* opcional y una versión = un lote completo | Ver *Versionamiento de lotes*. |
| Multicompañía | `company_id` y reglas estándar en ventas y lotes | Patrón idiomático de Odoo y de bajo coste. |

### Versionamiento de lotes

**El problema.** Si alguien corrige una venta del Excel de junio y lo vuelve a subir, la huella cambia y el archivo entraba como un lote nuevo: el tablero contaba junio dos veces y la única salida era borrar a mano el lote anterior.

**La clave: la columna `Referencia`.** Comparar versiones fila por fila exige saber qué venta del archivo nuevo corresponde a cuál del lote. El Excel original no trae ningún identificador, y el contenido no sirve como clave: dos filas iguales pueden ser dos ventas reales, y una clave sacada del contenido cambia justo cuando la venta se corrige (una venta *actualizada* parecería una *faltante* más una *nueva*). Por eso se añade una columna opcional *Referencia* (el número de factura o de pedido). Los archivos sin ella funcionan como antes y nunca se tratan como versiones.

**Detección.** Si la huella no coincide con un lote vigente, se buscan los lotes vigentes de la misma compañía que tengan referencias en común con el archivo y algún mes de venta en común. Para cada uno se calculan dos coberturas: la del lote (qué parte de sus ventas viene en el archivo) y la del archivo (qué parte de sus ventas ya está en el lote). El umbral (*U*, 80 % por defecto) se cambia en *Ajustes*.

| Situación | Resultado | Qué ofrece el asistente |
|---|---|---|
| Cobertura del lote ≥ *U* | **Nueva versión** | Guardar como nueva versión · Reemplazar lote · Cancelar |
| Cobertura del archivo ≥ *U* y cobertura del lote < 50 % | **Corrección parcial**: pocas filas, casi todas conocidas | Aplicar solo los cambios al lote existente · Cancelar |
| Cobertura del archivo ≥ *U* y cobertura del lote entre 50 % y *U* | **Nueva versión** | Igual que la primera fila. Importarlo como lote aparte duplicaría esas ventas. |
| Cualquier otro caso | Lote nuevo, como siempre | Importa directamente |

Son dos consultas agregadas (`_read_group`), sea cual sea el número de lotes. La clasificación y la comparación (`tools/batch_diff.py`) son funciones puras, sin ORM, como el parser.

**Comparación.** Por referencia: *sin cambios*, *actualizada* (mismos datos tras resolver cliente, producto y vendedor, e importes redondeados a la moneda), *nueva* o *falta en el archivo*. El asistente muestra los conteos y el detalle antes y después. Hasta que el usuario confirma **no se crean ni cambian ventas ni lotes**; al confirmar se vuelve a leer y comparar el archivo, por si el lote cambió mientras tanto.

**Impacto en el total vendido.** Antes de confirmar, una tabla muestra por cada mes afectado el *total actual*, el *total con los cambios* y la *diferencia*. Es el número del tablero: ventas **confirmadas** y vigentes de **todos** los lotes de la compañía en ese mes, no solo las del lote comparado.

- **Cómo se calcula.** Solo se suman deltas. Una venta actualizada resta su importe anterior y suma el nuevo, cada uno en su mes; si cambia de mes, afecta a dos. Una venta nueva suma. Un cambio de estado también cuenta: una venta que pasa de *Borrador* a *Confirmada* suma, y una que se cancela resta.
- **Qué consultas hace.** Los totales actuales salen de un solo `_read_group`. La suma de deltas por mes (`month_totals`, en `tools/batch_diff.py`) es una función pura.
- **Ventas que faltan en el archivo.** No cambian el total mientras se conservan. Al marcar *Eliminar*, el total y la diferencia de su mes se recalculan en el formulario sin guardar: son campos calculados que dependen de la casilla.
- **Un número por decisión.** *Total con los cambios* es lo que hará **Guardar como nueva versión** o, en una corrección parcial, **Aplicar solo los cambios**. En modo versión hay además *Total al reemplazar* y su diferencia: **Reemplazar lote** quita todas las faltantes, así que ese total no depende de la casilla *Eliminar*.

| Acción | Efecto |
|---|---|
| **Guardar como nueva versión** | Crea un lote `vN+1` con todas las ventas: las del archivo y las que faltan en él, salvo las marcadas *Eliminar*. La versión anterior queda como *Reemplazada*. Un solo `create` y un solo aviso de bus. |
| **Reemplazar lote** | Borra el lote con **todas** sus versiones y sus ventas, e importa el archivo como versión 1, sin historial. |
| **Aplicar solo los cambios al lote existente** | Corrección parcial: actualiza y agrega las ventas del archivo **en el mismo lote**, sin versión nueva y sin tocar las demás. |
| **Restaurar** (desde el lote) | Hace vigente una versión anterior. Es inmediato porque cada versión es completa. |

**Una sola versión vigente por cadena.** Mientras quede alguna versión, cada cadena tiene exactamente una vigente.

- **Al borrar la vigente**, se reactiva la de número de versión más alto que quede, sea anterior o posterior. Es posterior cuando antes se restauró una versión antigua.
- **Al borrar cualquier versión**, la cadena se vuelve a enlazar: la de menor número pasa a ser el origen y cada una apunta a la anterior que queda. Sin esto, `ondelete="set null"` partiría en lotes sueltos las versiones de una v1 borrada.
- **Dónde se aplica.** Lo hace un `@api.ondelete` antes del borrado, con la cadena aún enlazada.
- **Reparación al actualizar.** Para los datos creados antes del arreglo, `data/sales_import_batch_data.xml` llama a `_ensure_one_current_version` en cada instalación o actualización del módulo. La función es idempotente, así que no hace falta un script de migración.

**Decisiones:**

- **Una versión es un lote completo, no un delta.** Restaurar es mover la marca de vigencia y cada versión se consulta sola. Cuesta duplicar filas, aceptable con el límite de 10.000 filas por archivo.
- **El tablero solo cuenta lo vigente.** `is_current` es un campo almacenado e indexado en la venta (verdadero también para las ventas creadas a mano). Las acciones *Tablero* y *Ventas* filtran por él; las ventas de una versión reemplazada siguen consultables desde su lote.
- **Las faltantes no se borran solas.** Se listan y el usuario decide cuáles eliminar; sin marcar, pasan a la nueva versión.
- **Solo un *Responsable*** crea, reemplaza, corrige o restaura versiones, porque escribe o borra lotes. Un *Usuario* recibe un mensaje claro.
- **Duplicado exacto, igual que antes,** pero solo frente a lotes **vigentes**: volver a subir el contenido de una versión reemplazada propone una nueva versión en lugar de bloquearse (o de importarse duplicado al forzar).
- **Sin script de migración.** Los campos nuevos tienen valores por defecto (`version=1`, `is_current=True`), así que los lotes existentes quedan como versión 1 vigente al actualizar el módulo. La huella de un archivo sin *Referencia* no cambia.

### Seguridad

- Dos grupos bajo un `res.groups.privilege` (Odoo 19):
  - **Usuario:** consulta, importa, crea y edita.
  - **Responsable:** además, borra ventas y lotes.
- Un usuario interno de Odoo 19 **no puede crear** contactos ni productos (hacen falta `base.group_partner_manager` y `product.group_product_manager`). Para no conceder esos grupos, que permiten editar precios, la creación de clientes y productos que faltan usa un **`sudo()` acotado**, documentado como excepción en la constitución del proyecto:
  - solo `create`, nunca `write` ni `unlink`;
  - campos en lista blanca (`name`; `type='consu'`);
  - solo si quien importa es **Responsable**;
  - todo lo creado queda contado en el lote.

  Si quien importa es un *Usuario*, un cliente o producto inexistente es un error de fila.
- Búsquedas con `=ilike` y `escape_psql`. No hay SQL armado a mano ni `eval` de datos del archivo.
- El archivo se valida en formato real, tamaño y número de filas antes de procesarlo.

### Estructura del código

```text
sales_import_analytics/
├── models/            venta, lote y vendedor (invariantes y aviso de bus)
├── tools/             sales_excel_parser.py: lectura y validación pura, sin ORM (bytes → filas + errores)
│                      batch_diff.py: comparación por referencia, clasificación versión / corrección parcial
│                      y total por mes tras los cambios
├── wizard/            orquestación: comprobar duplicado, parsear, resolver referencias, comparar y crear
├── security/          privilegio, grupos, reglas multicompañía y ACL
├── data/              parámetro del sistema con el umbral de versiones
├── views/             lista (js_class), formulario, búsqueda, gráfico, tabla dinámica, ajustes y menús
├── static/src/        trailing_throttle.js y el controlador de la lista en tiempo real
├── static/tests/      tests hoot (throttle y controlador)
└── tests/             tests Python y el runner de los tests JS
```

El parser no conoce el ORM. Recibe como parámetro unas `AmountRules`: cómo redondear la cantidad y cómo comparar importes con la tolerancia de la moneda. Así valida los valores **tal como los guardará el modelo**, y una fila aceptada no puede fallar después sin número de fila. Sus mensajes se traducen de forma explícita con `ParseError.render(env._)`. El asistente solo orquesta. Para resolver las referencias hace **una consulta por modelo**, no una por fila, y crea todas las ventas en **un único `create`**. Un archivo de 10.000 filas se importa en unos 2 s.

---

## 4. Notificaciones en tiempo real

### 4.1 Mecanismo de notificación

**Qué se usa: el bus de Odoo sobre websocket.** No hay polling.

**Qué dispara el aviso** ([`models/sales_import_record.py`](sales_import_analytics/models/sales_import_record.py)). El `create` del modelo envía **un aviso por lote**, sea cual sea el número de registros:

```python
@api.model_create_multi
def create(self, vals_list):
    records = super().create(vals_list)
    if records:
        records._notify_new_records()
    return records

def _notify_new_records(self):
    self.env.ref(NOTIFIED_GROUP)._bus_send(NEW_RECORDS_NOTIFICATION, {})
```

- **Por qué en `create` y no en el asistente.** Así avisa cualquier vía de creación: una importación, un usuario desde el formulario o una integración por RPC.
- **A quién se envía.** El canal es el **grupo del módulo**. En Odoo 19, `res.groups` hereda `bus.listener.mixin`, y `ir.websocket._build_bus_channel_list` suscribe cada sesión a los canales de **todos los grupos de su usuario** (`channels.extend(self.env.user.all_group_ids)`). Resultado: solo reciben el aviso quienes tienen acceso al módulo, sin un canal de texto adivinable, sin override y sin `addChannel` en el cliente.
- **Qué lleva el aviso.** El payload va **vacío**: el aviso solo dice "hay novedades". Cada navegador recarga con sus propios permisos, así que el bus nunca transporta datos que el receptor quizá no pueda ver.
- **Cuándo sale.** El bus encola el mensaje en `cr.precommit`, de modo que **solo se envía si la transacción hace commit**. Una importación que falla y hace rollback no avisa de nada.

**Qué lo recibe.** El servicio `bus_service` del navegador. El controlador de la lista se suscribe al tipo `sales_import_analytics/new_records`.

**Reconexión.** No hace falta código propio. Al reconectarse, el worker del websocket envía el id del último aviso recibido (`last`) y el servidor reenvía los que se perdieron.

**Evidencia contra el servidor real.** Importar 25 ventas generó **1** aviso por websocket, con una latencia de 0,52 s incluida la importación.

### 4.2 Control de ráfagas

**Qué se usa: un throttle que ejecuta al inicio y al final de cada ventana** (leading + trailing), con ventanas de 2 s ([`static/src/utils/trailing_throttle.js`](sales_import_analytics/static/src/utils/trailing_throttle.js)).

```js
export function createTrailingThrottle(callback, interval) {
    let timeoutId = null;
    let pending = false;
    function openWindow() { timeoutId = setTimeout(closeWindow, interval); }
    function closeWindow() {
        timeoutId = null;
        if (pending) { pending = false; run(); }
    }
    function run() { openWindow(); callback(); }   // la ventana se abre antes de ejecutar
    return {
        call() { if (timeoutId !== null) { pending = true; return; } run(); },
        cancel() { clearTimeout(timeoutId); timeoutId = null; pending = false; },
    };
}
```

Cómo se comporta:

- **Primer aviso:** con el throttle en reposo, recarga **al instante**. La latencia es mínima.
- **Avisos dentro de la ventana:** solo la marcan como pendiente.
- **Cierre de la ventana:** si hubo avisos, **una** recarga y se abre otra ventana.

| Escenario | Resultado |
|---|---|
| Ráfaga (200 avisos a la vez) | **2 recargas**: la primera y la del final |
| Flujo sostenido (un aviso cada 300 ms) | **Una recarga cada 2 s** mientras dure |
| Último aviso de una secuencia | Siempre termina en una recarga, sin perder ventas |
| Sin avisos | Ninguna petición |

**Por qué no un debounce simple.** Un debounce ("recargar N ms después del *último* aviso") resuelve la ráfaga corta, pero **falla con un flujo sostenido**. Si los avisos llegan cada 300 ms y el debounce espera 1 s, el temporizador se reinicia en cada aviso y **nunca recarga mientras dure el flujo**. Es un caso de inanición: el usuario vería la lista congelada justo cuando más ventas entran. Ocurre por ejemplo con una integración que carga ventas de forma continua o con varios vendedores importando a la vez.

Odoo 19 usa precisamente ese debounce para un caso parecido (`im_livechat/static/src/views/livechat_looking_for_help_controller_mixin.js`, `useDebounced` de 300 ms). Además, el `debounce` de `@web/core/utils/timing` no tiene `maxWait`, así que no puede resolverlo.

El test [`trailing_throttle.test.js`](sales_import_analytics/static/tests/trailing_throttle.test.js) lo demuestra con el propio `debounce` de Odoo: 0 ejecuciones durante un flujo de 10 s.

**Evidencia en Chrome real.** Con la lista abierta y 62 ventas creadas en 20 s (una cada 300 ms, cada una con su commit y su aviso), la lista recargó a los 13.1, 15.1, 17.1… 33.1 s: **una vez cada 2,0 s** durante todo el flujo. Luego no hubo ninguna recarga en reposo ni errores en la consola.

### 4.3 Integración sin duplicar la UI

Se extiende **solo el controlador** de la lista nativa y se registra como una variante de vista con `js_class` ([`sales_realtime_list_view.js`](sales_import_analytics/static/src/views/sales_realtime_list/sales_realtime_list_view.js)):

```js
export class SalesRealtimeListController extends ListController {
    setup() {
        super.setup();
        this.busService = useService("bus_service");
        this.reloadThrottle = createTrailingThrottle(() => this.reloadList(), RELOAD_INTERVAL_MS);
        this.onNewRecords = () => this.reloadThrottle.call();
        this.busService.subscribe(NEW_RECORDS_NOTIFICATION, this.onNewRecords);
        onWillDestroy(() => {
            this.busService.unsubscribe(NEW_RECORDS_NOTIFICATION, this.onNewRecords);
            this.reloadThrottle.cancel();
        });
    }

    async reloadList() {
        if (status(this) === "destroyed") return;
        if (this.isUserBusy()) {   // edición en línea o filas seleccionadas: reintentar luego
            this.reloadThrottle.call();
            return;
        }
        await this.model.load();
    }

    isUserBusy() {
        const { root } = this.model;
        return Boolean(root.editedRecord || root.selection.length);
    }
}

registry.category("views").add("sales_import_realtime_list", {
    ...listView,
    Controller: SalesRealtimeListController,
});
```

```xml
<list string="Ventas" js_class="sales_import_realtime_list"> … </list>
```

- **Qué se reutiliza.** El renderer, el modelo relacional, el template, la paginación, la selección y la edición son los de la lista estándar.
- **Cómo se recarga.** `model.load()` sin parámetros reutiliza la configuración vigente, así que se conservan filtros, agrupaciones, orden y página. Es la misma recarga que haría el propio Odoo.
- **Qué pasa si el usuario está trabajando.** Si hay una fila en edición en línea o filas seleccionadas para una acción, la recarga se aplaza a la siguiente ventana, en lugar de descartar lo que escribe o perder la selección.

**Cuándo sí haría falta un componente nuevo.** Cuando la interfaz tenga que mostrar algo que la lista no sabe pintar. Por ejemplo:

- un aviso de "12 ventas nuevas, pulsa para verlas", para no mover la lista mientras el usuario lee;
- resaltar las filas recién llegadas;
- combinar tarjetas de indicadores con la lista.

Aun así, lo correcto sería un componente que **envuelva** la vista nativa (con `View` de `@web/views/view`) o un `patch` del renderer, nunca una lista reescrita.

### 4.4 Limpieza de recursos y condición de carrera

**Cómo se deja de escuchar al salir.**

- La suscripción se hace en `setup()` y se deshace en **`onWillDestroy`**: `unsubscribe` más `cancel()` del throttle.
- **Por qué `onWillDestroy` y no `onWillUnmount`.** Un componente puede destruirse **sin haber llegado a montarse**, por ejemplo si el usuario cambia de menú mientras carga la lista. En ese caso `onWillUnmount` no se ejecuta, y la suscripción hecha en `setup()` quedaría huérfana.
- **Una función por instancia.** El callback es propio de cada controlador (`this.onNewRecords`). `bus_service` guarda un mapa de callback a wrapper, así que dos listas abiertas no pueden compartir la misma función sin pisarse al darse de baja.

**Qué pasa si llega un aviso justo al salir.** JavaScript es monohilo, así que el aviso se procesa *antes* o *después* del `unsubscribe`, nunca a la vez:

- **Si llega antes:** a lo sumo deja una recarga programada en el throttle, y `cancel()` la elimina.
- **Si llega después:** ya no hay nadie escuchando.
- **Si había una recarga en curso** (`model.load()` esperando la respuesta del servidor cuando el usuario sale): la guarda `status(this) === "destroyed"` impide lanzar recargas nuevas, y OWL ignora el renderizado de un componente destruido. No hay errores ni peticiones fantasma.

**Qué pasa si llega un aviso justo al entrar.** La lista nativa de Odoo 19 se monta *antes* de tener datos (carga diferida: el panel de control aparece enseguida) y `model.load()` descarta cualquier carga anterior que siga pendiente (`keepLast`). Si el aviso llega durante la carga inicial (es lo que ocurre al guardar una versión de un lote: se abren sus ventas y en ese momento llega el aviso de esas mismas ventas), una recarga inmediata dejaba la carga inicial sin terminar y la lista **en blanco**. Por eso el controlador no recarga hasta que el modelo está listo (`model.isReady`): el aviso queda pendiente en el throttle y la lista recarga en la ventana siguiente, sin perderlo. Lo cubre el test *"a notification during the initial load does not break the list"*.

El test *"after destroying the view nothing listens nor reloads"* ([`sales_realtime_list.test.js`](sales_import_analytics/static/tests/sales_realtime_list.test.js)) lo comprueba así: deja una recarga pendiente, destruye la vista, avanza el tiempo, envía otro aviso y verifica que no hay ninguna petición.

---

## 5. Tests

| Archivo | Qué cubre |
|---|---|
| `test_sales_excel_parser.py` | Cabeceras tolerantes, formatos de fecha y número, variantes de estado, filas vacías; cada error de fila y de archivo (no Excel, vacío, sin cabeceras, sin filas, límite de filas); reporte completo con número de fila. Columna *Referencia*: opcional, obligatoria por fila si existe, sin repetirse; la huella de un archivo sin ella no cambia. |
| `test_batch_diff.py` | Comparación pura por referencia (sin cambios, actualizada, nueva, faltante), clasificación versión / corrección parcial / ninguna en sus fronteras y total por mes tras los cambios (mes sin ventas, varios deltas, deltas negativos, faltante sin cambio). |
| `test_batch_versioning.py` | Nada se escribe hasta confirmar; nueva versión con ventas sin cambios, actualizadas y nuevas; faltante conservada y confirmada; reemplazo completo; corrección parcial (detección, aplicación en el mismo lote y archivo completo posterior sin cambios); frontera 50 %–umbral; debajo del umbral; meses distintos; sin columna *Referencia*; duplicado exacto y forzado; Usuario sin permiso; cada acción solo vale para el tipo detectado; lote cambiado durante la revisión; restaurar; borrar la versión vigente con versiones anteriores, con una posterior reemplazada tras restaurar, la única versión y una intermedia (la cadena se re-enlaza); reparación de cadenas sin vigente o con varias; reimportar una versión reemplazada; tablero solo con lo vigente; un aviso de bus por versión; umbral desde *Ajustes* y su validación; lotes existentes como v1 vigente. Impacto en el total por mes: coincide con el tablero tras guardar la versión y tras aplicar una corrección parcial; incluye otros lotes vigentes del mes y excluye las versiones reemplazadas; solo cuenta confirmadas (cancelar resta, de borrador a confirmada suma); una venta que cambia de mes afecta a los dos; marcar y desmarcar *Eliminar* lo recalcula por el onchange del formulario; el total al reemplazar quita todas las faltantes, no depende de la casilla, coincide con el tablero tras reemplazar y no aparece en una corrección parcial. |
| `test_sales_import_record.py` | Restricciones SQL y de coherencia (también al editar), tolerancia de redondeo, vendedor único sin distinguir mayúsculas, aislamiento multicompañía, agregación del tablero por mes. |
| `test_sales_import_wizard.py` | Importación completa, unificación de variantes, reutilización de maestros, que nunca se crea `res.users`, todo o nada, archivo inválido y límite de tamaño, duplicado y forzado, Usuario frente a Responsable, borrado en cascada y permisos, **10.000 filas en menos de 30 s**. |
| `test_realtime_notification.py` | Un aviso por lote, ninguno sin registros, canal, tipo y payload vacío; una importación genera un solo aviso. |
| `static/tests/trailing_throttle.test.js` | Ráfaga, flujo sostenido, disparo final garantizado, cancelación, llamada reentrante y contraste con el debounce. |
| `static/tests/sales_realtime_list.test.js` | La lista nativa recarga ante un aviso; una ráfaga produce 2 recargas; tras destruir la vista no hay oyentes ni recargas; ni una edición en línea ni una selección de filas se pierden; un aviso durante la carga inicial no deja la lista en blanco. |

---

## 6. Limitaciones conocidas

- Solo `.xlsx` y solo la primera hoja del libro.
- La comparación de nombres no distinguye mayúsculas pero **sí tildes** ("Pérez" ≠ "Perez"). Es coherente con `=ilike` en PostgreSQL y evita crear duplicados frente a la base de datos.
- En multicompañía, un usuario del grupo en otra compañía también recibe el aviso y recarga su lista sin ver cambios. El coste es bajo y el payload vacío no filtra datos.
- Los colores del gráfico los asigna Odoo por orden de serie, no por estado (por ejemplo, *Confirmada* puede salir en rojo). Fijarlos exigiría parchear el renderer del gráfico.
- Los importes de los mensajes de error se formatean con separadores fijos (`9,840,000.00`), no con los del idioma del usuario.
- **Escala de la resolución de referencias.** Se hace una consulta por modelo, pero cada consulta es un `OR` de condiciones `=ilike`, una por nombre distinto. Con cientos de nombres por archivo (el caso de un mes de ventas) es inmediato. Con miles de nombres distintos contra cientos de miles de contactos convendría una sola comparación `lower(name) IN (...)` con la clase `SQL`.
- Si se borra un lote o una venta, las listas abiertas no se recargan: el aviso en tiempo real cubre las creaciones, que es lo que pide el enunciado. Las ventas borradas desaparecen en la siguiente recarga. Restaurar una versión y aplicar una corrección parcial sí avisan, porque cambian las ventas vigentes.
- **Corrección parcial sin historial.** Se aplica sobre el mismo lote, como pidió el negocio: el valor anterior de las ventas corregidas solo queda en el resumen que se mostró antes de confirmar. Si hace falta conservarlo, se puede guardar como nueva versión volviendo a subir el archivo completo.
- **Versiones concurrentes.** Si dos Responsables confirman a la vez una versión del mismo lote, ambas transacciones podrían ver el lote vigente. Lo cubriría un bloqueo de fila (`SELECT … FOR UPDATE`) sobre el lote candidato al confirmar.
- Los resúmenes antes/después de la comparación se recortan en la lista. El texto completo aparece al pasar el ratón.

---

## 7. Uso de herramientas agénticas (Claude Code)

El desarrollo se hizo con **Claude Code**. El agente trabajó siempre bajo supervisión: las decisiones de negocio y de seguridad las tomó el desarrollador.

### Configuración

| Archivo | Propósito |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Prompt base del proyecto: enunciado resumido, decisiones de diseño aprobadas, estándares de Odoo 19, Clean Code, SOLID aplicado a Odoo, rendimiento, seguridad (incluida la excepción de `sudo()`), flujo de trabajo, ramas y bump de versión. |
| [`.claude/skills/odoo-19`](.claude/skills/odoo-19) | Base de conocimiento de la API de Odoo 19 (18 guías; `unclecatvn/agent-skills`). |
| [`.claude/skills/ponytail`](.claude/skills/ponytail) | Fuerza la solución más simple que funciona (YAGNI) y contrarresta el sobre-diseño. |
| [`.claude/skills/caveman`](.claude/skills/caveman) | Respuestas concisas en el chat, para ahorrar tokens. No aplica a los entregables. |
| [`.claude/skills/speckit-*`](.claude/skills) | [GitHub Spec Kit](https://github.com/github/spec-kit): desarrollo guiado por especificación. |
| [`skills-lock.json`](skills-lock.json) | Origen y hash de las skills instaladas con `npx skills`. |

Una regla de `CLAUDE.md` fija el código fuente de Odoo 19 del clon local como **fuente de verdad**. Cada API se verificó ahí con búsquedas dirigidas, y no se dio por buena la memoria del modelo ni lo que dijera la skill.

### Flujo de trabajo

1. **Spec Kit.** Pasos: `constitution` (principios, versión 1.1.0) → `specify` (4 historias, 29 requisitos, 10 criterios medibles) → `clarify` (4 preguntas, más 1 decisión de seguridad durante el plan) → `plan` (investigación contra el código de Odoo, modelo de datos, contratos) → `tasks` (44 tareas) → `analyze` (coherencia entre artefactos) → `implement`. Por decisión del desarrollador, los artefactos (`specs/`, `.specify/`) se quedan en local y no se versionan.
2. **Incrementos.** Cada fase cierra con el módulo actualizado en Docker, los tests en verde, el bump de versión y un commit (ver `git log`).
3. **Registro.** En un archivo de contexto no versionado se anotaron las decisiones y correcciones; de ahí sale esta sección.

### Decisiones y cómo se supervisó al agente

**El desarrollador corrigió al agente**:

| Tema | Propuesta del agente | Decisión del desarrollador | Motivo |
|---|---|---|---|
| Vendedor | `res.users` | Modelo propio | Evitar crear usuarios y que el Excel de ejemplo falle en otra base de datos |
| Total del mes | Filtro "este mes" | Agrupar por mes | El tablero quedaría vacío para el evaluador |
| Duplicados | No detectarlos | Detección por huella del contenido | Poder reimportar con seguridad y deshacer un lote |

**Conflicto de seguridad detectado por el agente, resuelto por el desarrollador.** Durante el plan, el agente verificó que un usuario interno de Odoo 19 no puede crear contactos ni productos. Eso chocaba con "buscar o crear" y con la regla de la constitución que prohíbe `sudo()`. En lugar de romper la regla en silencio, lo planteó como decisión. El desarrollador eligió un `sudo()` acotado solo para Responsables y pidió **enmendar la constitución** con una excepción documentada de cuatro condiciones.

**Pedido explícito del desarrollador.** Añadir Clean Code, SOLID y seguridad como reglas. El agente las acotó con la regla *"si un principio empuja a una abstracción sin segundo uso, gana `ponytail`"*, para no sobre-diseñar.

**Errores que encontraron los tests y la verificación, no la revisión a ojo:**

- **Traducción.** La traducción diferida (`_lt`) resuelta en `__str__` fallaba fuera de un contexto con `env`. Se rediseñó a una traducción explícita, `ParseError.render(env._)`.
- **Throttle.** Tenía un bug de reentrada: una llamada desde el propio callback producía recursión infinita. Se detectó al diseñar el test de edición en línea y se corrigió con un test de regresión.
- **Tests JS saltados.** Se saltaban en silencio por falta de `websocket-client`. Se detectó porque en el log no había ninguna línea `[HOOT]`. Lección: comprobar que un test *se ejecuta*, no solo que *no falla*.
- **Tabla dinámica.** `__count` no es válido en el arch de un pivot. Se sustituyó por `pivot_measures` en el contexto, el patrón que usa el propio Odoo.
- **Datos de prueba.** Los tests dependían de datos que ya había en la base de desarrollo. Se aislaron con nombres propios.
- **Versión.** El agente olvidó un bump de versión exigido por `CLAUDE.md` y lo corrigió antes de continuar.

**Revisión de código final (`/code-review`).** Se revisó la rama completa y aparecieron 10 hallazgos. El agente evaluó cada uno antes de actuar y reprodujo el más grave contra el servidor. 9 se corrigieron con un test de regresión cada uno; el décimo (escala de la resolución de referencias) quedó documentado en §6. Los más relevantes:

- **Redondeo.** El parser validaba con los valores crudos, pero el modelo redondea la cantidad a 2 decimales al guardar. Una fila válida para el parser podía fallar en el modelo con un error sin número de fila. Ahora ambos validan los mismos valores.
- **Vendedor archivado.** Un vendedor archivado no se encontraba y se intentaba crear de nuevo, lo que violaba el índice único.
- **Hoja corrupta.** Una hoja con el XML dañado reventaba durante la lectura perezosa en lugar de reportarse como archivo inválido.
- **Selección de filas.** La recarga en tiempo real borraba la selección de filas del usuario.
- **Otros:** `price_unit` se sumaba en la tabla dinámica, no se validaba la extensión del archivo y había etiquetas y límites repetidos.

**Validación con un segundo mes.** Al generar el Excel de julio y regenerar el de junio, junio se importó dos veces. La huella se calculaba sobre los bytes del archivo, y openpyxl (igual que Excel) cambia los bytes en cada guardado. Se corrigió para calcularla sobre las ventas leídas, con tests de regresión. Ahora un archivo reguardado se detecta como duplicado.

**Redirección tras importar.** Al terminar la importación desde el formulario, el lote se creaba pero el navegador fallaba con `TypeError: Cannot read properties of undefined (reading 'map')` y no redirigía a sus ventas. La acción de las ventas del lote viaja anidada en `params.next` de la notificación, y el servidor (`clean_action`) solo completa `views` a partir de `view_mode` en la acción de primer nivel. Se reprodujo en Chrome con el servicio de acciones y se corrigió declarando `views` de forma explícita, con un test de regresión. Los tests Python solo comprobaban el diccionario devuelto, y las pruebas de extremo a extremo por RPC no ejecutaban la acción en el navegador.

**Versionamiento de lotes (incremento posterior).** Antes de programar, el agente revisó el código y avisó de que **las ventas no tenían ninguna referencia única**: el Excel no trae un ID y el contenido no sirve como clave. Propuso una columna *Referencia* opcional y el desarrollador la aprobó. El desarrollador también ajustó el diseño: pidió que los lotes existentes quedaran como v1 sin script, exponer el umbral en *Ajustes* y añadir la **corrección parcial**, aplicada sobre el mismo lote en lugar de crear una versión. Problemas que encontraron los tests y la verificación con los Excel reales:

- **Escribir `company_id`** al corregir una venta recalculaba la moneda, y la restricción del total se evaluaba con el importe antiguo. La corrección en el sitio ya no escribe lote ni compañía.
- **Caché obsoleta.** `version_ids` era un campo calculado sin dependencia de las versiones nuevas: tras crear una, restaurar no veía la versión vigente. Se recalcula sobre un `One2many` inverso, que el ORM invalida solo.
- **Versión reemplazada tratada como duplicado.** Tras restaurar la v1, volver a subir el archivo de la v2 se bloqueaba, y forzarlo creaba un lote duplicado. El duplicado exacto ahora solo se compara con lotes vigentes.
- **Número de versión repetido** al crear una versión desde una restaurada. Ahora se numera con el máximo de la cadena.
- **Lista en blanco tras guardar una versión** (encontrado por el desarrollador en la revisión manual). El servidor guardaba bien y devolvía las ventas, pero la lista no se pintaba. El log mostró dos lecturas de la lista con 50 ms de diferencia: la carga inicial y una recarga en tiempo real, porque el aviso de bus de esas mismas ventas llegó mientras la lista se abría. El agente lo reprodujo en Chrome headless (inyectando el aviso durante una carga retrasada) y encontró la causa en el código de Odoo 19. La lista se monta antes de tener datos y `model.load()` descarta la carga anterior (`keepLast`), así que la carga inicial no terminaba nunca. Un primer arreglo, comprobar `status(this) === "mounted"`, no bastaba precisamente por eso, y la reproducción lo descartó antes de darlo por bueno. La corrección espera a `model.isReady`, con un test hoot que falla sin ella. Lección: los tests con datos simulados no reproducían el orden real de los eventos, y hubo que forzarlo.
- **Impacto en el total por mes** (ajuste pedido tras la revisión). Antes de programar, el agente preguntó tres cosas que el enunciado dejaba abiertas:
  - qué estados cuentan: solo confirmadas, como el total vendido del tablero;
  - de qué es el total: del mes completo del tablero, no solo del lote;
  - qué pasa con las faltantes: el total se recalcula al marcar *Eliminar*.

  En la verificación en Chrome headless, la columna *Total con los cambios* salía truncada y se le fijó el ancho. El agente también comprobó en vivo que marcar *Eliminar* cambia el total sin guardar. En la revisión, el desarrollador pidió añadir el total de *Reemplazar lote*, para que ninguna decisión quedara sin su número.
- **Cadena sin versión vigente** (encontrado por el agente al revisar los datos después de la prueba manual). El lote v2 de una prueba anterior había quedado *Reemplazado*, sin cadena y fuera del tablero.
  - **Causa:** al borrar la vigente solo se reactivaba la versión anterior. Tras restaurar la v1, borrarla no dejaba ninguna vigente. Además, `ondelete="set null"` partía la cadena.
  - **Regla:** el desarrollador fijó una versión vigente por cadena, la de número más alto que quede.
  - **Arreglo:** la cadena se re-enlaza al borrar, y los datos se reparan con una función idempotente que se ejecuta al actualizar el módulo, sin script de migración.

**Verificación final, más allá de los tests unitarios.** Importación real por RPC, cliente websocket autenticado contando avisos y Chrome headless (protocolo DevTools) con la lista abierta contando recargas durante un flujo sostenido. Las cifras están en §4.1 y §4.2.
