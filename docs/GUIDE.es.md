# apthunt — Guía de uso

*In English: [GUIDE.md](GUIDE.md)*

Todo, desde la instalación hasta la rutina diaria. La referencia de llaves
de configuración está en [CONFIG.md](CONFIG.md) (inglés); para agregar un
portal nuevo: [ADDING_A_SITE.es.md](ADDING_A_SITE.es.md).

## 1. Instalar

```bash
git clone https://github.com/johnvergel-dev/House-Research.git apthunt
cd apthunt
pip install -e .
```

Eso te da el comando `apthunt` (equivalente: `python apthunt.py …`).
Requisitos: Python ≥ 3.10. La única dependencia es
[Scrapling](https://github.com/D4Vinci/Scrapling) (descargas) — el parseo,
el visor y los tests no dependen de nada.

Solo si activas un portal con `fetcher = "browser"` (p. ej. `metrocuadrado`):

```bash
scrapling install        # descarga única de un navegador headless
```

## 2. Inicializar

```bash
apthunt init
```

El asistente pregunta (en español o inglés — la primera pregunta elige):

1. **Ciudad** — para las búsquedas de respaldo en Google Maps / Street View.
2. **Compra o arriendo**, y el **tipo de inmueble** como lo nombran tus portales.
3. **Preset de moneda** (COP / USD / EUR / MXN / otra) — define el formato
   numérico, el atajo de millones y el indicativo telefónico de una vez.
4. **Presupuesto y mínimos** — precio máximo, habitaciones, baños,
   parqueadero, antigüedad máxima.
5. **Zonas** — los barrios que de verdad quieres, separados por coma. Los
   slugs de URL se derivan solos (`Chicó` → `chico`); los raros se corrigen
   después con `[filters.zone_slugs]`.
6. **Portales** — activa o no los colombianos integrados; en otra ciudad
   sáltalos y agrega después un adaptador sin código.
7. **Puntos de interés** — pares lat/lng opcionales para distancias.
   (Tip: clic derecho en cualquier punto de Google Maps → la primera opción
   del menú copia las coordenadas.)
8. **Topic de ntfy** — alertas push opcionales; vacío = apagado.

Resultado: un `config.toml` comentado que puedes seguir editando a mano.
Está en el .gitignore — tus criterios de búsqueda son tuyos.

## 3. Scrapear

```bash
apthunt scrape
```

Qué pasa, en orden:

1. Cada portal activo arma sus URLs de búsqueda (una por zona), consulta
   **robots.txt**, duerme `delay` segundos entre peticiones y parsea la
   página de resultados. No se piden páginas de detalle.
2. Las tarjetas pasan por tus filtros: tipos excluidos, zona, rango de
   precio, habitaciones mínimas (L2), luego parqueadero / antigüedad (L3).
3. Se mezcla `data/manual.csv` (tus hallazgos a mano, ver §6).
4. Todo se normaliza al esquema canónico y se deduplica (misma URL = mismo
   aviso; misma zona+dirección+área+habitaciones entre portales = misma
   propiedad: gana la fila más completa y se rellenan los vacíos).
5. Se compara contra el CSV anterior: **nuevos / retirados / cambios de
   precio** → `data/changes.json`, un snapshot gzip queda en
   `data/history/`, y se imprime el resumen. Si configuraste ntfy, el push
   sale en este momento.

Flags útiles mientras calibras:

```bash
apthunt scrape --portal fincaraiz          # solo un portal (aunque esté off)
apthunt scrape --zone Chapinero            # solo una zona
apthunt scrape --max-pages 1               # corrida rápida de prueba
apthunt scrape --dump-html data/debug      # guarda el HTML crudo (debug)
```

**Nota de la primera corrida:** es tu línea base — todo es "nuevo", así que
no envía alerta.

## 4. Explorar (el visor)

```bash
apthunt serve            # http://localhost:8000/viewer.html
```

> Conserva el puerto por defecto. Tus estados/notas/etiquetas viven en el
> localStorage del navegador, atado a `localhost:8000`. Cambiar de puerto
> los "esconde" (no se pierden — vuelve a servir en 8000 y reaparecen).

Tres vistas — **Tarjetas**, **Tabla** (columnas ordenables) y **Mapa**
(pines coloreados por $/m² contra la mediana filtrada: verde = buen valor,
rojo = caro). El botón EN/ES de la barra cambia el idioma cuando quieras.

Cosas que vale la pena saber:

- **Las cajas de precio usan atajo** cuando tu moneda tiene
  `price_shorthand_multiplier = 1_000_000`: escribir `650` significa 650
  millones.
- **Las medianas de $/m²** se recalculan sobre lo que muestran tus filtros,
  así que "buen valor" siempre significa *dentro de lo que estás considerando*.
- **Estados** (`nuevo / por visitar / visitado / oferta / descartado`); el
  filtro por defecto esconde los descartados.
- **Etiquetas**: predefinidas de un clic (⭐ favorito, visitar ya, …,
  configurables en `[tags.presets]`) más las tuyas de texto libre; filtra
  por cualquiera. Colores deterministas.
- **Notas** de texto libre por aviso.
- Todo lo anterior se **autoguarda en localStorage** al editarlo y se
  re-aplica en cada carga de CSV — re-scrapear nunca te cuesta tu trabajo.
  **Exportar CSV** descarga el CSV anotado cuando quieras respaldo portable.
- **Insignias de Nuevo**: los ids que este navegador nunca ha visto salen
  con "Nuevo" + contador + filtro "solo nuevos" — después de cada scrape
  revisas solo lo que apareció.
- **Bajadas de precio**: precio viejo tachado + píldora verde ↓pct (gris ↑
  para subidas). **Retirados** abre un panel con los avisos que salieron y
  su último precio.
- **Chips de distancia** (si configuraste POIs): km en línea recta por
  punto; hay filtro de km máximos y orden por distancia. Marcadores ⭐ en
  el mapa.

Sin servidor (doble clic a `viewer.html`): todo funciona igual, solo cargas
el CSV con el botón **Cargar CSV**.

## 5. Seguir los cambios en el tiempo

```bash
apthunt diff                          # cambios del último scrape, en detalle
apthunt diff previous latest          # lo mismo, explícito
apthunt diff 20260607-000000.csv.gz latest    # cualquier par de snapshots
```

`data/history/` conserva los `history_keep` snapshots más recientes (60 por
defecto). Ese es tu historial de precios — nada se pierde en silencio.

## 6. Hallazgos manuales y prospectos

Dos tipos de vivienda nunca salen de un scraper:

- **Avisos que ves en redes** (Facebook Marketplace, Instagram, un WhatsApp
  reenviado). Scrapear esas plataformas viola sus términos; anotar a mano
  lo que viste, no:

  ```bash
  apthunt add        # responde las preguntas; queda en data/manual.csv
  ```

- **Prospectos** — un edificio que te encanta y NO está en venta. Responde
  "sí" a la pregunta de prospecto y entra al pipeline con botón **Llamar —
  ¿venden?** y el embudo de vendedor
  (`por contactar → abierto a vender / no vende → negociando`). La
  estadística "Por llamar" del visor es tu lista de llamadas pendiente.

Las entradas manuales se mezclan en cada scrape (y **se saltan tus
filtros** — las agregaste a propósito).

## 7. Alertas en tu celular

1. Instala la app **ntfy** (Android/iOS) o deja abierta
   `https://ntfy.sh/<topic>` en una pestaña.
2. Elige un topic largo y aleatorio (funciona como contraseña):
   `apthunt-ana-k93jx2`.
3. `config.toml` → `[notify] ntfy_topic = "apthunt-ana-k93jx2"`.
4. `apthunt notify-test` → suena tu celular.

Cada scrape enviará un resumen como:

```
apthunt: 2 new, 1 price drop
DROP -4.6%  $650M -> $620M  Apartamento Quinta Camacho (Chapinero)
https://...
```

`notify_on` controla qué eventos notifican: `new`, `price_drop`, `removed`.

Para scrapear con horario (el complemento natural de las alertas):
[SCHEDULING.es.md](SCHEDULING.es.md).

## 8. Archivos de datos

| Archivo | Qué es | ¿Va al repo? |
|---|---|---|
| `config.toml` | tu definición de búsqueda | no (gitignored) |
| `data/listings.csv` | estado actual, esquema canónico | no |
| `data/history/*.csv.gz` | un snapshot por scrape | no |
| `data/changes.json` | último diff (insignias del visor, `diff`) | no |
| `data/viewer_config.json` | settings del visor generados del config | no |
| `data/manual.csv` | tus hallazgos a mano | no |
| `data/id_migration.json` | mapa de ids viejos→nuevos (remapeo de ediciones) | no |

Las columnas canónicas del CSV están definidas en `core/schema.py`.

## 9. Respaldos y el detalle del localStorage

Tus **anotaciones** (estados/notas/etiquetas) viven en el navegador, no en
el CSV — eso permite que un re-scrape regenere el CSV sin tocar tu trabajo.
Dos consecuencias:

- **Respaldo** = presiona **Exportar CSV** de vez en cuando (incluye las
  anotaciones).
- Otro navegador, otra máquina, ventana privada u otro puerto = otro
  localStorage. Exporta en un lado, carga en el otro.

"Borrar memoria del navegador" en la barra lateral limpia anotaciones e
historial de nuevos (con confirmación).

## 10. Solución de problemas

| Síntoma | Causa probable / arreglo |
|---|---|
| `fetch failed` / `HTTP 403` en todas las URLs | El portal bloquea el fetcher básico. Reintenta más tarde; prueba la URL a mano; considera `fetcher = "browser"` + `scrapling install`. |
| `robots.txt disallows …` | El portal pide no bajar esa ruta. apthunt obedece y salta la zona. Usa las alertas del propio portal para esa zona. |
| `0 avisos — dejo el CSV existente intacto` | Fallaron las descargas o el filtro botó todo. Corre con `--portal X --zone Y --max-pages 1 --dump-html data/debug`, inspecciona el HTML y usa `apthunt test-adapter`. |
| El scrape corre pero un portal sale con campos vacíos | El sitio cambió su HTML. Revalida con `test-adapter` sobre una captura fresca; en portales sin código ajusta las rutas del config. |
| El visor sale vacío con `file://` | Normal — fetch está bloqueado en URLs de archivo. Usa **Cargar CSV** o `apthunt serve`. |
| Mis ediciones desaparecieron | Casi siempre: otro origen (puerto/navegador/perfil). Sirve en el 8000 con el mismo navegador. En el peor caso, recarga tu último **Exportar CSV**. |
| La consola muestra signos raros (Ñ, ó) | `chcp 65001` o usa Windows Terminal; apthunt ya imprime UTF-8. |
