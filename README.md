# File Review Desktop

Aplicación de escritorio para revisar la estructura de un archivo de texto del Formato 536. La revisión se ejecuta en el equipo del usuario.

## Descargar para Windows

En [Releases](https://github.com/PinedaS/file-review-desktop-app/releases), abre la versión publicada más reciente y busca `FileReviewDesktop.exe` en **Assets**. El ejecutable se abre directamente en Windows y no requiere instalar Python.

Antes de la primera publicación, el paquete de prueba se obtiene desde **Actions → Build Windows app → Artifacts → FileReviewDesktop-Windows** en una ejecución manual exitosa. Esta descarga requiere iniciar sesión en GitHub y llega como ZIP.

## Ejecutar

Requiere Python 3.12 con Tkinter. Desde la carpeta del proyecto:

```sh
python app.py
```

## Revisar un 536

1. Selecciona el archivo en **Archivo 536**.
2. Pulsa **Validar 536**.
3. Consulta el panel **Resultados**. La aplicación revisa el encabezado y el cierre, la longitud de los registros, los consecutivos y el total declarado. Si encuentra un problema, indica la línea cuando corresponde.

La revisión actual cubre la estructura del 536. El cruce con el 631 y la validación de los valores de negocio están pendientes.

## Preparar una versión de Windows

1. Ejecuta manualmente **Build Windows app** desde `main` una vez integrado el cambio.
2. Descarga **FileReviewDesktop-Windows**, extrae el ZIP y verifica el ejecutable con archivos ficticios.
3. Crea una versión en **Releases** con una etiqueta de versión sobre el mismo commit que compiló la ejecución. Adjunta `FileReviewDesktop.exe` y `FileReviewDesktop.exe.sha256`.

## Contribuir

Crea una rama corta desde `main` para cada cambio. Usa un nombre como `feature/file-picker`, `fix/startup` o `docs/usage`. Abre un pull request hacia `main` con un resumen y los pasos para comprobar el cambio.

Revisa el diff antes de subirlo y mantén los archivos de trabajo, los datos y las credenciales fuera de Git. Espera a que la comprobación de Windows pase antes de integrar con **Squash and merge**. GitHub elimina la rama remota después de integrar el cambio.
