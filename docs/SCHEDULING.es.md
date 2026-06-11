# Programar scrapes (y que te avise el celular)

*In English: [SCHEDULING.md](SCHEDULING.md)*

apthunt no trae demonio propio a propósito — tu sistema operativo ya tiene
un buen programador, y un `apthunt scrape` agendado + un topic de ntfy te
dan el ciclo completo de "avísame cuando aparezca algo nuevo o más barato".

**Cadencia recomendada:** 1–2 scrapes al día sobran. Los avisos se mueven
en días, no en minutos, y la cortesía importa más que la frescura. Un buen
arreglo: una corrida en la mañana; agrega otra en la noche si tu mercado
está caliente.

## Windows (Programador de tareas)

Por interfaz:

1. Inicio → "Programador de tareas" → **Crear tarea básica…**
2. Nombre: `apthunt scrape` → Desencadenador: **Diariamente**, p. ej. 07:30.
3. Acción: **Iniciar un programa**
   - Programa: `python`
   - Argumentos: `apthunt.py scrape`
   - Iniciar en: `C:\ruta\a\apthunt`   ← importante (ahí vive config.toml)
4. Finalizar. Clic derecho a la tarea → Ejecutar, para probarla una vez.

En una línea (PowerShell, ajusta la ruta):

```powershell
schtasks /Create /TN "apthunt scrape" /SC DAILY /ST 07:30 `
  /TR "cmd /c cd /d C:\ruta\a\apthunt && python apthunt.py scrape"
```

Tips:

- En la configuración de la tarea, activa "Ejecutar la tarea lo antes
  posible después de un inicio programado perdido" — los portátiles duermen.
- Logs: agrega `>> data\scrape.log 2>&1` dentro del `cmd /c "…"` si quieres
  rastro en papel.

## Linux / WSL (cron)

```bash
crontab -e
# m h dom mon dow
30 7 * * *  cd /home/tu/apthunt && /usr/bin/python3 apthunt.py scrape >> data/scrape.log 2>&1
```

## macOS (launchd, esquema)

cron también sirve en macOS, pero launchd sobrevive mejor los reinicios:
crea `~/Library/LaunchAgents/com.apthunt.scrape.plist` con
`ProgramArguments` = `["/usr/bin/python3", "apthunt.py", "scrape"]`,
`WorkingDirectory` apuntando a tu clon y `StartCalendarInterval`
`{Hour = 7; Minute = 30;}`, y luego `launchctl load`.

## El lado de las alertas (ntfy.sh)

1. Instala la app **ntfy** (Play Store / App Store), o deja abierta
   `https://ntfy.sh/TU-TOPIC` en cualquier navegador.
2. Elige un topic como `apthunt-ana-k93jx2`. **El nombre del topic es el
   único secreto** — cualquiera que lo adivine puede leer tus alertas, así
   que hazlo largo y aleatorio, y no pongas tu dirección en él.
3. `config.toml`:

   ```toml
   [notify]
   ntfy_topic = "apthunt-ana-k93jx2"
   notify_on = ["new", "price_drop"]      # agrega "removed" si también los quieres
   ```

4. Verifica el tubo completo:

   ```bash
   apthunt notify-test
   ```

La corrida agendada solo notifica cuando algo cambió de verdad — sin
novedades, sin ruido. (La primera corrida tras configurar es la línea base
y nunca alerta.)

## ntfy autoalojado (opcional)

Si prefieres no usar el servidor público ntfy.sh, ntfy es open source y muy
fácil de autoalojar; apunta `[notify] server` a tu instancia.
