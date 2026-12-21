# 2 gaijin 3n Japón

Archivo del diario de Marina y Jeudiel sobre su estancia en Japón. El sitio reúne 13 entradas, la bienvenida, las fotografías y cinco comentarios publicados. Conserva los enlaces de las entradas, categorías, etiquetas, autores y la galería de Evangelion.

Cada entrada se guarda como un archivo HTML y un JSON con el mismo nombre en `content/posts/`. La bienvenida está en `content/pages/`. Las imágenes conservan sus rutas en `static/wp-content/uploads/`. Los vídeos y formularios externos se abren al seguir sus enlaces. Los comentarios del archivo se pueden leer dentro de su entrada.

Para actualizar el sitio, modifica sus archivos fuente. El workflow de GitHub Pages comprueba las rutas locales y despliega cada cambio en `main`. La URL definitiva es `https://2g3j.jeudiel.com`. Las compilaciones con otras direcciones están marcadas como vistas previas para buscadores.

## Previsualizar localmente

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
python3 -m http.server 8765 --directory dist
```

El texto y las imágenes pertenecen a sus respectivos autores.
