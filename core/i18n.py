"""
core/i18n.py — bilingual CLI strings (the viewer has its own dict).

Tiny on purpose: t(lang) returns the message table; code does t["key"].
Adding a language = adding a dict here and in viewer.html's I18N.
"""

MESSAGES = {
    "en": {
        "wiz_welcome": "apthunt setup — answer a few questions, get a config.toml.\n"
                       "Press Enter to accept the [default] shown.",
        "wiz_city": "City for map searches (e.g. 'Madrid, Spain')",
        "wiz_operation": "Are you buying or renting? 1) buy  2) rent",
        "wiz_ptype": "Property type, in your portals' own wording",
        "wiz_currency": "Currency: 1) COP  2) USD  3) EUR  4) MXN  5) other",
        "wiz_currency_code": "ISO currency code (e.g. GBP)",
        "wiz_locale": "Number-format locale (e.g. en-GB)",
        "wiz_multiplier": "Price shorthand: does typing '650' mean 650 million? 1) yes  2) no, literal",
        "wiz_phone_cc": "Phone country code to prepend to bare mobiles (blank = none)",
        "wiz_price_max": "Max price (digits only, blank = no cap)",
        "wiz_beds": "Minimum bedrooms",
        "wiz_baths": "Minimum bathrooms",
        "wiz_parking": "Require parking? y/n",
        "wiz_age": "Max building age in years (blank = ignore)",
        "wiz_zones": "Zones/neighborhoods you want, comma-separated\n"
                     "  (display names; URL slugs are derived automatically)",
        "wiz_builtins": "Enable the built-in Colombian portals (FincaRaíz, Ciencuadras, Properati)? y/n",
        "wiz_builtins_no": "  OK — no portals enabled yet. Add your city's sites with a no-code\n"
                           "  adapter: see docs/ADDING_A_SITE.md (it takes ~15 minutes).",
        "wiz_city_slug": "City slug used in {} URLs",
        "wiz_poi": "Add a point of interest for commute distances? Name (blank = done)",
        "wiz_poi_lat": "  {} latitude",
        "wiz_poi_lng": "  {} longitude",
        "wiz_ntfy": "ntfy.sh topic for push alerts (blank = off; suggestion: {})",
        "wiz_done": "\nWrote {}. Next steps:\n"
                    "  1. apthunt scrape     (first run builds your baseline)\n"
                    "  2. apthunt serve      (opens the viewer at http://localhost:8000)\n"
                    "Edit config.toml anytime — docs/CONFIG.md explains every key.",
        "wiz_exists": "{} already exists. Re-run with --force to overwrite it.",
        "wiz_viewer_copied": "Copied viewer.html into this folder (it's a single self-contained file).",
        "add_title": "Title (e.g. 'Building on 7th Ave')",
        "add_zone": "Zone",
        "add_address": "Address",
        "add_price": "Price (digits, blank if unknown)",
        "add_beds": "Bedrooms",
        "add_baths": "Bathrooms",
        "add_area": "Area m²",
        "add_phone": "Contact phone",
        "add_url": "Listing URL (blank for walk-ins)",
        "add_prospect": "Is this an unlisted prospect (you'll ask the doorman)? y/n",
        "add_notes": "Notes",
        "add_done": "Added to {} — it will be merged into your next scrape.",
        "serve_hint": "Serving {} at http://localhost:{} — opening viewer. Ctrl+C stops.",
        "serve_no_viewer": "viewer.html not found in {}. Run from your apthunt folder, "
                           "or run `apthunt init` here first.",
        "scrape_none": "No portals enabled in config.toml — enable one or add a no-code "
                       "adapter (docs/ADDING_A_SITE.md).",
        "scrape_zero": "0 listings — leaving the existing CSV untouched (nothing overwritten).\n"
                       "If every source printed 'fetch failed' / 'HTTP ...', confirm Scrapling is\n"
                       "installed and try one URL by hand to see the real error.",
        "demo_exists": "{} already exists — refusing to overwrite your real data. "
                       "Use --force if you really want demo data.",
        "demo_done": "Demo data written. Run `apthunt serve` and explore the viewer.",
        "notify_off": "[notify] ntfy_topic is empty in config.toml — nothing to test.",
        "notify_ok": "Push sent. Check the ntfy app / https://ntfy.sh/{} in your browser.",
        "notify_fail": "Push failed — see the error above.",
    },
    "es": {
        "wiz_welcome": "Configuración de apthunt — responde unas preguntas y obtén tu config.toml.\n"
                       "Presiona Enter para aceptar el [valor] sugerido.",
        "wiz_city": "Ciudad para búsquedas en el mapa (ej. 'Bogotá, Colombia')",
        "wiz_operation": "¿Compras o arriendas? 1) comprar  2) arrendar",
        "wiz_ptype": "Tipo de inmueble, como lo nombran tus portales",
        "wiz_currency": "Moneda: 1) COP  2) USD  3) EUR  4) MXN  5) otra",
        "wiz_currency_code": "Código ISO de la moneda (ej. GBP)",
        "wiz_locale": "Locale de formato numérico (ej. es-CO)",
        "wiz_multiplier": "Atajo de precio: ¿escribir '650' significa 650 millones? 1) sí  2) no, literal",
        "wiz_phone_cc": "Indicativo de país para celulares sueltos (vacío = ninguno)",
        "wiz_price_max": "Precio máximo (solo dígitos, vacío = sin tope)",
        "wiz_beds": "Habitaciones mínimas",
        "wiz_baths": "Baños mínimos",
        "wiz_parking": "¿Exigir parqueadero? s/n",
        "wiz_age": "Antigüedad máxima en años (vacío = ignorar)",
        "wiz_zones": "Zonas/barrios que te interesan, separados por coma\n"
                     "  (nombres normales; los slugs de URL se derivan solos)",
        "wiz_builtins": "¿Activar los portales colombianos integrados (FincaRaíz, Ciencuadras, Properati)? s/n",
        "wiz_builtins_no": "  OK — sin portales activos por ahora. Agrega los sitios de tu ciudad\n"
                           "  con un adaptador sin código: docs/ADDING_A_SITE.es.md (~15 minutos).",
        "wiz_city_slug": "Slug de ciudad usado en las URLs de {}",
        "wiz_poi": "¿Agregar un punto de interés para distancias? Nombre (vacío = listo)",
        "wiz_poi_lat": "  Latitud de {}",
        "wiz_poi_lng": "  Longitud de {}",
        "wiz_ntfy": "Topic de ntfy.sh para alertas push (vacío = apagado; sugerencia: {})",
        "wiz_done": "\nEscribí {}. Próximos pasos:\n"
                    "  1. apthunt scrape     (la primera corrida crea tu línea base)\n"
                    "  2. apthunt serve      (abre el visor en http://localhost:8000)\n"
                    "Edita config.toml cuando quieras — docs/CONFIG.md explica cada llave.",
        "wiz_exists": "{} ya existe. Vuelve a correr con --force para sobreescribirlo.",
        "wiz_viewer_copied": "Copié viewer.html a esta carpeta (es un solo archivo autocontenido).",
        "add_title": "Título (ej. 'Edificio sobre la Cra 7')",
        "add_zone": "Zona",
        "add_address": "Dirección",
        "add_price": "Precio (dígitos, vacío si no se sabe)",
        "add_beds": "Habitaciones",
        "add_baths": "Baños",
        "add_area": "Área m²",
        "add_phone": "Teléfono de contacto",
        "add_url": "URL del aviso (vacío para hallazgos presenciales)",
        "add_prospect": "¿Es un prospecto NO listado (preguntarás en portería)? s/n",
        "add_notes": "Notas",
        "add_done": "Agregado a {} — se mezclará en tu próximo scrape.",
        "serve_hint": "Sirviendo {} en http://localhost:{} — abriendo el visor. Ctrl+C para parar.",
        "serve_no_viewer": "No hay viewer.html en {}. Corre desde tu carpeta apthunt, "
                           "o corre `apthunt init` aquí primero.",
        "scrape_none": "No hay portales activos en config.toml — activa uno o agrega un "
                       "adaptador sin código (docs/ADDING_A_SITE.es.md).",
        "scrape_zero": "0 avisos — dejo el CSV existente intacto (no se sobreescribió nada).\n"
                       "Si cada fuente imprimió 'fetch failed' / 'HTTP ...', confirma que Scrapling\n"
                       "está instalado y prueba una URL a mano para ver el error real.",
        "demo_exists": "{} ya existe — no voy a sobreescribir tus datos reales. "
                       "Usa --force si de verdad quieres los datos de demo.",
        "demo_done": "Datos de demo escritos. Corre `apthunt serve` y explora el visor.",
        "notify_off": "[notify] ntfy_topic está vacío en config.toml — nada que probar.",
        "notify_ok": "Push enviado. Revisa la app de ntfy / https://ntfy.sh/{} en tu navegador.",
        "notify_fail": "El push falló — mira el error de arriba.",
    },
}


def t(lang: str) -> dict:
    return MESSAGES.get(lang, MESSAGES["en"])
